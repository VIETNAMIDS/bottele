import json
import urllib.error
import urllib.parse
import urllib.request


class TikTokAPI:
    def __init__(self, endpoint, token):
        self.endpoint = endpoint
        self.token = token

    def request(self, action, value):
        legacy = self.endpoint.rstrip("/").endswith(".php")
        url = self.endpoint if legacy else self.endpoint.rstrip("/") + "/tiktok/" + action
        payload = {"action": action, value[0]: value[1]} if legacy else {value[0]: value[1]}
        encoded = json.dumps(payload).encode() if legacy else urllib.parse.urlencode(payload).encode()
        content_type = "application/json" if legacy else "application/x-www-form-urlencoded"
        req = urllib.request.Request(url, encoded, {"Content-Type": content_type, "Authorization": "Bearer " + self.token})
        try:
            with urllib.request.urlopen(req, timeout=65) as res:
                data = json.loads(res.read())
        except urllib.error.HTTPError as exc:
            try:
                body = json.loads(exc.read())
                reason = body.get("error") or body.get("message") or "service_unavailable"
            except Exception:
                reason = "service_unavailable"
            raise RuntimeError("HTTP " + str(exc.code) + " " + str(reason)) from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise RuntimeError("service_unavailable") from exc
        if data.get("ok") is False or data.get("success") is False or data.get("error"):
            raise RuntimeError(str(data.get("error") or data.get("message") or "service_unavailable"))
        result = data.get(action) or data.get("data") or data.get("result")
        if isinstance(result, dict) and isinstance(result.get(action), dict):
            result = result[action]
        if isinstance(result, dict) and isinstance(result.get("body"), dict) and not result.get("aweme_id"):
            result = result["body"]
        return result if isinstance(result, dict) else data

    def profile(self, username):
        return self.request("profile", ("username", username))

    def video(self, url):
        return self.request("video", ("url", url))

    def account(self):
        req = urllib.request.Request(self.endpoint.rstrip("/") + "/me", headers={"Authorization": "Bearer " + self.token, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as res:
                data = json.loads(res.read())
        except urllib.error.HTTPError as exc:
            try:
                body = json.loads(exc.read())
                reason = body.get("error") or body.get("message") or "request_failed"
            except Exception:
                reason = "request_failed"
            raise RuntimeError("HTTP " + str(exc.code) + " " + str(reason)) from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise RuntimeError("network_unavailable") from exc
        if data.get("ok") is False or data.get("error"):
            raise RuntimeError(str(data.get("error") or data.get("message") or "request_failed"))
        return data
