"""Offline checks for a packaged build. Writes a report without playing audio."""
import json, tempfile, wave, traceback
from pathlib import Path
from app_paths import LOGS_DIR
def run():
    report={}
    try:
        import speak
        with tempfile.TemporaryDirectory() as temp:
            speak.RAW=Path(temp)/"test.wav"
            model=speak.get_voice_model_path("dmitri")
            speak.synthesize_with_piper("Проверка голоса Eidos.",model)
            with wave.open(str(speak.RAW),"rb") as wav:
                if wav.getnframes()==0: raise RuntimeError("Empty WAV")
                report["voice"]={"ok":True,"sample_rate":wav.getframerate(),"frames":wav.getnframes()}
        import av, faster_whisper, sounddevice, ctranslate2
        report['cpu_compute_types'] = sorted(ctranslate2.get_supported_compute_types('cpu'))
        report["runtime"]={"ok":True}
        report["ok"]=True
    except Exception:
        report["ok"]=False
        report["error"]=traceback.format_exc()
    (LOGS_DIR/"self-test.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    return 0 if report["ok"] else 1
