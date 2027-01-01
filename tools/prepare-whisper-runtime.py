"""Prepare the pinned faster-whisper package for Eidos's PCM-only audio path."""
from importlib.metadata import version
from importlib.util import find_spec
from pathlib import Path
import shutil
import sys

if len(sys.argv) != 2:
    raise SystemExit("Usage: prepare-whisper-runtime.py OVERLAY")
if version("faster-whisper") != "1.2.1":
    raise SystemExit("Review the PCM adapter before changing faster-whisper version.")
spec = find_spec("faster_whisper")
if not spec or not spec.submodule_search_locations:
    raise SystemExit("faster-whisper is not installed.")
source = Path(next(iter(spec.submodule_search_locations)))
target = Path(sys.argv[1]) / "faster_whisper"
shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
shutil.copyfile(Path(__file__).with_name("whisper_pcm_audio.py"), target / "audio.py")
print("Prepared faster-whisper PCM adapter:", target)
