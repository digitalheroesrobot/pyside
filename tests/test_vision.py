import unittest

from PySide6.QtWidgets import QApplication

from hud.pages.vision import VisionPage


class VisionTest(unittest.TestCase):
    def test_face_analysis_workspace(self):
        app = QApplication.instance() or QApplication([])
        page = VisionPage()
        page.show()
        self.addCleanup(page.close)
        app.processEvents()

        self.assertTrue(page.timer.isActive())
        self.assertEqual(page.view.mode, 0)
        self.assertEqual(page.view.active[0], "F-001")

        page.action.click()
        self.assertEqual(page.view.active[0], "F-002")

        page.group.button(3).click()
        page.kind.setCurrentIndex(2)
        self.assertEqual(page.results.count(), 1)
        self.assertEqual(page.view.active[0], "F-003")

        page.threshold.setValue(99)
        self.assertEqual(page.results.count(), 0)
        self.assertIsNone(page.view.active)
        self.assertFalse(page.action.isEnabled())

        page.threshold.setValue(70)
        page.kind.setCurrentIndex(0)
        page.group.button(2).click()
        self.assertEqual(page.view.mode, 2)
        self.assertIsNotNone(page.view.active)
        page.action.click()
        self.assertEqual(page.view.track_state, "TRACKING")

        for _ in range(140):
            page.tick()
        self.assertEqual(len(page.view.path), 120)

        page.view.picked.emit("F-002")
        self.assertEqual(page.view.active[0], "F-002")

        page.pause.click()
        self.assertFalse(page.timer.isActive())
        page.pause.click()
        self.assertTrue(page.timer.isActive())
        page.hide()
        self.assertFalse(page.timer.isActive())


if __name__ == "__main__":
    unittest.main()
