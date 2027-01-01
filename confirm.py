"""Словесное подтверждение «да / нет» перед изменением файлов."""
import re
import time

TIMEOUT = 60  # секунд
_pending = None


def ask(question, action):
    """Запоминает действие и возвращает вопрос. Выполняется только после «да»."""
    global _pending
    _pending = (action, time.monotonic() + TIMEOUT)
    return f"Босс, {question}? Скажите «да» или «нет»."


def resolve(text):
    """Возвращает ответ, если это «да»/«нет», иначе None и отменяет ожидание."""
    global _pending
    if _pending is None:
        return None
    action, deadline = _pending
    _pending = None  # ответ действует один раз
    words = re.sub(r"[^\w\s]", " ", str(text).lower())
    words = " ".join(w for w in words.split() if w not in ("эйдос", "эйд"))
    if words in ("нет", "не надо", "отмена", "отмени"):
        return "Босс, отменил."
    if words in ("да", "подтверждаю"):
        if time.monotonic() > deadline:
            return "Босс, время подтверждения вышло. Повторите команду."
        return action()
    return None
