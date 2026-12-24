import html
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def update_subscriber(chat_id, enabled):
    path = ROOT / "subscribers.json"
    try:
        items = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        items = []
    current = {str(value) for value in items if str(value).lstrip("-").isdigit()}
    if enabled:
        current.add(str(chat_id))
    else:
        current.discard(str(chat_id))
    path.write_text(json.dumps(sorted(current), ensure_ascii=False), encoding="utf-8")


def remind_subscribers(tg, version, release_url):
    try:
        items = json.loads((ROOT / "subscribers.json").read_text(encoding="utf-8"))
    except Exception:
        items = []
    text = f"🔔 <b>CÓ BẢN CẬP NHẬT MỚI</b>\n\nBot sắp tải và khởi động lại với phiên bản <b>{version}</b>. Bot có thể tạm ngừng phản hồi trong lúc cập nhật."
    keyboard = [[{"text": "📦 Xem bản phát hành", "url": release_url}]] if release_url.startswith("https://github.com/") else None
    for chat_id in items:
        try:
            tg.send(int(chat_id), text, keyboard)
        except Exception:
            continue


def send_installer(tg, chat_id, config):
    repo = config.get("github_repo", "VIETNAMIDS/bottele")
    url = "https://raw.githubusercontent.com/" + repo + "/main/installer.py"
    api_url = html.escape(str(config.get("api_url", "")))
    caption = f"📥 <b>BỘ CÀI BOT TELEGRAM</b>\nLưu file này, chạy <code>python installer.py</code>. Nhập token Telegram và Free API token từ <code>/freeapi</code>; URL API mặc định: <code>{api_url}</code>. Token sẽ hiện trong terminal khi nhập. Cần Python 3."
    try:
        tg.call("sendDocument", {"chat_id": chat_id, "document": url, "caption": caption, "parse_mode": "HTML"})
    except Exception:
        tg.send(chat_id, caption + "\n" + url)


def api_error(exc, item):
    error = str(exc).lower()
    if any(value in error for value in ("bad_key", "unauthorized", "invalid_token", "invalid token", "invalid_api_key")):
        return "🔐 <b>Free API token không hợp lệ hoặc đã bị đổi.</b> Chạy lại installer.py và nhập token hiện tại lấy từ <code>/freeapi</code>."
    if "rate_limit" in error:
        return "⏳ <b>Free API đang giới hạn lượt gọi.</b> Đợi một phút rồi thử lại."
    return f"⚠️ <b>API chưa lấy được thông tin {item}.</b> Lỗi: <code>{html.escape(str(exc)[:120])}</code>. Thử lại sau ít phút."


def api_status(tg, api, chat_id):
    try:
        api.account()
        version = json.loads((ROOT / "version.json").read_text(encoding="utf-8")).get("version", "?")
        tg.send(chat_id, f"🟢 Free API kết nối được, token hợp lệ.\nBot: <code>v{html.escape(str(version))}</code>")
    except Exception as exc:
        tg.send(chat_id, api_error(exc, "token Free API") + "\nChạy <code>/version</code> để xem bản đang chạy.")
