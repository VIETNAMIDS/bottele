import html
from datetime import datetime
from tg import CUSTOM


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


def menu():
    text = em("🎵") + " <b>BOT TIKTOK</b> " + em("🔎") + "\n\n"
    text += "<blockquote>Tra cứu hồ sơ và thông tin video TikTok công khai.\n"
    text += "Dùng lệnh trong group, không cần tag bot.</blockquote>\n\n"
    text += "<code>/tiktok @username</code> · hồ sơ\n"
    text += "<code>/video link</code> · thông tin video\n"
    text += "<code>/install</code> · tải bộ cài bot\n"
    text += "<code>/updates on</code> · nhắc khi có bản mới"
    keyboard = [[{"text": "🔎 Hồ sơ", "callback_data": "ask_profile"}, {"text": "🎬 Video", "callback_data": "ask_video"}], [{"text": "📥 Cài bot riêng", "callback_data": "install"}]]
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
    keyboard = [[{"text": "Mở TikTok", "url": "https://www.tiktok.com/@" + handle}]]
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
