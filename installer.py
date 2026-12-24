import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath


REPO = "VIETNAMIDS/bottele"
API_URL = "https://apibuffmxh.ruaxbonz.com/api/v1/free"
ALLOWED = {"bot.py", "tg.py", "tiktok.py", "views.py", "updater.py", "features.py", "installer.py", "version.json", "README.md", "run.bat", "run.sh", "config.example.json"}
REQUIRED = {"bot.py", "tg.py", "tiktok.py", "views.py", "updater.py", "features.py", "version.json", "config.example.json"}


def fetch(url, label):
    print(label, flush=True)
    request = urllib.request.Request(url, headers={"User-Agent": "bottelevip-installer", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=40) as response:
        total = int(response.headers.get("Content-Length", 0))
        chunks = []
        size = 0
        while True:
            chunk = response.read(131072)
            if not chunk:
                break
            chunks.append(chunk)
            size += len(chunk)
            if size > 30_000_000:
                raise RuntimeError("Gói tải về vượt giới hạn.")
            progress = f"{size / 1024:.0f} KB"
            if total:
                progress += f" / {total / 1024:.0f} KB ({size * 100 // total}%)"
            print("\r  " + progress + "   ", end="", flush=True)
    print()
    return b"".join(chunks)


def latest_archive():
    info = json.loads(fetch("https://api.github.com/repos/" + REPO + "/releases/latest", "Đang kiểm tra bản mới trên GitHub..."))
    tag = str(info.get("tag_name", ""))
    if not tag or any(char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-" for char in tag):
        raise RuntimeError("Không tìm thấy bản phát hành hợp lệ.")
    archive = fetch("https://api.github.com/repos/" + REPO + "/zipball/" + tag, "Đang tải mã bot " + tag + "...")
    return tag, archive


def extract(data, destination):
    print("Đang giải nén và cài code bot vào " + str(destination) + "...", flush=True)
    files = {}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for item in archive.infolist():
            parts = PurePosixPath(item.filename).parts
            if len(parts) != 2 or item.is_dir() or parts[-1] not in ALLOWED:
                continue
            if stat.S_ISLNK(item.external_attr >> 16) or item.file_size > 2_000_000:
                continue
            files[parts[-1]] = archive.read(item)
    if not REQUIRED.issubset(files):
        raise RuntimeError("Bản tải thiếu file cần thiết.")
    destination.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        (destination / name).write_bytes(content)


def main():
    print("Bottelevip — bộ cài một file", flush=True)
    print("Token sẽ hiển thị trong terminal khi nhập; đừng chia sẻ màn hình lúc cài.")
    token = input("Telegram bot token (paste accepted): ").strip()
    api_token = input("Free API token từ /freeapi (paste accepted): ").strip()
    api_url = input("Free API URL [" + API_URL + "]: ").strip() or API_URL
    if not token:
        raise RuntimeError("Telegram bot token đang trống; chạy lại và dán token.")
    if not api_token:
        raise RuntimeError("Free API token đang trống; lấy token bằng /freeapi rồi chạy lại.")
    if not api_url.startswith("https://"):
        raise RuntimeError("API URL phải bắt đầu bằng https://.")
    print("Không cần cài thêm thư viện pip; bot dùng thư viện chuẩn Python.", flush=True)
    tag, archive = latest_archive()
    target = Path.home() / "bottelevip"
    extract(archive, target)
    config = {"telegram_token": token, "api_token": api_token, "api_url": api_url, "github_repo": REPO, "update_interval_seconds": 1800}
    (target / "config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Đã cài phiên bản " + tag + ". Đang khởi động bot...", flush=True)
    subprocess.call([sys.executable, str(target / "bot.py")], cwd=str(target))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("Cài đặt thất bại:", str(exc))
        input("Nhấn Enter để thoát.")
