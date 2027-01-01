"""Безопасное хранение пользовательских настроек."""
from app_paths import load_settings, save_settings
from model_profiles import MODELS, DEFAULT_MODEL

def get_model_key(default=DEFAULT_MODEL):
    value = load_settings().get("model_key", default)
    return value if value in MODELS else default

def set_model_key(key):
    if key not in MODELS:
        raise ValueError("Неизвестный ключ модели")
    data = load_settings()
    data["model_key"] = key
    save_settings(data)

def get_voice_settings():
    value = load_settings().get("voice", {})
    return value if isinstance(value, dict) else {}


VOICE_KEYS = ("dmitri", "denis")

def get_voice_key(default="dmitri"):
    value = load_settings().get("voice_key", default)
    return value if value in VOICE_KEYS else default

def set_voice_key(key):
    if key not in VOICE_KEYS:
        raise ValueError("Неизвестный голос")
    data = load_settings()
    data["voice_key"] = key
    save_settings(data)


# Microphone input selection. None means the current Windows default device.
def get_microphone_device():
    value = load_settings().get("microphone_device", None)
    if value is None or value == "default":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None

def set_microphone_device(device_index):
    data = load_settings()
    if device_index is None or device_index == "default":
        data["microphone_device"] = None
    else:
        data["microphone_device"] = int(device_index)
    save_settings(data)
