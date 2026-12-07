from bot.http import APIError, post_json


class Telegram:
    def __init__(self, token):
        self.base_url = f"https://api.telegram.org/bot{token}/"

    def call(self, method, payload, timeout=10):
        response = post_json(
            self.base_url + method,
            payload,
            source=f"Telegram {method}",
            timeout=timeout,
        )
        if response.get("ok") is not True or "result" not in response:
            raise APIError(f"Telegram {method}", response.get("error_code"))
        return response["result"]

    def updates(self, offset):
        return self.call(
            "getUpdates",
            {"offset": offset, "timeout": 25, "limit": 10, "allowed_updates": ["message"]},
            timeout=35,
        )

    def send(self, chat_id, text):
        self.call("sendMessage", {"chat_id": chat_id, "text": text})
