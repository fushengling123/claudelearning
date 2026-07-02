"""MySQL 连接管理。"""
import pymysql
import pymysql.cursors


class MySQLPool:
    """MySQL 连接管理。"""

    def __init__(self, config: dict):
        cfg = config.get("mysql", {})
        self._conn_args = {
            "host": cfg.get("host", "localhost"),
            "port": cfg.get("port", 3306),
            "user": cfg.get("user", "root"),
            "password": cfg.get("password", ""),
            "database": cfg.get("database", ""),
            "charset": "utf8mb4",
            "cursorclass": pymysql.cursors.DictCursor,
            "autocommit": False,
        }

    def connection(self):
        return pymysql.connect(**self._conn_args)

    def execute(self, sql: str, params: dict = None):
        conn = self.connection()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, params or {})
                return cur.fetchall()
        finally:
            conn.close()
