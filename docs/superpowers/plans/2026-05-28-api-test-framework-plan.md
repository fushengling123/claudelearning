# 接口自动化测试框架 v1 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 `api_test/` 下落地一套基于 pytest + API Object 的接口自动化测试框架，覆盖 ecommerce 后端 6 个业务域（HTTP）+ gRPC + 跨存储断言 + Allure 报告 + 飞书 webhook（可选）。

**Architecture:** 三层结构——`testcases/` 用例层只写业务断言，`api/` API Object 层封装业务动作，`core/` 基础设施层提供协议客户端 / 鉴权 / 配置 / DB / 断言 / 报告。同一用例内多个 ApiObject 通过 fixture 共享 `request_context` dict 实现跨域串联。

**Tech Stack:** Python 3.10+ · pytest · requests · grpcio + grpc_reflection · PyMySQL · redis-py · Faker · allure-pytest · python-dotenv · pyyaml · pip + requirements.txt

**Spec 文档:** `docs/superpowers/specs/2026-05-28-api-test-framework-design.md`

**Phase 划分:**
- Phase 1：垂直切片打通（最小闭环：登录用例 → Allure 报告可看）
- Phase 2：横向铺开（MySQL/Redis fixture + 断言扩展 + 数据工厂 + 跨存储用例）
- Phase 3：6 业务域 ApiObject + happy-path 用例 + 全链路 scenario
- Phase 4：gRPC 通道（reflection 动态加载 + 一个 gRPC 用例）
- Phase 5：报告/通知收尾（失败 dump + 飞书 webhook + README）

**关键命令（贯穿全程）:**
```bash
# 启动后端（带 test 后门）
cd ecommerce && mvn spring-boot:run \
  -Dspring-boot.run.profiles=test \
  -Dspring-boot.run.arguments="--ecommerce.test-backdoor.enabled=true"

# 跑测试 + 出 Allure 报告
cd api_test && pytest --env=test --alluredir=reports/allure-results
allure serve reports/allure-results
```

---

## Phase 0: 基线检查

### Task 0.1: 确认后端环境

**Files:** （无新建）

- [ ] **Step 1: 启动后端 + 后门**

```bash
cd ecommerce && mvn spring-boot:run \
  -Dspring-boot.run.profiles=test \
  -Dspring-boot.run.arguments="--ecommerce.test-backdoor.enabled=true"
```

Expected: 日志出现 `[TEST-BACKDOOR] /api/internal/test/login-as is ENABLED`，监听 8082。gRPC 监听 19090。

- [ ] **Step 2: 手测后门接口**

```bash
curl -X POST "http://localhost:8082/api/internal/test/login-as?userId=1"
```

Expected: `{"code":0,"msg":"success","data":{"token":"eyJ...","userId":1,"username":"admin","role":"ADMIN"}}`

- [ ] **Step 3: 确认 MySQL/Redis 在跑**

```bash
mysql -uroot -proot -e "SELECT id, phone, role FROM ecommerce_demo.user;"
redis-cli ping
```

Expected: MySQL 至少返回 admin(id=1, role=ADMIN)；redis 返回 PONG。

---

## Phase 1: 垂直切片打通

### Task 1.1: 初始化目录骨架

**Files:**
- Create: `api_test/requirements.txt`
- Create: `api_test/pytest.ini`
- Create: `api_test/.env.example`
- Create: `api_test/.gitignore`
- Create: `api_test/README.md`

- [ ] **Step 1: 建目录**

```bash
mkdir -p api_test/{config,core/{client,auth,config,db,assertions,data,reporting},api,fixtures,testcases/{http,grpc,scenarios},data/schemas,scripts,reports}
touch api_test/{core,core/client,core/auth,core/config,core/db,core/assertions,core/data,core/reporting,api,fixtures,testcases,testcases/http,testcases/grpc,testcases/scenarios}/__init__.py
```

- [ ] **Step 2: 写 `api_test/requirements.txt`**

```
pytest==8.2.0
pytest-rerunfailures==14.0
allure-pytest==2.13.5
requests==2.31.0
grpcio==1.62.1
grpcio-reflection==1.62.1
grpcio-tools==1.62.1
PyMySQL==1.1.0
redis==5.0.4
PyYAML==6.0.1
python-dotenv==1.0.1
jsonpath-ng==1.6.1
jsonschema==4.21.1
Faker==24.11.0
```

- [ ] **Step 3: 写 `api_test/pytest.ini`**

```ini
[pytest]
testpaths = testcases
python_files = test_*.py
python_classes = Test*
python_functions = test_*
addopts = -ra --strict-markers --tb=short
markers =
    smoke: 冒烟用例 (< 5 分钟)
    regression: 全量回归
    p0: 优先级 P0
    p1: 优先级 P1
    p2: 优先级 P2
    grpc: gRPC 用例
    cross_store: 跨存储断言用例
    scenario: 多接口编排
log_cli = true
log_cli_level = INFO
log_cli_format = %(asctime)s [%(levelname)s] %(name)s: %(message)s
```

- [ ] **Step 4: 写 `.env.example` 和 `.gitignore`**

```
# .env.example
MYSQL_PASSWORD=root
REDIS_PASSWORD=
NOTIFY_LARK_WEBHOOK=
API_TEST_ENV=test
```

```
# .gitignore
.env
reports/
__pycache__/
*.pyc
.pytest_cache/
.allure/
```

- [ ] **Step 5: 装依赖**

```bash
cd api_test && python3 -m pip install -r requirements.txt
```

- [ ] **Step 6: Commit**

```bash
git add api_test/
git commit -m "feat(api_test): scaffold directory and dependencies"
```

### Task 1.2: 配置加载器

**Files:**
- Create: `api_test/config/default.yaml`
- Create: `api_test/config/test.yaml`
- Create: `api_test/core/config/loader.py`

- [ ] **Step 1: 写 `api_test/config/default.yaml`**

```yaml
backend:
  http_base_url: http://localhost:8082
  grpc_endpoint: localhost:19090
  test_login_path: /api/internal/test/login-as
  http_timeout:
    connect: 5
    read: 30

mysql:
  host: localhost
  port: 3306
  user: root
  password: root
  database: ecommerce_demo

redis:
  host: localhost
  port: 6379
  password: ""
  db: 0
  snapshot_keys:
    - "inventory:available:*"
    - "cart:*"

accounts: {}
test_data: {}
notify:
  lark_webhook: ""
```

- [ ] **Step 2: 写 `api_test/config/test.yaml`**

```yaml
accounts:
  admin:       { userId: 1 }
  user_normal: { userId: 100 }
  user_vip:    { userId: 200 }

test_data:
  products:
    default: 1
    out_of_stock: 99
  addresses:
    default: 1
```

- [ ] **Step 3: 写 `api_test/core/config/loader.py`**

```python
from __future__ import annotations
import os
from copy import deepcopy
from pathlib import Path
import yaml
from dotenv import load_dotenv

ENV_TO_YAML = {
    "MYSQL_PASSWORD":      ("mysql", "password"),
    "REDIS_PASSWORD":      ("redis", "password"),
    "NOTIFY_LARK_WEBHOOK": ("notify", "lark_webhook"),
    "ECOMMERCE_BASE_URL":  ("backend", "http_base_url"),
    "GRPC_ENDPOINT":       ("backend", "grpc_endpoint"),
}


def _deep_merge(base: dict, override: dict) -> dict:
    out = deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def _set_nested(d: dict, path: tuple, value):
    cur = d
    for key in path[:-1]:
        cur = cur.setdefault(key, {})
    cur[path[-1]] = value


def load_config(env: str = None, root: Path = None) -> dict:
    root = root or Path(__file__).resolve().parents[2]
    load_dotenv(root / ".env", override=False)
    env = env or os.environ.get("API_TEST_ENV", "test")
    default = yaml.safe_load((root / "config" / "default.yaml").read_text()) or {}
    env_file = root / "config" / f"{env}.yaml"
    overrides = yaml.safe_load(env_file.read_text()) if env_file.exists() else {}
    cfg = _deep_merge(default, overrides or {})
    for env_key, path in ENV_TO_YAML.items():
        val = os.environ.get(env_key)
        if val:
            _set_nested(cfg, path, val)
    cfg["_env"] = env
    return cfg
```

- [ ] **Step 4: Smoke check**

```bash
cd api_test && python -c "from core.config.loader import load_config; import json; print(json.dumps(load_config(), indent=2))"
```

Expected: 输出含 accounts、test_data、backend 的 dict。

- [ ] **Step 5: Commit**

### Task 1.3: 错误类型

**Files:**
- Create: `api_test/core/errors.py`

- [ ] **Step 1: 写 `api_test/core/errors.py`**

```python
class ApiTestError(Exception):
    """框架基类异常。"""


class ApiClientError(ApiTestError):
    """协议/连接级异常。"""


class AuthError(ApiTestError):
    """认证/token 异常。"""


class BizError(ApiTestError):
    """业务码非 0 抛出（assert_ok）。用 pytest.raises(BizError) 捕获。"""
    def __init__(self, code: int, msg: str, raw: dict = None):
        self.code = code
        self.msg = msg
        self.raw = raw or {}
        super().__init__(f"BizError(code={code}, msg={msg})")
```

- [ ] **Step 2: Commit**

### Task 1.4: Allure step hook

**Files:**
- Create: `api_test/core/reporting/allure_hooks.py`

- [ ] **Step 1: 写 `api_test/core/reporting/allure_hooks.py`**

```python
"""统一的请求/响应记录工具：每个 HTTP/gRPC/DB 调用产出一个 Allure step。"""
from __future__ import annotations
import json
from contextlib import contextmanager

import allure


def _mask_headers(headers: dict) -> dict:
    out = {}
    for k, v in (headers or {}).items():
        if k.lower() == "authorization":
            out[k] = "Bearer ***"
        else:
            out[k] = v
    return out


def _pretty(obj) -> str:
    if obj is None:
        return ""
    if isinstance(obj, (dict, list)):
        try:
            return json.dumps(obj, ensure_ascii=False, indent=2, default=str)
        except Exception:
            return str(obj)
    return str(obj)


def record_http(method: str, url: str, *,
                request_headers: dict = None,
                request_body=None,
                status: int = None,
                response_body=None,
                elapsed_ms: float = None,
                error: str = None):
    title_status = error or (str(status) if status is not None else "ERR")
    elapsed_part = f"{elapsed_ms:.0f}ms" if elapsed_ms is not None else "-"
    title = f"{method.upper()} {url}  ({elapsed_part}, {title_status})"
    body = (
        "request:\n"
        f"  headers: {_pretty(_mask_headers(request_headers))}\n"
        f"  body: {_pretty(request_body)}\n"
        "response:\n"
        f"  body: {_pretty(response_body) if not error else 'ERROR: ' + error}\n"
    )
    with allure.step(title):
        allure.attach(body, name="http-call", attachment_type=allure.attachment_type.TEXT)


def record_grpc(service: str, method: str, *,
                request_dict=None,
                response_dict=None,
                elapsed_ms: float = None,
                status: str = "OK",
                error: str = None):
    elapsed_part = f"{elapsed_ms:.0f}ms" if elapsed_ms is not None else "-"
    title = f"{service}/{method}  ({elapsed_part}, {error or status})"
    body = (
        f"request:  {_pretty(request_dict)}\n"
        f"response: {_pretty(response_dict) if not error else 'ERROR: ' + error}\n"
    )
    with allure.step(title):
        allure.attach(body, name="grpc-call", attachment_type=allure.attachment_type.TEXT)


@contextmanager
def step(title: str):
    with allure.step(title):
        yield


def record_db(label: str, command: str, params=None, result=None):
    title = f"{label}"
    body = (
        f"command: {command}\n"
        f"params:  {_pretty(params)}\n"
        f"result:  {_pretty(result)}\n"
    )
    with allure.step(title):
        allure.attach(body, name="db-call", attachment_type=allure.attachment_type.TEXT)
```

- [ ] **Step 2: Commit**

### Task 1.5: HTTP 客户端

**Files:**
- Create: `api_test/core/client/base.py`
- Create: `api_test/core/client/http_client.py`

- [ ] **Step 1: 写 `api_test/core/client/base.py`**

```python
"""协议客户端基类——目前只用作类型标记，HTTP/gRPC 各自实现 request。"""
from typing import Protocol, Any


class BaseClient(Protocol):
    def request(self, method: str, target: str, **kwargs) -> Any: ...
```

- [ ] **Step 2: 写 `api_test/core/client/http_client.py`**

```python
from __future__ import annotations
import time

import requests

from core.errors import ApiClientError
from core.reporting.allure_hooks import record_http


class HttpClient:
    """对 requests.Session 的薄包装。

    - 注入 Authorization Bearer 头（如果构造时给了 token）
    - 自动落 Allure step（headers/body/响应）
    - 不做请求级重试（token 过期由 token_pool 单独处理）
    """

    def __init__(self, *, base_url: str, token: str = None,
                 connect_timeout: float = 5, read_timeout: float = 30):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = (connect_timeout, read_timeout)
        self.session = requests.Session()

    def _headers(self, extra: dict = None) -> dict:
        h = {"Content-Type": "application/json"}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        if extra:
            h.update(extra)
        return h

    def request(self, method: str, path: str, *,
                json=None, params=None, headers=None, data=None) -> requests.Response:
        url = path if path.startswith("http") else f"{self.base_url}{path}"
        all_headers = self._headers(headers)
        start = time.perf_counter()
        error_msg = None
        resp = None
        try:
            resp = self.session.request(
                method.upper(), url,
                json=json, params=params, data=data,
                headers=all_headers, timeout=self.timeout,
            )
            return resp
        except requests.RequestException as e:
            error_msg = f"{type(e).__name__}: {e}"
            raise ApiClientError(error_msg) from e
        finally:
            elapsed_ms = (time.perf_counter() - start) * 1000
            try:
                response_body = resp.json() if resp is not None else None
            except Exception:
                response_body = resp.text if resp is not None else None
            record_http(
                method, _shorten(url, self.base_url),
                request_headers=all_headers,
                request_body=json if json is not None else (params or data),
                status=(resp.status_code if resp is not None else None),
                response_body=response_body,
                elapsed_ms=elapsed_ms,
                error=error_msg,
            )

    # 便捷别名
    def get(self, path, **kw):    return self.request("GET",    path, **kw)
    def post(self, path, **kw):   return self.request("POST",   path, **kw)
    def put(self, path, **kw):    return self.request("PUT",    path, **kw)
    def delete(self, path, **kw): return self.request("DELETE", path, **kw)


def _shorten(url: str, base: str) -> str:
    return url[len(base):] if url.startswith(base) else url
```

- [ ] **Step 3: Commit**

### Task 1.6: Token Pool

**Files:**
- Create: `api_test/core/auth/token_pool.py`

- [ ] **Step 1: 写 `api_test/core/auth/token_pool.py`**

```python
from __future__ import annotations
import threading
import requests

from core.errors import AuthError


class TokenPool:
    """免密换 token 池：按角色名缓存 token，401/过期时自动刷新一次。"""

    def __init__(self, *, base_url: str, login_path: str, accounts: dict):
        self.base_url = base_url.rstrip("/")
        self.login_path = login_path
        self.accounts = accounts  # {role: {userId: int}}
        self._cache: dict[str, str] = {}
        self._lock = threading.Lock()

    def _fetch(self, role: str) -> str:
        if role not in self.accounts:
            raise AuthError(f"role '{role}' not in accounts config")
        user_id = self.accounts[role]["userId"]
        url = f"{self.base_url}{self.login_path}"
        resp = requests.post(url, params={"userId": user_id}, timeout=(5, 30))
        if resp.status_code != 200:
            raise AuthError(f"backdoor login failed: status={resp.status_code}, body={resp.text}")
        body = resp.json()
        if body.get("code") != 0:
            raise AuthError(f"backdoor login biz error: {body}")
        return body["data"]["token"]

    def get(self, role: str = "user_normal") -> str:
        with self._lock:
            if role not in self._cache:
                self._cache[role] = self._fetch(role)
            return self._cache[role]

    def refresh(self, role: str) -> str:
        with self._lock:
            self._cache.pop(role, None)
            self._cache[role] = self._fetch(role)
            return self._cache[role]
```

- [ ] **Step 2: Commit**

### Task 1.7: 第一个 ApiObject (User)

**Files:**
- Create: `api_test/api/base.py`
- Create: `api_test/api/user_api.py`

- [ ] **Step 1: 写 `api_test/api/base.py`**

```python
from __future__ import annotations
from core.errors import BizError


class BaseApi:
    """所有业务 API Object 的基类。"""

    def __init__(self, *, client, context: dict):
        self.client = client
        self.context = context

    def assert_ok(self, resp) -> dict:
        """要求业务码 == 0，否则抛 BizError。返回解析后的 dict。"""
        try:
            body = resp.json()
        except Exception as e:
            raise BizError(code=-1, msg=f"non-json response: {resp.text[:200]}") from e
        code = body.get("code")
        if code != 0:
            raise BizError(code=code, msg=body.get("msg", ""), raw=body)
        return body
```

- [ ] **Step 2: 写 `api_test/api/user_api.py`**

```python
from api.base import BaseApi


class UserApi(BaseApi):
    def get_me(self):
        resp = self.client.get("/api/users/me")
        data = self.assert_ok(resp)["data"]
        self.context["last_user_id"] = data.get("id")
        return data

    def list_addresses(self):
        resp = self.client.get("/api/users/addresses")
        return self.assert_ok(resp).get("data") or []

    def add_address(self, *, receiver_name="测试收件人", receiver_phone="13900000000",
                    province="北京", city="北京", district="海淀",
                    detail="测试地址", is_default=False):
        payload = {
            "receiverName": receiver_name,
            "receiverPhone": receiver_phone,
            "province": province,
            "city": city,
            "district": district,
            "detail": detail,
            "isDefault": is_default,
        }
        resp = self.client.post("/api/users/addresses", json=payload)
        body = self.assert_ok(resp)
        address_id = (body.get("data") or {}).get("addressId")
        if address_id:
            self.context["last_address_id"] = address_id
        return body.get("data")

    def login_real(self, *, phone: str, password: str):
        """走真实 /api/users/login，不走后门。"""
        resp = self.client.post("/api/users/login", json={"phone": phone, "password": password})
        return self.assert_ok(resp)["data"]
```

- [ ] **Step 3: Commit**

### Task 1.8: 顶层 conftest

**Files:**
- Create: `api_test/conftest.py`

- [ ] **Step 1: 写 `api_test/conftest.py`**

```python
"""框架顶层 fixture。"""
from __future__ import annotations
import sys
from pathlib import Path

# 把 api_test/ 加进 sys.path，让 `core.*` / `api.*` / `testcases.*` 都能直接 import
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pytest

from core.config.loader import load_config
from core.client.http_client import HttpClient
from core.auth.token_pool import TokenPool
from api.user_api import UserApi


def pytest_addoption(parser):
    parser.addoption("--env", action="store", default=None,
                     help="环境名：dev / test / staging（默认从 API_TEST_ENV 环境变量或 test）")
    parser.addoption("--lark-notify", action="store", default="off",
                     help="on / off，是否在 session_finish 推送飞书卡片")
    parser.addoption("--snapshot-on-fail", action="store_true", default=False,
                     help="失败时拉取 MySQL/Redis 快照写入 Allure 附件")


@pytest.fixture(scope="session")
def config(request):
    env = request.config.getoption("--env")
    cfg = load_config(env=env)
    return cfg


@pytest.fixture(scope="session")
def token_pool(config) -> TokenPool:
    return TokenPool(
        base_url=config["backend"]["http_base_url"],
        login_path=config["backend"]["test_login_path"],
        accounts=config["accounts"],
    )


@pytest.fixture
def request_context() -> dict:
    """function 作用域：用例级跨 ApiObject 共享 dict。"""
    return {}


@pytest.fixture
def http_client_factory(config, token_pool):
    """返回一个工厂：`http_client_factory(role='admin')` -> HttpClient(with token)。"""
    timeouts = config["backend"]["http_timeout"]

    def _make(role: str = "user_normal") -> HttpClient:
        token = token_pool.get(role)
        return HttpClient(
            base_url=config["backend"]["http_base_url"],
            token=token,
            connect_timeout=timeouts["connect"],
            read_timeout=timeouts["read"],
        )
    return _make


@pytest.fixture
def http_client(http_client_factory) -> HttpClient:
    """默认拿 user_normal 的客户端。需要其他角色用 http_client_factory(role=...)."""
    return http_client_factory("user_normal")


@pytest.fixture
def test_data(config):
    return config.get("test_data") or {}


# ---- 各业务域 ApiObject 工厂 fixture（首版只装 user_api，其他 Phase 3 补） ----

@pytest.fixture
def user_api(http_client, request_context):
    return UserApi(client=http_client, context=request_context)


@pytest.fixture
def admin_user_api(http_client_factory, request_context):
    return UserApi(client=http_client_factory("admin"), context=request_context)
```

- [ ] **Step 2: Commit**

### Task 1.9: Seed 测试账号

**Files:**
- Create: `api_test/scripts/seed_users.sql`

- [ ] **Step 1: 写 `api_test/scripts/seed_users.sql`**

```sql
-- 框架要求的测试账号；userId 强制为 100 / 200，方便配置文件锚定
-- BCrypt of 'Test1234' 仅用于真实登录用例对照（test_user::test_real_login_*）
USE ecommerce_demo;

INSERT INTO `user` (id, phone, username, password, password_version, role, status)
VALUES
  (100, '13900000100', 'user_normal',
        '$2a$10$IXC3KKcAyCch2cvVM/Kli.RR/FPgthA/totSFr2gNOEy14VCiCSKK',
        1, 'USER', 1),
  (200, '13900000200', 'user_vip',
        '$2a$10$IXC3KKcAyCch2cvVM/Kli.RR/FPgthA/totSFr2gNOEy14VCiCSKK',
        1, 'USER', 1)
ON DUPLICATE KEY UPDATE phone=VALUES(phone), role=VALUES(role), status=VALUES(status);

-- 给 admin 准备一个默认收货地址（addressId=1，配合 test_data.addresses.default 锚定）
INSERT INTO user_address (id, user_id, receiver_name, receiver_phone, province, city, district, detail, is_default)
VALUES (1, 1, '收件人A', '13900000001', '北京', '北京', '海淀', '中关村大街 1 号', 1)
ON DUPLICATE KEY UPDATE user_id=VALUES(user_id), is_default=VALUES(is_default);

-- 同样给 user_normal(100) 一个默认地址（id 自增即可）
INSERT IGNORE INTO user_address (id, user_id, receiver_name, receiver_phone, province, city, district, detail, is_default)
VALUES (100, 100, '收件人B', '13900000100', '上海', '上海', '浦东', '世纪大道 100 号', 1);

-- user_vip 同
INSERT IGNORE INTO user_address (id, user_id, receiver_name, receiver_phone, province, city, district, detail, is_default)
VALUES (200, 200, '收件人C', '13900000200', '广州', '广州', '天河', '体育西 200 号', 1);
```

- [ ] **Step 2: 执行 seed**

```bash
mysql -uroot -proot < api_test/scripts/seed_users.sql
```

- [ ] **Step 3: Commit**

### Task 1.10: 第一个真实用例

**Files:**
- Create: `api_test/testcases/http/test_user.py`

- [ ] **Step 1: 写 `api_test/testcases/http/test_user.py`**

```python
import pytest

from core.errors import BizError


@pytest.mark.smoke
@pytest.mark.p0
def test_get_me_with_backdoor_token(user_api):
    """走后门换 token，调 /api/users/me，断言能拿到登录态。"""
    me = user_api.get_me()
    assert me["id"] == 100
    assert me["role"] == "USER"


@pytest.mark.smoke
@pytest.mark.p0
def test_admin_get_me(admin_user_api):
    """admin 角色也能换 token 并拿到自身信息。"""
    me = admin_user_api.get_me()
    assert me["role"] == "ADMIN"


@pytest.mark.p1
def test_real_login_with_correct_password(http_client_factory):
    """真实 /api/users/login 链路：手机号 + 密码登录。"""
    client = http_client_factory("user_normal")
    # 由 seed_users.sql 写入：13900000100 / Test1234
    client.token = None  # 退出登录态，走完整登录
    user_api_no_auth = type("Tmp", (), {})()  # 局部走 raw client
    resp = client.post("/api/users/login", json={"phone": "13900000100", "password": "Test1234"})
    body = resp.json()
    assert body["code"] == 0
    assert "token" in body["data"]


@pytest.mark.p1
def test_real_login_with_wrong_password(http_client_factory):
    client = http_client_factory("user_normal")
    client.token = None
    resp = client.post("/api/users/login", json={"phone": "13900000100", "password": "WrongPass1"})
    body = resp.json()
    assert body["code"] != 0
```

- [ ] **Step 2: 跑用例**

```bash
cd api_test && pytest -m smoke --alluredir=reports/allure-results -v
```

Expected: `test_get_me_with_backdoor_token` 和 `test_admin_get_me` 都通过。

- [ ] **Step 3: 看 Allure 报告**

```bash
allure serve api_test/reports/allure-results
```

Expected: 浏览器自动打开，能看到每个用例 step 里有 HTTP 请求/响应详情。

- [ ] **Step 4: Commit**

---

## Phase 2: 横向铺开

### Task 2.1: MySQL 客户端 + fixture

**Files:**
- Create: `api_test/core/db/mysql.py`
- Modify: `api_test/conftest.py`（追加 fixture）

- [ ] **Step 1: 写 `api_test/core/db/mysql.py`**

```python
from __future__ import annotations
import pymysql

from core.reporting.allure_hooks import record_db


class MysqlRunner:
    """session 级，直接 commit。适合“断言接口在另一连接里 commit 了什么”。

    用例结束不自动回滚；如果用例自己 INSERT 了数据，需要在 conftest 的清理 fixture 里删。
    """

    def __init__(self, *, host, port, user, password, database):
        self.conn = pymysql.connect(
            host=host, port=int(port), user=user, password=password,
            database=database, charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=True,
        )

    def query_one(self, sql: str, **params) -> dict | None:
        with self.conn.cursor() as cur:
            cur.execute(sql, params)
            row = cur.fetchone()
        record_db("mysql.query_one", sql, params, row)
        return row

    def query_all(self, sql: str, **params) -> list[dict]:
        with self.conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
        record_db("mysql.query_all", sql, params, f"<{len(rows)} rows>")
        return list(rows)

    def execute(self, sql: str, **params) -> int:
        with self.conn.cursor() as cur:
            affected = cur.execute(sql, params)
        record_db("mysql.execute", sql, params, f"affected={affected}")
        return affected

    def close(self):
        try:
            self.conn.close()
        except Exception:
            pass


class MysqlSession:
    """function 级，事务包裹，结束 ROLLBACK。

    适合“我自己 setup 数据再调接口”——但**注意**：接口在另一连接 commit 的写入，
    在 REPEATABLE-READ 隔离下从本 session 读不到。要断言接口写入用 mysql_runner。
    """

    def __init__(self, *, host, port, user, password, database):
        self.conn = pymysql.connect(
            host=host, port=int(port), user=user, password=password,
            database=database, charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=False,
        )

    def query_one(self, sql, **params):
        with self.conn.cursor() as cur:
            cur.execute(sql, params)
            row = cur.fetchone()
        record_db("mysql_session.query_one", sql, params, row)
        return row

    def execute(self, sql, **params):
        with self.conn.cursor() as cur:
            cur.execute(sql, params)
        record_db("mysql_session.execute", sql, params, "ok")

    def rollback(self):
        self.conn.rollback()

    def close(self):
        try:
            self.conn.rollback()
        except Exception:
            pass
        try:
            self.conn.close()
        except Exception:
            pass
```

- [ ] **Step 2: 在 `conftest.py` 追加 fixture**

```python
# 在 conftest.py 末尾追加
from core.db.mysql import MysqlRunner, MysqlSession


@pytest.fixture(scope="session")
def mysql_runner(config):
    runner = MysqlRunner(**{k: config["mysql"][k]
                            for k in ("host", "port", "user", "password", "database")})
    yield runner
    runner.close()


@pytest.fixture
def mysql_session(config):
    sess = MysqlSession(**{k: config["mysql"][k]
                           for k in ("host", "port", "user", "password", "database")})
    yield sess
    sess.close()
```

- [ ] **Step 3: Commit**

### Task 2.2: Redis 客户端 + fixture

**Files:**
- Create: `api_test/core/db/redis_client.py`
- Modify: `api_test/conftest.py`

- [ ] **Step 1: 写 `api_test/core/db/redis_client.py`**

```python
from __future__ import annotations
import fnmatch
import redis

from core.reporting.allure_hooks import record_db


class RedisHelper:
    """对 redis-py 的轻量包装：用例前 snapshot 关键 key，用例后 restore。"""

    def __init__(self, *, host, port, password, db, snapshot_keys: list[str]):
        self.client = redis.Redis(host=host, port=int(port),
                                  password=password or None, db=int(db),
                                  decode_responses=True)
        self.snapshot_keys = snapshot_keys or []
        self._snapshot: dict[str, tuple[str, object]] = {}

    def snapshot(self):
        """按 snapshot_keys 中通配，记录每个 key 的当前值（type + payload）。"""
        self._snapshot.clear()
        for pattern in self.snapshot_keys:
            for key in self.client.scan_iter(pattern):
                t = self.client.type(key)
                if t == "string":
                    self._snapshot[key] = ("string", self.client.get(key))
                elif t == "hash":
                    self._snapshot[key] = ("hash", self.client.hgetall(key))
                elif t == "list":
                    self._snapshot[key] = ("list", self.client.lrange(key, 0, -1))
                elif t == "set":
                    self._snapshot[key] = ("set", self.client.smembers(key))
                elif t == "zset":
                    self._snapshot[key] = ("zset", self.client.zrange(key, 0, -1, withscores=True))
                else:
                    self._snapshot[key] = ("unknown", None)

    def restore(self):
        """按 snapshot 还原；snapshot 之后新出现的、命中通配的 key 删除。"""
        current = set()
        for pattern in self.snapshot_keys:
            for key in self.client.scan_iter(pattern):
                current.add(key)

        snapshot_keys = set(self._snapshot)
        for key in current - snapshot_keys:
            self.client.delete(key)
        for key, (t, val) in self._snapshot.items():
            self.client.delete(key)
            if val is None:
                continue
            if t == "string":
                self.client.set(key, val)
            elif t == "hash" and val:
                self.client.hset(key, mapping=val)
            elif t == "list" and val:
                self.client.rpush(key, *val)
            elif t == "set" and val:
                self.client.sadd(key, *val)
            elif t == "zset" and val:
                self.client.zadd(key, {m: s for m, s in val})

    # ---- 用例可直接调用的代理方法（带 Allure step） ----
    def get(self, key):
        v = self.client.get(key)
        record_db("redis.get", f"GET {key}", None, v)
        return v

    def set(self, key, value, ex=None):
        record_db("redis.set", f"SET {key} {value} EX={ex}", None, "ok")
        return self.client.set(key, value, ex=ex)

    def hgetall(self, key):
        v = self.client.hgetall(key)
        record_db("redis.hgetall", f"HGETALL {key}", None, v)
        return v

    def delete(self, *keys):
        n = self.client.delete(*keys)
        record_db("redis.del", f"DEL {' '.join(keys)}", None, f"deleted={n}")
        return n

    def exists(self, key):
        v = bool(self.client.exists(key))
        record_db("redis.exists", f"EXISTS {key}", None, v)
        return v

    def keys(self, pattern):
        return list(self.client.scan_iter(pattern))
```

- [ ] **Step 2: 在 `conftest.py` 追加 fixture**

```python
from core.db.redis_client import RedisHelper


@pytest.fixture
def redis_client(config):
    helper = RedisHelper(
        host=config["redis"]["host"],
        port=config["redis"]["port"],
        password=config["redis"].get("password"),
        db=config["redis"]["db"],
        snapshot_keys=config["redis"].get("snapshot_keys") or [],
    )
    helper.snapshot()
    yield helper
    helper.restore()
```

- [ ] **Step 3: Commit**

### Task 2.3: 断言扩展

**Files:**
- Create: `api_test/core/assertions/jsonpath.py`
- Create: `api_test/core/assertions/db.py`
- Create: `api_test/core/assertions/schema.py`

- [ ] **Step 1: 写 `core/assertions/jsonpath.py`**

```python
from __future__ import annotations
import re

from jsonpath_ng.ext import parse


def jp(body: dict, path: str):
    """从 dict 中按 jsonpath 提取首个值；找不到返回 None。"""
    matches = parse(path).find(body)
    return matches[0].value if matches else None


def assert_jsonpath(body: dict, path: str, expected, op: str = "eq"):
    actual = jp(body, path)
    if op == "eq":
        assert actual == expected, f"jsonpath {path}: expected={expected!r}, got={actual!r}"
    elif op == "ne":
        assert actual != expected
    elif op == "exists":
        assert actual is not None, f"jsonpath {path}: expected to exist"
    elif op == "gt":
        assert actual is not None and actual > expected
    elif op == "lt":
        assert actual is not None and actual < expected
    elif op == "regex":
        assert actual is not None and re.search(expected, str(actual))
    elif op == "contains":
        assert expected in actual
    else:
        raise ValueError(f"unsupported op: {op}")
    return actual
```

- [ ] **Step 2: 写 `core/assertions/db.py`**

```python
def assert_mysql_row(runner, sql: str, *, expected: dict, ignore=(), **params):
    row = runner.query_one(sql, **params)
    assert row is not None, f"row not found: sql={sql}, params={params}"
    for k, v in expected.items():
        if k in ignore:
            continue
        assert row.get(k) == v, f"mismatch on {k}: expected={v!r}, got={row.get(k)!r}"
    return row


def assert_redis_key(helper, key: str, expected, op: str = "eq"):
    actual = helper.get(key)
    if op == "exists":
        assert actual is not None, f"redis key not found: {key}"
        return actual
    if op == "absent":
        assert actual is None, f"redis key should be absent: {key} = {actual!r}"
        return None
    if op == "eq":
        assert str(actual) == str(expected), \
            f"redis {key}: expected={expected!r}, got={actual!r}"
        return actual
    raise ValueError(f"unsupported op: {op}")
```

- [ ] **Step 3: 写 `core/assertions/schema.py`**

```python
import json
from pathlib import Path
from jsonschema import validate, ValidationError


def assert_schema(body, schema):
    if isinstance(schema, (str, Path)):
        schema = json.loads(Path(schema).read_text())
    try:
        validate(instance=body, schema=schema)
    except ValidationError as e:
        raise AssertionError(f"jsonschema validation failed: {e.message}") from e


def load_schema(filename: str, base_dir="data/schemas"):
    return json.loads(Path(base_dir).joinpath(filename).read_text())
```

- [ ] **Step 4: Commit**

### Task 2.4: 数据工厂

**Files:**
- Create: `api_test/core/data/factory.py`

- [ ] **Step 1: 写 `core/data/factory.py`**

```python
from __future__ import annotations
import random
import string

from faker import Faker

fake = Faker("zh_CN")


def random_phone() -> str:
    """合法的中国大陆手机号：1[3-9]\\d{9}。"""
    return "1" + random.choice("3456789") + "".join(random.choices(string.digits, k=9))


def make_address(**overrides) -> dict:
    base = {
        "receiverName": fake.name(),
        "receiverPhone": random_phone(),
        "province": fake.province() if hasattr(fake, "province") else "北京",
        "city": fake.city_name() if hasattr(fake, "city_name") else "北京",
        "district": fake.district() if hasattr(fake, "district") else "海淀",
        "detail": fake.street_address(),
        "isDefault": False,
    }
    base.update(overrides)
    return base


def make_register_payload(**overrides) -> dict:
    pwd = "Test" + "".join(random.choices(string.digits, k=4))
    base = {
        "phone": random_phone(),
        "password": pwd,
        "confirmPassword": pwd,
        "username": "u_" + "".join(random.choices(string.ascii_lowercase, k=6)),
    }
    base.update(overrides)
    return base
```

- [ ] **Step 2: Commit**

### Task 2.5: 跨存储用例（Phase 2 验收）

放在 Phase 3 的 OrderApi 写好之后才能跑通。所以这一步先占位，正式用例在 Task 3.5 写。

---

## Phase 3: 6 业务域 ApiObject + 用例

### Task 3.1: ProductApi（含 admin 创建商品 + 用户查询）

**Files:**
- Create: `api_test/api/product_api.py`

- [ ] **Step 1: 写 `api/product_api.py`**

```python
from api.base import BaseApi


class ProductApi(BaseApi):
    # ---- 用户侧 ----
    def list_products(self, *, category_id=None, keyword=None, page=0, size=20):
        params = {"page": page, "size": size}
        if category_id is not None:
            params["categoryId"] = category_id
        if keyword:
            params["keyword"] = keyword
        resp = self.client.get("/api/products", params=params)
        return self.assert_ok(resp)["data"]

    def get_detail(self, product_id):
        resp = self.client.get(f"/api/products/{product_id}")
        return self.assert_ok(resp)["data"]

    # ---- admin 侧 ----
    def admin_create(self, *, category_id=1, name=None, price=99.0, description="测试商品"):
        from core.data.factory import fake
        name = name or f"测试商品-{fake.uuid4()[:8]}"
        payload = {"categoryId": category_id, "name": name,
                   "price": price, "description": description}
        resp = self.client.post("/api/admin/products", json=payload)
        body = self.assert_ok(resp)
        pid = (body.get("data") or {}).get("productId")
        if pid:
            self.context["last_product_id"] = pid
        return body.get("data")

    def admin_on_sale(self, product_id):
        resp = self.client.put(f"/api/admin/products/{product_id}/on-sale")
        return self.assert_ok(resp)

    def admin_off_sale(self, product_id):
        resp = self.client.put(f"/api/admin/products/{product_id}/off-sale")
        return self.assert_ok(resp)

    def admin_delete(self, product_id):
        resp = self.client.delete(f"/api/admin/products/{product_id}")
        return self.assert_ok(resp)
```

### Task 3.2: CartApi

**Files:**
- Create: `api_test/api/cart_api.py`

```python
from api.base import BaseApi


class CartApi(BaseApi):
    def add_item(self, *, product_id, quantity=1):
        payload = {"productId": product_id, "quantity": quantity}
        resp = self.client.post("/api/cart/items", json=payload)
        return self.assert_ok(resp)

    def update_item(self, *, product_id, quantity):
        resp = self.client.put(f"/api/cart/items/{product_id}",
                               json={"quantity": quantity})
        return self.assert_ok(resp)

    def delete_item(self, product_id):
        resp = self.client.delete(f"/api/cart/items/{product_id}")
        return self.assert_ok(resp)

    def get_cart(self):
        resp = self.client.get("/api/cart")
        return self.assert_ok(resp)["data"]

    def clear(self):
        resp = self.client.delete("/api/cart")
        return self.assert_ok(resp)
```

### Task 3.3: InventoryApi

**Files:**
- Create: `api_test/api/inventory_api.py`

```python
from api.base import BaseApi


class InventoryApi(BaseApi):
    def get_stock(self, *, product_id) -> int:
        """返回可用库存数；接口 GET /api/products/{id}/inventory。"""
        resp = self.client.get(f"/api/products/{product_id}/inventory")
        data = self.assert_ok(resp)["data"]
        return int(data.get("availableStock", 0))

    def admin_init(self, *, product_id, total_stock):
        resp = self.client.post("/api/admin/inventory",
                                json={"productId": product_id, "totalStock": total_stock})
        return self.assert_ok(resp)["data"]

    def admin_restock(self, *, product_id, quantity):
        resp = self.client.put(f"/api/admin/inventory/{product_id}/restock",
                               json={"quantity": quantity})
        return self.assert_ok(resp)["data"]
```

### Task 3.4: OrderApi

**Files:**
- Create: `api_test/api/order_api.py`

```python
from api.base import BaseApi


class OrderApi(BaseApi):
    def create_order(self, *, product_ids: list, address_id: int):
        """注意：被测后端要求商品先入购物车；调用方需先用 CartApi.add_item。"""
        payload = {"productIds": product_ids, "addressId": address_id}
        resp = self.client.post("/api/orders", json=payload)
        body = self.assert_ok(resp)
        order = body["data"]  # {orderId, orderNo, totalAmount, status}
        self.context["last_order_id"] = order["orderId"]
        self.context["last_order_no"] = order["orderNo"]
        return order

    def list_orders(self, *, status=None, page=0, size=20):
        params = {"page": page, "size": size}
        if status:
            params["status"] = status
        resp = self.client.get("/api/orders", params=params)
        return self.assert_ok(resp)["data"]

    def get_order(self, order_id=None):
        oid = order_id or self.context["last_order_id"]
        resp = self.client.get(f"/api/orders/{oid}")
        return self.assert_ok(resp)["data"]

    def cancel(self, order_id=None, reason="测试取消"):
        oid = order_id or self.context["last_order_id"]
        resp = self.client.put(f"/api/orders/{oid}/cancel", json={"reason": reason})
        return self.assert_ok(resp)

    def pay(self, order_id=None):
        oid = order_id or self.context["last_order_id"]
        resp = self.client.put(f"/api/orders/{oid}/pay")
        return self.assert_ok(resp)

    def confirm(self, order_id=None):
        oid = order_id or self.context["last_order_id"]
        resp = self.client.put(f"/api/orders/{oid}/confirm")
        return self.assert_ok(resp)

    def admin_ship(self, order_id=None):
        oid = order_id or self.context["last_order_id"]
        resp = self.client.put(f"/api/admin/orders/{oid}/ship")
        return self.assert_ok(resp)
```

### Task 3.5: RefundApi

**Files:**
- Create: `api_test/api/refund_api.py`

```python
from api.base import BaseApi


class RefundApi(BaseApi):
    def apply(self, *, order_id=None, reason="测试退款", refund_amount=None):
        oid = order_id or self.context.get("last_order_id")
        payload = {"reason": reason}
        if refund_amount is not None:
            payload["refundAmount"] = refund_amount
        resp = self.client.post(f"/api/orders/{oid}/refunds", json=payload)
        body = self.assert_ok(resp)
        rid = (body.get("data") or {}).get("refundId") or (body.get("data") or {}).get("id")
        if rid:
            self.context["last_refund_id"] = rid
        return body.get("data")

    def get_detail(self, refund_id=None):
        rid = refund_id or self.context["last_refund_id"]
        resp = self.client.get(f"/api/refunds/{rid}")
        return self.assert_ok(resp)["data"]

    def get_latest_for_order(self, order_id=None):
        oid = order_id or self.context["last_order_id"]
        resp = self.client.get(f"/api/orders/{oid}/refunds/latest")
        return self.assert_ok(resp)["data"]

    def admin_approve(self, refund_id=None):
        rid = refund_id or self.context["last_refund_id"]
        resp = self.client.put(f"/api/admin/refunds/{rid}/approve")
        return self.assert_ok(resp)

    def admin_reject(self, refund_id=None, reason="测试驳回"):
        rid = refund_id or self.context["last_refund_id"]
        resp = self.client.put(f"/api/admin/refunds/{rid}/reject", json={"reason": reason})
        return self.assert_ok(resp)
```

### Task 3.6: 把所有 ApiObject fixture 装到 conftest

**Files:**
- Modify: `api_test/conftest.py`

在 conftest 追加：

```python
from api.product_api import ProductApi
from api.cart_api import CartApi
from api.inventory_api import InventoryApi
from api.order_api import OrderApi
from api.refund_api import RefundApi


def _make_api(cls, factory, ctx, role="user_normal"):
    return cls(client=factory(role), context=ctx)


@pytest.fixture
def product_api(http_client_factory, request_context):
    return _make_api(ProductApi, http_client_factory, request_context, "user_normal")

@pytest.fixture
def admin_product_api(http_client_factory, request_context):
    return _make_api(ProductApi, http_client_factory, request_context, "admin")

@pytest.fixture
def cart_api(http_client_factory, request_context):
    return _make_api(CartApi, http_client_factory, request_context, "user_normal")

@pytest.fixture
def inventory_api(http_client_factory, request_context):
    return _make_api(InventoryApi, http_client_factory, request_context, "user_normal")

@pytest.fixture
def admin_inventory_api(http_client_factory, request_context):
    return _make_api(InventoryApi, http_client_factory, request_context, "admin")

@pytest.fixture
def order_api(http_client_factory, request_context):
    return _make_api(OrderApi, http_client_factory, request_context, "user_normal")

@pytest.fixture
def admin_order_api(http_client_factory, request_context):
    return _make_api(OrderApi, http_client_factory, request_context, "admin")

@pytest.fixture
def refund_api(http_client_factory, request_context):
    return _make_api(RefundApi, http_client_factory, request_context, "user_normal")

@pytest.fixture
def admin_refund_api(http_client_factory, request_context):
    return _make_api(RefundApi, http_client_factory, request_context, "admin")
```

### Task 3.7: 6 业务域 happy-path 用例

**Files:**
- Create: `api_test/testcases/http/test_product.py`
- Create: `api_test/testcases/http/test_cart.py`
- Create: `api_test/testcases/http/test_inventory.py`
- Create: `api_test/testcases/http/test_order.py`
- Create: `api_test/testcases/http/test_refund.py`

每个文件至少一个 happy-path + 一个错误码。代码见实施期。

### Task 3.8: 全链路 scenario 用例（含跨存储断言）

**Files:**
- Create: `api_test/testcases/scenarios/test_full_payment_flow.py`

代码见实施期。

---

## Phase 4: gRPC 通道

### Task 4.1: gRPC 动态 client

**Files:**
- Create: `api_test/core/client/grpc_client.py`

```python
"""通过 gRPC reflection 动态加载 proto，dict-in / dict-out 调用。

依赖：grpcio + grpcio-reflection + grpcio-tools（用于 protobuf descriptor）
"""
from __future__ import annotations
import time

import grpc
from grpc_reflection.v1alpha.proto_reflection_descriptor_database import (
    ProtoReflectionDescriptorDatabase,
)
from google.protobuf.descriptor_pool import DescriptorPool
from google.protobuf import symbol_database, json_format

from core.errors import ApiClientError
from core.reporting.allure_hooks import record_grpc


class GrpcClient:
    def __init__(self, *, endpoint: str, token: str = None):
        self.endpoint = endpoint
        self.token = token
        self.channel = grpc.insecure_channel(endpoint)
        # 反射数据库
        self._refl_db = ProtoReflectionDescriptorDatabase(self.channel)
        self._pool = DescriptorPool(self._refl_db)
        self._sym_db = symbol_database.SymbolDatabase(pool=self._pool)

    def call(self, service_fqn: str, method: str, request_dict: dict, *, timeout: float = 10) -> dict:
        """`service_fqn` 形如 "ecommerce.UserService"，`method` 形如 "Login"."""
        try:
            svc_desc = self._pool.FindServiceByName(service_fqn)
        except KeyError as e:
            raise ApiClientError(f"service not found via reflection: {service_fqn}") from e
        method_desc = svc_desc.FindMethodByName(method)
        if method_desc is None:
            raise ApiClientError(f"method not found: {service_fqn}/{method}")

        req_cls = self._sym_db.GetSymbol(method_desc.input_type.full_name)
        resp_cls = self._sym_db.GetSymbol(method_desc.output_type.full_name)
        req_msg = json_format.ParseDict(request_dict or {}, req_cls(), ignore_unknown_fields=True)

        method_path = f"/{service_fqn}/{method}"
        # 用 unary_unary 直接调，避免造 stub class
        rpc = self.channel.unary_unary(
            method_path,
            request_serializer=req_cls.SerializeToString,
            response_deserializer=resp_cls.FromString,
        )
        metadata = (("authorization", f"Bearer {self.token}"),) if self.token else ()
        start = time.perf_counter()
        error = None
        resp_dict = None
        status = "OK"
        try:
            resp = rpc(req_msg, metadata=metadata, timeout=timeout)
            resp_dict = json_format.MessageToDict(resp, preserving_proto_field_name=True)
            return resp_dict
        except grpc.RpcError as e:
            status = "ERR"
            error = f"{e.code()}: {e.details()}"
            raise ApiClientError(error) from e
        finally:
            elapsed_ms = (time.perf_counter() - start) * 1000
            record_grpc(service_fqn, method,
                        request_dict=request_dict, response_dict=resp_dict,
                        elapsed_ms=elapsed_ms, status=status, error=error)

    def close(self):
        try:
            self.channel.close()
        except Exception:
            pass
```

### Task 4.2: gRPC fixture + 一个用例

**Files:**
- Modify: `api_test/conftest.py`
- Create: `api_test/testcases/grpc/test_user_grpc.py`

代码见实施期。

---

## Phase 5: 报告通知收尾

### Task 5.1: 失败 attach（context dump）

**Files:**
- Modify: `api_test/conftest.py`（增加 pytest_runtest_makereport）

```python
import allure
import json


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" and report.failed:
        ctx = item.funcargs.get("request_context")
        if ctx is not None:
            allure.attach(
                json.dumps(ctx, indent=2, ensure_ascii=False, default=str),
                name="request_context",
                attachment_type=allure.attachment_type.JSON,
            )
```

### Task 5.2: 飞书 webhook（可选）

**Files:**
- Create: `api_test/core/reporting/lark_notifier.py`
- Modify: `api_test/conftest.py`

代码见实施期。MVP 可只放 stub + README 说明。

### Task 5.3: README

**Files:**
- Create: `api_test/README.md`

写明：依赖安装、启动后端命令、跑用例命令、看报告命令、目录结构说明、扩展指南。

---

## 验收清单（v1 完成时跑一遍）

- [ ] `pytest --env=test -m smoke -v` 全绿
- [ ] `pytest --env=test -v` 全绿
- [ ] `pytest --env=test --alluredir=reports/allure-results && allure serve reports/allure-results` —— 报告能开
- [ ] 故意制造一个失败，能在 Allure 看到失败 step + request_context dump
- [ ] 6 域 happy-path 各 1 个用例通过
- [ ] 跨存储断言用例通过（接口 + MySQL + Redis）
- [ ] gRPC 用例通过
- [ ] scenario 用例通过

---

## 自审

- 所有 Task 都对应 spec 中某节
- 接口字段（`productIds + addressId`、PUT pay、orders 表名）以 Controller 真实定义为准（已在 Task 3.4 / 3.5 / 跨存储用例使用）
- 顶层 sys.path 注入放 conftest，避免每个文件 `sys.path.insert`
- `mysql_runner` 与 `mysql_session` 边界已在 Task 2.1 注释明确
- Redis snapshot/restore 通配匹配 `config.redis.snapshot_keys`，未列入的 key 不动
- gRPC 反射只在 GrpcClient 构造时拉一次，channel 复用
