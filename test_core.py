"""Быстрые проверки хранения настроек и безопасных значений по умолчанию."""
import tempfile
import unittest
from pathlib import Path
import app_paths
import settings_store

class SettingsTests(unittest.TestCase):
    def test_piper_uses_python_api_not_frozen_executable_cli(self):
        source = (Path(__file__).parent / "speak.py").read_text(encoding="utf-8")
        self.assertIn("PiperVoice.load", source)
        self.assertIn("synthesize_wav(text, wav_file)", source)
        self.assertNotIn('sys.executable, "-m", "piper"', source)

    def test_selected_action_model_tracks_model_key(self):
        source = (Path(__file__).parent / "computer_control.py").read_text(encoding="utf-8")
        self.assertIn('ACTION_MODELS = MODELS', source)
        from model_profiles import MODELS
        self.assertEqual(MODELS["3b"], "qwen2.5:3b")
        self.assertEqual(MODELS["9b"], "qwen3.5:9b-q4_K_M")
        self.assertIn('"model": selected_action_model()', source)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = app_paths.SETTINGS_FILE
        app_paths.SETTINGS_FILE = Path(self.tmp.name) / "settings.json"

    def tearDown(self):
        app_paths.SETTINGS_FILE = self.old
        self.tmp.cleanup()

    def test_model_choice_persists(self):
        settings_store.set_model_key("3b")
        self.assertEqual(settings_store.get_model_key(), "3b")

    def test_invalid_model_falls_back(self):
        app_paths.save_settings({"model_key": "unexpected"})
        self.assertEqual(settings_store.get_model_key(), "cpu2b")

    def test_voice_settings_type_is_checked(self):
        app_paths.save_settings({"voice": "not-a-dict"})
        self.assertEqual(settings_store.get_voice_settings(), {})

    def test_voice_choice_persists(self):
        settings_store.set_voice_key("dmitri")
        self.assertEqual(settings_store.get_voice_key(), "dmitri")

    def test_invalid_voice_falls_back_to_dmitri(self):
        app_paths.save_settings({"voice_key": "unknown"})
        self.assertEqual(settings_store.get_voice_key(), "dmitri")

    def test_atomic_settings_file_exists(self):
        app_paths.save_settings({"workspace": "C:/EidosWorkspace"})
        self.assertTrue(app_paths.SETTINGS_FILE.is_file())
        self.assertFalse(app_paths.SETTINGS_FILE.with_suffix(".json.tmp").exists())

if __name__ == "__main__":
    unittest.main(verbosity=2)
