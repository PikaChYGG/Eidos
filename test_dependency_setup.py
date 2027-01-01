"""Offline tests for Eidos dependency setup."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import dependency_setup as setup


class DependencyTests(unittest.TestCase):
    def test_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "file"
            p.write_bytes(b"hello")
            git_hash = hashlib.sha1(b"blob 5\0hello").hexdigest()
            self.assertTrue(setup._valid_file(p, 5, "git", git_hash))
            self.assertTrue(setup._valid_file(p, 5, "sha256", hashlib.sha256(b"hello").hexdigest()))
            self.assertFalse(setup._valid_file(p, 4, "git", git_hash))

    def test_unverified_managed_whisper_is_not_used(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(setup, "MODELS_DIR", Path(tmp)):
            folder = Path(tmp) / "whisper" / "small"
            folder.mkdir(parents=True)
            for name in setup.WHISPER_FILES:
                (folder / name).write_bytes(b"x")
            self.assertIsNone(setup.whisper_path())
            (folder / ".verified").write_text(setup.WHISPER_REVISION)
            self.assertEqual(setup.whisper_path(), folder)

    def test_no_install_without_consent(self):
        with patch.object(setup, "ollama_ready", return_value=False), \
             patch.object(setup, "find_ollama", return_value=None), \
             patch.object(setup.os, "name", "nt"), patch.object(setup, "_download") as download:
            with self.assertRaisesRegex(RuntimeError, "согласие"):
                setup.ensure_ollama(lambda *_: None, lambda: False, False)
            download.assert_not_called()

    def test_existing_model_is_reused(self):
        with patch.object(setup, "installed_models", return_value={setup.MODELS["3b"]}), \
             patch.object(setup, "local_session") as session:
            setup.pull_model("3b", lambda *_: None, lambda: False)
            session.assert_not_called()

    def test_pull_requires_success(self):
        session = MagicMock()
        response = MagicMock()
        session.__enter__.return_value = session
        session.post.return_value.__enter__.return_value = response
        response.iter_lines.return_value = [json.dumps({"status": "downloading"}).encode()]
        with patch.object(setup, "installed_models", return_value=set()), \
             patch.object(setup, "local_session", return_value=session):
            with self.assertRaisesRegex(RuntimeError, "не подтвердила"):
                setup.pull_model("3b", lambda *_: None, lambda: False)

    def test_cancel_before_model_download(self):
        with patch.object(setup, "ensure_ollama"), patch.object(setup, "pull_model") as pull:
            with self.assertRaises(setup.SetupCancelled):
                setup.prepare_dependencies("3b", True, True, lambda *_: None, lambda: True)
            pull.assert_not_called()

    def test_no_voice_download_without_opt_in(self):
        with patch.object(setup, "ensure_ollama"), patch.object(setup, "pull_model") as pull, \
             patch.object(setup, "download_whisper") as voice:
            setup.prepare_dependencies("3b", False, True, lambda *_: None)
            pull.assert_called_once()
            voice.assert_not_called()

    def test_reject_insecure_download(self):
        with self.assertRaisesRegex(RuntimeError, "HTTPS"):
            setup._download("http://example.com/file", Path("unused"), lambda *_: None, lambda: False)


if __name__ == "__main__":
    unittest.main()
