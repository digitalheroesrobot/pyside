import unittest
from PySide6.QtWidgets import QApplication
from hud.pages.vision import VisionPage


class VisionTest(unittest.TestCase):
    def test_console(self):
        app = QApplication.instance() or QApplication([])
        page = VisionPage()
        page.show()
        self.addCleanup(page.close)
        app.processEvents()
        self.assertTrue(page.timer.isActive())
        page.action.click()
        self.assertEqual(page.view.active[0], "F-02")
        page.group.button(3).click()
        page.kind.setCurrentText("Drone")
        self.assertEqual(page.results.count(), 1)
        page.threshold.setValue(99)
        self.assertIsNone(page.view.active)
        self.assertFalse(page.action.isEnabled())
        page.threshold.setValue(70)
        page.action.click()
        self.assertEqual(page.view.mode, 2)
        self.assertEqual(page.view.active[0], "D-05")
        for _ in range(140):
            page.tick()
        self.assertEqual(len(page.view.path), 125)
        page.view.picked.emit("V-03")
        self.assertEqual(page.view.path, [])
        page.pause.click()
        self.assertFalse(page.timer.isActive())
        page.pause.click()
        self.assertTrue(page.timer.isActive())
        page.hide()
        self.assertFalse(page.timer.isActive())
