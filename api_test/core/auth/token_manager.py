"""Token 管理器。"""
import httpx


class TokenManager:
    def __init__(self, config: dict):
        self._config = config
        self._cache: dict[str, str] = {}

    def get_token(self, role: str = "user_normal") -> str:
        if role in self._cache:
            return self._cache[role]

        accounts = self._config.get("accounts", {})
        if role not in accounts:
            raise ValueError(
                f"角色 '{role}' 未在配置中定义。可用角色: {list(accounts.keys())}"
            )

        user_id = accounts[role]["userId"]
        backend = self._config["backend"]
        url = f"{backend['base_url']}{backend['test_login_path']}"

        resp = httpx.post(url, params={"userId": user_id})
        resp.raise_for_status()
        data = resp.json()

        if data.get("code") != 0:
            raise RuntimeError(f"获取 token 失败: {data.get('msg')}")

        token = data["data"]["token"]
        self._cache[role] = token
        return token

    def invalidate(self, role: str):
        self._cache.pop(role, None)
