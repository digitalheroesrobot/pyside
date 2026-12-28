"""Local camera face detection and opt-in face-template recognition.

Uses OpenCV YuNet for detection and SFace for embeddings. Only numerical
templates and consented cropped face portraits are stored; full camera frames are never written to disk.
"""

import json
import sqlite3
import time
from pathlib import Path


MODEL_DIR = Path(__file__).resolve().parents[2] / "models" / "face"
DETECTOR_MODEL = MODEL_DIR / "face_detection_yunet_2023mar.onnx"
RECOGNIZER_MODEL = MODEL_DIR / "face_recognition_sface_2021dec.onnx"
COSINE_THRESHOLD = 0.363


class FaceModelUnavailable(RuntimeError):
    pass


class FaceIdentityStore:
    """Local SQLite store for consented identity labels and face embeddings."""

    def __init__(self, database_path=None):
        if database_path is None:
            database_path = (
                Path.home()
                / ".local"
                / "share"
                / "aeros_hud"
                / "face_identities.sqlite3"
            )
        self.path = Path(database_path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self):
        with self._connect() as db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS identities (
                    identity_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    display_name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    embedding_json TEXT NOT NULL,
                    consented_at REAL NOT NULL,
                    consent_version TEXT NOT NULL DEFAULT '1.0',
                    consent_statement TEXT NOT NULL DEFAULT '',
                    portrait_jpeg BLOB,
                    updated_at REAL NOT NULL
                )
                """
            )
            columns = {
                row["name"]
                for row in db.execute("PRAGMA table_info(identities)").fetchall()
            }
            if "consent_version" not in columns:
                db.execute(
                    "ALTER TABLE identities ADD COLUMN consent_version "
                    "TEXT NOT NULL DEFAULT '1.0'"
                )
            if "consent_statement" not in columns:
                db.execute(
                    "ALTER TABLE identities ADD COLUMN consent_statement "
                    "TEXT NOT NULL DEFAULT ''"
                )
            if "portrait_jpeg" not in columns:
                db.execute("ALTER TABLE identities ADD COLUMN portrait_jpeg BLOB")

    def list_identities(self):
        with self._connect() as db:
            rows = db.execute(
                "SELECT identity_id, display_name, updated_at, portrait_jpeg IS NOT NULL AS has_portrait FROM identities "
                "ORDER BY display_name"
            ).fetchall()
        return [dict(row) for row in rows]

    def portrait(self, identity_id):
        with self._connect() as db:
            row = db.execute(
                "SELECT portrait_jpeg FROM identities WHERE identity_id = ?",
                (int(identity_id),),
            ).fetchone()
        return bytes(row["portrait_jpeg"]) if row and row["portrait_jpeg"] else None

    def templates(self):
        with self._connect() as db:
            rows = db.execute(
                "SELECT identity_id, display_name, embedding_json FROM identities"
            ).fetchall()
        return [
            (
                int(row["identity_id"]),
                row["display_name"],
                json.loads(row["embedding_json"]),
            )
            for row in rows
        ]

    def enroll(self, display_name, embedding, consent_record, portrait_jpeg=None):
        name = " ".join(display_name.split())
        if (
            not isinstance(consent_record, dict)
            or consent_record.get("granted") is not True
        ):
            raise ValueError("The enrolled person must explicitly grant consent.")
        consented_at = float(consent_record.get("consented_at", 0))
        consent_version = str(consent_record.get("consent_version", "")).strip()
        consent_statement = str(consent_record.get("statement", "")).strip()
        if consented_at <= 0 or not consent_version or not consent_statement:
            raise ValueError("The consent record is incomplete.")
        if not name:
            raise ValueError("Enter a name for this enrollment.")
        vector = normalize_embedding(embedding)
        now = time.time()
        with self._connect() as db:
            db.execute(
                """
                INSERT INTO identities(
                    display_name, embedding_json, consented_at,
                    consent_version, consent_statement, portrait_jpeg, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(display_name) DO UPDATE SET
                    embedding_json=excluded.embedding_json,
                    consented_at=excluded.consented_at,
                    consent_version=excluded.consent_version,
                    consent_statement=excluded.consent_statement,
                    portrait_jpeg=COALESCE(excluded.portrait_jpeg, identities.portrait_jpeg),
                    updated_at=excluded.updated_at
                """,
                (
                    name,
                    json.dumps(vector),
                    consented_at,
                    consent_version,
                    consent_statement,
                    sqlite3.Binary(portrait_jpeg) if portrait_jpeg else None,
                    now,
                ),
            )

    def delete(self, identity_id):
        with self._connect() as db:
            db.execute(
                "DELETE FROM identities WHERE identity_id = ?", (int(identity_id),)
            )

    def clear(self):
        with self._connect() as db:
            db.execute("DELETE FROM identities")


def normalize_embedding(embedding):
    if hasattr(embedding, "reshape"):
        values = embedding.reshape(-1).tolist()
    else:
        values = list(embedding)
    vector = [float(value) for value in values]
    norm = sum(value * value for value in vector) ** 0.5
    if not vector or norm != norm or norm == float("inf") or norm < 1e-8:
        raise ValueError("Invalid face embedding.")
    return [value / norm for value in vector]


def match_embedding(embedding, templates, threshold=COSINE_THRESHOLD):
    probe = normalize_embedding(embedding)
    best = None
    for identity_id, name, template in templates:
        candidate = normalize_embedding(template)
        if len(probe) != len(candidate):
            continue
        similarity = sum(a * b for a, b in zip(probe, candidate))
        if best is None or similarity > best[2]:
            best = (identity_id, name, similarity)
    if best is None or best[2] < float(threshold):
        return None
    return best


class OpenCVFaceEngine:
    def __init__(self):
        import cv2

        self.cv2 = cv2
        if not DETECTOR_MODEL.is_file() or not RECOGNIZER_MODEL.is_file():
            raise FaceModelUnavailable(
                "Face AI models are missing. Run: python3 scripts/download_face_models.py"
            )
        self.detector = self.cv2.FaceDetectorYN.create(
            str(DETECTOR_MODEL), "", (320, 320), 0.82, 0.3, 5000
        )
        self.recognizer = self.cv2.FaceRecognizerSF.create(str(RECOGNIZER_MODEL), "")

    def process(self, frame):
        height, width = frame.shape[:2]
        self.detector.setInputSize((width, height))
        _, faces = self.detector.detect(frame)
        observations = []
        if faces is None:
            return observations
        for face in faces:
            x, y, w, h = (int(round(value)) for value in face[:4])
            x0, y0 = max(0, x), max(0, y)
            x1, y1 = min(width, x + w), min(height, y + h)
            if x1 <= x0 or y1 <= y0:
                continue
            try:
                aligned = self.recognizer.alignCrop(frame, face[:-1])
                feature = self.recognizer.feature(aligned).reshape(-1)
                embedding = normalize_embedding(feature)
            except self.cv2.error:
                continue
            observations.append(
                {
                    "bbox": (x0, y0, x1 - x0, y1 - y0),
                    "detection": float(face[-1]),
                    "landmarks": [
                        (float(face[4 + index * 2]), float(face[5 + index * 2]))
                        for index in range(5)
                    ],
                    "embedding": embedding,
                }
            )
        return observations


class IoUFaceTracker:
    """Lightweight frame-to-frame tracker assigning stable IDs by box overlap."""

    def __init__(self, max_missing=12, iou_threshold=0.15):
        self.max_missing = int(max_missing)
        self.iou_threshold = float(iou_threshold)
        self.tracks = {}
        self.next_id = 1

    @staticmethod
    def _iou(a, b):
        ax, ay, aw, ah = a
        bx, by, bw, bh = b
        x0, y0 = max(ax, bx), max(ay, by)
        x1, y1 = min(ax + aw, bx + bw), min(ay + ah, by + bh)
        intersection = max(0, x1 - x0) * max(0, y1 - y0)
        union = aw * ah + bw * bh - intersection
        return intersection / union if union else 0.0

    def update(self, observations):
        for track in self.tracks.values():
            track["missing"] += 1
        available = set(self.tracks)
        for observation in observations:
            box = observation["bbox"]
            best_id, best_iou = None, self.iou_threshold
            for track_id in available:
                overlap = self._iou(box, self.tracks[track_id]["bbox"])
                if overlap > best_iou:
                    best_id, best_iou = track_id, overlap
            if best_id is None:
                best_id = self.next_id
                self.next_id += 1
                self.tracks[best_id] = {"bbox": box, "missing": 0}
            else:
                available.remove(best_id)
                self.tracks[best_id] = {"bbox": box, "missing": 0}
            observation["track_id"] = best_id
        self.tracks = {
            key: value
            for key, value in self.tracks.items()
            if value["missing"] <= self.max_missing
        }
        return observations
