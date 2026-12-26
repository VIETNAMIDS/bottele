import html
import json
from datetime import datetime
from pathlib import Path
from tg import CUSTOM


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
    caption = "📥 <b>BỘ CÀI BOT TELEGRAM</b>\nLưu file này, chạy <code>python installer.py</code>. Chỉ cần nhập token Telegram và Free API token từ <code>/freeapi</code>; địa chỉ API đã có sẵn trong bộ cài. Cần Python 3."
    try:
        tg.call("sendDocument", {"chat_id": chat_id, "document": url, "caption": caption, "parse_mode": "HTML"})
    except Exception:
        tg.send(chat_id, caption + "\n" + url)


def api_error(exc, item):
    msg = str(exc)
    error = msg.lower()
    if any(value in error for value in ("unauthorized", "invalid_token", "invalid token", "invalid_api_key")):
        return "🔐 <b>Free API token không hợp lệ hoặc đã bị đổi.</b> Chạy lại installer.py và nhập token hiện tại lấy từ <code>/freeapi</code>."
    if "bot_not_confirmed" in error or "chưa được xác nhận" in error:
        return "🔐 <b>Bot chưa được xác nhận quyền dùng API.</b> API đã gửi nút <b>✅ Xác nhận</b> sang bot gốc (<code>@bonzzvip_bot</code>) — hãy bấm xác nhận rồi thử lại."
    if "rate_limit" in error:
        return "⏳ <b>Free API đang giới hạn lượt gọi.</b> Đợi một phút rồi thử lại."
    if "cooldown" in error or "đang chờ cooldown" in error:
        return f"⏳ <b>Đang trong thời gian chờ (Cooldown)</b>\n<blockquote>{html.escape(msg)}</blockquote>"
    if "electron_offline" in error:
        return "⚠️ <b>Máy chủ buff tạm thời chưa bật.</b> Vui lòng thử lại sau ít phút."
    return f"⚠️ <b>API chưa xử lý được {item}.</b> Lỗi: <code>{html.escape(msg[:160])}</code>"


def em(symbol):
    icon_id = CUSTOM.get(symbol)
    if icon_id:
        return '<tg-emoji emoji-id="' + icon_id + '">' + symbol + '</tg-emoji>'
    return symbol


def number(value):
    try:
        return f"{int(value):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "0"


def menu(is_vip=True):
    text = em("🎵") + " <b>BOT TIKTOK</b> " + em("🔎") + "\n\n"
    if is_vip:
        text += "<blockquote>Tra cứu hồ sơ, thông tin video &amp; Buff Follow TikTok (VIP + Thường).\n"
    else:
        text += "<blockquote>Tra cứu hồ sơ, thông tin video &amp; Buff Follow TikTok (Bản Thường · 5 tab chung).\n"
    text += "Dùng lệnh trong group, không cần tag bot.</blockquote>\n\n"
    if is_vip:
        text += "<code>/tiktokvip @username</code> · buff Tab VIP riêng\n"
        text += "<code>/treovip</code> · danh sách đang treo VIP\n"
    text += "<code>/buff @username</code> · buff tab thường (chờ theo lượt)\n"
    text += "<code>/queue</code> · xem danh sách chờ &amp; 5 tab thường\n"
    if is_vip:
        text += "<code>/vip list</code> · danh sách nick VIP đã lưu\n"
    text += "<code>/jobs</code> · xem đơn đang chạy / thành công / lỗi\n"
    text += "<code>/tiktok @username</code> · tra hồ sơ\n"
    text += "<code>/video link</code> · thông tin video\n"
    text += "<code>/admin add|rm|list</code> · quản lý admin bot\n"
    text += "<code>/install</code> · tải bộ cài bot\n"
    text += "<code>/update</code> · tự kiểm tra &amp; cài bản mới nhất\n"
    text += "<code>/updates on</code> · nhắc khi có bản mới"
    if is_vip:
        keyboard = [
            [{"text": "🚀 Buff Thường", "callback_data": "ask_follow"}, {"text": "👑 Buff VIP", "callback_data": "ask_follow_vip"}],
            [{"text": "📋 Hàng đợi", "callback_data": "show_queue"}, {"text": "👑 Treo VIP", "callback_data": "show_treovip"}],
            [{"text": "⭐ VIP List", "callback_data": "show_viplist"}, {"text": "🔎 Hồ sơ", "callback_data": "ask_profile"}],
            [{"text": "🎬 Video", "callback_data": "ask_video"}, {"text": "📥 Cài bot riêng", "callback_data": "install"}],
        ]
    else:
        keyboard = [
            [{"text": "🚀 Buff Thường", "callback_data": "ask_follow"}, {"text": "📋 Hàng đợi", "callback_data": "show_queue"}],
            [{"text": "🔎 Hồ sơ", "callback_data": "ask_profile"}, {"text": "🎬 Video", "callback_data": "ask_video"}],
            [{"text": "📥 Cài bot riêng", "callback_data": "install"}],
        ]
    return text, keyboard


def profile(data):
    handle = html.escape(str(data.get("handle", "" )).lstrip("@"))
    name = html.escape(str(data.get("name") or handle))
    bio = html.escape(str(data.get("bio") or "Chưa có bio"))
    state = "Riêng tư 🔒" if data.get("privateAccount") else "Công khai 🌐"
    if data.get("is_live"):
        state += " · Đang LIVE 🔴"
    text = em("🎵") + " <b>HỒ SƠ TIKTOK</b> " + em("✅") + "\n\n"
    text += f"<blockquote>👤 <b>{name}</b> · <code>@{handle}</code>\n"
    text += f"🛡 Trạng thái: <b>{state}</b>\n"
    text += f"👥 Followers: <b>{number(data.get('followers'))}</b>\n"
    text += f"➡️ Đang follow: <b>{number(data.get('following'))}</b>\n"
    text += f"❤️ Tổng tim: <b>{number(data.get('likes'))}</b>\n"
    text += f"🎬 Video: <b>{number(data.get('videos'))}</b>\n"
    text += f"🆔 ID: <code>{html.escape(str(data.get('user_id') or '—'))}</code>\n"
    text += f"📝 Bio: <i>{bio[:400]}</i></blockquote>"
    keyboard = [[
        {"text": "🚀 Buff Thường", "callback_data": "buff_follow:" + handle},
        {"text": "👑 Buff VIP", "callback_data": "buff_vip:" + handle},
        {"text": "Mở TikTok", "url": "https://www.tiktok.com/@" + handle},
    ]]
    return text, keyboard, str(data.get("avatarUrl") or "")


def video(data, url):
    author = data.get("author") if isinstance(data.get("author"), dict) else {}
    stats = data.get("stats") if isinstance(data.get("stats"), dict) else {}
    title = html.escape(str(data.get("desc") or data.get("title") or "Video TikTok"))[:700]
    name = html.escape(str(author.get("nickname") or author.get("unique_id") or "—"))
    handle = html.escape(str(author.get("unique_id") or ""))
    try:
        duration = max(0, int(data.get("duration") or 0))
    except (TypeError, ValueError):
        duration = 0
    if duration > 1000:
        duration //= 1000
    try:
        created_at = int(data.get("create_time") or 0)
        created = datetime.fromtimestamp(created_at).strftime("%d/%m/%Y %H:%M") if created_at > 0 else "Không có dữ liệu"
    except (TypeError, ValueError, OSError):
        created = "Không có dữ liệu"
    music = data.get("music") if isinstance(data.get("music"), dict) else {}
    music_name = html.escape(str(music.get("title") or music.get("name") or "Không có dữ liệu"))
    text = em("🎵") + " <b>THÔNG TIN VIDEO</b> " + em("✅") + "\n\n"
    text += f"<blockquote>👤 Creator: <b>{name}</b> <code>@{handle}</code>\n"
    text += f"📁 Caption: {title}\n"
    text += f"👀 Views: <b>{number(stats.get('play_count'))}</b> · ❤️ Likes: <b>{number(stats.get('digg_count'))}</b>\n"
    text += f"💬 Comments: <b>{number(stats.get('comment_count'))}</b> · 🔗 Shares: <b>{number(stats.get('share_count'))}</b>\n"
    text += f"⭐ Saves: <b>{number(stats.get('collect_count'))}</b> · ⏱ {duration // 60}:{duration % 60:02d}\n"
    text += f"🗓 Đăng lúc: <b>{created}</b>\n🎯 Âm thanh: {music_name}\n🆔 Video ID: <code>{html.escape(str(data.get('aweme_id') or '—'))}</code></blockquote>"
    cover = str(data.get("cover") or data.get("animated_cover") or "")
    keyboard = [[{"text": "Mở video", "url": url}]]
    return text, keyboard, cover


def follow_job(data):
    job_id = html.escape(str(data.get("job_id") or ""))
    username = html.escape(str(data.get("username") or "").lstrip("@"))
    status = str(data.get("status") or "queued")
    stage = str(data.get("stage") or "queued")
    stage_text = html.escape(str(data.get("stage_text") or data.get("message") or "Đang xử lý..."))
    slot = int(data.get("slot") or 0)
    qpos = int(data.get("queue_position") or 0)
    elapsed = int(data.get("elapsed_seconds") or 0)

    if status == "success" or stage == "done":
        title = em("✅") + " <b>BUFF FOLLOW THÀNH CÔNG</b>"
    elif status == "failed":
        title = "⚠️ <b>BUFF FOLLOW THẤT BẠI</b>"
    elif status == "queued":
        title = em("⌛") + f" <b>ĐANG XẾP HÀNG CHỜ (VỊ TRÍ #{qpos or '?'})</b>"
    else:
        title = "🚀 <b>BOT ĐANG BUFF FOLLOW</b>" + (f" · <code>SLOT #{slot}/3</code>" if slot else "")

    lines = [
        f"• 🎯 <b>Tài khoản:</b> <code>@{username}</code>",
        f"• 🔄 <b>Trạng thái:</b> {stage_text}",
    ]
    if data.get("followers"):
        lines.append(f"• 📊 <b>Followers hiện tại:</b> <b>{html.escape(str(data.get('followers')))}</b>")
    if data.get("amount"):
        lines.append(f"• 🚀 <b>Đã buff được:</b> <b>{html.escape(str(data.get('amount')))}</b>")
    if data.get("before") is not None or data.get("after") is not None:
        before = number(data.get("before"))
        after = number(data.get("after"))
        gained = data.get("gained")
        gain_txt = f" (+{number(gained)})" if gained not in (None, "", 0) else ""
        lines.append(f"• 📈 <b>Followers:</b> <code>{before}</code> → <b>{after}</b>{gain_txt}")
    if data.get("cooldown"):
        lines.append(f"• ⏱ <b>Cooldown:</b> <code>{html.escape(str(data.get('cooldown')))}</code>")
    if elapsed > 0:
        lines.append(f"• 🕒 <b>Thời gian:</b> <code>{elapsed}s</code>")
    if job_id:
        lines.append(f"• 🆔 <b>Mã đơn:</b> <code>{job_id}</code>")

    text = f"{title}\n\n<blockquote>" + "\n".join(lines) + "</blockquote>"
    keyboard = []
    if not data.get("finished") and job_id:
        keyboard.append([
            {"text": "🔄 Cập nhật ngay", "callback_data": "refresh_job:" + job_id},
            {"text": "📋 Danh sách chờ", "callback_data": "show_queue"},
        ])
    else:
        keyboard.append([
            {"text": "🚀 Buff tiếp", "callback_data": "ask_follow"},
            {"text": "📋 Danh sách chờ", "callback_data": "show_queue"},
        ])
    return text, keyboard


def queue_view(data):
    busy = int(data.get("slots_busy") or 0)
    total = int(data.get("slots_total") or 5)
    qlen = int(data.get("queue_length") or 0)
    alive = bool(data.get("electron_alive", True))
    slots = data.get("slots") or []
    queue = data.get("queue") or []

    text = f"📋 <b>DANH SÁCH TREO THƯỜNG ({busy}/{total} TAB CHUNG)</b>\n"
    text += f"• Máy chủ Electron: {'🟢 Online' if alive else '🔴 Offline'}\n\n"
    if slots:
        text += "<b>⚡ Đang chạy (Tab thường):</b>\n<blockquote>"
        for s in slots:
            u = html.escape(str(s.get("username") or "—"))
            st = html.escape(str(s.get("stage_text") or s.get("stage") or "Đang chạy"))
            el = int(s.get("elapsed_seconds") or 0)
            text += f"• Slot #{s.get('slot', '?')}: <code>@{u}</code> ({el}s) — {st}\n"
        text = text.rstrip() + "</blockquote>\n\n"
    else:
        text += "<blockquote>🟢 Hiện cả 5 tab thường đều đang trống.</blockquote>\n\n"

    if queue:
        text += f"<b>⏳ Hàng đợi thường ({qlen}):</b>\n<blockquote>"
        for q in queue[:15]:
            u = html.escape(str(q.get("username") or "—"))
            w = int(q.get("waited_seconds") or 0)
            text += f"#{q.get('position', '?')} · <code>@{u}</code> (chờ {w}s)\n"
        text = text.rstrip() + "</blockquote>"
    else:
        text += "<i>Không có đơn thường nào đang xếp hàng chờ.</i>"

    keyboard = [
        [{"text": "🔄 Làm mới", "callback_data": "show_queue"}, {"text": "👑 Xem treo VIP", "callback_data": "show_treovip"}],
        [{"text": "🚀 Buff Thường", "callback_data": "ask_follow"}],
    ]
    return text, keyboard


def jobs_view(data):
    items = data.get("jobs") or []
    text = f"📊 <b>ĐƠN BUFF GẦN ĐÂY ({len(items)})</b>\n\n"
    if not items:
        text += "<blockquote>Chưa có đơn buff nào gần đây.</blockquote>"
    else:
        text += "<blockquote>"
        for j in items[:12]:
            st = str(j.get("status") or "")
            icon = "✅" if st == "success" else ("❌" if st == "failed" else ("⏳" if st == "queued" else "🚀"))
            u = html.escape(str(j.get("username") or "—"))
            msg = html.escape(str(j.get("stage_text") or st)[:60])
            text += f"{icon} <code>@{u}</code> — {msg}\n"
        text = text.rstrip() + "</blockquote>"
    keyboard = [[{"text": "📋 Danh sách chờ", "callback_data": "show_queue"}, {"text": "🚀 Buff Follow", "callback_data": "ask_follow"}]]
    return text, keyboard


def vip_queue_view(data, vip_items):
    vip_slot = data.get("vip_slot")
    vip_queue = data.get("vip_queue") or []
    text = "👑 <b>DANH SÁCH TREO VIP</b>\n\n"
    if isinstance(vip_slot, dict):
        vu = html.escape(str(vip_slot.get("username") or "—"))
        vel = int(vip_slot.get("elapsed_seconds") or 0)
        vst = html.escape(str(vip_slot.get("stage_text") or "Đang chạy trên Tab VIP"))
        text += f"<b>⚡ Đang chạy Tab VIP:</b>\n<blockquote>• <code>@{vu}</code> ({vel}s) — {vst}</blockquote>\n\n"
    else:
        text += "<blockquote>🟢 Tab VIP hiện đang trống.</blockquote>\n\n"

    if vip_queue:
        text += f"<b>⏳ Đang chờ VIP ({len(vip_queue)}):</b>\n<blockquote>"
        for q in vip_queue[:15]:
            vu = html.escape(str(q.get("username") or "—"))
            vw = int(q.get("waited_seconds") or 0)
            text += f"#{q.get('position', '?')} · <code>@{vu}</code> (chờ {vw}s)\n"
        text = text.rstrip() + "</blockquote>\n\n"
    else:
        text += "<i>Không có đơn VIP nào đang chờ.</i>\n\n"

    if vip_items:
        text += f"<b>⭐ Danh sách VIP đã lưu ({len(vip_items)}):</b>\n<blockquote>"
        text += ", ".join(f"<code>@{html.escape(u)}</code>" for u in vip_items[:20])
        text += "</blockquote>"
    keyboard = [[{"text": "🔄 Làm mới", "callback_data": "show_treovip"}, {"text": "⭐ VIP List", "callback_data": "show_viplist"}], [{"text": "🚀 Buff Follow", "callback_data": "ask_follow"}]]
    return text, keyboard


def vip_list_view(vip_items):
    text = f"⭐ <b>DANH SÁCH VIP ({len(vip_items)})</b>\n\n"
    if not vip_items:
        text += "<blockquote>Chưa có nick nào trong VIP List.\nDùng <code>/vip add @username</code> để thêm.</blockquote>"
        keyboard = [[{"text": "👑 Treo VIP", "callback_data": "show_treovip"}]]
        return text, keyboard
    text += "<blockquote>"
    for idx, u in enumerate(vip_items[:30], 1):
        text += f"{idx}. <code>@{html.escape(u)}</code>\n"
    text = text.rstrip() + "</blockquote>\n\n<i>Bấm nút bên dưới để buff nhanh hoặc dùng</i> <code>/vip rm @username</code> <i>để xóa.</i>"
    keyboard = [[{"text": f"🚀 Buff @{u}", "callback_data": f"buff_follow:{u}"}] for u in vip_items[:6]]
    keyboard.append([{"text": "👑 Danh sách treo VIP", "callback_data": "show_treovip"}])
    return text, keyboard


def admin_list_view(admins, owner_id=0):
    text = "🛡 <b>DANH SÁCH ADMIN BOT</b>\n\n<blockquote>"
    if owner_id:
        text += f"• 👑 Chủ token (Super Admin): <code>{int(owner_id)}</code>\n"
    if admins:
        for uid in admins:
            text += f"• 🔧 Admin: <code>{int(uid)}</code>\n"
    elif not owner_id:
        text += "• Chưa có admin nào."
    text = text.rstrip() + "</blockquote>\n\n<i>Dùng:</i> <code>/admin add user_id</code> · <code>/admin rm user_id</code>"
    return text
