import tempfile
import unittest
from pathlib import Path
from unittest import mock

import extra_commands as ec


def run(phrase):
    return ec.handle_extra_command(phrase.lower(), phrase)


class ExtraCommandTests(unittest.TestCase):
    def test_time_and_unknown(self):
        self.assertIn("сейчас", run("который час"))
        self.assertIsNone(run("расскажи про время"))

    def test_notes_append(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(ec, "workspace_dir", lambda: Path(tmp)):
            run("Запиши заметку купить хлеб")
            ec.confirm.resolve("да")
            run("Запиши заметку: позвонить")
            ec.confirm.resolve("Эйдос, да.")
            run("Запиши заметку лишнее")
            self.assertIn("отменил", ec.confirm.resolve("нет"))
            self.assertIsNone(ec.confirm.resolve("да"))
            result = run("прочитай заметки")
        self.assertIn("купить хлеб", result)
        self.assertIn("позвонить", result)
        self.assertNotIn("лишнее", result)

    def test_calculator(self):
        self.assertIn("60", run("посчитай 15 умножить на 4"))
        self.assertIn("2.5", run("посчитай 5 разделить на 2"))
        self.assertIn("ноль", run("посчитай 1 разделить на 0"))
        self.assertIn("30", run("Посчитай 15 процентов от 200."))

    def test_random_range(self):
        self.assertEqual(run("случайное число от 5 до 5"), "Босс, 5.")


if __name__ == "__main__":
    unittest.main()
