import tempfile
import unittest
from pathlib import Path

import numpy as np
from PySide6.QtWidgets import QApplication

from hud.pages.vision import VisionPage
from hud.simulation.face_recognition import FaceIdentityStore, match_embedding
from hud.simulation.face_recognition import IoUFaceTracker


class FaceIdentityStoreTest(unittest.TestCase):
    def test_consent_enrollment_matching_and_deletion(self):
        with tempfile.TemporaryDirectory() as directory:
            store = FaceIdentityStore(Path(directory) / "faces.sqlite3")
            vector = np.zeros(128, dtype=np.float32)
            vector[0] = 1.0

            with self.assertRaises(ValueError):
                store.enroll("Ada", vector, consented=False)

            store.enroll("Ada", vector, consented=True)
            templates = store.templates()
            self.assertEqual(len(templates), 1)
            match = match_embedding(vector, templates, threshold=0.36)
            self.assertEqual(match[1], "Ada")
            self.assertAlmostEqual(match[2], 1.0, places=5)

            unknown = np.zeros(128, dtype=np.float32)
            unknown[1] = 1.0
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


class VisionPageTest(unittest.TestCase):
    def test_live_camera_hud_starts_in_standby_without_demo_faces(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as directory:
            store = FaceIdentityStore(Path(directory) / "faces.sqlite3")
            page = VisionPage(store=store)
            page.show()
            self.addCleanup(page.close)
            app.processEvents()

            self.assertEqual(page.subjects.count(), 0)
            self.assertFalse(page.stop_button.isEnabled())
            self.assertFalse(page.enroll_button.isEnabled())
            self.assertTrue(page.start_button.isEnabled())
            self.assertEqual(page.view.status, "WAITING FOR CAMERA")
            self.assertIn("MISSING", page.model_pill.text()) or self.assertIn(
                "READY", page.model_pill.text()
            )


if __name__ == "__main__":
    unittest.main()
