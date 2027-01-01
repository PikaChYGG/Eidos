"""Финальная проверка исходного релизного комплекта Eidos.

По умолчанию отсутствие больших внешних ресурсов выводится как предупреждение.
С --strict-assets проверка завершится ошибкой, если нет моделей голосов или Eidos.ico.
"""
from __future__ import annotations
import argparse
import importlib.util
import platform
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REQUIRED_MODULES = {
    "PySide6": "PySide6",
    "requests": "requests",
    "numpy": "numpy",
    "scipy": "scipy",
    "sounddevice": "sounddevice",
    "faster-whisper": "faster_whisper",
    "PyAutoGUI": "pyautogui",
    "Pillow": "PIL",
    "piper-tts": "piper",
    "PyInstaller": "PyInstaller",
}
ASSETS = {
    "Dmitri ONNX": ROOT / "assets/voices/ru_RU-dmitri-medium.onnx",
    "Dmitri JSON": ROOT / "assets/voices/ru_RU-dmitri-medium.onnx.json",
    "Denis ONNX": ROOT / "assets/voices/ru_RU-denis-medium.onnx",
    "Denis JSON": ROOT / "assets/voices/ru_RU-denis-medium.onnx.json",
    "Eidos icon": ROOT / "assets/Eidos.ico",
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict-assets", action="store_true", help="считать отсутствие крупных ресурсов ошибкой")
    args = parser.parse_args()
    errors: list[str] = []
    warnings: list[str] = []

    print("=== EIDOS 1.0.0 — RELEASE CHECK ===")
    print(f"Платформа сборки: {platform.platform()}")
    if sys.version_info[:2] != (3, 11):
        warnings.append(f"Рекомендуется Python 3.11; сейчас {platform.python_version()}.")
    if struct.calcsize("P") * 8 != 64:
        errors.append("Нужен 64-битный Python для Windows x64.")

    for package, module in REQUIRED_MODULES.items():
        try:
            found = importlib.util.find_spec(module) is not None
        except (ImportError, ValueError):
            found = False
        print(f"{'[OK]' if found else '[MISSING]'} Python: {package}")
        if not found:
            errors.append(f"Не установлен обязательный пакет: {package}")

    missing_assets = []
    for label, path in ASSETS.items():
        ok = path.is_file() and path.stat().st_size > 0
        print(f"{'[OK]' if ok else '[NOT INCLUDED]'} {label}")
        if not ok:
            missing_assets.append(label)
    if missing_assets:
        message = "Не добавлены ресурсы: " + ", ".join(missing_assets)
        (errors if args.strict_assets else warnings).append(message)

    for required_file in ("launcher.py", "Eidos.spec", "installer.iss", "requirements-windows.txt"):
        if not (ROOT / required_file).is_file():
            errors.append(f"Отсутствует файл сборки: {required_file}")

    if sys.platform != "win32":
        warnings.append("Сборка EXE и Inno Setup должна выполняться на Windows 11 x64; текущая ОС не Windows.")

    for warning in warnings:
        print("[WARN]", warning)
    for error in errors:
        print("[ERROR]", error)
    if errors:
        print("\nПроверка не пройдена.")
        return 2
    print("\nПроверка исходного комплекта пройдена; предупреждения выше нужно учесть перед релизом.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
