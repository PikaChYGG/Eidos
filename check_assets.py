"""Проверка необязательных крупных ресурсов перед Windows-сборкой."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
checks = [
    (ROOT / "assets/voices/ru_RU-ruslan-medium.onnx", "голос Piper Ruslan ONNX"),
    (ROOT / "assets/voices/ru_RU-ruslan-medium.onnx.json", "конфигурация голоса Piper Ruslan"),
    (ROOT / "assets/bin/ffmpeg.exe", "FFmpeg для Windows"),
    (ROOT / "assets/Eidos.ico", "иконка Eidos"),
]
print("Проверка ресурсов Eidos Stage 07")
missing = []
for path, label in checks:
    if path.is_file() and path.stat().st_size > 0:
        print(f"[OK] {label}: {path.stat().st_size:,} байт")
    else:
        print(f"[НЕТ] {label}: {path.relative_to(ROOT)}")
        missing.append(label)
print("\nWhisper small и Ollama-модели загружаются отдельно при первом использовании/настройке.")
if missing:
    print("\nСборка технически возможна, но часть функций будет недоступна до добавления ресурсов.")
    sys.exit(2)
print("\nВсе перечисленные ресурсы найдены.")
