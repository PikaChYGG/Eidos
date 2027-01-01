import unittest
from voice_engine import WAKE_PATTERN, VoiceWorker

class WakeTests(unittest.TestCase):
    def test_names(self):
        for phrase in ("Эйдос, открой YouTube", "Эйд, привет", "эйдос", "ЭЙД"):
            with self.subTest(phrase=phrase):
                self.assertIsNotNone(WAKE_PATTERN.search(phrase))
    def test_boundaries(self):
        for phrase in ("период", "эйдосский", "идти домой"):
            self.assertIsNone(WAKE_PATTERN.search(phrase))
    def test_remove_name(self):
        worker=VoiceWorker()
        self.assertEqual(worker.remove_wake_word("Эйд, открой YouTube"), "открой youtube")
        self.assertEqual(worker.remove_wake_word("Эйдос, открой YouTube"), "открой youtube")

if __name__ == "__main__":
    unittest.main()
