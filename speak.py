import subprocess
import winsound
import time
import re
from pathlib import Path

from app_paths import APP_DATA, MODELS_DIR, resource_path, find_ffmpeg
from settings_store import get_voice_key, get_voice_settings
from functools import lru_cache
from threading import RLock
from speech_state import playback

_speech_lock = RLock()

BASE = Path(__file__).resolve().parent

VOICE_FILES = {
    "dmitri": "ru_RU-dmitri-medium.onnx",
    "denis": "ru_RU-denis-medium.onnx",
}

def get_voice_model_path(key=None):
    """Возвращает выбранную модель Piper; пользовательская копия имеет приоритет."""
    key = key or get_voice_key()
    filename = VOICE_FILES.get(key, VOICE_FILES["dmitri"])
    candidates = (
        MODELS_DIR / "voices" / filename,
        resource_path("assets", "voices", filename),
        resource_path(filename),
    )
    return next((candidate for candidate in candidates if candidate.is_file()), candidates[0])


LOGS = APP_DATA / "logs"
INPUT = LOGS / "tts_input.txt"
RAW = LOGS / "tts_raw.wav"
OUTPUT = LOGS / "eidos_reply.wav"


def clean_for_speech(text):
    text = str(text)

    # Убираем раздел с источниками и ссылками в конце ответа
    text = re.sub(
        r"(?im)^\s*(?:полезные\s+)?ссылки\s+на\s+источники\s*:.*$",
        "",
        text,
    )

    # Убираем строки со ссылками
    text = re.sub(
        r"(?im)^\s*(?:ссылка|url)\s*:\s*https?://\S+.*$",
        "",
        text,
    )

    # Убираем любые оставшиеся URL
    text = re.sub(
        r"https?://\S+|www\.\S+",
        "",
        text,
        flags=re.IGNORECASE,
    )

    # Убираем лишние пробелы и пустые строки
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{2,}", "\n", text)

    return text.strip()


@lru_cache(maxsize=3)
def _load_voice(path):
    from piper_tts import PiperVoice
    return PiperVoice.load(path)


def synthesize_with_piper(text, voice_path, speed=1.0):
    """Синтез через Python API Piper — работает и в PyInstaller-сборке."""
    try:
        from piper_tts import PiperVoice
        try:
            from piper_tts import SynthesisConfig
        except ImportError:
            SynthesisConfig = None
    except ImportError as exc:
        raise RuntimeError(
            "Piper не включён в приложение. Переустановите Eidos или "
            "проверьте комплект сборки."
        ) from exc

    voice = _load_voice(str(voice_path))
    import wave
    with wave.open(str(RAW), "wb") as wav_file:
        synthesize_wav = getattr(voice, "synthesize_wav", None)
        if not callable(synthesize_wav):
            raise RuntimeError(
                "Установленная версия Piper не поддерживает synthesize_wav. "
                "Требуется совместимая версия piper-tts из requirements-windows.txt."
            )
        if SynthesisConfig is not None:
            try:
                config = SynthesisConfig(length_scale=1.0 / max(0.7, min(1.5, speed)), sentence_silence=0.1)
                synthesize_wav(text, wav_file, syn_config=config)
            except TypeError:
                # Совместимость с API, где параметры синтеза ещё не поддержаны.
                synthesize_wav(text, wav_file)
        else:
            synthesize_wav(text, wav_file)


def speak(text, voice_key=None, settings=None):
    text = clean_for_speech(text)
    if not text:
        return
    with _speech_lock, playback():
        _speak_locked(text, voice_key, settings)


def _speak_locked(text, voice_key, settings):
    import logging
    import wave
    import numpy as np
    import sounddevice as sd

    options = dict(get_voice_settings() if settings is None else settings)
    def bounded(name, default, low, high):
        try:
            return max(low, min(high, float(options.get(name, default))))
        except (ValueError, TypeError):
            return default
    speed = bounded("speed", 1.0, 0.7, 1.5)
    pitch = bounded("pitch", 0.7, 0.7, 1.3)
    volume = bounded("volume", 100, 0, 100) / 100
    robot = bounded("robot", 30, 0, 100) / 100
    LOGS.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("eidos.voice")
    if not logger.handlers:
        handler = logging.FileHandler(LOGS / "voice.log", encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    try:
        voice_path = get_voice_model_path(voice_key)
        if not voice_path.is_file():
            raise FileNotFoundError(f"Voice model missing: {voice_path}")
        # Adjust pitch and echo locally without a bundled FFmpeg executable.
        synthesize_with_piper(text, voice_path, max(0.7, min(1.5, speed / pitch)))
        with wave.open(str(RAW), "rb") as wav:
            if wav.getsampwidth() != 2 or wav.getnframes() == 0:
                raise ValueError("Expected nonempty 16-bit PCM WAV")
            rate, channels = wav.getframerate(), wav.getnchannels()
            samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
        samples = samples.reshape(-1, channels).astype(np.float32) / 32768.0
        if abs(pitch - 1.0) > 0.001:
            count = max(1, round(len(samples) / pitch))
            positions = np.minimum(np.arange(count) * pitch, len(samples)-1)
            samples = np.stack([np.interp(positions, np.arange(len(samples)), samples[:, c])
                                for c in range(channels)], axis=1).astype(np.float32)
        delay = max(1, int(rate * 0.035))
        if robot > 0 and len(samples) > delay:
            samples[delay:] += samples[:-delay].copy() * (robot * 0.45)
        samples = np.clip(samples * volume, -1.0, 0.999969)
        try:
            sd.play(samples, samplerate=rate, blocking=True)
        except Exception:
            logger.exception("Default output failed; trying Windows WAV playback")
            with wave.open(str(OUTPUT), "wb") as wav:
                wav.setnchannels(channels)
                wav.setsampwidth(2)
                wav.setframerate(rate)
                wav.writeframes((samples * 32768).astype("<i2").tobytes())
            winsound.PlaySound(str(OUTPUT), winsound.SND_FILENAME)
        logger.info("Playback completed")
    except Exception:
        logger.exception("Speech failed")


if __name__ == "__main__":
    print("ПРОВЕРКА ГОЛОСА ЭЙДОСА")

    speak(
        "Босс, поиск завершён. "
        "Я нашёл пять полезных источников. "
        "Подробности и ссылки находятся в чате."
    )