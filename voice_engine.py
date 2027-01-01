
import time
import threading
import re

import numpy as np
import sounddevice as sd

from app_paths import MODELS_DIR, load_settings
from settings_store import get_microphone_device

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
SILENCE_THRESHOLD = 0.002
SILENCE_SECONDS = 0.8

MAX_COMMAND_SECONDS = 12
MIN_COMMAND_SECONDS = 0.4
WAIT_FOR_SPEECH_SECONDS = 8

WAKE_PATTERN = re.compile(r"(?<!\w)(?:эйдос|эйд|айдос|айд|eidos|eid)(?!\w)", re.IGNORECASE)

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

        text = text.lower().strip()

        match = WAKE_PATTERN.search(text)

        if match:
            text = text[match.end():]

        return text.strip(" ,.!?:;-")

    # ======================================
    # РАСПОЗНАВАНИЕ WHISPER
    # ======================================

    def recognize(self, audio):

        if audio is None or len(audio) == 0:
            return ""

        audio = np.asarray(audio, dtype=np.float32)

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
            vad_filter=True,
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
        self.audio_level.emit(float(np.sqrt(np.mean(chunk ** 2))) if chunk.size else 0.0)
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
            text = self.recognize(audio)
            if WAKE_PATTERN.search(text):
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

            # Use either the explicitly selected PortAudio input device or
            # the current Windows default input device (None).
            try:
                selected_device = get_microphone_device()
                if selected_device is None:
                    device_info = sd.query_devices(kind="input")
                    device_arg = None
                    device_label = "Windows по умолчанию"
                else:
                    device_info = sd.query_devices(selected_device)
                    device_arg = selected_device
                    device_label = device_info.get("name", str(selected_device))
                default_rate = int(device_info.get("default_samplerate") or SAMPLE_RATE)
                max_channels = int(device_info.get("max_input_channels") or 0)
                if max_channels < 1:
                    raise RuntimeError("Выбранное устройство не поддерживает запись звука.")
                self.sample_rate = default_rate
                print(f"Микрофон: {device_label} ({default_rate} Гц)")
            except Exception as device_error:
                raise RuntimeError(f"Не удалось открыть выбранный микрофон: {device_error}") from device_error

            with BufferedMicrophone(device_arg, self.sample_rate, CHUNK_SECONDS, self.stop_event) as stream:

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
