
import time
import threading
import re

import numpy as np
import sounddevice as sd

from app_paths import MODELS_DIR, load_settings

from brain import ask_eidos
from speak import speak
from audio_input import BufferedMicrophone, WakeWindow
from speech_state import generation
import logging
import os

log = logging.getLogger(__name__)

from PySide6.QtCore import QThread, Signal


# ==========================================
# НАСТРОЙКИ МИКРОФОНА
# ==========================================

# None = устройство ввода Windows по умолчанию. Не привязываемся к номеру устройства.
MICROPHONE = None
SAMPLE_RATE = 44100  # резервное значение; при запуске берём частоту default-микрофона
WHISPER_RATE = 16000

CHUNK_SECONDS = 0.25
SILENCE_THRESHOLD = 0.0015
SILENCE_SECONDS = 0.8

MAX_COMMAND_SECONDS = 12
MIN_COMMAND_SECONDS = 0.4
WAIT_FOR_SPEECH_SECONDS = 8

WAKE_PATTERN = re.compile(r"(?<!\w)(?:эй[\s,.-]*дос|ай[\s,.-]*дос|эйд|айд|eidos|eid|привет|прив)(?!\w)", re.IGNORECASE)


# Wake-word matching is deliberately tolerant of Whisper punctuation, spacing,
# common Russian/English variants, and a single recognition typo.
_WAKE_ALIASES = (
    "эйдос", "айдос", "эйд", "айд", "eidos", "eid",
    # Greeting: full form, short form, and common Whisper spellings.
    "привет", "прив", "приве", "превет", "приветт",
)
_WAKE_TOKEN_RE = re.compile(r"(?u)\b[\w]+\b")


def _normalize_wake_text(value):
    return value.lower().replace("ё", "е")


def _edit_distance_at_most_one(left, right):
    """Return True when strings are equal or differ by one edit."""
    if left == right:
        return True
    if abs(len(left) - len(right)) > 1:
        return False
    if len(left) == len(right):
        differences = sum(a != b for a, b in zip(left, right))
        return differences <= 1
    shorter, longer = (left, right) if len(left) < len(right) else (right, left)
    i = j = edits = 0
    while i < len(shorter) and j < len(longer):
        if shorter[i] == longer[j]:
            i += 1
            j += 1
        else:
            edits += 1
            j += 1
            if edits > 1:
                return False
    return True


def find_wake_word(text):
    """Return the original-text span of a likely wake word, or None."""
    if not text:
        return None
    tokens = list(_WAKE_TOKEN_RE.finditer(text))
    aliases = set(_WAKE_ALIASES)

    # First check individual words. Fuzzy matching is limited to the full
    # wake-word forms (length >= 4), avoiding a broad match on ordinary "эй".
    for token in tokens:
        word = _normalize_wake_text(token.group(0))
        if word in aliases or (
            len(word) >= 4 and any(
                len(alias) >= 4 and _edit_distance_at_most_one(word, alias)
                for alias in aliases
            )
        ):
            return token.start(), token.end()

    # Whisper may split the name into two words, e.g. "эй, дос".
    for first, second in zip(tokens, tokens[1:]):
        gap = text[first.end():second.start()]
        if not re.fullmatch(r"[\s,.;:!?’\-]*", gap):
            continue
        joined = _normalize_wake_text(first.group(0) + second.group(0))
        if joined in aliases or (
            len(joined) >= 4 and any(
                len(alias) >= 4 and _edit_distance_at_most_one(joined, alias)
                for alias in aliases
            )
        ):
            return first.start(), second.end()
    return None

STOP_WORDS = (
    "стоп",
    "выключись",
    "заверши работу",
)

INITIAL_PROMPT = (
    "Эйдос, голосовой помощник, Qwen, Ollama, "
    "Python, Telegram, Windows, микрофон, "
    "компьютер, программа."
)


# ==========================================
# ГОЛОСОВОЙ ДВИЖОК
# ==========================================

class VoiceWorker(QThread):

    message = Signal(str, str)
    status = Signal(str)
    error = Signal(str)
    audio_level = Signal(float)
    search_status = Signal(bool)

    def __init__(self):
        super().__init__()

        self.stop_event = threading.Event()
        self.model = None
        self.sample_rate = SAMPLE_RATE

    def stop(self):
        self.stop_event.set()

    # ======================================
    # УДАЛЕНИЕ СЛОВА ПРОБУЖДЕНИЯ
    # ======================================

    def remove_wake_word(self, text):
        """Remove the first recognized wake phrase and normalize the command."""
        if not text:
            return ""

        text = str(text).strip()
        span = find_wake_word(text)
        if span:
            text = text[span[1]:]

        return text.strip(" ,.!?:;-").lower()

    # ======================================
    # РАСПОЗНАВАНИЕ WHISPER
    # ======================================

    def recognize(self, audio, use_vad=True, purpose="command"):

        if audio is None or len(audio) == 0:
            log.warning("Whisper skipped: empty audio (%s)", purpose)
            return ""

        audio = np.asarray(audio, dtype=np.float32).reshape(-1)
        if not np.isfinite(audio).all():
            audio = np.nan_to_num(audio, copy=False)
        rms = float(np.sqrt(np.mean(np.square(audio, dtype=np.float64)))) if audio.size else 0.0
        peak = float(np.max(np.abs(audio))) if audio.size else 0.0
        duration = audio.size / float(self.sample_rate or SAMPLE_RATE)
        log.info("Whisper input [%s]: duration=%.2fs samples=%d rms=%.6f peak=%.6f",
                 purpose, duration, audio.size, rms, peak)
        if rms < 0.00015:
            log.warning("Whisper input [%s] is near-silent: rms=%.6f", purpose, rms)
            return ""

        if self.sample_rate != WHISPER_RATE:
            from scipy.signal import resample_poly
            from fractions import Fraction
            ratio = Fraction(WHISPER_RATE, self.sample_rate).limit_denominator(1000)
            audio = resample_poly(audio, ratio.numerator, ratio.denominator)

        segments, _ = self.model.transcribe(
            audio,
            language="ru",
            task="transcribe",
            beam_size=1,
            best_of=1,
            temperature=0,
            condition_on_previous_text=False,
            vad_filter=use_vad,
            vad_parameters={"threshold": 0.35, "min_speech_duration_ms": 120,
                            "min_silence_duration_ms": 450, "speech_pad_ms": 250} if use_vad else None,
            initial_prompt=INITIAL_PROMPT
        )

        return " ".join(
            segment.text for segment in segments
        ).lower().strip()

    # ======================================
    # ЧТЕНИЕ МИКРОФОНА
    # ======================================

    def read_chunk(self, stream):

        frames = int(
            self.sample_rate * CHUNK_SECONDS
        )

        audio, overflowed = stream.read(frames)

        chunk = audio.flatten().astype(np.float32)
        rms = float(np.sqrt(np.mean(np.square(chunk, dtype=np.float64)))) if chunk.size else 0.0
        peak = float(np.max(np.abs(chunk))) if chunk.size else 0.0
        self.audio_level.emit(rms)
        log.debug("Mic chunk: rms=%.6f peak=%.6f overflow=%s", rms, peak, overflowed)
        if overflowed:
            log.warning("PortAudio reported input overflow while reading microphone")
        return chunk

    # ======================================
    # ОЖИДАНИЕ ЭЙДОСА
    # СОХРАНЯЕМ АУДИО ПРОБУЖДЕНИЯ
    # ======================================

    def wait_for_wake_word(self, stream):

        self.status.emit("ОЖИДАЮ Eidos")

        window = WakeWindow(threshold=SILENCE_THRESHOLD)
        epoch = generation()
        while not self.stop_event.is_set():
            chunk = self.read_chunk(stream)
            if epoch != generation():
                window.clear()
                epoch = generation()
            audio = window.push(chunk)
            if audio is None:
                continue
            # Wake phrase is short; don't let VAD erase it before transcription.
            text = self.recognize(audio, use_vad=False, purpose="wake-word")
            if text:
                log.info("Wake-word transcription: %s", text)
            if find_wake_word(text) is not None:
                return audio, text

        return None

    # ======================================
    # ЗАПИСЬ КОМАНДЫ
    # ======================================

    def record_command(
        self,
        stream,
        initial_audio=None
    ):

        epoch = generation()
        chunks = []

        speech_started = False
        silence_time = 0.0
        speech_time = 0.0
        wait_time = 0.0

        # Если передали аудио с пробуждением,
        # включаем его в команду.

        if initial_audio is not None:

            chunks.append(initial_audio)
            speech_started = True

        while not self.stop_event.is_set():

            chunk = self.read_chunk(stream)
            if epoch != generation():
                epoch = generation()
                chunks.clear()
                speech_started = False
                silence_time = speech_time = wait_time = 0.0
                continue

            volume = float(
                np.sqrt(np.mean(chunk ** 2))
            )

            wait_time += CHUNK_SECONDS

            if volume >= SILENCE_THRESHOLD:

                speech_started = True
                silence_time = 0.0
                speech_time += CHUNK_SECONDS

                chunks.append(chunk)

            elif speech_started:

                silence_time += CHUNK_SECONDS
                chunks.append(chunk)

            if not speech_started:

                if wait_time >= WAIT_FOR_SPEECH_SECONDS:
                    return None

            if (
                speech_started
                and silence_time >= SILENCE_SECONDS
            ):
                break

            if speech_time >= MAX_COMMAND_SECONDS:
                break

        if self.stop_event.is_set():
            return None

        if not speech_started:
            return None

        if initial_audio is None:
            if speech_time < MIN_COMMAND_SECONDS:
                return None

        return np.concatenate(chunks)

    # ======================================
    # ОБРАБОТКА КОМАНДЫ
    # ======================================

    def process_command(self, command):

        if not command:
            return False

        # Убираем имя Эйдоса из команды.
        command = self.remove_wake_word(command)

        if not command:
            print("УСЛЫШАЛ ТОЛЬКО ИМЯ ЭЙДОСА")
            return False

        print("БОСС:", command)

        self.message.emit("ВЫ", command)

        # Команда остановки

        if any(
            word in command for word in STOP_WORDS
        ):

            self.status.emit(
                "ВОЗВРАЩАЮСЬ В ОЖИДАНИЕ"
            )

            self.message.emit(
                "Eidos",
                "Хорошо, Босс. Жду вашего обращения."
            )

            speak("До встречи, Босс.")

            return True

        # Ответ Qwen

        self.status.emit("QWEN ДУМАЕТ")

        answer = ask_eidos(command, self.search_status.emit)

        if not answer:
            answer = "Не удалось сформировать ответ."

        answer = str(answer)

        self.message.emit("Eidos", answer)

        self.status.emit("ОЗВУЧИВАЮ ОТВЕТ")

        speak(answer)

        return False

    # ======================================
    # ГЛАВНЫЙ ПОТОК
    # ======================================

    def run(self):

        try:

            self.status.emit("ЗАГРУЖАЮ СЛУХ")

            print("Загружаю Whisper...")

            from faster_whisper import WhisperModel
            from dependency_setup import whisper_path
            model_path = whisper_path()
            if model_path is None:
                raise RuntimeError("Модель речи отсутствует. Подготовьте голос в настройках Eidos.")
            model_options = dict(device="cpu", compute_type="int8",
                cpu_threads=min(8, max(1, (os.cpu_count() or 2) // 2)), num_workers=1,
                local_files_only=True)
            self.model = WhisperModel(str(model_path), **model_options)

            print("Whisper загружен.")

            self.status.emit(
                "ПОДКЛЮЧАЮ МИКРОФОН"
            )

            # Берём системное устройство ввода Windows по умолчанию.
            # Если пользователь поменяет default-микрофон, достаточно
            # перезапустить голосовой режим Eidos.
            try:
                default_input = sd.query_devices(kind="input")
                default_rate = int(default_input.get("default_samplerate") or SAMPLE_RATE)
                max_channels = int(default_input.get("max_input_channels") or 0)
                if max_channels < 1:
                    raise RuntimeError("В Windows не выбрано устройство записи по умолчанию.")
                self.sample_rate = default_rate
                print(f"Микрофон Windows по умолчанию: {default_input.get('name', 'неизвестно')} ({default_rate} Гц)")
            except Exception as device_error:
                raise RuntimeError(f"Не удалось определить микрофон Windows по умолчанию: {device_error}") from device_error

            with BufferedMicrophone(MICROPHONE, self.sample_rate, CHUNK_SECONDS, self.stop_event) as stream:

                while not self.stop_event.is_set():
                    self.status.emit("ОЖИДАЮ Eidos")
                    wake = self.wait_for_wake_word(stream)
                    if wake is None:
                        break
                    wake_audio, wake_text = wake
                    self.status.emit("Eidos АКТИВИРОВАН")
                    inline_command = self.remove_wake_word(wake_text)
                    if inline_command:
                        audio = self.record_command(stream, initial_audio=wake_audio)
                    else:
                        audio = self.record_command(stream)
                    if audio is None:
                        continue
                    self.status.emit("РАСПОЗНАЮ РЕЧЬ")
                    command = self.recognize(audio)
                    if command:
                        self.process_command(command)
                    stream.discard()

        except Exception as exc:
            log.exception("Voice worker failed")
            self.error.emit(str(exc))
            print("ОШИБКА ГОЛОСОВОГО МОДУЛЯ:", exc)

        finally:

            self.status.emit("ГОЛОС ВЫКЛЮЧЕН")

            print("Голосовой модуль остановлен.")
