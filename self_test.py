"""Offline checks for a packaged build. No network or microphone is used."""
import json, tempfile, time, wave, traceback
from pathlib import Path
from app_paths import LOGS_DIR

def run(model_path=None):
    report = {}
    try:
        import speak
        with tempfile.TemporaryDirectory() as temp:
            speak.RAW = Path(temp) / "test.wav"
            phrase = "Эйдос, открой браузер." if model_path else "Проверка голоса Eidos."
            speak.synthesize_with_piper(phrase, speak.get_voice_model_path("dmitri"))
            with wave.open(str(speak.RAW), "rb") as wav:
                if not wav.getnframes():
                    raise RuntimeError("Empty WAV")
                report["voice"] = {"ok": True, "sample_rate": wav.getframerate(), "frames": wav.getnframes()}
            import av, faster_whisper, sounddevice, ctranslate2
            types = sorted(ctranslate2.get_supported_compute_types("cpu"))
            report["cpu_compute_types"] = types
            if "int8" not in types:
                raise RuntimeError("CPU int8 is unavailable")
            report["runtime"] = {"ok": True}
            if model_path:
                if not Path(model_path).is_dir():
                    raise ValueError("Local Whisper model directory not found")
                started = time.monotonic()
                model = faster_whisper.WhisperModel(str(model_path), device="cpu", compute_type="int8",
                    cpu_threads=min(4, __import__("os").cpu_count() or 1), local_files_only=True)
                segments, _ = model.transcribe(str(speak.RAW), language="ru", beam_size=1,
                    temperature=0, condition_on_previous_text=False, vad_filter=True,
                    initial_prompt="Эйдос, голосовой помощник.")
                transcript = " ".join(s.text.strip() for s in segments)
                report["recognition"] = {"ok": bool(transcript.strip()), "transcript": transcript,
                    "seconds": round(time.monotonic() - started, 2)}
                if not transcript.strip():
                    raise RuntimeError("Empty transcript")
        report["ok"] = True
    except Exception:
        report["ok"] = False
        report["error"] = traceback.format_exc()
    (LOGS_DIR / "self-test.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if report["ok"] else 1
