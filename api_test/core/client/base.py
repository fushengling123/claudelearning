"""协议客户端统一抽象。"""
from abc import ABC, abstractmethod


class Response:
    """统一的响应对象。"""

    def __init__(self, status_code: int, body: dict, raw=None):
        self.status_code = status_code
        self.body = body
        self._raw = raw

    @property
    def code(self) -> int:
        return self.body.get("code", -1)

    @property
    def msg(self) -> str:
        return self.body.get("msg", "")

    @property
    def data(self) -> dict | list | None:
        return self.body.get("data")

    def jsonpath(self, path: str):
        import re
        parts = [p for p in path.strip("$").split(".") if p]
        current = self.body
        for part in parts:
            if isinstance(current, dict):
                current = current.get(part)
            elif isinstance(current, list) and part.isdigit():
                current = current[int(part)]
            else:
                return None
        return current


class BaseClient(ABC):
    @abstractmethod
    def request(self, method: str, path: str, **kwargs) -> Response:
        ...

    def get(self, path: str, **kwargs) -> Response:
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs) -> Response:
        return self.request("POST", path, **kwargs)

    def put(self, path: str, **kwargs) -> Response:
        return self.request("PUT", path, **kwargs)

    def delete(self, path: str, **kwargs) -> Response:
        return self.request("DELETE", path, **kwargs)
