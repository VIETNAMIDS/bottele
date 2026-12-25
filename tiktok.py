import json
import time
import urllib.error
import urllib.parse
import urllib.request


class TikTokAPI:
    def __init__(self, endpoint, token, bot_username=""):
        self.endpoint = endpoint
        self.token = token
        self.bot_username = str(bot_username or "").lstrip("@").strip()

    def _headers(self, extra=None):
        headers = {
            "Authorization": "Bearer " + self.token,
            "User-Agent": "bottelevip/0.2.1",
        }
        if self.bot_username:
            headers["X-Bot-Username"] = self.bot_username
        if extra:
            headers.update(extra)
        return headers

    def request(self, action, value):
        legacy = self.endpoint.rstrip("/").endswith(".php")
        url = self.endpoint if legacy else self.endpoint.rstrip("/") + "/tiktok/" + action
        payload = {"action": action, value[0]: value[1]} if legacy else {value[0]: value[1]}
        encoded = json.dumps(payload).encode() if legacy else urllib.parse.urlencode(payload).encode()
        content_type = "application/json" if legacy else "application/x-www-form-urlencoded"
        req = urllib.request.Request(url, encoded, self._headers({"Content-Type": content_type}))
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
        if action == "follow":
            return data
        result = data.get(action) or data.get("data") or data.get("result")
        if isinstance(result, dict) and isinstance(result.get(action), dict):
            result = result[action]
        if isinstance(result, dict) and isinstance(result.get("body"), dict) and not result.get("aweme_id"):
            result = result["body"]
        return result if isinstance(result, dict) else data

    def get(self, path, params=None):
        url = self.endpoint.rstrip("/") + path
        if params:
            qs = urllib.parse.urlencode({k: v for k, v in params.items() if v not in ("", None)})
            if qs:
                url += ("&" if "?" in url else "?") + qs
        req = urllib.request.Request(url, headers=self._headers({"Accept": "application/json"}))
        try:
            with urllib.request.urlopen(req, timeout=25) as res:
                data = json.loads(res.read())
        except urllib.error.HTTPError as exc:
            try:
                body = json.loads(exc.read())
                reason = body.get("message") or body.get("error") or "request_failed"
            except Exception:
                reason = "request_failed"
            raise RuntimeError("HTTP " + str(exc.code) + " " + str(reason)) from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise RuntimeError("network_unavailable") from exc
        if data.get("ok") is False or data.get("error"):
            raise RuntimeError(str(data.get("message") or data.get("error") or "request_failed"))
        return data

    def profile(self, username):
        return self.request("profile", ("username", username))

    def video(self, url):
        return self.request("video", ("url", url))

    def follow(self, username, mode="auto"):
        legacy = self.endpoint.rstrip("/").endswith(".php")
        url = self.endpoint if legacy else self.endpoint.rstrip("/") + "/tiktok/follow"
        payload = {"action": "follow", "username": username, "mode": mode} if legacy else {"username": username, "mode": mode}
        encoded = json.dumps(payload).encode() if legacy else urllib.parse.urlencode(payload).encode()
        content_type = "application/json" if legacy else "application/x-www-form-urlencoded"
        req = urllib.request.Request(url, encoded, self._headers({"Content-Type": content_type}))
        try:
            with urllib.request.urlopen(req, timeout=65) as res:
                data = json.loads(res.read())
        except urllib.error.HTTPError as exc:
            try:
                body = json.loads(exc.read())
                reason = body.get("message") or body.get("error") or "service_unavailable"
            except Exception:
                reason = "service_unavailable"
            raise RuntimeError("HTTP " + str(exc.code) + " " + str(reason)) from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise RuntimeError("service_unavailable") from exc
        if data.get("ok") is False or data.get("success") is False or data.get("error"):
            raise RuntimeError(str(data.get("message") or data.get("error") or "service_unavailable"))
        return data

    def job(self, job_id="", username=""):
        return self.get("/tiktok/job", {"job_id": job_id, "username": username})

    def queue(self):
        return self.get("/tiktok/queue")

    def jobs(self, limit=15, status="all"):
        return self.get("/tiktok/jobs", {"limit": limit, "status": status})

    def account(self):
        req = urllib.request.Request(self.endpoint.rstrip("/") + "/me", headers=self._headers({"Accept": "application/json"}))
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

    def ensure_bot_confirmed(self):
        if not self.bot_username:
            return True
        req = urllib.request.Request(self.endpoint.rstrip("/") + "/me", headers=self._headers({"Accept": "application/json"}))
        try:
            with urllib.request.urlopen(req, timeout=20) as res:
                data = json.loads(res.read())
            if data.get("ok"):
                return True
        except urllib.error.HTTPError as exc:
            try:
                body = json.loads(exc.read())
            except Exception:
                body = {}
            if exc.code == 403 and body.get("error") == "BOT_NOT_CONFIRMED":
                request_id = str(body.get("request_id") or "")
                print(body.get("message") or f"Bot @{self.bot_username} chưa xác nhận. Hãy bấm ✅ Xác nhận bên bot gốc (@bonzzvip_bot)...", flush=True)
                if not request_id:
                    raise RuntimeError("BOT_NOT_CONFIRMED")
                status_url = self.endpoint.rstrip("/") + "/bottelevip/install"
                deadline = time.monotonic() + 600
                while time.monotonic() < deadline:
                    time.sleep(5)
                    sreq = urllib.request.Request(
                        status_url,
                        json.dumps({"action": "status", "request_id": request_id}).encode(),
                        self._headers({"Content-Type": "application/json"}),
                    )
                    try:
                        with urllib.request.urlopen(sreq, timeout=20) as sres:
                            sdata = json.loads(sres.read())
                        st = str(sdata.get("status") or "")
                        if st == "confirmed":
                            print(f"✅ Bot @{self.bot_username} đã được xác nhận! Tiếp tục chạy...", flush=True)
                            return True
                        if st in ("cancelled", "expired"):
                            raise RuntimeError("Yêu cầu xác nhận bot đã bị từ chối hoặc hết hạn.")
                    except urllib.error.HTTPError:
                        continue
                raise RuntimeError("Hết thời gian chờ xác nhận bot trên bot gốc.")
            raise RuntimeError(str(body.get("message") or body.get("error") or f"HTTP {exc.code}")) from exc
        return True
