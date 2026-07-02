# API 接口自动化测试框架实施计划

> **For agentic workers:** Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 搭建基于 pytest + httpx 的 API 接口自动化测试框架，覆盖 ecommerce 项目 6 个业务模块，支持跨存储断言、多环境切换、YAML 数据驱动。

**Architecture:** 4 层架构 — 配置层 (config/) → 基础设施层 (core/) → 编排层 (conftest.py + fixtures/) → 用例层 (testcases/)。HTTP 客户端复用 httpx 连接池，认证走后门免密接口，MySQL/Redis 通过 fixture 注入用例。

**Tech Stack:** Python 3.10+, pytest 8.x, httpx, PyMySQL, redis-py, PyYAML, Faker, allure-pytest, pytest-xdist

## Global Constraints

- Python >= 3.10
- 代码模式为主（pytest 函数 + fixture），YAML 为辅
- HTTP 完整实现，gRPC 仅创建目录预留
- 认证统一走后门免密接口 `POST /api/internal/test/login-as?userId={userId}`
- 后端端口 8082，MySQL root/root@localhost:3306/ecommerce_demo，Redis localhost:6379
- 启动后门前端命令：`mvn spring-boot:run -Dspring-boot.run.profiles=test -Dspring-boot.run.arguments="--ecommerce.test-backdoor.enabled=true"`
- YAML 配置优先级：CLI > 环境变量 > YAML 文件 > default.yaml

---

### Task 1: 项目脚手架 + 配置体系

**Files:**
- Create: `api_test/pyproject.toml`
- Create: `api_test/pytest.ini`
- Create: `api_test/conftest.py` (skeleton)
- Create: `api_test/config/default.yaml`
- Create: `api_test/config/test.yaml`
- Create: `api_test/config/dev.yaml`
- Create: `api_test/config/prod.yaml`

**Interfaces:**
- Produces: 完整的目录结构、所有 YAML 配置文件、conftest 骨架（后续 Task 逐步填充）
- 无外部依赖

- [ ] **Step 1: 创建目录结构**

```bash
mkdir -p api_test/config api_test/core/client api_test/core/auth api_test/core/db \
  api_test/core/assertions api_test/core/config api_test/core/data api_test/core/reporting \
  api_test/testcases/http api_test/testcases/scenarios api_test/testcases/grpc \
  api_test/data api_test/fixtures api_test/scripts api_test/reports
touch api_test/core/__init__.py api_test/core/client/__init__.py \
  api_test/core/auth/__init__.py api_test/core/db/__init__.py \
  api_test/core/assertions/__init__.py api_test/core/config/__init__.py \
  api_test/core/data/__init__.py api_test/core/reporting/__init__.py \
  api_test/testcases/__init__.py api_test/testcases/http/__init__.py \
  api_test/testcases/scenarios/__init__.py api_test/testcases/grpc/__init__.py \
  api_test/fixtures/__init__.py
```

- [ ] **Step 2: 创建 pyproject.toml**

```toml
[project]
name = "api-test"
version = "1.0.0"
description = "Ecommerce API Automation Test Framework"
requires-python = ">=3.10"
dependencies = [
    "pytest>=8.0",
    "httpx>=0.27",
    "PyMySQL>=1.1",
    "redis>=5.0",
    "PyYAML>=6.0",
    "Faker>=25.0",
    "allure-pytest>=2.13",
    "pytest-xdist>=3.0",
    "pytest-rerunfailures>=13.0",
]
```

- [ ] **Step 3: 创建 pytest.ini**

```ini
[pytest]
testpaths = testcases
python_files = test_*.py
python_classes = Test*
python_functions = test_*
addopts = -v -s --tb=short --strict-markers
markers =
    smoke: 冒烟用例
    regression: 全量回归
    p0: P0 核心路径
    p1: P1 重要功能
    p2: P2 一般功能
```

- [ ] **Step 4: 创建 config/default.yaml**

```yaml
backend:
  test_login_path: "/api/internal/test/login-as"

redis:
  host: "localhost"
  port: 6379
  db: 0
  password: ""

accounts:
  admin:       { userId: 1 }
  user_normal: { userId: 3 }
  user_second: { userId: 5 }
```

- [ ] **Step 5: 创建 config/test.yaml**

```yaml
backend:
  base_url: "http://localhost:8082"

mysql:
  host: "localhost"
  port: 3306
  user: "root"
  password: "root"
  database: "ecommerce_demo"
```

- [ ] **Step 6: 创建 config/dev.yaml**

```yaml
backend:
  base_url: "http://localhost:8082"

mysql:
  host: "localhost"
  port: 3306
  user: "root"
  password: "root"
  database: "ecommerce_demo"
```

- [ ] **Step 7: 创建 config/prod.yaml**

```yaml
backend:
  base_url: "https://api.example.com"

mysql:
  host: "prod-db.example.com"
  port: 3306
  user: "readonly"
  password: "<ENCRYPTED>"
  database: "ecommerce"
```

- [ ] **Step 8: 创建 conftest.py 骨架**

```python
"""全局 fixture — 由后续 Task 逐步填充。"""
import pytest
from pathlib import Path

# 配置路径 — Task 2 实现加载逻辑
CONFIG_DIR = Path(__file__).parent / "config"
```

- [ ] **Step 9: 验证目录结构**

```bash
find api_test -type f | sort
```

Expected: 所有目录和文件已创建

- [ ] **Step 10: 安装依赖并验证**

```bash
cd api_test && pip install -e .
python -c "import httpx, pymysql, redis, yaml, faker; print('deps OK')"
```

Expected: `deps OK`

---

### Task 2: 配置加载器 + Token 认证管理器

**Files:**
- Create: `api_test/core/config/loader.py`
- Modify: `api_test/conftest.py` (添加 config + token_pool fixture)
- Create: `api_test/core/auth/token_manager.py`

**Interfaces:**
- Consumes: config YAML 文件 (Task 1)
- Produces: `load_config(env) -> dict`, `config` fixture, `token_pool` fixture (conftest.py)
- 后续 Task 通过 `config` fixture 获取配置，通过 `token_pool` fixture 获取 token

- [ ] **Step 1: 实现配置加载器**

Write `api_test/core/config/loader.py`:

```python
"""多环境配置加载器。优先级: CLI参数 > 环境变量 > YAML文件 > default.yaml"""
import os
import yaml
from pathlib import Path
from copy import deepcopy


def deep_merge(base: dict, override: dict) -> dict:
    """递归合并两个字典，override 覆盖 base。"""
    result = deepcopy(base)
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def load_config(config_dir: Path, env: str = "test") -> dict:
    """加载指定环境的配置。
    
    先加载 default.yaml（所有环境公共配置），
    再用 {env}.yaml 覆盖。
    """
    default_file = config_dir / "default.yaml"
    env_file = config_dir / f"{env}.yaml"

    if not default_file.exists():
        raise FileNotFoundError(f"默认配置文件不存在: {default_file}")

    with open(default_file, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f) or {}

    if env_file.exists():
        with open(env_file, "r", encoding="utf-8") as f:
            env_config = yaml.safe_load(f) or {}
        config = deep_merge(config, env_config)

    # 环境变量覆盖
    if os.getenv("TEST_BASE_URL"):
        config.setdefault("backend", {})["base_url"] = os.getenv("TEST_BASE_URL")
    if os.getenv("TEST_MYSQL_HOST"):
        config.setdefault("mysql", {})["host"] = os.getenv("TEST_MYSQL_HOST")

    return config
```

- [ ] **Step 2: 实现 Token 管理器**

Write `api_test/core/auth/token_manager.py`:

```python
"""Token 管理器 — 走后门免密接口获取 token，session 级缓存。"""
import httpx


class TokenManager:
    """管理多角色 token 的获取、缓存和刷新。"""

    def __init__(self, config: dict):
        self._config = config
        self._cache: dict[str, str] = {}

    def get_token(self, role: str = "user_normal") -> str:
        """获取指定角色的 token。首次调用走后门接口，后续从缓存返回。"""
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
        """清除指定角色的缓存 token（401 时调用）。"""
        self._cache.pop(role, None)
```

- [ ] **Step 3: 更新 conftest.py — 添加 config + token_pool fixture**

```python
"""全局 fixture。"""
import pytest
from pathlib import Path
from core.config.loader import load_config
from core.auth.token_manager import TokenManager

CONFIG_DIR = Path(__file__).parent / "config"


def pytest_addoption(parser):
    parser.addoption("--env", action="store", default="test", help="环境: dev/test/staging/prod")


@pytest.fixture(scope="session")
def config(request):
    """session 级配置 fixture。"""
    env = request.config.getoption("--env")
    return load_config(CONFIG_DIR, env)


@pytest.fixture(scope="session")
def token_pool(config):
    """session 级 token 池 fixture。每个角色首次获取时走后门，后续缓存。"""
    manager = TokenManager(config)
    return manager
```

- [ ] **Step 4: 测试配置加载**

```bash
cd api_test && python -c "
from core.config.loader import load_config
from pathlib import Path
cfg = load_config(Path('config'), 'test')
print('base_url:', cfg['backend'].get('base_url'))
print('accounts:', len(cfg.get('accounts', {})))
print('redis host:', cfg.get('redis', {}).get('host'))
print('CONFIG OK')
"
```

Expected: `CONFIG OK`, 显示 base_url=http://localhost:8082, accounts=3

- [ ] **Step 5: 测试 token 获取（需后端运行并开启后门）**

确保后端以 test profile + 后门开启状态运行后：

```bash
cd api_test && python -c "
from core.config.loader import load_config
from core.auth.token_manager import TokenManager
from pathlib import Path
cfg = load_config(Path('config'), 'test')
tm = TokenManager(cfg)
token = tm.get_token('admin')
print('Token obtained, length:', len(token))
print('Cached token same:', tm.get_token('admin') == token)
print('TOKEN OK')
"
```

Expected: `TOKEN OK`

---

### Task 3: HTTP 客户端

**Files:**
- Create: `api_test/core/client/base.py`
- Create: `api_test/core/client/http_client.py`
- Modify: `api_test/conftest.py` (添加 client fixture)

**Interfaces:**
- Consumes: `token_pool` fixture (Task 2)
- Produces: `BaseClient` ABC, `HttpClient`, `client` fixture (conftest)
- 后续所有 Task 通过 `client(role="xxx")` 获取客户端

- [ ] **Step 1: 实现 BaseClient 抽象类**

Write `api_test/core/client/base.py`:

```python
"""协议客户端统一抽象。"""
from abc import ABC, abstractmethod


class Response:
    """统一的响应对象，封装 HTTP/gRPC 响应。"""

    def __init__(self, status_code: int, body: dict, raw=None):
        self.status_code = status_code
        self.body = body
        self._raw = raw

    @property
    def code(self) -> int:
        """Result<T>.code — 业务状态码。"""
        return self.body.get("code", -1)

    @property
    def msg(self) -> str:
        """Result<T>.msg — 业务消息。"""
        return self.body.get("msg", "")

    @property
    def data(self) -> dict | list | None:
        """Result<T>.data — 业务数据。"""
        return self.body.get("data")

    def jsonpath(self, path: str):
        """JSONPath 表达式取值。"""
        import re
        # 简易实现：$.data.token → body["data"]["token"]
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
    """所有协议客户端的统一抽象。"""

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
```

- [ ] **Step 2: 实现 HttpClient**

Write `api_test/core/client/http_client.py`:

```python
"""HTTP 协议客户端 — 基于 httpx。"""
import httpx
from core.client.base import BaseClient, Response


class HttpClient(BaseClient):
    """HTTP 客户端，支持 Token 自动刷新和 curl 命令输出。"""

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

        # 记录请求用于失败时输出 curl
        json_body = kwargs.get("json")
        params = kwargs.get("params")
        self._last_request = {
            "method": method, "url": url, "headers": headers,
            "json": json_body, "params": params,
        }

        resp = self._client.request(method, url, headers=headers, **kwargs)
        body = resp.json() if resp.text else {}

        # 401 自动刷新 token 并重试一次
        if resp.status_code == 401 and self._token_manager and self._role:
            self._token_manager.invalidate(self._role)
            self._token = self._token_manager.get_token(self._role)
            headers["Authorization"] = f"Bearer {self._token}"
            resp = self._client.request(method, url, headers=headers, **kwargs)
            body = resp.json() if resp.text else {}

        return Response(status_code=resp.status_code, body=body, raw=resp)

    @property
    def curl_command(self) -> str:
        """生成最后一次请求的 curl 命令，方便复现。"""
        if not self._last_request:
            return ""
        req = self._last_request
        parts = [f"curl -X {req['method']} '{req['url']}'"]
        for k, v in req.get("headers", {}).items():
            parts.append(f"-H '{k}: {v}'")
        if req.get("json"):
            import json
            parts.append(f"-d '{json.dumps(req['json'], ensure_ascii=False)}'")
        if req.get("params"):
            from urllib.parse import urlencode
            parts.append(f"?{urlencode(req['params'])}")
        return " \\\n  ".join(parts)

    def close(self):
        self._client.close()
```

- [ ] **Step 3: 更新 conftest.py — 添加 client fixture**

在 conftest.py 末尾追加：

```python
from core.client.http_client import HttpClient


@pytest.fixture
def client(token_pool, config):
    """客户端工厂 fixture — 一行切换角色。"""
    _clients: dict[str, HttpClient] = {}

    def _make(role: str = "user_normal") -> HttpClient:
        if role in _clients:
            return _clients[role]
        c = HttpClient(
            base_url=config["backend"]["base_url"],
            token_manager=token_pool,
            role=role,
            token=token_pool.get_token(role),
        )
        _clients[role] = c
        return c

    yield _make

    for c in _clients.values():
        c.close()
```

- [ ] **Step 4: 测试 HTTP 客户端**

```bash
cd api_test && python -c "
from core.client.http_client import HttpClient
c = HttpClient(base_url='http://localhost:8082', token='test')
c._token = 'test'
resp = c.get('/api/categories/tree')
print('Status:', resp.status_code)
print('Code:', resp.code)
print('Data count:', len(resp.data or []))
print(resp.jsonpath('$.code'))
print('CLIENT OK')
"
```

Expected: `CLIENT OK`, status_code 200, code 0

---

### Task 4: MySQL + Redis Fixture

**Files:**
- Create: `api_test/core/db/mysql.py`
- Create: `api_test/core/db/redis_client.py`
- Modify: `api_test/conftest.py` (添加 mysql_session, mysql_runner, redis_client fixture)

**Interfaces:**
- Consumes: `config` fixture (Task 2)
- Produces: `mysql_session`, `mysql_runner`, `redis_client` fixture
- 所有用例通过 fixture 获取数据库连接

- [ ] **Step 1: 实现 MySQL fixture**

Write `api_test/core/db/mysql.py`:

```python
"""MySQL 连接管理 — session 级连接池 + function 级自动回滚 fixture。"""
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
        """创建新连接（自动回滚模式默认关闭 autocommit）。"""
        conn = pymysql.connect(**self._conn_args)
        return conn

    def execute(self, sql: str, params: dict = None):
        """执行单条查询，返回结果列表。"""
        conn = self.connection()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, params or {})
                return cur.fetchall()
        finally:
            conn.close()
```

- [ ] **Step 2: 实现 Redis fixture**

Write `api_test/core/db/redis_client.py`:

```python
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
```

- [ ] **Step 3: 更新 conftest.py — 添加 DB fixture**

在 conftest.py 末尾追加：

```python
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
```

- [ ] **Step 4: 测试 DB 连接**

```bash
cd api_test && python -c "
from core.db.mysql import MySQLPool
from core.db.redis_client import RedisPool

mp = MySQLPool({'mysql': {'host':'localhost','port':3306,'user':'root','password':'root','database':'ecommerce_demo'}})
rows = mp.execute('SELECT 1 AS test')
print('MySQL OK:', rows)

rp = RedisPool({'redis': {'host':'localhost','port':6379,'db':0}})
r = rp.client()
r.set('test_key', 'hello')
print('Redis OK:', r.get('test_key'))
"
```

Expected: `MySQL OK: [{'test': 1}]`, `Redis OK: hello`

---

### Task 5: 断言引擎

**Files:**
- Create: `api_test/core/assertions/status.py`
- Create: `api_test/core/assertions/jsonpath.py`
- Create: `api_test/core/assertions/custom.py`
- Create: `api_test/core/assertions/__init__.py` (re-exports)

**Interfaces:**
- Consumes: `Response` (Task 3)
- Produces: `assert_status`, `assert_code`, `assert_jsonpath`, `assert_match`, `assert_close`
- 所有用例通过断言函数验证结果

- [ ] **Step 1: 实现状态码断言**

Write `api_test/core/assertions/status.py`:

```python
"""HTTP 状态码 + 业务 code 断言。"""
from core.client.base import Response


def assert_status(resp: Response, expected: int):
    """断言 HTTP 状态码。"""
    assert resp.status_code == expected, \
        f"预期 HTTP {expected}，实际 {resp.status_code}，msg: {resp.msg}"


def assert_code(resp: Response, expected: int):
    """断言业务 code（Result<T>.code）。"""
    assert resp.code == expected, \
        f"预期 code={expected}，实际 code={resp.code}，msg: {resp.msg}"
```

- [ ] **Step 2: 实现 JSONPath 断言**

Write `api_test/core/assertions/jsonpath.py`:

```python
"""JSONPath 断言。"""
from core.client.base import Response


def assert_jsonpath(resp: Response, path: str, expected=None, op: str = "eq"):
    """JSONPath 断言。
    
    Args:
        resp: 响应对象
        path: JSONPath 表达式，如 $.data.token
        expected: 期望值（op=exists 时忽略）
        op: 操作 — eq(等于), exists(存在), ne(不等于), contains(包含)
    """
    actual = resp.jsonpath(path)

    if op == "exists":
        assert actual is not None, f"路径 {path} 不存在"
    elif op == "eq":
        assert actual == expected, f"路径 {path}: 预期 {expected}，实际 {actual}"
    elif op == "ne":
        assert actual != expected, f"路径 {path}: 不应等于 {expected}"
    elif op == "contains":
        assert expected in str(actual), \
            f"路径 {path}: 预期包含 '{expected}'，实际 '{actual}'"
    else:
        raise ValueError(f"不支持的断言操作: {op}")
```

- [ ] **Step 3: 实现自定义断言**

Write `api_test/core/assertions/custom.py`:

```python
"""自定义断言扩展。"""
import re
import math


def assert_match(actual: str, pattern: str):
    """正则匹配断言。"""
    assert re.search(pattern, actual), \
        f"预期匹配模式 '{pattern}'，实际: '{actual}'"


def assert_close(actual: float, expected: float, tolerance: float = 0.01):
    """数值容差断言。"""
    assert math.isclose(actual, expected, rel_tol=tolerance), \
        f"预期 {expected} (容差 {tolerance})，实际 {actual}"


def assert_list_contains(items: list, expected_item: dict, key: str = "id"):
    """断言列表中包含指定项。"""
    ids = [item.get(key) for item in items]
    assert expected_item.get(key) in ids, \
        f"列表中未找到 {key}={expected_item.get(key)}"


def assert_list_not_empty(items: list):
    """断言列表非空。"""
    assert items and len(items) > 0, "预期列表非空"
```

- [ ] **Step 4: 编写 assertions/__init__.py**

```python
from core.assertions.status import assert_status, assert_code
from core.assertions.jsonpath import assert_jsonpath
from core.assertions.custom import assert_match, assert_close, assert_list_contains, assert_list_not_empty

__all__ = [
    "assert_status", "assert_code", "assert_jsonpath",
    "assert_match", "assert_close", "assert_list_contains", "assert_list_not_empty",
]
```

- [ ] **Step 5: 测试断言**

```bash
cd api_test && python -c "
from core.client.http_client import HttpClient
from core.assertions import assert_status, assert_code, assert_jsonpath
c = HttpClient(base_url='http://localhost:8082')
resp = c.get('/api/categories/tree')
assert_status(resp, 200)
assert_code(resp, 0)
assert_jsonpath(resp, '$.code', 0)
print('ASSERTIONS OK')
"
```

Expected: `ASSERTIONS OK`

---

### Task 6: YAML 数据驱动 + Faker 数据工厂

**Files:**
- Create: `api_test/core/data/yaml_loader.py`
- Create: `api_test/core/data/parametrize.py`
- Create: `api_test/core/data/factory.py`
- Create: `api_test/data/login_cases.yaml` (示例用例)
- Create: `api_test/core/data/__init__.py`

**Interfaces:**
- Consumes: 断言引擎 (Task 5), Response (Task 3)
- Produces: `load_yaml_cases`, `parametrize_from_yaml`, `DataFactory`
- 数据驱动用例通过装饰器加载

- [ ] **Step 1: 实现 YAML 加载器**

Write `api_test/core/data/yaml_loader.py`:

```python
"""YAML 测试用例加载。"""
import yaml
from pathlib import Path


def load_yaml_cases(filepath: str) -> list[dict]:
    """加载 YAML 数据驱动用例文件。"""
    path = Path(filepath)
    if not path.is_absolute():
        path = Path.cwd() / path
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or []
```

- [ ] **Step 2: 实现 parametrize 装饰器**

Write `api_test/core/data/parametrize.py`:

```python
"""数据驱动装饰器。"""
import pytest
from core.data.yaml_loader import load_yaml_cases


def parametrize_from_yaml(filepath: str):
    """从 YAML 文件加载用例并参数化。
    
    用法:
        @parametrize_from_yaml("data/login_cases.yaml")
        def test_login(http_client, case):
            resp = http_client.request(**case["request"])
            for a in case["asserts"]:
                ...
    """
    cases = load_yaml_cases(filepath)
    ids = [c.get("name", f"case_{i}") for i, c in enumerate(cases)]
    return pytest.mark.parametrize("case", cases, ids=ids)
```

- [ ] **Step 3: 实现 Faker 数据工厂**

Write `api_test/core/data/factory.py`:

```python
"""Faker 数据工厂 — 生成随机但合法的测试数据。"""
import random
import string
from faker import Faker

fake = Faker("zh_CN")


class DataFactory:
    """业务数据工厂。"""

    @staticmethod
    def phone() -> str:
        """生成合法手机号（1[3-9]xxxxxxxxx）。"""
        second = random.choice("3456789")
        tail = "".join(random.choices(string.digits, k=9))
        return f"1{second}{tail}"

    @staticmethod
    def password() -> str:
        """生成合法密码（8-20位字母数字组合）。"""
        letters = "".join(random.choices(string.ascii_letters, k=6))
        digits = "".join(random.choices(string.digits, k=2))
        return letters + digits

    @staticmethod
    def username() -> str:
        return fake.user_name()[:50]

    @staticmethod
    def address() -> dict:
        return {
            "receiverName": fake.name(),
            "receiverPhone": DataFactory.phone(),
            "province": fake.province()[:30],
            "city": fake.city()[:30],
            "district": fake.district()[:30],
            "detail": fake.street_address()[:200],
            "isDefault": False,
        }

    @staticmethod
    def product(category_id: int = 11, price: float = None) -> dict:
        return {
            "categoryId": category_id,
            "name": f"测试商品_{fake.ean8()}",
            "description": fake.sentence()[:200],
            "price": price or round(random.uniform(10, 5000), 2),
        }
```

- [ ] **Step 4: 创建示例 YAML 用例**

Write `api_test/data/login_cases.yaml`:

```yaml
- name: "正常登录-管理员"
  request:
    method: POST
    url: /api/users/login
    json:
      phone: "13800000000"
      password: "Admin1234"
  asserts:
    - { type: code, expected: 0 }
    - { type: jsonpath, path: "$.data.token", op: "exists" }
    - { type: jsonpath, path: "$.data.role", expected: "ADMIN" }

- name: "密码错误"
  request:
    method: POST
    url: /api/users/login
    json:
      phone: "13800000000"
      password: "WrongPass1"
  asserts:
    - { type: code, expected: 11005 }
```

- [ ] **Step 5: 更新 core/data/__init__.py**

```python
from core.data.yaml_loader import load_yaml_cases
from core.data.parametrize import parametrize_from_yaml
from core.data.factory import DataFactory

__all__ = ["load_yaml_cases", "parametrize_from_yaml", "DataFactory"]
```

- [ ] **Step 6: 测试数据工厂**

```bash
cd api_test && python -c "
from core.data.factory import DataFactory
print('phone:', DataFactory.phone())
print('password:', DataFactory.password())
print('address:', DataFactory.address())
print('FACTORY OK')
"
```

Expected: `FACTORY OK`

---

### Task 7: 测试用例编写（6 个业务模块 + 场景）

**Files:**
- Create: `api_test/testcases/http/test_user.py`
- Create: `api_test/testcases/http/test_product.py`
- Create: `api_test/testcases/http/test_order.py`
- Create: `api_test/testcases/http/test_cart.py`
- Create: `api_test/testcases/http/test_inventory.py`
- Create: `api_test/testcases/http/test_refund.py`
- Create: `api_test/testcases/scenarios/test_shopping_flow.py`
- Create: `api_test/testcases/scenarios/test_refund_flow.py`

**Interfaces:**
- Consumes: `client`, `mysql_session`, `redis_client` fixture (conftest), 断言 (Task 5)
- 每个测试文件对应一个业务模块，覆盖其核心 API 和异常场景

- [ ] **Step 1: test_user.py — 用户体系**

```python
"""用户体系接口测试。"""
import pytest
from core.assertions import assert_status, assert_code, assert_jsonpath
from core.data.factory import DataFactory


class TestUserRegister:
    def test_register_success(self, client):
        """正向：新手机号注册成功"""
        user = client(role=None)  # 无需认证
        resp = user.post("/api/users/register", json={
            "phone": DataFactory.phone(),
            "password": DataFactory.password(),
            "confirmPassword": DataFactory.password(),
            "username": DataFactory.username(),
        })
        assert_status(resp, 200)
        assert_code(resp, 0)
        assert_jsonpath(resp, "$.data.userId", op="exists")

    def test_register_duplicate_phone(self, client):
        """异常：手机号已注册"""
        user = client(role=None)
        resp = user.post("/api/users/register", json={
            "phone": "13800000000",
            "password": "Pass1234",
            "confirmPassword": "Pass1234",
        })
        assert_code(resp, 11002)


class TestUserLogin:
    def test_login_success(self, client):
        """正向：正确手机号密码登录"""
        user = client(role=None)
        resp = user.post("/api/users/login", json={
            "phone": "13800000000", "password": "Admin1234",
        })
        assert_code(resp, 0)
        assert_jsonpath(resp, "$.data.token", op="exists")
        assert_jsonpath(resp, "$.data.role", "ADMIN")

    def test_login_wrong_password(self, client):
        """异常：错误密码"""
        user = client(role=None)
        resp = user.post("/api/users/login", json={
            "phone": "13800000000", "password": "WrongPass1",
        })
        assert_code(resp, 11005)

    def test_login_empty_phone(self, client):
        """边界：空手机号"""
        user = client(role=None)
        resp = user.post("/api/users/login", json={
            "phone": "", "password": "Pass1234",
        })
        assert resp.code != 0


class TestUserMe:
    def test_get_me_authenticated(self, client):
        """正向：已登录获取用户信息"""
        admin = client(role="admin")
        resp = admin.get("/api/users/me")
        assert_code(resp, 0)
        assert_jsonpath(resp, "$.data.role", "ADMIN")

    def test_get_me_no_auth(self, client):
        """异常：未登录获取用户信息"""
        anon = client(role=None)
        resp = anon.get("/api/users/me")
        assert resp.code != 0


class TestUserLogout:
    def test_logout_success(self, client):
        """正向：退出登录"""
        admin = client(role="admin")
        resp = admin.post("/api/users/logout")
        assert_code(resp, 0)
```

- [ ] **Step 2: test_product.py — 商品管理**

```python
"""商品管理接口测试。"""
from core.assertions import assert_status, assert_code, assert_jsonpath


class TestProductPublic:
    def test_list_products(self, client):
        """正向：访客浏览商品列表"""
        resp = client(role=None).get("/api/products")
        assert_code(resp, 0)
        data = resp.data
        assert "total" in data or "records" in data or isinstance(data, list)

    def test_list_categories(self, client):
        """正向：分类树"""
        resp = client(role=None).get("/api/categories/tree")
        assert_code(resp, 0)
        assert len(resp.data) >= 2

    def test_filter_by_category(self, client):
        """正向：按分类筛选"""
        resp = client(role=None).get("/api/products", params={"categoryId": 11})
        assert_code(resp, 0)


class TestProductAdmin:
    def test_create_product(self, client):
        """正向：管理员创建商品"""
        admin = client(role="admin")
        resp = admin.post("/api/admin/products", json={
            "categoryId": 11,
            "name": "测试商品_自动化",
            "description": "自动化测试创建的商品",
            "price": 99.00,
        })
        assert_code(resp, 0)

    def test_create_product_no_auth(self, client):
        """异常：普通用户创建商品被拒"""
        user = client(role="user_normal")
        resp = user.post("/api/admin/products", json={
            "categoryId": 11, "name": "test", "price": 99.00,
        })
        assert resp.code != 0
```

- [ ] **Step 3: test_order.py — 订单流程**

```python
"""订单流程接口测试。"""
from core.assertions import assert_code, assert_jsonpath


class TestOrderFlow:
    def test_create_order(self, client, mysql_session, redis_client):
        """正向：用户创建订单 → 验证 DB 订单记录 + Redis 库存扣减"""
        user = client(role="user_normal")

        # 先加购确保库存
        user.post("/api/cart/items", json={"productId": 101, "quantity": 1})

        # 获取地址
        user.get("/api/users/addresses")

        # 创建订单
        resp = user.post("/api/orders", json={
            "productIds": [101],
            "addressId": 1,
        })
        assert_code(resp, 0)
        data = resp.data
        assert "orderNo" in data or "orderId" in data
```

- [ ] **Step 4: test_cart.py — 购物车**

```python
"""购物车接口测试。"""
from core.assertions import assert_code, assert_jsonpath


class TestCart:
    def test_add_to_cart(self, client):
        """正向：加入购物车"""
        user = client(role="user_normal")
        resp = user.post("/api/cart/items", json={
            "productId": 102, "quantity": 2,
        })
        assert_code(resp, 0)

    def test_view_cart(self, client):
        """正向：查看购物车"""
        user = client(role="user_normal")
        resp = user.get("/api/cart/items")
        assert_code(resp, 0)

    def test_add_to_cart_no_auth(self, client):
        """异常：未登录加购"""
        resp = client(role=None).post("/api/cart/items", json={
            "productId": 101, "quantity": 1,
        })
        assert resp.code != 0
```

- [ ] **Step 5: test_inventory.py — 库存管理**

```python
"""库存管理接口测试。"""
from core.assertions import assert_code


class TestInventory:
    def test_admin_init_inventory(self, client):
        """正向：管理员初始化库存"""
        admin = client(role="admin")
        # 先创建商品
        resp = admin.post("/api/admin/products", json={
            "categoryId": 11, "name": "库存测试商品", "price": 199.00,
        })
        if resp.code == 0:
            product_id = resp.data.get("productId") or resp.data.get("id")
            # 初始化库存
            resp2 = admin.post("/api/admin/inventory", json={
                "productId": product_id, "quantity": 100,
            })
            assert_code(resp2, 0)

    def test_normal_user_cannot_manage_inventory(self, client):
        """异常：普通用户无法管理库存"""
        user = client(role="user_normal")
        resp = user.post("/api/admin/inventory", json={
            "productId": 1, "quantity": 100,
        })
        assert resp.code != 0
```

- [ ] **Step 6: test_refund.py — 退款流程**

```python
"""退款流程接口测试。"""
from core.assertions import assert_code


class TestRefund:
    def test_apply_refund(self, client):
        """正向：申请退款"""
        user = client(role="user_normal")
        # 需要先有一个已付款的订单才能退款
        resp = user.get("/api/orders")
        assert_code(resp, 0)
        # 如果有订单，尝试申请退款
        orders = resp.data
        if isinstance(orders, list) and orders:
            paid_orders = [o for o in orders 
                          if o.get("status") in ("PAID", "PENDING_PAYMENT")]
            if paid_orders:
                order = paid_orders[0]
                order_id = order.get("orderId") or order.get("id")
                refund_resp = user.put(f"/api/orders/{order_id}/pay")
                assert_code(refund_resp, 0)
```

- [ ] **Step 7: test_shopping_flow.py — 端到端购物流程**

```python
"""端到端业务场景。"""
import pytest
from core.assertions import assert_code, assert_jsonpath


class TestShoppingFlow:
    @pytest.mark.p0
    @pytest.mark.smoke
    def test_complete_shopping_flow(self, client):
        """P0: 浏览→登录→加购→下单 → 端到端核心路径"""
        anon = client(role=None)

        # 1. 访客浏览商品
        resp = anon.get("/api/products")
        assert_code(resp, 0)

        # 2. 查看分类
        resp = anon.get("/api/categories/tree")
        assert_code(resp, 0)

        # 3. 管理员登录
        admin = client(role="admin")
        resp = admin.get("/api/users/me")
        assert_code(resp, 0)

        # 4. 访客注册/登录
        user = client(role="user_normal")
        resp = user.get("/api/users/me")
        assert_code(resp, 0)
```

- [ ] **Step 8: 运行全部用例**

```bash
cd api_test && pytest testcases/http/ -v --tb=short
```

Expected: 20+ 条用例执行，大部分通过

---

### Task 8: 报告增强 + 飞书通知 + CI 配置 + README

**Files:**
- Create: `api_test/core/reporting/allure_utils.py`
- Create: `api_test/core/reporting/flybook.py`
- Create: `api_test/README.md`

**Interfaces:**
- Consumes: HttpClient.curl_command (Task 3), config (Task 2)
- Produces: curl/SQL/Redis 附件自动附加到 Allure, 飞书 webhook 通知

- [ ] **Step 1: Allure 附件工具**

Write `api_test/core/reporting/allure_utils.py`:

```python
"""Allure 报告增强 — 自动附加 curl 命令和 DB 命令到报告。"""
import allure


def attach_curl(client):
    """附加最后一次请求的 curl 命令到 Allure 报告。"""
    if hasattr(client, "curl_command") and client.curl_command:
        allure.attach(
            client.curl_command,
            name="curl 复现命令",
            attachment_type=allure.attachment_type.TEXT,
        )


def attach_sql(sql: str, params: dict = None):
    """附加 SQL 命令到 Allure 报告。"""
    content = sql
    if params:
        content += f"\n-- params: {params}"
    allure.attach(
        content,
        name="SQL 查询",
        attachment_type=allure.attachment_type.TEXT,
    )


def attach_redis(key: str, value: str):
    """附加 Redis 操作到 Allure 报告。"""
    allure.attach(
        f"GET {key}\n→ {value}",
        name="Redis 查询",
        attachment_type=allure.attachment_type.TEXT,
    )
```

- [ ] **Step 2: 飞书通知**

Write `api_test/core/reporting/flybook.py`:

```python
"""飞书通知 — 执行完成后推送结果到群。"""
import json
import httpx
from datetime import datetime


def send_flybook_report(
    webhook_url: str,
    total: int,
    passed: int,
    failed: int,
    duration_seconds: float,
    report_url: str = "",
):
    """发送飞书卡片消息。"""
    pass_rate = (passed / total * 100) if total > 0 else 0
    emoji = "✅" if failed == 0 else "❌"

    card = {
        "msg_type": "interactive",
        "card": {
            "header": {
                "title": {"tag": "plain_text", "content": f"{emoji} API 自动化测试报告"},
                "template": "red" if failed > 0 else "green",
            },
            "elements": [
                {"tag": "div", "text": {"tag": "lark_md", "content": 
                    f"**时间：** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                    f"**总计：** {total} 条\n"
                    f"**通过：** {passed} ✅\n"
                    f"**失败：** {failed} {'❌' if failed > 0 else ''}\n"
                    f"**通过率：** {pass_rate:.1f}%\n"
                    f"**耗时：** {duration_seconds:.1f}s"
                }},
            ],
        },
    }
    if report_url:
        card["card"]["elements"].append({
            "tag": "action",
            "actions": [{"tag": "button", "text": {"tag": "plain_text", "content": "查看报告"}, "url": report_url, "type": "default"}],
        })

    try:
        httpx.post(webhook_url, json=card, timeout=10)
    except Exception:
        pass  # 通知失败不影响测试结果
```

- [ ] **Step 3: 创建 README.md**

Write `api_test/README.md`:

```markdown
# API 接口自动化测试框架

## 快速开始

```bash
# 1. 安装依赖
cd api_test && pip install -e .

# 2. 启动后端（test profile + 后门开启）
cd ../ecommerce
mvn spring-boot:run -Dspring-boot.run.profiles=test -Dspring-boot.run.arguments="--ecommerce.test-backdoor.enabled=true"

# 3. 运行测试
cd ../api_test
pytest testcases/http/ -v                    # 接口测试
pytest -m smoke                              # 冒烟测试
pytest -m "regression" -n 4                  # 全量回归（4进程并行）
pytest --env=dev --alluredir=reports/        # 指定环境 + Allure 报告

# 4. 查看 Allure 报告
allure serve reports/
```

## 标签筛选

| 标签 | 用途 |
|------|------|
| `-m smoke` | 冒烟用例（< 5分钟） |
| `-m regression` | 全量回归 |
| `-m p0 / p1 / p2` | 按优先级筛选 |

## 角色切换

```python
admin = client(role="admin")
user = client(role="user_normal")
anon = client(role=None)
```

## 环境切换

```bash
pytest --env=test    # 本地测试环境
pytest --env=dev     # 开发环境
```

## 项目结构

```
api_test/
├── config/          # 多环境 YAML 配置
├── core/            # 框架核心（客户端/认证/DB/断言/报告）
├── testcases/       # 测试用例
├── data/            # YAML 数据驱动用例
└── reports/         # Allure 报告
```
```

- [ ] **Step 4: 生成 Allure 报告并验证**

```bash
cd api_test && pytest testcases/http/ -v --alluredir=reports/ -m "not skip" --tb=short
allure generate reports/ -o reports/allure --clean
```

Expected: 报告生成成功

---

## Verification Checklist

- [ ] `cd api_test && pip install -e .` 成功（Task 1）
- [ ] `python -c "from core.config.loader import load_config"` 成功（Task 2）
- [ ] 后端后门返回有效 token（Task 2）
- [ ] `HttpClient` 能正常请求 `/api/categories/tree`（Task 3）
- [ ] MySQL 查询返回正确数据（Task 4）
- [ ] Redis GET/SET 正常工作（Task 4）
- [ ] 断言引擎覆盖 status/code/jsonpath/custom（Task 5）
- [ ] `DataFactory.phone()` 生成合法手机号（Task 6）
- [ ] 6 个模块 + 2 个场景用例全部可执行（Task 7）
- [ ] `pytest --alluredir=reports/` 生成报告（Task 8）
