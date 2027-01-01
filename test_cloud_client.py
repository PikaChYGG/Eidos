import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import brain
import cloud_client as cloud


class CloudTests(unittest.TestCase):
    def test_https_endpoint_only(self):
        self.assertEqual(cloud.endpoint_url("https://example.com/v1/"), "https://example.com/v1")
        for value in ("http://example.com", "https://user@example.com", "https://example.com/?key=x",
                      "https://example.com/#fragment", ""):
            with self.subTest(value=value), self.assertRaises(ValueError):
                cloud.endpoint_url(value)

    def test_routing_is_opt_in(self):
        self.assertFalse(cloud.wants_cloud("сложная задача", "local"))
        self.assertFalse(cloud.wants_cloud("привет", "hybrid"))
        self.assertTrue(cloud.wants_cloud("в облако объясни физику", "hybrid"))
        self.assertTrue(cloud.wants_cloud("привет", "cloud"))

    def test_request_contains_only_current_text_and_bound_key(self):
        settings = {"cloud_endpoint": "https://example.com/v1", "cloud_model": "test"}
        with patch.object(cloud, "credentials", return_value={"endpoint": "https://example.com/v1", "key": "secret"}):
            endpoint, body, key = cloud.make_request("вопрос", settings)
        self.assertEqual(endpoint, settings["cloud_endpoint"])
        self.assertEqual(key, "secret")
        self.assertEqual(body["messages"][-1], {"role": "user", "content": "вопрос"})
        self.assertNotIn("secret", str(body))
        with patch.object(cloud, "credentials", return_value={"endpoint": "https://other.example", "key": "secret"}):
            with self.assertRaises(ValueError):
                cloud.make_request("вопрос", settings)

    def test_no_redirect_or_fallback(self):
        post = Mock()
        post.return_value.status_code = 302
        with self.assertRaises(RuntimeError):
            cloud.send_approved("https://example.com/v1", {"model": "test"}, "secret", post)
        self.assertFalse(post.call_args.kwargs["allow_redirects"])
        self.assertEqual(post.call_count, 1)

    def test_openai_uses_completion_token_limit(self):
        post = Mock()
        post.return_value.status_code = 200
        post.return_value.json.return_value = {"choices": [{"message": {"content": "ответ"}}]}
        settings = {"cloud_endpoint": "https://api.openai.com/v1", "cloud_model": "gpt-5.4-mini"}
        with patch.object(cloud, "credentials", return_value={"endpoint": settings["cloud_endpoint"], "key": "key"}):
            endpoint, body, key = cloud.make_request("вопрос", settings)
        self.assertEqual(cloud.send_approved(endpoint, body, key, post), "ответ")
        sent = post.call_args.kwargs["json"]
        self.assertEqual(sent["max_completion_tokens"], 700)
        self.assertNotIn("max_tokens", sent)

    def test_groq_preset_uses_supported_reasoning_options(self):
        settings = {"cloud_endpoint": cloud.GROQ_ENDPOINT, "cloud_model": cloud.GROQ_MODEL}
        with patch.object(cloud, "credentials", return_value={"endpoint": cloud.GROQ_ENDPOINT, "key": "key"}):
            endpoint, body, _ = cloud.make_request("вопрос", settings)
        self.assertEqual(endpoint, "https://api.groq.com/openai/v1")
        self.assertEqual(body["model"], "openai/gpt-oss-20b")
        self.assertEqual(body["reasoning_effort"], "low")
        self.assertEqual(body["max_completion_tokens"], 2048)

    def test_refusal_never_sends_and_local_actions_stay_local(self):
        import cloud_ui
        with patch.object(brain, "extract_search_query", return_value=None), \
             patch.object(brain, "is_screen_read_request", return_value=False), \
             patch.object(brain, "handle_computer_command", return_value=None), \
             patch.object(brain, "handle_file_command", return_value=None), \
             patch.object(cloud, "mode", return_value="cloud"), \
             patch.object(cloud, "make_request", return_value=("https://example.com/v1", {"messages": []}, "key")), \
             patch.object(cloud_ui, "approve", return_value=False), \
             patch.object(cloud, "send_approved") as send:
            self.assertIn("отменили", brain.ask_eidos("вопрос"))
            send.assert_not_called()
        with patch.object(brain, "extract_search_query", return_value=None), \
             patch.object(brain, "is_screen_read_request", return_value=False), \
             patch.object(brain, "handle_computer_command", return_value="локально"), \
             patch.object(cloud, "make_request") as make:
            self.assertEqual(brain.ask_eidos("открой браузер"), "локально")
            make.assert_not_called()

    @unittest.skipUnless(os.name == "nt", "Windows DPAPI")
    def test_windows_protection_roundtrip(self):
        value = b"temporary test key"
        encrypted = cloud._protect(value)
        self.assertNotIn(value, encrypted)
        self.assertEqual(cloud._protect(encrypted, decrypt=True), value)


if __name__ == "__main__":
    unittest.main()
