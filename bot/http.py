import json
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class APIError(Exception):
    def __init__(self, source, status=None):
        self.status = status
        super().__init__(f"{source}: HTTP {status}" if status else f"{source}: ошибка ответа или соединения")


def post_json(url, payload, *, source, timeout, headers=None):
    request = Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", **(headers or {})},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            data = json.load(response)
    except HTTPError as exc:
        exc.close()
        raise APIError(source, exc.code) from None
    except (URLError, OSError, HTTPException, ValueError):
        raise APIError(source) from None
    if not isinstance(data, dict):
        raise APIError(source)
    return data
