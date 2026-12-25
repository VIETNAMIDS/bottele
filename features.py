import html
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def _read_json_list(filename):
    path = ROOT / filename
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _write_json_list(filename, items):
    (ROOT / filename).write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def load_admins(config=None):
    ids = set()
    for v in (config or {}).get("admin_ids", []):
        if str(v).lstrip("-").isdigit():
            ids.add(int(v))
    for v in _read_json_list("admins.json"):
        if str(v).lstrip("-").isdigit():
            ids.add(int(v))
    return sorted(ids)


def is_admin(user_id, owner_id=0, config=None):
    uid = int(user_id or 0)
    if uid <= 0:
        return False
    if owner_id and uid == int(owner_id):
        return True
    return uid in load_admins(config)


def add_admin(user_id):
    uid = int(user_id)
    items = [int(v) for v in _read_json_list("admins.json") if str(v).lstrip("-").isdigit()]
    if uid not in items:
        items.append(uid)
        _write_json_list("admins.json", sorted(set(items)))
        return True
    return False


def remove_admin(user_id):
    uid = int(user_id)
    items = [int(v) for v in _read_json_list("admins.json") if str(v).lstrip("-").isdigit()]
    if uid in items:
        items = [v for v in items if v != uid]
        _write_json_list("admins.json", items)
        return True
    return False


def load_vip_list():
    out = []
    seen = set()
    for v in _read_json_list("vip_list.json"):
        u = str(v).strip().lstrip("@").lower()
        if u and u not in seen:
            seen.add(u)
            out.append(u)
    return out


def add_vip_item(username):
    u = str(username).strip().lstrip("@").lower()
    items = load_vip_list()
    if u and u not in items:
        items.append(u)
        _write_json_list("vip_list.json", items)
        return True
    return False


def remove_vip_item(username):
    u = str(username).strip().lstrip("@").lower()
    items = load_vip_list()
    if u in items:
        items = [v for v in items if v != u]
        _write_json_list("vip_list.json", items)
        return True
    return False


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
    caption = "📥 <b>BỘ CÀI BOT TELEGRAM</b>\nLưu file này, chạy <code>python installer.py</code>. Chỉ cần nhập token Telegram và Free API token từ <code>/freeapi</code>; địa chỉ API đã có sẵn trong bộ cài. Cần Python 3."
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
