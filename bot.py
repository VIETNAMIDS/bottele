import json
import html
import os
import re
import sys
import time
from pathlib import Path
from tg import Telegram
from tiktok import TikTokAPI
from views import em, menu, profile, video
from updater import check


ROOT = Path(__file__).resolve().parent
PENDING = {}


def load_config():
    path = ROOT / "config.json"
    if not path.is_file():
        raise RuntimeError("Copy config.example.json to config.json and add your tokens.")
    data = json.loads(path.read_text(encoding="utf-8"))
    for key, env in (("telegram_token", "TELEGRAM_BOT_TOKEN"), ("api_token", "TIKTOK_FREE_API_TOKEN")):
        data[key] = os.getenv(env) or data.get(key, "")
    data["api_token"] = data.get("api_token") or data.get("owner_api_token", "")
    if not data.get("telegram_token") or not data.get("api_token") or not data.get("api_url"):
        raise RuntimeError("Set telegram_token, api_token and api_url in config.json.")
    return data


def parse_command(text):
    text = text.strip()
    first, _, rest = text.partition(" ")
    command = first.split("@", 1)[0].lower()
    if command.startswith("/"):
        return command, rest.strip()
    if text.lower() == "tiktok":
        return "/tiktok", ""
    if text.lower().startswith("tiktok "):
        value = text[7:].strip()
        return ("/video" if is_video_link(value) else "/profile"), value
    if "tiktok.com/" in text.lower():
        return ("/video" if is_video_link(text) else "/profile"), text
    return "", ""


def is_video_link(value):
    lowered = value.lower()
    return "/video/" in lowered or "vm.tiktok.com/" in lowered or "vt.tiktok.com/" in lowered


def username_from(value):
    value = value.strip().split("?", 1)[0].rstrip("/")
    if "tiktok.com/" in value.lower():
        value = value.rsplit("/", 1)[-1]
    value = value.lstrip("@").strip()
    return value if re.fullmatch(r"[A-Za-z0-9._]{2,32}", value) else ""


def subscribers_path():
    return ROOT / "subscribers.json"


def update_subscriber(chat_id, enabled):
    path = subscribers_path()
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
        items = json.loads(subscribers_path().read_text(encoding="utf-8"))
    except Exception:
        items = []
    text = "🔔 <b>CÓ BẢN CẬP NHẬT MỚI</b>\n\n"
    text += f"Bot sắp tải và khởi động lại với phiên bản <b>{version}</b>. Bot có thể tạm ngừng phản hồi trong lúc cập nhật."
    keyboard = [[{"text": "📦 Xem bản phát hành", "url": release_url}]] if release_url.startswith("https://github.com/") else None
    for chat_id in items:
        try:
            tg.send(int(chat_id), text, keyboard)
        except Exception:
            continue


def show_profile(tg, api, chat_id, raw):
    username = username_from(raw)
    if not username:
        tg.send(chat_id, "Nhập <code>/tiktok @username</code> hoặc bấm nút Hồ sơ.")
        return
    loading = tg.send(chat_id, em("🔎") + " <b>ĐANG TRA HỒ SƠ...</b>")
    try:
        text, keyboard, avatar = profile(api.profile(username))
        if avatar.startswith("https://"):
            try:
                tg.photo(chat_id, avatar, text, keyboard)
                tg.call("deleteMessage", {"chat_id": chat_id, "message_id": loading["message_id"]})
                return
            except Exception:
                pass
        tg.edit(chat_id, loading["message_id"], text, keyboard)
    except Exception:
        tg.edit(chat_id, loading["message_id"], "⚠️ <b>API tra hồ sơ đang bận.</b> Thử lại sau ít phút.")


def show_video(tg, api, chat_id, raw):
    if not raw.lower().startswith("http"):
        tg.send(chat_id, "Dán link video TikTok công khai sau lệnh <code>/video</code>.")
        return
    loading = tg.send(chat_id, em("🔎") + " <b>ĐANG TRA VIDEO...</b>")
    try:
        text, keyboard, cover = video(api.video(raw), raw)
        if cover.startswith("https://"):
            try:
                tg.photo(chat_id, cover, text, keyboard)
                tg.call("deleteMessage", {"chat_id": chat_id, "message_id": loading["message_id"]})
                return
            except Exception:
                pass
        tg.edit(chat_id, loading["message_id"], text, keyboard)
    except Exception:
        tg.edit(chat_id, loading["message_id"], "⚠️ <b>Không lấy được thông tin video.</b> Kiểm tra link rồi thử lại.")


def send_installer(tg, chat_id, config):
    repo = config.get("github_repo", "VIETNAMIDS/bottele")
    url = "https://raw.githubusercontent.com/" + repo + "/main/installer.py"
    api_url = html.escape(str(config.get("api_url", "")))
    caption = f"📥 <b>BỘ CÀI BOT TELEGRAM</b>\nLưu file này, chạy <code>python installer.py</code>. Nhập token Telegram và Free API token từ <code>/freeapi</code>; URL API mặc định: <code>{api_url}</code>. Token sẽ hiện trong terminal khi nhập. Cần Python 3."
    try:
        tg.call("sendDocument", {"chat_id": chat_id, "document": url, "caption": caption, "parse_mode": "HTML"})
    except Exception:
        tg.send(chat_id, caption + "\n" + url)


def handle(tg, api, update, config):
    if "callback_query" in update:
        cb = update["callback_query"]
        chat_id = cb.get("message", {}).get("chat", {}).get("id")
        user_id = cb.get("from", {}).get("id")
        action = cb.get("data", "")
        tg.answer(cb["id"])
        if action in ("ask_profile", "ask_video"):
            PENDING[(chat_id, user_id)] = action
            tg.send(chat_id, "Gửi @username để tra hồ sơ." if action == "ask_profile" else "Gửi link video TikTok để tra.")
        elif action == "menu":
            text, keyboard = menu()
            tg.send(chat_id, text, keyboard)
        elif action == "install":
            send_installer(tg, chat_id, config)
        return
    message = update.get("message") or update.get("edited_message")
    if not message or not isinstance(message.get("text"), str):
        return
    chat_id = message["chat"]["id"]
    user_id = message.get("from", {}).get("id", 0)
    text = message["text"].strip()
    pending = PENDING.pop((chat_id, user_id), "")
    if pending == "ask_profile":
        show_profile(tg, api, chat_id, text)
        return
    if pending == "ask_video":
        show_video(tg, api, chat_id, text)
        return
    command, arg = parse_command(text)
    if command == "/updates":
        if message["chat"].get("type") != "private":
            tg.send(chat_id, "Mở chat riêng với bot rồi dùng <code>/updates on</code> để nhận nhắc cập nhật.")
        elif arg.lower() in ("on", "off"):
            enabled = arg.lower() == "on"
            update_subscriber(chat_id, enabled)
            tg.send(chat_id, "Đã bật nhắc cập nhật." if enabled else "Đã tắt nhắc cập nhật.")
        else:
            tg.send(chat_id, "Dùng <code>/updates on</code> hoặc <code>/updates off</code> trong chat riêng.")
        return
    if command in ("/install", "/cai"):
        send_installer(tg, chat_id, config)
        return
    if command in ("/start", "/help", "/menu", "/tiktok") and not arg:
        body, keyboard = menu()
        tg.send(chat_id, body, keyboard)
    elif command == "/tiktok" and is_video_link(arg):
        show_video(tg, api, chat_id, arg)
    elif command in ("/profile", "/tiktokinfo", "/tiktok"):
        show_profile(tg, api, chat_id, arg)
    elif command == "/video":
        show_video(tg, api, chat_id, arg)


def main():
    config = load_config()
    tg = Telegram(config["telegram_token"])
    api = TikTokAPI(config["api_url"], config["api_token"])
    offset = 0
    next_update = 0
    interval = max(300, int(config.get("update_interval_seconds", 1800)))
    print("bottelevip running")
    while True:
        try:
            if config.get("github_repo") and time.monotonic() >= next_update:
                next_update = time.monotonic() + interval
                if check(config["github_repo"], lambda version, url: remind_subscribers(tg, version, url)):
                    os.execv(sys.executable, [sys.executable, str(ROOT / "bot.py")])
            updates = tg.call("getUpdates", {"offset": offset, "timeout": 35, "allowed_updates": ["message", "edited_message", "callback_query"]})
            for update in updates:
                offset = max(offset, int(update["update_id"]) + 1)
                try:
                    handle(tg, api, update, config)
                except Exception as exc:
                    print("update_error:", str(exc)[:160])
        except KeyboardInterrupt:
            break
        except Exception as exc:
            print("bot_error:", str(exc)[:160])
            time.sleep(3)


if __name__ == "__main__":
    main()
