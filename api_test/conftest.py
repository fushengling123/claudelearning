"""全局 fixture。"""
import pytest
from pathlib import Path
from core.config.loader import load_config
from core.auth.token_manager import TokenManager

CONFIG_DIR = Path(__file__).parent / "config"


def pytest_addoption(parser):
    parser.addoption("--env", action="store", default="test", help="环境: dev/test/staging/prod")


def pytest_configure(config):
    """pytest 启动时打印运行环境信息。"""
    env = config.getoption("--env")
    cfg = load_config(CONFIG_DIR, env)
    print(f"\n{'#'*60}")
    print(f"#  API 自动化测试框架")
    print(f"#  环境     : {env}")
    print(f"#  后端地址 : {cfg['backend'].get('base_url', 'N/A')}")
    print(f"#  MySQL    : {cfg.get('mysql', {}).get('host', 'N/A')}:{cfg.get('mysql', {}).get('port', 'N/A')}")
    print(f"#  Redis    : {cfg.get('redis', {}).get('host', 'N/A')}:{cfg.get('redis', {}).get('port', 'N/A')}")
    print(f"#  角色数   : {len(cfg.get('accounts', {}))}")
    print(f"{'#'*60}\n")


@pytest.fixture(scope="session")
def config(request):
    env = request.config.getoption("--env")
    return load_config(CONFIG_DIR, env)


@pytest.fixture(scope="session")
def token_pool(config):
    manager = TokenManager(config)
    return manager


from core.client.http_client import HttpClient


@pytest.fixture
def client(token_pool, config):
    """客户端工厂 fixture — client(role='admin') 一行切换角色。"""
    _clients: dict[str, HttpClient] = {}

    def _make(role: str = "user_normal") -> HttpClient:
        if role in _clients:
            return _clients[role]
        token = ""
        if role is not None:
            token = token_pool.get_token(role)
        c = HttpClient(
            base_url=config["backend"]["base_url"],
            token_manager=token_pool,
            role=role,
            token=token,
        )
        _clients[role] = c
        return c

    yield _make

    for c in _clients.values():
        c.close()


from core.db.mysql import MySQLPool
from core.db.redis_client import RedisPool


@pytest.fixture(scope="session")
def mysql_pool(config):
    return MySQLPool(config)


@pytest.fixture
def mysql_session(mysql_pool):
    """function 级，自动回滚 — 适合用例中做断言查询。"""
    conn = mysql_pool.connection()
    yield conn
    conn.rollback()
    conn.close()


@pytest.fixture
def mysql_runner(mysql_pool):
    """function 级，不自动回滚 — 适合数据准备/清理。"""
    conn = mysql_pool.connection()
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def redis_client(config):
    pool = RedisPool(config)
    return pool.client()
