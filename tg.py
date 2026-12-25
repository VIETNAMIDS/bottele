import json
import re
import urllib.error
import urllib.request


CUSTOM = {
    "🔎": "5188217332748527444",
    "🤖": "5372981976804366741",
    "✅": "5427009714745517609",
    "⌛": "5386367538735104399",
    "🏠": "5416041192905265756",
    "🎵": "5353034628263330616",
}


class Telegram:
    def __init__(self, token):
        self.base = "https://api.telegram.org/bot" + token + "/"

    def call(self, method, data):
        raw = json.dumps(data, ensure_ascii=False).encode()
        req = urllib.request.Request(self.base + method, raw, {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=50) as res:
                result = json.loads(res.read())
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")
            if "<tg-emoji" in str(data.get("text", "")) or "<tg-emoji" in str(data.get("caption", "")):
                fallback = dict(data)
                for key in ("text", "caption"):
                    fallback[key] = re.sub(r'<tg-emoji emoji-id="\d+">(.*?)</tg-emoji>', r"\1", str(fallback.get(key, "")))
                return self.call(method, fallback)
            raise RuntimeError(body[:300]) from exc
        if not result.get("ok"):
            raise RuntimeError(str(result.get("description", "Telegram API error")))
        return result.get("result")

    def send(self, chat_id, text, keyboard=None, reply_to=None):
        data = {"chat_id": chat_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True}
        if keyboard:
            data["reply_markup"] = {"inline_keyboard": keyboard}
        if reply_to:
            data["reply_to_message_id"] = reply_to
        return self.call("sendMessage", data)

    def edit(self, chat_id, message_id, text, keyboard=None):
        data = {"chat_id": chat_id, "message_id": message_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True}
        if keyboard:
            data["reply_markup"] = {"inline_keyboard": keyboard}
        try:
            return self.call("editMessageText", data)
        except Exception as exc:
            if "message is not modified" in str(exc).lower():
                return None
            raise

    def photo(self, chat_id, photo, caption, keyboard=None):
        data = {"chat_id": chat_id, "photo": photo, "caption": caption, "parse_mode": "HTML"}
        if keyboard:
            data["reply_markup"] = {"inline_keyboard": keyboard}
        return self.call("sendPhoto", data)

    def answer(self, callback_id, text=""):
        return self.call("answerCallbackQuery", {"callback_query_id": callback_id, "text": text})
