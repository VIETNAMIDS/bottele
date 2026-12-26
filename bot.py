import json
import html
import os
import re
import sys
import threading
import time
from pathlib import Path
from tg import Telegram
from tiktok import TikTokAPI
from views import admin_list_view, api_error, em, follow_job, jobs_view, menu, profile, queue_view, remind_subscribers, send_installer, update_subscriber, video, vip_list_view, vip_queue_view
from features import add_admin, add_vip_item, api_status, check_antispam, is_admin, is_hidden_message, load_admins, load_vip_list, remove_admin, remove_vip_item, strip_invisible
from updater import check


ROOT = Path(__file__).resolve().parent
PENDING = {}
OWNER_ID = 0
INITIAL_IS_VIP = None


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
    if text.lower().startswith("tiktokvip "):
        return "/tiktokvip", text[10:].strip()
    if text.lower().startswith("tiktokvio "):
        return "/tiktokvip", text[10:].strip()
    if text.lower().startswith("buff "):
        return "/buff", text[5:].strip()
    if text.lower().startswith("follow "):
        return "/buff", text[7:].strip()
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
    except Exception as exc:
        tg.edit(chat_id, loading["message_id"], api_error(exc, "hồ sơ"))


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
    except Exception as exc:
        tg.edit(chat_id, loading["message_id"], api_error(exc, "video"))


def poll_follow_job(tg, api, chat_id, message_id, job_id):
    last_sig = ""
    deadline = time.monotonic() + 200
    while time.monotonic() < deadline:
        time.sleep(4)
        try:
            job = api.job(job_id=job_id)
        except Exception:
            continue
        sig = f"{job.get('status')}|{job.get('stage')}|{job.get('slot')}|{job.get('queue_position')}|{job.get('after')}"
        if sig != last_sig:
            last_sig = sig
            text, keyboard = follow_job(job)
            try:
                tg.edit(chat_id, message_id, text, keyboard)
            except Exception:
                pass
        if job.get("finished"):
            break


def start_follow_job(tg, api, chat_id, raw, mode="free", reply_to=None):
    username = username_from(raw)
    if not username:
        cmd_hint = "/tiktokvip @username" if mode == "vip" else "/buff @username"
        tg.send(chat_id, f"Nhập <code>{cmd_hint}</code> để buff follow TikTok.", reply_to=reply_to)
        return
    label = "👑 <b>ĐANG GỬI YÊU CẦU BUFF VIP" if mode == "vip" else "⌛ <b>ĐANG GỬI YÊU CẦU BUFF FOLLOW"
    loading = tg.send(chat_id, f"{label} @{html.escape(username)}...</b>", reply_to=reply_to)
    try:
        job = api.follow(username, mode=mode)
        text, keyboard = follow_job(job)
        tg.edit(chat_id, loading["message_id"], text, keyboard)
        job_id = str(job.get("job_id") or "")
        if job_id and not job.get("finished"):
            threading.Thread(
                target=poll_follow_job,
                args=(tg, api, chat_id, loading["message_id"], job_id),
                daemon=True,
            ).start()
    except Exception as exc:
        tg.edit(chat_id, loading["message_id"], api_error(exc, "buff follow"))


def show_queue(tg, api, chat_id):
    loading = tg.send(chat_id, "📋 <b>ĐANG TẢI DANH SÁCH CHỜ...</b>")
    try:
        text, keyboard = queue_view(api.queue())
        tg.edit(chat_id, loading["message_id"], text, keyboard)
    except Exception as exc:
        tg.edit(chat_id, loading["message_id"], api_error(exc, "danh sách chờ"))


def show_jobs(tg, api, chat_id):
    loading = tg.send(chat_id, "📊 <b>ĐANG TẢI DANH SÁCH ĐƠN...</b>")
    try:
        text, keyboard = jobs_view(api.jobs(limit=12))
        tg.edit(chat_id, loading["message_id"], text, keyboard)
    except Exception as exc:
        tg.edit(chat_id, loading["message_id"], api_error(exc, "danh sách đơn"))


def handle(tg, api, update, config):
    if "callback_query" in update:
        cb = update["callback_query"]
        chat_id = cb.get("message", {}).get("chat", {}).get("id")
        user_id = cb.get("from", {}).get("id")
        action = cb.get("data", "")
        adm = is_admin(user_id, OWNER_ID, config)
        if config.get("antispam", True) and not adm:
            allowed, spam_mode = check_antispam(chat_id or user_id, user_id, "cb:" + action, is_adm=False, is_cb=True)
            if not allowed:
                tg.answer(cb["id"], "⛔ Bạn đang bấm quá nhanh! Tạm khóa 2 phút." if spam_mode == "warn" else "")
                return
        tg.answer(cb["id"])
        if action in ("ask_profile", "ask_video", "ask_follow", "ask_follow_vip"):
            if action == "ask_follow_vip" and not INITIAL_IS_VIP:
                tg.send(chat_id, "🔒 Bot đang dùng <b>Token Thường</b> — chỉ tải &amp; chạy tài nguyên thường. Mua <b>Token VIP</b> tại <code>@bonzzvip_bot</code> (<code>/freeapi</code>) để mở khóa Tab VIP!")
                return
            if action == "ask_follow_vip" and not is_admin(user_id, OWNER_ID, config):
                tg.send(chat_id, "⛔ Chỉ người được <code>/admin add</code> mới dùng được <b>Buff VIP</b>. Hãy dùng <b>Buff Thường</b> (<code>/buff @username</code>) nhé.")
                return
            PENDING[(chat_id, user_id)] = action
            prompts = {
                "ask_profile": "Gửi @username để tra hồ sơ.",
                "ask_video": "Gửi link video TikTok để tra.",
                "ask_follow": "Gửi @username TikTok cần buff tab thường (chờ theo lượt).",
                "ask_follow_vip": "Gửi @username TikTok cần buff trên Tab VIP riêng.",
            }
            tg.send(chat_id, prompts[action])
        elif action.startswith("buff_follow:"):
            start_follow_job(tg, api, chat_id, action.split(":", 1)[1], mode="free")
        elif action.startswith("buff_vip:"):
            if not INITIAL_IS_VIP:
                tg.send(chat_id, "🔒 Bot đang dùng <b>Token Thường</b>, không mở khóa được Tab VIP.")
                return
            if not is_admin(user_id, OWNER_ID, config):
                tg.send(chat_id, "⛔ Chỉ người được <code>/admin add</code> mới dùng được <b>Buff VIP</b>.")
                return
            start_follow_job(tg, api, chat_id, action.split(":", 1)[1], mode="vip")
        elif action == "show_queue":
            show_queue(tg, api, chat_id)
        elif action == "show_treovip":
            if not INITIAL_IS_VIP:
                tg.send(chat_id, "🔒 Tính năng <b>Treo VIP</b> chỉ mở khóa cho <b>Token VIP</b>.")
                return
            try:
                text, keyboard = vip_queue_view(api.queue(), load_vip_list())
                tg.send(chat_id, text, keyboard)
            except Exception as exc:
                tg.send(chat_id, api_error(exc, "danh sách treo VIP"))
        elif action == "show_viplist":
            text, keyboard = vip_list_view(load_vip_list())
            tg.send(chat_id, text, keyboard)
        elif action.startswith("refresh_job:"):
            jid = action.split(":", 1)[1]
            try:
                text, keyboard = follow_job(api.job(job_id=jid))
                tg.edit(chat_id, cb.get("message", {}).get("message_id"), text, keyboard)
            except Exception as exc:
                tg.send(chat_id, api_error(exc, "trạng thái đơn"))
        elif action == "menu":
            text, keyboard = menu(bool(INITIAL_IS_VIP))
            tg.send(chat_id, text, keyboard)
        elif action == "install":
            send_installer(tg, chat_id, config)
        return
    message = update.get("message") or update.get("edited_message")
    if not message or not isinstance(message.get("text"), str):
        return
    chat_id = message["chat"]["id"]
    user_id = message.get("from", {}).get("id", 0)
    in_msg_id = message.get("message_id")
    raw_text = message["text"]
    adm = is_admin(user_id, OWNER_ID, config)
    if config.get("antispam", True) and not adm:
        hidden, reason = is_hidden_message(message, raw_text)
        if hidden:
            if chat_id < 0 and in_msg_id:
                try:
                    tg.call("deleteMessage", {"chat_id": chat_id, "message_id": in_msg_id})
                except Exception:
                    pass
            tg.send(chat_id, f"🚫 Đã chặn {html.escape(reason)}. Không gửi tin nhắn ẩn/ký tự tàng hình!")
            return
        allowed, spam_mode = check_antispam(chat_id, user_id, raw_text, is_adm=False)
        if not allowed:
            if chat_id < 0 and in_msg_id:
                try:
                    tg.call("deleteMessage", {"chat_id": chat_id, "message_id": in_msg_id})
                except Exception:
                    pass
            if spam_mode == "warn":
                tg.send(chat_id, "⛔ <b>Phát hiện spam bot!</b> Tạm khóa thao tác với bot trong <b>2 phút</b>.")
            return
    text = strip_invisible(raw_text)
    pending = PENDING.pop((chat_id, user_id), "")
    if pending == "ask_profile":
        show_profile(tg, api, chat_id, text)
        return
    if pending == "ask_video":
        show_video(tg, api, chat_id, text)
        return
    if pending == "ask_follow":
        start_follow_job(tg, api, chat_id, text, mode="free", reply_to=in_msg_id)
        return
    if pending == "ask_follow_vip":
        if not is_admin(user_id, OWNER_ID, config):
            tg.send(chat_id, "⛔ Chỉ người được <code>/admin add</code> mới dùng được <b>Buff VIP</b>.", reply_to=in_msg_id)
            return
        start_follow_job(tg, api, chat_id, text, mode="vip", reply_to=in_msg_id)
        return
    command, arg = parse_command(text)
    if command == "/version":
        version = json.loads((ROOT / "version.json").read_text(encoding="utf-8")).get("version", "?")
        tg.send(chat_id, "Phiên bản bot: <code>v" + html.escape(str(version)) + "</code>")
        return
    if command in ("/apistatus", "/checkapi"):
        if message["chat"].get("type") != "private":
            tg.send(chat_id, "Mở chat riêng với bot rồi dùng <code>/apistatus</code>.")
        else:
            api_status(tg, api, chat_id)
        return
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
    if command in ("/update", "/capnhat"):
        repo = config.get("github_repo", "VIETNAMIDS/bottele")
        msg = tg.send(chat_id, "🔄 <b>Đang kiểm tra bản cập nhật mới nhất...</b>")
        try:
            if check(repo, lambda version, url: remind_subscribers(tg, version, url)):
                tg.edit(chat_id, msg["message_id"], "✅ <b>Đã tải &amp; cài bản mới nhất!</b> Đang khởi động lại bot...")
                sys.stdout.flush()
                os.execv(sys.executable, [sys.executable, str(ROOT / "bot.py")])
            else:
                ver = json.loads((ROOT / "version.json").read_text(encoding="utf-8")).get("version", "?")
                tg.edit(chat_id, msg["message_id"], f"✅ Bot đang ở bản mới nhất (<code>v{html.escape(str(ver))}</code>).")
        except Exception as exc:
            tg.edit(chat_id, msg["message_id"], f"⚠️ Không kiểm tra được cập nhật: <code>{html.escape(str(exc)[:120])}</code>")
        return
    elif command == "/antispam":
        if not is_admin(user_id, OWNER_ID, config):
            tg.send(chat_id, "⛔ Chỉ Admin mới dùng được lệnh <code>/antispam</code>.", reply_to=in_msg_id)
            return
        val = arg.strip().lower()
        if val in ("on", "bat", "1"):
            config["antispam"] = True
            (ROOT / "config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
            tg.send(chat_id, "🛡 Đã <b>BẬT</b> chế độ Anti-Spam &amp; Anti Tin Nhắn Ẩn.", reply_to=in_msg_id)
        elif val in ("off", "tat", "0"):
            config["antispam"] = False
            (ROOT / "config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
            tg.send(chat_id, "⚠️ Đã <b>TẮT</b> chế độ Anti-Spam &amp; Anti Tin Nhắn Ẩn.", reply_to=in_msg_id)
        else:
            st = "BẬT 🟢" if config.get("antispam", True) else "TẮT 🔴"
            tg.send(chat_id, f"🛡 Trạng thái Anti-Spam: <b>{st}</b>\nDùng <code>/antispam on</code> hoặc <code>/antispam off</code>.", reply_to=in_msg_id)
    elif command in ("/start", "/help", "/menu") or (command == "/tiktok" and not arg):
        body, keyboard = menu(bool(INITIAL_IS_VIP))
        tg.send(chat_id, body, keyboard)
    elif command == "/restart":
        if not is_admin(user_id, OWNER_ID, config):
            tg.send(chat_id, "⛔ Chỉ Admin mới dùng được lệnh <code>/restart</code>.")
            return
        tg.send(chat_id, "🔄 <b>Đang khởi động lại bot...</b>")
        sys.stdout.flush()
        os.execv(sys.executable, [sys.executable, str(ROOT / "bot.py")])
    elif command == "/admin":
        if not is_admin(user_id, OWNER_ID, config):
            tg.send(chat_id, "⛔ Chỉ Admin mới dùng được lệnh <code>/admin</code>.")
            return
        sub, _, rest = arg.strip().partition(" ")
        sub = sub.lower()
        target_id = rest.strip()
        if not target_id and isinstance(message.get("reply_to_message"), dict):
            target_id = str(message["reply_to_message"].get("from", {}).get("id") or "")
        if sub == "add" and target_id.lstrip("-").isdigit():
            added = add_admin(int(target_id))
            tg.send(chat_id, f"✅ Đã thêm admin <code>{target_id}</code>." if added else f"ℹ️ <code>{target_id}</code> đã là admin.")
        elif sub in ("rm", "del", "remove") and target_id.lstrip("-").isdigit():
            removed = remove_admin(int(target_id))
            tg.send(chat_id, f"✅ Đã xóa admin <code>{target_id}</code>." if removed else f"⚠️ Không tìm thấy <code>{target_id}</code> trong danh sách admin.")
        else:
            tg.send(chat_id, admin_list_view(load_admins(config), OWNER_ID))
    elif command in ("/vip", "/tavip", "/viplist"):
        if command == "/viplist":
            sub, rest = "list", ""
        else:
            sub, _, rest = arg.strip().partition(" ")
            sub = sub.lower() or "list"
        if sub in ("add", "them"):
            if not is_admin(user_id, OWNER_ID, config):
                tg.send(chat_id, "⛔ Chỉ Admin mới được thêm VIP List.")
                return
            u = username_from(rest)
            if not u:
                tg.send(chat_id, "Nhập đúng <code>/vip add @username</code>.")
                return
            added = add_vip_item(u)
            tg.send(chat_id, f"⭐ Đã thêm <code>@{html.escape(u)}</code> vào VIP List." if added else f"ℹ️ <code>@{html.escape(u)}</code> đã có trong VIP List.")
        elif sub in ("rm", "del", "remove", "xoa"):
            if not is_admin(user_id, OWNER_ID, config):
                tg.send(chat_id, "⛔ Chỉ Admin mới được xóa VIP List.")
                return
            u = username_from(rest)
            if not u:
                tg.send(chat_id, "Nhập đúng <code>/vip rm @username</code>.")
                return
            removed = remove_vip_item(u)
            tg.send(chat_id, f"✅ Đã xóa <code>@{html.escape(u)}</code> khỏi VIP List." if removed else f"⚠️ Không tìm thấy <code>@{html.escape(u)}</code> trong VIP List.")
        else:
            text, keyboard = vip_list_view(load_vip_list())
            tg.send(chat_id, text, keyboard)
    elif command in ("/treovip", "/danhsachtreovip", "/vipqueue"):
        if not INITIAL_IS_VIP:
            tg.send(chat_id, "🔒 Tính năng <b>Treo VIP</b> chỉ dành cho <b>Token VIP</b>.", reply_to=in_msg_id)
            return
        loading = tg.send(chat_id, "👑 <b>ĐANG TẢI DANH SÁCH TREO VIP...</b>")
        try:
            text, keyboard = vip_queue_view(api.queue(), load_vip_list())
            tg.edit(chat_id, loading["message_id"], text, keyboard)
        except Exception as exc:
            tg.edit(chat_id, loading["message_id"], api_error(exc, "danh sách treo VIP"))
    elif command == "/tiktok" and is_video_link(arg):
        show_video(tg, api, chat_id, arg)
    elif command in ("/profile", "/tiktokinfo", "/tiktok"):
        show_profile(tg, api, chat_id, arg)
    elif command in ("/tiktokvip", "/tiktokvio", "/buffvip"):
        if not INITIAL_IS_VIP:
            tg.send(chat_id, "🔒 Bot đang dùng <b>Token Thường</b> — chỉ hỗ trợ lệnh thường (<code>/buff</code>). Mua <b>Token VIP</b> tại <code>@bonzzvip_bot</code> (<code>/freeapi</code>) để dùng <code>/tiktokvip</code>!", reply_to=in_msg_id)
            return
        if not is_admin(user_id, OWNER_ID, config):
            tg.send(chat_id, "⛔ Chỉ người được <code>/admin add</code> mới dùng được <code>/tiktokvip</code>. Bạn hãy dùng <code>/buff @username</code> (tab thường) nhé.", reply_to=in_msg_id)
            return
        start_follow_job(tg, api, chat_id, arg, mode="vip", reply_to=in_msg_id)
    elif command in ("/buff", "/follow", "/bufffollow", "/xtiktok", "/tiktokfree"):
        start_follow_job(tg, api, chat_id, arg, mode="free", reply_to=in_msg_id)
    elif command in ("/queue", "/hangdoi", "/cho"):
        show_queue(tg, api, chat_id)
    elif command in ("/jobs", "/trangthai"):
        show_jobs(tg, api, chat_id)
    elif command == "/video":
        show_video(tg, api, chat_id, arg)


def main():
    config = load_config()
    tg = Telegram(config["telegram_token"])
    try:
        tg.call("deleteWebhook", {"drop_pending_updates": False})
    except Exception:
        pass
    me = tg.call("getMe", {}) or {}
    bot_username = str(me.get("username") or "").lstrip("@")
    api = TikTokAPI(config["api_url"], config["api_token"], bot_username=bot_username)
    global OWNER_ID, INITIAL_IS_VIP
    try:
        me_acc = api.account()
        tok_info = me_acc.get("token") if isinstance(me_acc.get("token"), dict) else {}
        OWNER_ID = int(tok_info.get("tg_user_id") or 0)
        INITIAL_IS_VIP = bool(tok_info.get("is_vip"))
    except Exception:
        pass
    threading.Thread(target=lambda: api.ensure_bot_confirmed(), daemon=True).start()
    offset = 0
    next_update = 0
    vip_notice_sent = False
    interval = max(60, int(config.get("update_interval_seconds", 120)))
    print("bottelevip running (auto-update mỗi", interval, "giây)", flush=True)
    while True:
        try:
            if time.monotonic() >= next_update:
                next_update = time.monotonic() + interval
                try:
                    acc_now = api.account()
                    tok_now = acc_now.get("token") if isinstance(acc_now.get("token"), dict) else {}
                    if OWNER_ID == 0 and tok_now.get("tg_user_id"):
                        OWNER_ID = int(tok_now.get("tg_user_id"))
                    cur_vip = bool(tok_now.get("is_vip"))
                    if INITIAL_IS_VIP is False and cur_vip and not vip_notice_sent:
                        vip_notice_sent = True
                        notice = "👑 <b>TOKEN ĐÃ NÂNG CẤP LÊN VIP!</b>\n\nVui lòng <b>tắt bot và chạy lại</b> (hoặc Admin gõ <code>/restart</code>) để áp dụng cấu hình VIP mới."
                        print("👑 Token đã nâng cấp VIP! Hãy tắt bot và chạy lại.", flush=True)
                        for admin_id in set(load_admins(config) + ([OWNER_ID] if OWNER_ID else [])):
                            try:
                                tg.send(admin_id, notice)
                            except Exception:
                                pass
                except Exception:
                    pass
                if config.get("github_repo") and check(config["github_repo"], lambda version, url: remind_subscribers(tg, version, url)):
                    print("🔄 Đã tự cài bản cập nhật mới, đang khởi động lại...", flush=True)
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
