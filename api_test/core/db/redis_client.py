"""Redis 连接管理。"""
import redis


class RedisPool:
    """Redis 连接管理。"""

    def __init__(self, config: dict):
        cfg = config.get("redis", {})
        self._args = {
            "host": cfg.get("host", "localhost"),
            "port": cfg.get("port", 6379),
            "db": cfg.get("db", 0),
            "password": cfg.get("password", "") or None,
            "decode_responses": True,
        }

    def client(self) -> redis.Redis:
        return redis.Redis(**self._args)
