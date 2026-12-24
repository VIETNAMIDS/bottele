import json
import urllib.error
import urllib.request


class TikTokAPI:
    def __init__(self, endpoint, token):
        self.endpoint = endpoint
        self.token = token

    def request(self, action, value):
        payload = {"action": action, value[0]: value[1]}
        req = urllib.request.Request(self.endpoint, json.dumps(payload).encode(), {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + self.token,
        })
        try:
            with urllib.request.urlopen(req, timeout=65) as res:
                data = json.loads(res.read())
        except urllib.error.HTTPError as exc:
            try:
                data = json.loads(exc.read())
            except Exception:
                data = {}
            raise RuntimeError(str(data.get("error", "service_unavailable"))) from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise RuntimeError("service_unavailable") from exc
        if not data.get("ok"):
            raise RuntimeError(str(data.get("error", "service_unavailable")))
        return data.get(action)

    def profile(self, username):
        return self.request("profile", ("username", username))

    def video(self, url):
        return self.request("video", ("url", url))
