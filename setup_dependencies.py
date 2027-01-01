"""Prepare Eidos dependencies from a source checkout on Windows."""
import argparse
import sys
import time
from dependency_setup import MODELS, SetupCancelled, prepare_dependencies
from model_profiles import DEFAULT_MODEL
from app_paths import load_settings, save_settings


def main():
    parser = argparse.ArgumentParser(description="Настройка Ollama и моделей Eidos")
    parser.add_argument("--model", choices=MODELS, default=DEFAULT_MODEL, help="Модель Ollama")
    parser.add_argument("--voice", action="store_true", help="Также загрузить Whisper Small")
    parser.add_argument("--yes", action="store_true", help="Подтвердить установку и загрузки")
    args = parser.parse_args()
    print("Eidos установит Ollama с официального сайта, если она отсутствует,")
    print(f"и загрузит {MODELS[args.model]} через локальную Ollama.")
    if args.voice:
        print("Также будет загружена модель Whisper Small (около 500 МБ).")
    print("Потребуется несколько гигабайт свободного места и доступ к интернету.")
    if not args.yes and input("Продолжить? [y/N]: ").strip().lower() not in ("y", "yes", "д", "да"):
        print("Настройка отменена.")
        return 0
    last = [None, 0.0]
    def progress(message, percent):
        state = (message, percent)
        now = time.monotonic()
        if state != last[0] and (message != (last[0] or ("",))[0] or now - last[1] > 1 or percent == 100):
            print(message + (f" — {percent}%" if percent >= 0 else ""), flush=True)
            last[:] = [state, now]
    try:
        prepare_dependencies(args.model, args.voice, True, progress)
        data = load_settings()
        data.update(model_key=args.model, manage_ollama=True)
        save_settings(data)
        print("Готово. Запустите Eidos.")
        return 0
    except (KeyboardInterrupt, SetupCancelled):
        print("\nНастройка прервана.")
        return 130
    except Exception as exc:
        print(f"Ошибка настройки: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
