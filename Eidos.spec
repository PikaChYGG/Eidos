from pathlib import Path
import sys
from PyInstaller.utils.hooks import collect_all
ROOT = Path(SPECPATH)
datas, binaries, hiddenimports = [], [], ["piper_tts.espeakbridge", "piper_tts.phonemize_espeak"]
for package in ("faster_whisper", "ctranslate2", "sounddevice", "piper_tts"):
    d,b,h = collect_all(package)
    datas += d
    binaries += b
    hiddenimports += h
piper_data = Path(sys.prefix) / "Lib/site-packages/piper_tts/espeak-ng-data"
if not piper_data.is_dir():
    raise RuntimeError("Missing Piper eSpeak data")
datas.append((str(piper_data), "piper_tts/espeak-ng-data"))
for item in (ROOT / "assets").rglob("*"):
    if item.is_file():
        datas.append((str(item), str(item.relative_to(ROOT).parent)))
a = Analysis([str(ROOT / "launcher.py")], pathex=[str(ROOT)], binaries=binaries, datas=datas,
    hiddenimports=hiddenimports, hookspath=[], hooksconfig={}, runtime_hooks=[],
    excludes=["av","tkinter","matplotlib","pytest"], noarchive=False)
# These optional Qt plugins introduce QML, PDF and virtual keyboard modules.
# Eidos uses Widgets only. Keep the Qt libraries dynamically replaceable.
unused_qt = {"qt6pdf.dll","qt6qml.dll","qt6qmlmeta.dll","qt6qmlmodels.dll",
             "qt6qmlworkerscript.dll","qt6quick.dll","qt6virtualkeyboard.dll",
             "qpdf.dll","qtvirtualkeyboardplugin.dll"}
a.binaries = [entry for entry in a.binaries if Path(entry[0]).name.lower() not in unused_qt]
# Russian voices use eSpeak. Exclude unused language models, ASIO and GPU DLLs.
unused_native = {"cudnn64_9.dll", "libportaudio32bit.dll", "libportaudio32bit-asio.dll",
                 "libportaudio64bit-asio.dll", "libportaudioarm64bit.dll",
                 "libportaudioarm64bit-asio.dll"}
def keep_native(entry):
    path = Path(entry[0])
    name = path.name.lower()
    if name in unused_native:
        return False
    if "portaudio-binaries" in path.parts and name.startswith("libportaudio") and name != "libportaudio64bit.dll":
        return False
    return True

a.binaries = [entry for entry in a.binaries if keep_native(entry)]
a.datas = [entry for entry in a.datas if keep_native(entry)
           and Path(entry[0]).name.lower() != "nakdimon.onnx"
           and not ("tashkeel" in Path(entry[0]).parts and Path(entry[0]).suffix.lower() == ".onnx")]
# The microphone uses NumPy arrays. Eidos's PCM adapter does not need PyAV.
for entry in a.binaries + a.datas:
    paths = " ".join(str(part).lower().replace("\\", "/") for part in entry[:2])
    if "av.libs/" in paths or "/site-packages/av/" in paths:
        raise RuntimeError("Unexpected PyAV/FFmpeg files in the release: " + paths)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Eidos", debug=False,
    bootloader_ignore_signals=False, strip=False, upx=False, console=False,
    icon=str(ROOT / "assets/Eidos.ico"))
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="Eidos")
