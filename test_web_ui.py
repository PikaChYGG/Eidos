"""Offscreen checks for the local/search indicator."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import unittest
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
import eidos_gui


class SearchUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_indicator_and_no_mode_switch(self):
        with patch.object(eidos_gui, "load_settings", return_value={"voice_enabled": False}), \
             patch.object(eidos_gui.EidosWindow, "setup_tray"):
            window = eidos_gui.EidosWindow()
            self.assertFalse(hasattr(window, "mode_button"))
            self.assertIn("ЛОКАЛЬНЫЙ", window.connection.text())
            window.set_search_status(True)
            self.assertIn("ПОИСК", window.connection.text())
            window.set_search_status(False)
            self.assertIn("ЛОКАЛЬНЫЙ", window.connection.text())
            window.close()


if __name__ == "__main__":
    unittest.main()
