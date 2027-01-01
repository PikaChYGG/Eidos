"""Диагностика окружения Eidos перед сборкой и первым запуском Windows."""
from __future__ import annotations
import importlib.util
import json
import platform
import shutil
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REQUIRED = ("PySide6", "requests", "numpy", "scipy", "sounddevice", "faster_whisper", "pyautogui", "PIL", "piper")
OPTIONAL_ASSETS = {
    "голос Piper Ruslan": ROOT / "assets" / "voices" / "ru_RU-ruslan-medium.onnx",
    "конфигурация Piper Ruslan": ROOT / "assets" / "voices" / "ru_RU-ruslan-medium.onnx.json",
    "FFmpeg Windows": ROOT / "assets" / "bin" / "ffmpeg.exe",
    "иконка Eidos": ROOT / "assets" / "Eidos.ico",
}

def main() -> int:
    print("=== EIDOS: ДИАГНОСТИКА WINDOWS ===")
    print(f"ОС: {platform.platform()}")
    missing = []
    for name in REQUIRED:
        ok = importlib.util.find_spec(name) is not None
        print(f"{'[OK]' if ok else '[НЕТ]'} Python-модуль: {name}")
        if not ok:
            missing.append(name)

    for label, path in OPTIONAL_ASSETS.items():
        ok = path.is_file() and path.stat().st_size > 0
        print(f"{'[OK]' if ok else '[НЕ ДОБАВЛЕН]'} Ресурс: {label}")

    ffmpeg = shutil.which("ffmpeg")
    print(f"{'[OK]' if ffmpeg else '[НЕТ]'} FFmpeg в PATH" if ffmpeg else "[НЕТ] FFmpeg в PATH (можно положить assets\\bin\\ffmpeg.exe)")

    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=2) as response:
            data = json.loads(response.read().decode("utf-8"))
        names = [m.get("name", "") for m in data.get("models", [])]
        print("[OK] Ollama отвечает; установленные модели:", ", ".join(names) if names else "нет")
    except Exception as exc:
        print(f"[ИНФО] Ollama пока недоступна: {exc}")

    if missing:
        print("\nНе хватает обязательных Python-зависимостей. Сначала выполните build_windows.bat.")
        return 2
    print("\nОбязательные Python-зависимости найдены. Отсутствующие ресурсы могут отключить соответствующие функции.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
