import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath


REPO = "VIETNAMIDS/bottele"
API_URL = "https://apibuffmxh.ruaxbonz.com/api/v1/free"
LINK_URL = API_URL + "/bottelevip/install"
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


def verify_vip_token(api_token):
    request = urllib.request.Request(
        API_URL + "/me",
        headers={"Authorization": "Bearer " + api_token, "Accept": "application/json", "User-Agent": "bottelevip-installer"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            data = json.loads(response.read())
    except urllib.error.HTTPError as exc:
        try:
            body = json.loads(exc.read())
            reason = body.get("message") or body.get("error") or f"HTTP {exc.code}"
        except Exception:
            reason = f"HTTP {exc.code}"
        raise RuntimeError("Không xác minh được API token: " + str(reason)) from exc
    except Exception as exc:
        raise RuntimeError("Không kết nối được máy chủ kiểm tra token VIP.") from exc
    token_info = data.get("token") if isinstance(data.get("token"), dict) else {}
    if token_info.get("is_vip"):
        print("👑 Xác nhận Token VIP — mở khóa đầy đủ tài nguyên VIP & Tab VIP riêng.", flush=True)
    else:
        print("🆓 Xác nhận Token Thường — chỉ tải gói tài nguyên thường (không gồm Tab VIP).", flush=True)
    return token_info


def verify_bot_token(token):
    url = "https://api.telegram.org/bot" + token + "/getMe"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bottelevip-installer"}), timeout=20) as response:
            data = json.loads(response.read())
    except Exception as exc:
        raise RuntimeError("Không xác minh được token bot Telegram. Kiểm tra token rồi thử lại.") from exc
    username = str((data.get("result") or {}).get("username") or "")
    if not data.get("ok") or not username:
        raise RuntimeError("Token Telegram không hợp lệ hoặc bot chưa có username.")
    return username


def link_api(api_token, payload):
    request = urllib.request.Request(LINK_URL, json.dumps(payload).encode(), {"Content-Type": "application/json", "Authorization": "Bearer " + api_token, "User-Agent": "bottelevip-installer"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            data = json.loads(response.read())
    except urllib.error.HTTPError as exc:
        try:
            body = json.loads(exc.read())
            reason = body.get("message") or body.get("error") or "request_failed"
        except Exception:
            reason = "request_failed"
        raise RuntimeError("Xác nhận cài bot thất bại: " + str(reason)) from exc
    except Exception as exc:
        raise RuntimeError("Không kết nối được máy chủ xác nhận ruaxbonz.com.") from exc
    if not data.get("ok"):
        raise RuntimeError("Xác nhận cài bot thất bại: " + str(data.get("message") or data.get("error") or "request_failed"))
    return data


def wait_confirmation(api_token, bot_username):
    request = link_api(api_token, {"action": "request", "bot_username": bot_username})
    request_id = str(request.get("request_id", ""))
    if not request_id:
        raise RuntimeError("Máy chủ chưa tạo được yêu cầu xác nhận.")
    print("Đã gửi nút xác nhận tới bot chính cho @" + bot_username + ". Chờ bạn bấm nút...", flush=True)
    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        result = link_api(api_token, {"action": "status", "request_id": request_id})
        status = str(result.get("status", ""))
        if status == "confirmed":
            print("Đã xác nhận. Tiếp tục tải code bot...", flush=True)
            return
        if status in ("cancelled", "expired"):
            raise RuntimeError("Yêu cầu cài bot đã bị từ chối hoặc hết hạn.")
        time.sleep(5)
    raise RuntimeError("Hết thời gian chờ xác nhận. Chạy installer lại để gửi yêu cầu mới.")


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
    if not token:
        raise RuntimeError("Telegram bot token đang trống; chạy lại và dán token.")
    if not api_token:
        raise RuntimeError("Free API token đang trống; lấy token bằng /freeapi rồi chạy lại.")
    print("Free API đã được cài sẵn: " + API_URL, flush=True)
    print("Không cần cài thêm thư viện pip; bot dùng thư viện chuẩn Python.", flush=True)
    print("Đang kiểm tra loại Token (Thường / VIP)...", flush=True)
    verify_vip_token(api_token)
    print("Đang xác minh token bot Telegram...", flush=True)
    bot_username = verify_bot_token(token)
    wait_confirmation(api_token, bot_username)
    tag, archive = latest_archive()
    target = Path.home() / "bottelevip"
    extract(archive, target)
    config = {"telegram_token": token, "api_token": api_token, "api_url": API_URL, "github_repo": REPO, "update_interval_seconds": 120}
    (target / "config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Đã cài phiên bản " + tag + ". Đang khởi động bot...", flush=True)
    subprocess.call([sys.executable, str(target / "bot.py")], cwd=str(target))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("Cài đặt thất bại:", str(exc))
        input("Nhấn Enter để thoát.")
