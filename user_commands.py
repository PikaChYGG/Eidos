"""Свои команды пользователя: хранение и выполнение."""
import json
import os
import re
import webbrowser

from app_paths import APP_DATA

FILE = APP_DATA / "commands.json"
KINDS = {"site": "Открыть сайт", "app": "Открыть программу или файл", "text": "Вставить текст"}


def normalize(phrase):
    return " ".join(re.sub(r"[^\w\s]", " ", str(phrase).lower()).split())


def load():
    try:
        data = json.loads(FILE.read_text(encoding="utf-8"))
        return {p: c for p, c in data.items()
                if isinstance(c, dict) and c.get("kind") in KINDS and c.get("value")}
    except (OSError, ValueError, AttributeError):
        return {}


def save(commands):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    temp = FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(commands, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(FILE)


def run(phrase):
    command = load().get(normalize(phrase))
    if command is None:
        return None
    kind, value = command["kind"], command["value"]
    if kind == "site":
        if not value.lower().startswith(("http://", "https://")):
            value = "https://" + value
        webbrowser.open(value, new=2)
    elif kind == "app":
        if not os.path.exists(value):
            return "Босс, файл для этой команды не найден."
        os.startfile(value)
    else:
        import pyautogui
        import pyperclip
        pyperclip.copy(value)
        pyautogui.hotkey("ctrl", "v")
    return "Босс, готово."
