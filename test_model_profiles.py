import unittest
from unittest.mock import patch

import brain
import computer_control
import dependency_setup
import model_profiles as profiles


class ModelProfileTests(unittest.TestCase):
    def test_cpu_profiles_use_cpu_for_every_model_path(self):
        for key in profiles.CPU_KEYS:
            with self.subTest(key=key):
                self.assertEqual(profiles.inference_options(key, {"temperature": 0.1}),
                                 {"temperature": 0.1, "num_gpu": 0, "num_ctx": 4096})
                self.assertGreaterEqual(profiles.inference_timeout(key, 180), 600)
                with patch.object(brain, "get_model_key", return_value=key), \
                     patch.object(computer_control, "get_model_key", return_value=key):
                    self.assertEqual(brain.vision_model(), profiles.MODELS[key])
                    self.assertEqual(computer_control.selected_action_model(), profiles.MODELS[key])
                    self.assertEqual(computer_control.vision_model(), profiles.MODELS[key])
                self.assertEqual(dependency_setup.MODELS[key], profiles.MODELS[key])

    def test_gpu_profiles_allow_ollama_auto_placement(self):
        for key in ("4b", "9b"):
            self.assertNotIn("num_gpu", profiles.inference_options(key, {"temperature": 0.5}))
            self.assertEqual(profiles.inference_timeout(key, 180), 180)

    def test_legacy_vision_model_remains_unchanged(self):
        self.assertEqual(profiles.vision_model_for("3b"), "qwen2.5vl:3b")


if __name__ == "__main__":
    unittest.main()
