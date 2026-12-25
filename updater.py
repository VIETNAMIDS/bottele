import io
import json
import os
import shutil
import stat
import tempfile
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parent
ALLOWED = {"bot.py", "tg.py", "tiktok.py", "views.py", "updater.py", "features.py", "installer.py", "version.json", "README.md", "run.bat", "run.sh", "config.example.json"}
REQUIRED = {"bot.py", "tg.py", "tiktok.py", "views.py", "updater.py", "features.py", "version.json"}


def get_json(url, headers=None):
    request = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(request, timeout=20) as response:
        if response.status != 200:
            raise RuntimeError("github_unavailable")
        return response.read(30_000_001)


def install_archive(data, target_version):
    if len(data) > 30_000_000:
        raise RuntimeError("release_too_large")
    files = {}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for item in archive.infolist():
            parts = PurePosixPath(item.filename).parts
            if not parts or item.is_dir() or parts[-1] not in ALLOWED:
                continue
            if not (len(parts) == 2 or (len(parts) >= 2 and parts[-2] == "bottelevip")):
                continue
            if stat.S_ISLNK(item.external_attr >> 16) or item.file_size > 2_000_000:
                continue
            files[parts[-1]] = archive.read(item)
    if not REQUIRED.issubset(files):
        raise RuntimeError("release_missing_files")
    version = json.loads(files["version.json"].decode())
    if str(version.get("version", "")) != target_version:
        raise RuntimeError("release_version_mismatch")
    stage = Path(tempfile.mkdtemp(prefix="bottelevip-update-", dir=ROOT))
    backup = stage / "backup"
    fresh = stage / "fresh"
    backup.mkdir()
    fresh.mkdir()
    try:
        for name, content in files.items():
            (fresh / name).write_bytes(content)
            if (ROOT / name).is_file():
                shutil.copy2(ROOT / name, backup / name)
        try:
            for name in files:
                os.replace(fresh / name, ROOT / name)
        except Exception:
            for name in files:
                if (backup / name).is_file():
                    os.replace(backup / name, ROOT / name)
            raise
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def parse_version(value):
    parts = []
    for part in str(value or "").lstrip("v").split("."):
        digits = "".join(ch for ch in part if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


def check(repo, on_available=None):
    if not repo or "/" not in repo or len(repo) > 100:
        return False
    current = json.loads((ROOT / "version.json").read_text(encoding="utf-8"))["version"]
    info = json.loads(get_json("https://api.github.com/repos/" + repo + "/releases/latest", {"Accept": "application/vnd.github+json", "User-Agent": "bottelevip"}))
    target = str(info.get("tag_name", "")).lstrip("v")
    if not target or parse_version(target) <= parse_version(current):
        return False
    archive_url = info.get("zipball_url", "")
    if not archive_url.startswith("https://api.github.com/repos/"):
        raise RuntimeError("invalid_release_url")
    if on_available:
        on_available(target, str(info.get("html_url", "")))
    install_archive(get_json(archive_url, {"Accept": "application/vnd.github+json", "User-Agent": "bottelevip"}), target)
    return True
