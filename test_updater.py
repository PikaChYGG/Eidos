"""Offline tests for GitHub release updates."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, MagicMock

import updater as u


def release_data(version="1.0.2"):
    name = f"Eidos-Setup-{version}-x64.exe"
    return {"tag_name": "v" + version, "draft": False, "prerelease": False,
            "body": "Исправления", "assets": [{
                "name": name, "state": "uploaded", "size": 5,
                "digest": "sha256:" + hashlib.sha256(b"hello").hexdigest(),
                "browser_download_url": f"https://github.com/{u.GITHUB_REPOSITORY}/releases/download/v{version}/{name}"
            }]}


class UpdaterTests(unittest.TestCase):
    def test_version_order(self):
        self.assertGreater(u.version_tuple("v1.10.0"), u.version_tuple("1.9.9"))
        with self.assertRaises(u.UpdateError):
            u.version_tuple("1.2.0-beta")

    def test_release_requires_official_asset_and_digest(self):
        data = release_data()
        self.assertEqual(u.parse_release(data).version, "1.0.2")
        data["assets"][0]["browser_download_url"] = "https://example.com/setup.exe"
        with self.assertRaises(u.UpdateError):
            u.parse_release(data)
        data = release_data()
        del data["assets"][0]["digest"]
        with self.assertRaises(u.UpdateError):
            u.parse_release(data)

    def test_draft_rejected(self):
        data = release_data()
        data["draft"] = True
        with self.assertRaises(u.UpdateError):
            u.parse_release(data)

    def test_download_verifies_before_rename(self):
        release = u.parse_release(release_data())
        response = MagicMock()
        response.__enter__.return_value = response
        response.url = release.url
        response.history = []
        response.iter_content.return_value = [b"hello"]
        with tempfile.TemporaryDirectory() as tmp, patch.object(u, "CACHE_DIR", Path(tmp)), \
             patch.object(u.requests, "get", return_value=response):
            path = u.download_release(release, lambda _: None)
            self.assertEqual(path.read_bytes(), b"hello")
            response.iter_content.return_value = [b"wrong"]
            with self.assertRaises(u.UpdateError):
                u.download_release(release, lambda _: None)
            self.assertEqual(path.read_bytes(), b"hello")
            self.assertFalse(list(path.parent.glob("*.part")))

    def test_cancel_cleans_partial(self):
        release = u.parse_release(release_data())
        response = MagicMock()
        response.__enter__.return_value = response
        response.url, response.history = release.url, []
        response.iter_content.return_value = [b"hello"]
        with tempfile.TemporaryDirectory() as tmp, patch.object(u, "CACHE_DIR", Path(tmp)), \
             patch.object(u.requests, "get", return_value=response):
            with self.assertRaises(u.UpdateCancelled):
                u.download_release(release, lambda _: None, lambda: True)
            self.assertFalse(list(Path(tmp).rglob("*.part")))

    def test_no_release_is_not_an_error(self):
        response = MagicMock(status_code=404)
        with patch.object(u.requests, "get", return_value=response):
            self.assertIsNone(u.check_release().available)


if __name__ == "__main__":
    unittest.main()
