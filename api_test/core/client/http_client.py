"""HTTP 协议客户端 — 基于 httpx。"""
import httpx
from core.client.base import BaseClient, Response


class HttpClient(BaseClient):
    def __init__(self, base_url: str, token: str = "",
                 token_manager=None, role: str = ""):
        self.base_url = base_url.rstrip("/")
        self._token = token
        self._token_manager = token_manager
        self._role = role
        self._client = httpx.Client(timeout=30)
        self._last_request: dict | None = None

    def request(self, method: str, path: str, **kwargs) -> Response:
        url = f"{self.base_url}{path}"
        headers = kwargs.pop("headers", {})
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"

        json_body = kwargs.get("json")
        params = kwargs.get("params")
        self._last_request = {"method": method, "url": url, "headers": headers.copy(),
                              "json": json_body, "params": params}

        # 打印请求
        import json
        print(f"\n{'='*60}")
        print(f">>> {method} {url}")
        if params:
            print(f"    params : {params}")
        if json_body:
            safe_body = json_body.copy()
            if "password" in safe_body:
                safe_body["password"] = "***"
                safe_body.pop("confirmPassword", None)
                safe_body.pop("oldPassword", None)
            print(f"    body   : {json.dumps(safe_body, ensure_ascii=False)}")

        resp = self._client.request(method, url, headers=headers, **kwargs)
        body = resp.json() if resp.text else {}

        if resp.status_code == 401 and self._token_manager and self._role:
            print(f"    401 → 自动刷新 token 并重试")
            self._token_manager.invalidate(self._role)
            self._token = self._token_manager.get_token(self._role)
            headers["Authorization"] = f"Bearer {self._token}"
            resp = self._client.request(method, url, headers=headers, **kwargs)
            body = resp.json() if resp.text else {}

        # 打印响应
        summary = body.copy() if body else {}
        if "data" in summary and isinstance(summary.get("data"), dict):
            if "token" in summary["data"]:
                summary["data"] = {**summary["data"], "token": summary["data"]["token"][:20] + "..."}
        print(f"<<< {resp.status_code} | code={body.get('code', 'N/A')} | msg={body.get('msg', '')}")
        print(f"{'='*60}")

        return Response(status_code=resp.status_code, body=body, raw=resp)

    @property
    def curl_command(self) -> str:
        if not self._last_request:
            return ""
        req = self._last_request
        parts = [f"curl -X {req['method']} '{req['url']}'"]
        for k, v in req.get("headers", {}).items():
            parts.append(f"-H '{k}: {v}'")
        if req.get("json"):
            import json
            parts.append(f"-d '{json.dumps(req['json'], ensure_ascii=False)}'")
        return " \\\n  ".join(parts)

    def close(self):
        self._client.close()
