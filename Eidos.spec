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
    excludes=["tkinter","matplotlib","pytest"], noarchive=False)
# These optional Qt plugins introduce QML, PDF and virtual keyboard modules.
# Eidos uses Widgets only. Keep the Qt libraries dynamically replaceable.
unused_qt = {"qt6pdf.dll","qt6qml.dll","qt6qmlmeta.dll","qt6qmlmodels.dll",
             "qt6qmlworkerscript.dll","qt6quick.dll","qt6virtualkeyboard.dll",
             "qpdf.dll","qtvirtualkeyboardplugin.dll"}
a.binaries = [entry for entry in a.binaries if Path(entry[0]).name.lower() not in unused_qt]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Eidos", debug=False,
    bootloader_ignore_signals=False, strip=False, upx=False, console=False,
    icon=str(ROOT / "assets/Eidos.ico"))
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="Eidos")
