"""Collect high-quality, full-resolution vehicle observations for offline 3D reconstruction."""

import json
import math
import time
from pathlib import Path


class VehicleCaptureManager:
    """Persist a small, quality-ranked set of RGBA vehicle crops per tracking ID."""

    def __init__(self, root: Path, max_frames: int = 8, min_interval: float = 0.75):
        self.root = Path(root)
        self.max_frames = max(3, int(max_frames))
        self.min_interval = max(0.1, float(min_interval))
        self.last_capture = {}
        self.frame_records = {}

    @staticmethod
    def _atomic_json(path: Path, payload: dict) -> None:
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        temporary.replace(path)

    def capture(
        self,
        frame,
        mask,
        bbox,
        track_id: int,
        label: str,
        confidence: float,
        frame_index: int,
    ):
        """Capture a segmented full-resolution observation when it adds useful evidence."""
        import cv2
        import numpy as np

        now = time.monotonic()
        track_id = int(track_id)
        if now - self.last_capture.get(track_id, 0.0) < self.min_interval:
            return len(self.frame_records.get(track_id, []))
        self.last_capture[track_id] = now

        height, width = frame.shape[:2]
        x1, y1, x2, y2 = [int(value) for value in bbox]
        box_width, box_height = max(1, x2 - x1), max(1, y2 - y1)
        pad_x, pad_y = int(box_width * 0.14), int(box_height * 0.14)
        left, top = max(0, x1 - pad_x), max(0, y1 - pad_y)
        right, bottom = min(width, x2 + pad_x), min(height, y2 + pad_y)
        if right - left < 24 or bottom - top < 24:
            return len(self.frame_records.get(track_id, []))

        full_mask = cv2.resize(
            mask.astype(np.uint8), (width, height), interpolation=cv2.INTER_NEAREST
        )
        full_mask[:top, :] = 0
        full_mask[bottom:, :] = 0
        full_mask[:, :left] = 0
        full_mask[:, right:] = 0
        crop_mask = full_mask[top:bottom, left:right]
        area = int(np.count_nonzero(crop_mask))
        crop_area = crop_mask.size
        if area < 500 or area / max(1, crop_area) < 0.035:
            return len(self.frame_records.get(track_id, []))

        crop = frame[top:bottom, left:right]
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        if not math.isfinite(sharpness):
            return len(self.frame_records.get(track_id, []))

        folder = self.root / f"track_{track_id:06d}"
        folder.mkdir(parents=True, exist_ok=True)
        if track_id not in self.frame_records:
            existing_manifest = folder / "manifest.json"
            existing_records = []
            if existing_manifest.is_file():
                try:
                    saved = json.loads(existing_manifest.read_text(encoding="utf-8"))
                    existing_records = [
                        item
                        for item in saved.get("frames", [])
                        if (folder / item.get("image", "")).is_file()
                    ]
                except (OSError, ValueError, TypeError):
                    existing_records = []
            self.frame_records[track_id] = existing_records
        records = self.frame_records[track_id]
        score = sharpness * min(1.0, area / max(1.0, crop_area * 0.25))
        if len(records) >= self.max_frames and score <= min(
            item["score"] for item in records
        ):
            return len(records)

        rgba = cv2.cvtColor(crop, cv2.COLOR_BGR2BGRA)
        rgba[:, :, 3] = crop_mask * 255
        filename = f"frame_{int(frame_index):08d}.png"
        image_path = folder / filename
        if not cv2.imwrite(str(image_path), rgba):
            return len(records)

        record = {
            "frame": int(frame_index),
            "image": filename,
            "score": round(score, 4),
            "sharpness": round(sharpness, 4),
            "confidence": round(float(confidence), 5),
            "class": str(label),
            "bbox": [left, top, right, bottom],
            "source_size": [width, height],
            "mask_pixels": area,
        }
        records.append(record)
        records.sort(key=lambda item: item["score"], reverse=True)
        while len(records) > self.max_frames:
            removed = records.pop()
            old_path = folder / removed["image"]
            if old_path.exists():
                old_path.unlink()

        manifest = {
            "schema_version": 1,
            "track_id": track_id,
            "class": str(label),
            "capture_mode": "fixed_cctv_multiframe",
            "image_format": "RGBA PNG; alpha channel is the segmentation mask",
            "frames": records,
            "reconstruction_status": "CAPTURE_READY"
            if len(records) >= 3
            else "COLLECTING",
            "glb": f"track_{track_id:06d}.glb",
        }
        self._atomic_json(folder / "manifest.json", manifest)
        return len(records)

    def frame_count(self, track_id: int) -> int:
        return len(self.frame_records.get(int(track_id), []))
