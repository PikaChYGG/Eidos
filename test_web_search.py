"""Offline tests for explicit web search routing."""
import unittest
from unittest.mock import patch, MagicMock
import brain


class WebSearchTests(unittest.TestCase):
    def setUp(self):
        self.history = patch.object(brain, "messages", [])
        self.history.start()
        self.addCleanup(self.history.stop)
        for name in ("handle_computer_command", "handle_file_command"):
            p = patch.object(brain, name, return_value=None)
            p.start()
            self.addCleanup(p.stop)
        self.model = patch.object(brain.http, "post")
        self.post = self.model.start()
        self.addCleanup(self.model.stop)
        self.post.return_value.json.return_value = {"message": {"content": "Ответ"}}

    def test_normal_questions_stay_local(self):
        with patch.object(brain, "search_web") as search:
            self.assertEqual(brain.ask_eidos("Объясни, что такое интернет"), "Ответ")
            search.assert_not_called()
            self.post.assert_called_once()

    def test_explicit_search(self):
        status = []
        with patch.object(brain, "search_web", return_value="Источник: пример") as search:
            self.assertEqual(brain.ask_eidos("Эйдос, найди в интернете погоду", status.append), "Ответ")
            search.assert_called_once_with("погоду")
        self.assertEqual(status, [True, False])

    def test_status_resets_on_error(self):
        status = []
        with patch.object(brain, "search_web", side_effect=RuntimeError("network")):
            with self.assertRaises(RuntimeError):
                brain.ask_eidos("поищи в сети новости", status.append)
        self.assertEqual(status, [True, False])

    def test_empty_search_does_not_send(self):
        with patch.object(brain, "search_web") as search:
            self.assertIn("уточните", brain.ask_eidos("найди в интернете"))
            search.assert_not_called()
            self.post.assert_not_called()

    def test_local_file_request_is_not_web_search(self):
        self.assertIsNone(brain.extract_search_query("поищи файл на диске"))
        self.assertIsNone(brain.extract_search_query("Как искать в интернете?"))
        self.assertEqual(brain.extract_search_query("загугли: погода"), "погода")


if __name__ == "__main__":
    unittest.main()
