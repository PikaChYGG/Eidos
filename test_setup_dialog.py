"""Offline checks for the setup dialog."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import unittest
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
import first_run


class SetupDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_new_install_recommends_cpu(self):
        with patch.object(first_run, "load_settings", return_value={}), \
             patch.object(first_run, "ollama_ready", return_value=False):
            dialog = first_run.FirstRunDialog()
            self.assertEqual(dialog.model.currentData(), "cpu2b")
            self.assertFalse(dialog.finish.isEnabled())
            self.assertTrue(dialog.setup.isEnabled())
            dialog.close()

    def test_ready_setup_saves_selection(self):
        with patch.object(first_run, "load_settings", return_value={}), \
             patch.object(first_run, "save_settings") as save, \
             patch.object(first_run, "ollama_ready", return_value=True), \
             patch.object(first_run, "installed_models", return_value={first_run.MODELS["cpu2b"].casefold()}):
            dialog = first_run.FirstRunDialog()
            self.assertTrue(dialog.finish.isEnabled())
            dialog.complete()
            self.assertEqual(save.call_args.args[0]["model_key"], "cpu2b")
            self.assertTrue(save.call_args.args[0]["manage_ollama"])

    def test_voice_requires_model(self):
        with patch.object(first_run, "load_settings", return_value={}), \
             patch.object(first_run, "ollama_ready", return_value=True), \
             patch.object(first_run, "installed_models", return_value={first_run.MODELS["cpu2b"].casefold()}), \
             patch.object(first_run, "whisper_cached", return_value=False):
            dialog = first_run.FirstRunDialog(enable_voice=True)
            self.assertFalse(dialog.finish.isEnabled())
            self.assertTrue(dialog.setup.isEnabled())
            dialog.close()


if __name__ == "__main__":
    unittest.main()
