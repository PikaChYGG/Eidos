"""Read and download stable Eidos releases from the official GitHub repository."""
from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
from urllib.parse import urlparse
import requests

from app_paths import CACHE_DIR
from app_version import VERSION, GITHUB_REPOSITORY

API = f"https://api.github.com/repos/{GITHUB_REPOSITORY}/releases/latest"
RELEASES_PAGE = f"https://github.com/{GITHUB_REPOSITORY}/releases"
HEADERS = {"Accept": "application/vnd.github+json", "User-Agent": "Eidos-Updater/" + VERSION}


class UpdateError(Exception):
    pass


class UpdateCancelled(UpdateError):
    pass


@dataclass(frozen=True)
class Release:
    version: str
    url: str
    name: str
    size: int
    sha256: str
    notes: str


@dataclass(frozen=True)
class CheckResult:
    latest_version: str | None
    available: Release | None


def version_tuple(value):
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", str(value).strip())
    if not match:
        raise UpdateError("Неподдерживаемый номер версии.")
    return tuple(map(int, match.groups()))


def parse_release(data):
    if data.get("draft") or data.get("prerelease"):
        raise UpdateError("Релиз ещё не опубликован как стабильный.")
    tag = str(data.get("tag_name", ""))
    version = ".".join(map(str, version_tuple(tag)))
    name = f"Eidos-Setup-{version}-x64.exe"
    asset = next((a for a in data.get("assets", []) if a.get("name") == name
                  and a.get("state") == "uploaded"), None)
    if not asset:
        raise UpdateError("В релизе отсутствует установщик Windows x64.")
    url = str(asset.get("browser_download_url", ""))
    expected = f"https://github.com/{GITHUB_REPOSITORY}/releases/download/{tag}/{name}"
    if url != expected:
        raise UpdateError("Адрес установщика не соответствует репозиторию Eidos.")
    digest = str(asset.get("digest") or "")
    if not re.fullmatch(r"sha256:[a-fA-F0-9]{64}", digest):
        raise UpdateError("GitHub не предоставил SHA-256 установщика. Используйте страницу релиза.")
    size = int(asset.get("size") or 0)
    if not 0 < size <= 4 * 1024**3:
        raise UpdateError("Некорректный размер установщика.")
    return Release(version, url, name, size, digest.split(":", 1)[1].lower(),
                   str(data.get("body") or "")[:4000])


def check_release():
    try:
        response = requests.get(API, headers=HEADERS, timeout=(10, 25))
        if response.status_code == 404:
            return CheckResult(None, None)
        if response.status_code == 403:
            raise UpdateError("GitHub ограничил число запросов. Повторите позже.")
        response.raise_for_status()
        data = response.json()
        tag = data.get("tag_name", "")
        latest = ".".join(map(str, version_tuple(tag)))
        if version_tuple(tag) <= version_tuple(VERSION):
            return CheckResult(latest, None)
        return CheckResult(latest, parse_release(data))
    except requests.RequestException as exc:
        raise UpdateError("Не удалось связаться с GitHub. Проверьте интернет.") from exc
    except (ValueError, TypeError, KeyError) as exc:
        raise UpdateError("GitHub вернул некорректные данные релиза.") from exc


def download_release(release, progress, cancelled=lambda: False):
    folder = CACHE_DIR / "updates"
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / release.name
    part = folder / (release.name + ".part")
    digest = hashlib.sha256()
    count = 0
    try:
        # The URL was checked against the official repository in parse_release.
        with requests.get(release.url, stream=True, timeout=(15, 60)) as response:
            response.raise_for_status()
            if any(urlparse(r.url).scheme != "https" for r in [*response.history, response]):
                raise UpdateError("Небезопасное перенаправление.")
            with part.open("wb") as stream:
                for chunk in response.iter_content(1024 * 1024):
                    if cancelled():
                        raise UpdateCancelled("Загрузка отменена.")
                    if not chunk:
                        continue
                    count += len(chunk)
                    if count > release.size:
                        raise UpdateError("Размер файла превышает ожидаемый.")
                    digest.update(chunk)
                    stream.write(chunk)
                    progress(int(count * 100 / release.size))
        if count != release.size or digest.hexdigest() != release.sha256:
            raise UpdateError("Проверка SHA-256 не пройдена. Установщик не запущен.")
        part.replace(dest)
        return dest
    except requests.RequestException as exc:
        raise UpdateError("Загрузка прервалась. Повторите попытку.") from exc
    finally:
        part.unlink(missing_ok=True)
