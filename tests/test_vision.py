import tempfile
import unittest
from pathlib import Path

from hud.simulation.face_recognition import (
    FaceIdentityStore,
    IoUFaceTracker,
    match_embedding,
)


class FaceIdentityStoreTest(unittest.TestCase):
    def test_consent_enrollment_matching_and_deletion(self):
        with tempfile.TemporaryDirectory() as directory:
            store = FaceIdentityStore(Path(directory) / "faces.sqlite3")
            vector = [1.0] + [0.0] * 127

            with self.assertRaises(ValueError):
                store.enroll("Ada", vector, consented=False)

            store.enroll("Ada", vector, consented=True)
            templates = store.templates()
            self.assertEqual(len(templates), 1)
            match = match_embedding(vector, templates, threshold=0.36)
            self.assertEqual(match[1], "Ada")
            self.assertAlmostEqual(match[2], 1.0, places=5)

            unknown = [0.0, 1.0] + [0.0] * 126
            self.assertIsNone(match_embedding(unknown, templates, threshold=0.36))

            store.delete(templates[0][0])
            self.assertEqual(store.list_identities(), [])


class FaceTrackerTest(unittest.TestCase):
    def test_track_id_is_stable_for_overlapping_boxes(self):
        tracker = IoUFaceTracker()
        first = [{"bbox": (10, 10, 100, 100)}]
        second = [{"bbox": (14, 12, 100, 100)}]
        tracker.update(first)
        tracker.update(second)
        self.assertEqual(first[0]["track_id"], second[0]["track_id"])


if __name__ == "__main__":
    unittest.main()
