"""Explicitly approved, text-only OpenAI-compatible cloud requests."""
import ctypes
from ctypes import wintypes
import json
import re
from urllib.parse import urlsplit

import requests
from app_paths import APP_DATA, load_settings, save_settings

KEY_FILE = APP_DATA / "cloud-credentials.bin"
MODES = ("local", "hybrid", "cloud")
GROQ_ENDPOINT = "https://api.groq.com/openai/v1"
GROQ_MODEL = "openai/gpt-oss-20b"
SYSTEM = ("Ты Eidos, русскоязычный помощник. Отвечай полезно и кратко. "
          "Не выполняй действия на компьютере и не утверждай, что выполнил их.")


def endpoint_url(value):
    value = str(value).strip().rstrip("/")
    parts = urlsplit(value)
    if (parts.scheme != "https" or not parts.hostname or parts.username or parts.password
            or parts.query or parts.fragment or any(c.isspace() for c in value)):
        raise ValueError("Укажите HTTPS-адрес API без логина, параметров и фрагмента.")
    try:
        parts.port
    except ValueError:
        raise ValueError("Некорректный порт API.") from None
    return value


def _protect(data, decrypt=False):
    if not hasattr(ctypes, "WinDLL"):
        raise RuntimeError("Защищённое хранилище доступно только в Windows.")
    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte))]
    buffer = ctypes.create_string_buffer(data)
    source = Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
    target = Blob()
    crypt = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    fn = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    fn.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p,
                   ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    fn.restype = wintypes.BOOL
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    if not fn(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(target)):
        raise RuntimeError("Не удалось открыть защищённое хранилище Windows.")
    try:
        return ctypes.string_at(target.data, target.size)
    finally:
        kernel.LocalFree(target.data)


def credentials():
    try:
        return json.loads(_protect(KEY_FILE.read_bytes(), decrypt=True).decode("utf-8"))
    except (OSError, ValueError, UnicodeError, RuntimeError):
        return {}


def save_cloud_config(mode, endpoint, model, key=""):
    if mode not in MODES:
        raise ValueError("Неизвестный режим.")
    endpoint = endpoint_url(endpoint) if endpoint.strip() else ""
    model = model.strip()
    old = credentials()
    key = key.strip() or (old.get("key", "") if old.get("endpoint") == endpoint else "")
    if mode != "local" and (not endpoint or not model or not key):
        raise ValueError("Для облака нужны адрес API, имя модели и ключ.")
    if model and not re.fullmatch(r"[\w./:@+-]{1,160}", model, re.ASCII):
        raise ValueError("Некорректное имя модели.")
    if key and endpoint:
        encrypted = _protect(json.dumps({"endpoint": endpoint, "key": key}).encode("utf-8"))
        temp = KEY_FILE.with_suffix(".tmp")
        temp.write_bytes(encrypted)
        temp.replace(KEY_FILE)
    settings = load_settings()
    settings.update(ai_mode=mode, cloud_endpoint=endpoint, cloud_model=model)
    save_settings(settings)


def mode():
    value = load_settings().get("ai_mode", "local")
    return value if value in MODES else "local"


def wants_cloud(text, selected_mode):
    if selected_mode == "local":
        return False
    if selected_mode == "cloud":
        return True
    # Hybrid suggests cloud for longer reasoning requests. Every request still
    # requires approval, and no local history is included.
    return (len(text) >= 300 or text.lower().startswith(("в облако ", "спроси в облаке "))
            or any(word in text.lower() for word in
                   ("подробно проанализируй", "сравни подробно", "сложная задача", "напиши программу")))


def make_request(text, settings=None):
    settings = settings if settings is not None else load_settings()
    endpoint = endpoint_url(settings.get("cloud_endpoint", ""))
    model = str(settings.get("cloud_model", "")).strip()
    secret = credentials()
    if not model or not secret.get("key") or secret.get("endpoint") != endpoint:
        raise ValueError("Настройте облачный API в настройках Eidos.")
    # Only the current text is sent. Local chat history, files and screenshots
    # are never added to this request.
    body = {"model": model, "messages": [
        {"role": "system", "content": SYSTEM}, {"role": "user", "content": text}],
        "stream": False, "max_tokens": 700}
    if urlsplit(endpoint).netloc.lower() == "api.openai.com":
        body["max_completion_tokens"] = body.pop("max_tokens")
    elif endpoint == GROQ_ENDPOINT and model == GROQ_MODEL:
        body.pop("max_tokens")
        body["max_completion_tokens"] = 2048
        body["reasoning_effort"] = "low"
    return endpoint, body, secret["key"]


def send_approved(endpoint, body, key, post=requests.post):
    try:
        response = post(endpoint + "/chat/completions", json=body,
                        headers={"Authorization": "Bearer " + key},
                        timeout=(15, 120), allow_redirects=False)
    except requests.RequestException:
        raise RuntimeError("Не удалось связаться с облачным API.") from None
    if response.status_code != 200:
        raise RuntimeError(f"Облачный API вернул HTTP {response.status_code}. Проверьте ключ и лимиты.")
    try:
        content = response.json()["choices"][0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            raise ValueError()
        return content.strip()
    except (KeyError, IndexError, TypeError, ValueError):
        raise RuntimeError("Облачный API вернул некорректный ответ.") from None
