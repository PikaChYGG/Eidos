"""Windows dependency setup for Eidos. Network and installation require caller consent."""
import atexit
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import urlparse

import requests
from app_paths import MODELS_DIR, load_settings

OLLAMA_URL = "https://ollama.com/download/OllamaSetup.exe"
OLLAMA_API = "http://127.0.0.1:11434"
MODELS = {"4b": "qwen3.5:4b-q4_K_M", "3b": "qwen2.5:3b", "9b": "qwen3.5:9b-q4_K_M"}
WHISPER_REVISION = "536b0662742c02347bc0e980a01041f333bce120"
WHISPER_FILES = {
    "config.json": (2370, "git", "e5047537059bd8f182d9ca64c470201585015187"),
    "model.bin": (483546902, "sha256", "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671"),
    "tokenizer.json": (2203239, "git", "7818adb6de9fa3064d3ff81226fdd675be1f6344"),
    "vocabulary.txt": (459861, "git", "c9074644d9d1205686f16d411564729461324b75"),
}
_ollama_process = None
_process_lock = threading.Lock()

class SetupCancelled(Exception):
    pass

def check_cancel(cancelled):
    if cancelled():
        raise SetupCancelled("Загрузка отменена.")

def local_session():
    session = requests.Session()
    session.trust_env = False
    return session

def installed_models():
    with local_session() as session:
        response = session.get(OLLAMA_API + "/api/tags", timeout=2)
        response.raise_for_status()
        return {m.get("name", "").casefold() for m in response.json().get("models", [])}

def ollama_ready():
    try:
        installed_models()
        return True
    except (requests.RequestException, ValueError):
        return False

def whisper_path():
    root = MODELS_DIR / "whisper"
    candidates = [root / "small"] if (root / "small" / ".verified").is_file() else []
    snapshots = root / "models--Systran--faster-whisper-small" / "snapshots"
    if snapshots.is_dir():
        candidates.extend(p for p in snapshots.iterdir() if p.is_dir())
    required = ("model.bin", "config.json", "tokenizer.json", "vocabulary.txt")
    return next((p for p in candidates if all((p / f).is_file() and (p / f).stat().st_size > 0
                                              for f in required)), None)

def _valid_file(path, size, kind, expected):
    if not path.is_file() or path.stat().st_size != size:
        return False
    digest = hashlib.sha256() if kind == "sha256" else hashlib.sha1()
    if kind == "git":
        digest.update(("blob " + str(size) + "\0").encode())
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest() == expected

def _download(url, path, progress, cancelled, expected_size=None):
    if urlparse(url).scheme != "https":
        raise RuntimeError("Разрешены только HTTPS-загрузки.")
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(path.suffix + ".part")
    offset = part.stat().st_size if part.exists() and expected_size else 0
    if expected_size and offset >= expected_size:
        offset = 0
    headers = {"Range": f"bytes={offset}-"} if offset else {}
    # Do not send Hugging Face credentials or cookies from the user's account.
    with requests.get(url, headers=headers, stream=True, timeout=(15, 60)) as response:
        response.raise_for_status()
        if any(urlparse(r.url).scheme != "https" for r in [*response.history, response]):
            raise RuntimeError("Небезопасное перенаправление загрузки.")
        if offset and response.status_code != 206:
            offset = 0
        if offset and not response.headers.get("Content-Range", "").startswith(f"bytes {offset}-"):
            raise RuntimeError("Сервер вернул неверный диапазон.")
        total = expected_size or int(response.headers.get("Content-Length") or 0)
        limit = expected_size or 5 * 1024 ** 3
        done = offset
        with part.open("ab" if offset else "wb") as out:
            for chunk in response.iter_content(1024 * 1024):
                check_cancel(cancelled)
                if not chunk:
                    continue
                done += len(chunk)
                if done > limit:
                    raise RuntimeError("Размер загрузки превышает ожидаемый.")
                out.write(chunk)
                progress(done, total)
        if expected_size and done != expected_size:
            raise RuntimeError("Загрузка прервалась. Повторите попытку.")
    part.replace(path)

def download_whisper(status, cancelled):
    existing = whisper_path()
    if existing:
        return existing
    dest = MODELS_DIR / "whisper" / "small"
    dest.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(dest).free < sum(v[0] for v in WHISPER_FILES.values()) + 64 * 1024 ** 2:
        raise RuntimeError("Недостаточно места для Whisper Small.")
    total = sum(v[0] for v in WHISPER_FILES.values())
    completed = 0
    for name, (size, kind, digest) in WHISPER_FILES.items():
        check_cancel(cancelled)
        path = dest / name
        if not _valid_file(path, size, kind, digest):
            url = f"https://huggingface.co/Systran/faster-whisper-small/resolve/{WHISPER_REVISION}/{name}"
            _download(url, path, lambda n, _: status("Загрузка Whisper Small", int(100 * (completed + n) / total)),
                      cancelled, size)
            if not _valid_file(path, size, kind, digest):
                path.unlink(missing_ok=True)
                raise RuntimeError(f"Контрольная сумма {name} не совпала. Повторите загрузку.")
        completed += size
        status("Загрузка Whisper Small", int(100 * completed / total))
    (dest / ".verified").write_text(WHISPER_REVISION, encoding="ascii")
    return dest

def _external_process_args():
    return {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0),
            "stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}

_dll_lock = threading.Lock()

def _spawn_external(args, **kwargs):
    # Frozen apps alter the Windows DLL search path. Restore the normal search
    # path while starting external programs, then restore the bundled path.
    if os.name != "nt" or not getattr(sys, "frozen", False):
        return subprocess.Popen(args, **kwargs)
    import ctypes
    with _dll_lock:
        kernel = ctypes.windll.kernel32
        kernel.SetDllDirectoryW(None)
        try:
            return subprocess.Popen(args, **kwargs)
        finally:
            kernel.SetDllDirectoryW(str(sys._MEIPASS))

def _run_external(args, **kwargs):
    timeout = kwargs.pop("timeout", None)
    process = _spawn_external(args, **kwargs)
    try:
        process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
        raise
    return process

def verify_ollama_signature(path):
    if os.name != "nt":
        raise RuntimeError("Установка Ollama поддерживается на Windows.")
    # Same publisher check as Ollama's official Windows installer script.
    command = ("$s=Get-AuthenticodeSignature -LiteralPath $env:EIDOS_VERIFY_FILE; "
               "if ($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch "
               "'(^|, )O=Ollama Inc\\.(,|$)') { exit 1 }; exit 0")
    env = os.environ.copy()
    env["EIDOS_VERIFY_FILE"] = str(path)
    result = _run_external([str(Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"), "-NoProfile", "-NonInteractive", "-Command", command],
                            env=env, timeout=90, **_external_process_args())
    if result.returncode:
        raise RuntimeError("Подпись Ollama не подтверждена. Установка остановлена.")

def find_ollama():
    base = os.environ.get("LOCALAPPDATA")
    paths = []
    if base:
        paths += [Path(base) / "Programs" / "Ollama" / "ollama.exe", Path(base) / "Ollama" / "ollama.exe"]
    if os.environ.get("ProgramFiles"):
        paths.append(Path(os.environ["ProgramFiles"]) / "Ollama" / "ollama.exe")
    found = shutil.which("ollama")
    if found:
        paths.append(Path(found))
    return next((p for p in paths if p.is_file()), None)

def _start_ollama():
    global _ollama_process
    with _process_lock:
        if ollama_ready():
            return
        if _ollama_process is not None and _ollama_process.poll() is None:
            return
        executable = find_ollama()
        if not executable:
            raise RuntimeError("Ollama установлена, но исполняемый файл не найден.")
        verify_ollama_signature(executable)
        _ollama_process = _spawn_external([str(executable), "serve"], **_external_process_args())

def _stop_owned_ollama():
    if _ollama_process is not None and _ollama_process.poll() is None:
        _ollama_process.terminate()

atexit.register(_stop_owned_ollama)

def ensure_ollama(status, cancelled, allow_install):
    if ollama_ready():
        return
    if os.name != "nt":
        raise RuntimeError("Автоматическая установка доступна только на Windows.")
    if not find_ollama():
        if not allow_install:
            raise RuntimeError("Для установки Ollama требуется согласие.")
        if shutil.disk_usage(tempfile.gettempdir()).free < 3 * 1024 ** 3:
            raise RuntimeError("Для установщика Ollama требуется около 3 ГБ свободного места.")
        with tempfile.TemporaryDirectory(prefix="eidos-ollama-") as temp:
            installer = Path(temp) / "OllamaSetup.exe"
            status("Загрузка официального установщика Ollama", -1)
            _download(OLLAMA_URL, installer, lambda n, total: status(
                "Загрузка официального установщика Ollama", int(100*n/total) if total else -1), cancelled)
            check_cancel(cancelled)
            status("Проверка подписи Ollama", -1)
            verify_ollama_signature(installer)
            check_cancel(cancelled)
            status("Установка Ollama. Дождитесь завершения.", -2)
            result = _run_external([str(installer), "/VERYSILENT", "/NORESTART", "/SUPPRESSMSGBOXES"],
                                    **_external_process_args())
            if result.returncode:
                raise RuntimeError(f"Установщик Ollama завершился с кодом {result.returncode}.")
    # The installer may already be starting the Ollama tray application.
    if not ollama_ready():
        _start_ollama()
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        check_cancel(cancelled)
        if ollama_ready():
            return
        status("Ожидание запуска Ollama", -1)
        time.sleep(2)
    raise RuntimeError("Ollama не ответила. Запустите её из меню Пуск и повторите настройку.")

def pull_model(key, status, cancelled):
    if key not in MODELS:
        raise ValueError("Неизвестная модель.")
    name = MODELS[key]
    if name.casefold() in installed_models():
        return
    with local_session() as session:
        with session.post(OLLAMA_API + "/api/pull", json={"model": name, "stream": True},
                          stream=True, timeout=(5, 120)) as response:
            response.raise_for_status()
            success = False
            for line in response.iter_lines():
                check_cancel(cancelled)
                if not line:
                    continue
                item = json.loads(line)
                if item.get("error"):
                    raise RuntimeError(item["error"])
                total = item.get("total") or 0
                done = item.get("completed") or 0
                status("Загрузка " + name, min(100, int(100 * done / total)) if total else -1)
                success = item.get("status") == "success"
            if not success:
                raise RuntimeError("Ollama не подтвердила загрузку модели.")
    if name.casefold() not in installed_models():
        raise RuntimeError("Модель не появилась в Ollama после загрузки.")

def prepare_dependencies(key, voice, allow_install, status, cancelled=lambda: False):
    if key not in MODELS:
        raise ValueError("Неизвестная модель.")
    ensure_ollama(status, cancelled, allow_install)
    check_cancel(cancelled)
    pull_model(key, status, cancelled)
    if voice:
        check_cancel(cancelled)
        download_whisper(status, cancelled)
    status("Настройка завершена", 100)

def start_if_configured():
    if not load_settings().get("manage_ollama", False):
        return
    try:
        if not ollama_ready():
            _start_ollama()
    except Exception:
        import logging
        logging.getLogger(__name__).exception("Could not start configured Ollama")
