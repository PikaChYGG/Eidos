"""Единые пути Eidos: пользовательские данные отдельно от папки установки."""
from pathlib import Path
import os, sys

def is_frozen():
    return bool(getattr(sys, "frozen", False))

def app_data_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
    if base:
        path = Path(base) / "Eidos"
    else:
        path = Path.home() / ".local" / "share" / "Eidos"
    path.mkdir(parents=True, exist_ok=True)
    return path

APP_DATA = app_data_dir()
MODELS_DIR = APP_DATA / "models"
CACHE_DIR = APP_DATA / "cache"
LOGS_DIR = APP_DATA / "logs"
for _p in (MODELS_DIR, CACHE_DIR, LOGS_DIR):
    _p.mkdir(parents=True, exist_ok=True)
SETTINGS_FILE = APP_DATA / "settings.json"

def load_settings() -> dict:
    import json
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}

def save_settings(data: dict) -> None:
    import json, tempfile
    if not isinstance(data, dict):
        raise TypeError("settings must be a dictionary")
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = SETTINGS_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(SETTINGS_FILE)

def workspace_dir() -> Path:
    settings = load_settings()
    configured = settings.get("workspace")
    if configured:
        path = Path(configured).expanduser().resolve()
    elif is_frozen():
        path = (Path.home() / "Documents" / "Eidos Workspace").resolve()
    else:
        path = (Path(__file__).resolve().parent / "Workspace").resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def resource_path(*parts) -> Path:
    """Путь к ресурсам рядом с приложением или внутри сборки PyInstaller."""
    if getattr(sys, "_MEIPASS", None):
        root = Path(sys._MEIPASS)
    else:
        root = Path(__file__).resolve().parent
    return root.joinpath(*parts)


def find_ffmpeg() -> Path | None:
    """Ищет FFmpeg в комплекте приложения, пользовательских ресурсах и PATH."""
    import shutil
    candidates = (
        resource_path("assets", "bin", "ffmpeg.exe"),
        resource_path("bin", "ffmpeg.exe"),
        resource_path("ffmpeg.exe"),
        APP_DATA / "bin" / "ffmpeg.exe",
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    found = shutil.which("ffmpeg")
    return Path(found) if found else None
