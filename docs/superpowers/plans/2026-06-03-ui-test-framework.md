# UI 自动化测试框架（ui_test）Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 新建独立的 Python Playwright UI 自动化框架 `ui_test/`，覆盖 ecommerce-web 用户端购物主流程（浏览→加购→下单→支付→订单→退款）+ 少量真实登录用例。

**Architecture:** 沿用 `api_test` 的架构理念（多环境配置分层、后门免密登录、Allure 报告），代码独立。后门 `login-as` 换 token → 生成 Playwright `storageState` 注入 localStorage 秒级登录。Page Object 封装页面动作，用例只串动作 + web-first 断言。失败时 Playwright 的 trace/screenshot/video 桥接进 Allure。

**Tech Stack:** Python 3 · pytest · pytest-playwright（同步 API）· allure-pytest · requests · PyYAML

**设计依据:** `docs/superpowers/specs/2026-06-03-ui-test-framework-design.md`

**运行前提（执行 E2E 任务前必须满足）:**
1. 后端带后门启动在 8082：test profile + `--ecommerce.test-backdoor.enabled=true`
2. 前端 Vite dev 起在 5173：`cd ecommerce-web && npm run dev`
3. seed 账号：`mysql -uroot -proot < api_test/scripts/seed_users.sql`（userId 100/200，各带默认地址）

**真实前端事实（来自源码勘探，写 Page Object 必须按此）:**
- 路由：`/login`、`/`(首页商品列表)、`/products/:id`、`/cart`、`/checkout`、`/orders`、`/orders/:id`
- 登录页输入框 placeholder：`13800000000`(手机号)、`请输入密码`(密码)；登录按钮文案 `登录`
- 商品卡片：`.kw-product-card`，整卡可点进详情；首页无独立加购按钮
- 详情页加购按钮文案 `加入购物车`；购物车页结算按钮 `去结算`；结算页提交按钮 `提交订单`
- 地址选择项 class `.kw-radio`，选中态加 `.on`
- 订单状态 badge class `.kw-badge`，文案映射：`待付款`(PENDING_PAYMENT)/`已付款`(PAID)/`配送中`(SHIPPED)/`已完成`(COMPLETED)/`退款中`(REFUNDING)
- 支付按钮文案 `模拟付款`；退款入口按钮 `申请退款`；退款弹窗内提交按钮 `提交申请`，原因填在 `textarea`
- 已登录态标志：导航栏出现 `我的` 按钮（未登录则是 `登录` 链接）

---

## File Structure

| 文件 | 职责 |
|------|------|
| `ui_test/requirements.txt` `pytest.ini` `.gitignore` `.env.example` | 工程配置 |
| `ui_test/config/{default,test}.yaml` | 多环境数据（前端/后端地址、账号、test_data） |
| `ui_test/core/config/loader.py` | 配置分层加载 + `Env` 包装对象 |
| `ui_test/core/auth/session_factory.py` | 后门换 token + 构造 storageState |
| `ui_test/core/reporting/allure_pw.py` | 失败时把 PW trace/截图/video 附进 Allure |
| `ui_test/core/reporting/lark_notifier.py` | 可选飞书汇总（默认关） |
| `ui_test/conftest.py` | pytest 选项 + fixtures（env / storage_states / browser_context_args / 页面工厂） |
| `ui_test/pages/base_page.py` | Page Object 基类 |
| `ui_test/pages/home_page.py` | 首页/商品列表 |
| `ui_test/pages/product_detail_page.py` | 商品详情 |
| `ui_test/pages/cart_page.py` | 购物车 |
| `ui_test/pages/checkout_page.py` | 结算/下单 |
| `ui_test/pages/order_detail_page.py` | 订单详情（含支付、退款弹窗） |
| `ui_test/pages/login_page.py` | 登录页（真实登录用例） |
| `ui_test/testcases/smoke/test_smoke.py` | 登录注入自证冒烟 |
| `ui_test/testcases/scenarios/test_shopping_flow.py` | 端到端购物主流程 |
| `ui_test/testcases/scenarios/test_login.py` | 真实登录用例 |
| `ui_test/tests_unit/test_loader.py` `test_session_factory.py` | 纯函数单测（不需浏览器） |

---

## Task 0: 工程脚手架与依赖

**Files:**
- Create: `ui_test/requirements.txt`, `ui_test/pytest.ini`, `ui_test/.gitignore`, `ui_test/.env.example`
- Create: 空 `__init__.py` 占位包目录

- [ ] **Step 1: 创建目录骨架**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习
mkdir -p ui_test/{config,core/config,core/auth,core/reporting,pages,testcases/smoke,testcases/scenarios,tests_unit,reports}
touch ui_test/core/__init__.py ui_test/core/config/__init__.py ui_test/core/auth/__init__.py ui_test/core/reporting/__init__.py ui_test/pages/__init__.py ui_test/testcases/__init__.py ui_test/testcases/smoke/__init__.py ui_test/testcases/scenarios/__init__.py
```

- [ ] **Step 2: 写 `ui_test/requirements.txt`**

```
pytest==8.2.0
pytest-playwright==0.5.2
allure-pytest==2.13.5
requests==2.31.0
PyYAML==6.0.1
python-dotenv==1.0.1
```

- [ ] **Step 3: 写 `ui_test/pytest.ini`**

```ini
[pytest]
testpaths = testcases tests_unit
python_files = test_*.py
python_classes = Test*
python_functions = test_*
addopts = -ra --strict-markers --tb=short
markers =
    smoke: 冒烟（已登录态秒进）
    scenario: 端到端场景
    login: 真实登录页用例
log_cli = true
log_cli_level = INFO
```

- [ ] **Step 4: 写 `ui_test/.gitignore`**

```
reports/
test-results/
.env
__pycache__/
*.pyc
.pytest_cache/
```

- [ ] **Step 5: 写 `ui_test/.env.example`**

```
# 复制为 .env（已 gitignore）。仅在需要覆盖默认值时设置。
UI_TEST_ENV=test
UI_FRONTEND_URL=http://localhost:5173
UI_BACKEND_URL=http://localhost:8082
NOTIFY_LARK_WEBHOOK=
```

- [ ] **Step 6: 安装依赖与浏览器**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习/ui_test
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```
Expected: pip 安装成功；`playwright install` 下载 chromium 完成。

- [ ] **Step 7: 验证 pytest 能收集（暂无用例）**

Run: `cd ui_test && pytest --collect-only`
Expected: 退出码 5（no tests collected）或 0，无 import 错误。

- [ ] **Step 8: Commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add ui_test/requirements.txt ui_test/pytest.ini ui_test/.gitignore ui_test/.env.example ui_test/core ui_test/pages ui_test/testcases
git commit -m "chore(ui-test): 工程脚手架与依赖"
```

---

## Task 1: 多环境配置加载（core/config/loader.py）

**Files:**
- Create: `ui_test/config/default.yaml`, `ui_test/config/test.yaml`
- Create: `ui_test/core/config/loader.py`
- Test: `ui_test/tests_unit/test_loader.py`

- [ ] **Step 1: 写 `ui_test/config/default.yaml`**

```yaml
frontend:
  base_url: http://localhost:5173
backend:
  http_base_url: http://localhost:8082
  test_login_path: /api/internal/test/login-as
users: {}
test_data: {}
```

- [ ] **Step 2: 写 `ui_test/config/test.yaml`**

```yaml
users:
  normal: { id: 100, role: USER,  phone: "13800000100", password: Admin1234 }
  vip:    { id: 200, role: USER,  phone: "13800000200", password: Admin1234 }
  admin:  { id: 1,   role: ADMIN, phone: "13800000000", password: Admin1234 }
test_data:
  refund_reason: "不想要了"
```

- [ ] **Step 3: 写失败测试 `ui_test/tests_unit/test_loader.py`**

```python
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.config.loader import load_config


def test_load_test_env_merges_defaults_and_overrides():
    env = load_config("test")
    assert env.name == "test"
    assert env.frontend_url == "http://localhost:5173"
    assert env.backend_url == "http://localhost:8082"
    assert env.test_login_path == "/api/internal/test/login-as"
    assert env.users["normal"]["id"] == 100
    assert env.users["normal"]["role"] == "USER"


def test_env_var_overrides_frontend_url(monkeypatch):
    monkeypatch.setenv("UI_FRONTEND_URL", "http://127.0.0.1:9999")
    env = load_config("test")
    assert env.frontend_url == "http://127.0.0.1:9999"
```

- [ ] **Step 4: 运行测试确认失败**

Run: `cd ui_test && pytest tests_unit/test_loader.py -v`
Expected: FAIL（`ModuleNotFoundError: core.config.loader` 或 import 错误）

- [ ] **Step 5: 实现 `ui_test/core/config/loader.py`**

```python
from __future__ import annotations

import os
from pathlib import Path

import yaml

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
except Exception:
    pass

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"


def _deep_merge(base: dict, override: dict) -> dict:
    out = dict(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


class Env:
    """对 config dict 的只读包装，提供属性访问。"""

    def __init__(self, cfg: dict):
        self._c = cfg

    @property
    def name(self) -> str:
        return self._c["_env"]

    @property
    def frontend_url(self) -> str:
        return self._c["frontend"]["base_url"]

    @property
    def backend_url(self) -> str:
        return self._c["backend"]["http_base_url"]

    @property
    def test_login_path(self) -> str:
        return self._c["backend"]["test_login_path"]

    @property
    def users(self) -> dict:
        return self._c.get("users") or {}

    @property
    def test_data(self) -> dict:
        return self._c.get("test_data") or {}


def load_config(env: str | None = None) -> Env:
    env = env or os.getenv("UI_TEST_ENV") or "test"
    base = yaml.safe_load((CONFIG_DIR / "default.yaml").read_text()) or {}
    env_file = CONFIG_DIR / f"{env}.yaml"
    if env_file.exists():
        base = _deep_merge(base, yaml.safe_load(env_file.read_text()) or {})
    base["_env"] = env
    if os.getenv("UI_FRONTEND_URL"):
        base["frontend"]["base_url"] = os.environ["UI_FRONTEND_URL"]
    if os.getenv("UI_BACKEND_URL"):
        base["backend"]["http_base_url"] = os.environ["UI_BACKEND_URL"]
    return Env(base)
```

- [ ] **Step 6: 运行测试确认通过**

Run: `cd ui_test && pytest tests_unit/test_loader.py -v`
Expected: 2 passed

- [ ] **Step 7: Commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add ui_test/config ui_test/core/config/loader.py ui_test/tests_unit/test_loader.py
git commit -m "feat(ui-test): 多环境配置加载 loader + Env"
```

---

## Task 2: 后门换 token 与 storageState（core/auth/session_factory.py）

**Files:**
- Create: `ui_test/core/auth/session_factory.py`
- Test: `ui_test/tests_unit/test_session_factory.py`

- [ ] **Step 1: 写失败测试 `ui_test/tests_unit/test_session_factory.py`**

```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.auth.session_factory import build_storage_state


def test_build_storage_state_shape():
    state = build_storage_state(
        frontend_url="http://localhost:5173",
        token="tok-abc",
        user_id=100,
        role="USER",
    )
    assert state["cookies"] == []
    origin = state["origins"][0]
    assert origin["origin"] == "http://localhost:5173"
    kv = {item["name"]: item["value"] for item in origin["localStorage"]}
    assert kv == {"token": "tok-abc", "userId": "100", "role": "USER"}
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd ui_test && pytest tests_unit/test_session_factory.py -v`
Expected: FAIL（import 错误）

- [ ] **Step 3: 实现 `ui_test/core/auth/session_factory.py`**

```python
from __future__ import annotations

import requests


def backdoor_token(env, user_id: int) -> str:
    """照搬 api_test：用后门 login-as 免密换 token。"""
    url = f"{env.backend_url}{env.test_login_path}"
    resp = requests.post(url, params={"userId": user_id}, timeout=(5, 30))
    if resp.status_code != 200:
        raise RuntimeError(f"backdoor login HTTP {resp.status_code}: {resp.text[:300]}")
    body = resp.json()
    if body.get("code") != 0:
        raise RuntimeError(f"backdoor login biz error userId={user_id}: {body}")
    return body["data"]["token"]


def build_storage_state(*, frontend_url: str, token: str, user_id: int, role: str) -> dict:
    """构造 Playwright storageState：把前端登录态三件套写进 localStorage。

    前端 main.ts 的 restoreFromStorage() 读取 token/userId/role，
    page 一打开即恢复为已登录态。
    """
    return {
        "cookies": [],
        "origins": [{
            "origin": frontend_url,
            "localStorage": [
                {"name": "token", "value": token},
                {"name": "userId", "value": str(user_id)},
                {"name": "role", "value": role},
            ],
        }],
    }
```

- [ ] **Step 4: 运行测试确认通过**

Run: `cd ui_test && pytest tests_unit/test_session_factory.py -v`
Expected: 1 passed

- [ ] **Step 5: Commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add ui_test/core/auth/session_factory.py ui_test/tests_unit/test_session_factory.py
git commit -m "feat(ui-test): 后门换 token + 构造 storageState"
```

---

## Task 3: conftest fixtures（env / storage_states / 登录态注入）

**Files:**
- Create: `ui_test/conftest.py`

- [ ] **Step 1: 写 `ui_test/conftest.py`**

```python
"""ui_test 顶层 conftest：pytest 选项与 fixtures。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402

from core.config.loader import load_config  # noqa: E402
from core.auth.session_factory import backdoor_token, build_storage_state  # noqa: E402


def pytest_addoption(parser):
    parser.addoption("--env", action="store", default=None,
                     help="环境名：dev / test（默认 UI_TEST_ENV 或 'test'）")
    parser.addoption("--lark-notify", action="store", default="off",
                     help="on / off，session 结束是否推飞书卡片（默认 off）")


@pytest.fixture(scope="session")
def env(request):
    return load_config(request.config.getoption("--env"))


@pytest.fixture(scope="session")
def storage_states(env):
    """每个 yaml 账号换一次 token，生成 storageState，session 缓存。"""
    return {
        key: build_storage_state(
            frontend_url=env.frontend_url,
            token=backdoor_token(env, meta["id"]),
            user_id=meta["id"],
            role=meta["role"],
        )
        for key, meta in env.users.items()
    }


@pytest.fixture
def browser_context_args(browser_context_args, env, storage_states):
    """覆盖 pytest-playwright 原生 fixture：默认 normal 已登录态 + base_url。

    context 仍由插件托管，--tracing/--video/--screenshot 自动生效。
    """
    return {
        **browser_context_args,
        "base_url": env.frontend_url,
        "storage_state": storage_states["normal"],
    }
```

- [ ] **Step 2: 验证 conftest 可加载（仍无用例）**

Run: `cd ui_test && pytest --collect-only -q`
Expected: 退出码 0/5，无 import / fixture 定义错误。

- [ ] **Step 3: Commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add ui_test/conftest.py
git commit -m "feat(ui-test): conftest fixtures（env/storage_states/登录态注入）"
```

---

## Task 4: base_page + 登录注入自证冒烟

> 本任务起需要**后端(8082 带后门) + 前端(5173) + seed 账号**已就绪（见计划顶部运行前提）。

**Files:**
- Create: `ui_test/pages/base_page.py`
- Create: `ui_test/testcases/smoke/test_smoke.py`

- [ ] **Step 1: 写 `ui_test/pages/base_page.py`**

```python
from __future__ import annotations

from playwright.sync_api import Page


class BasePage:
    path: str = "/"   # 相对路径；context 已配 base_url

    def __init__(self, page: Page):
        self.page = page

    def open(self):
        self.page.goto(self.path)
        return self
```

- [ ] **Step 2: 写冒烟 `ui_test/testcases/smoke/test_smoke.py`**

```python
import allure
from playwright.sync_api import Page, expect


@allure.feature("登录态注入")
def test_injected_session_is_logged_in(page: Page):
    """storageState 注入 normal 账号后打开首页，导航栏应出现"我的"（已登录标志）。"""
    page.goto("/")
    expect(page.get_by_role("button", name="我的")).to_be_visible()
```

- [ ] **Step 3: 运行冒烟（红绿验证：登录注入链路是否打通）**

Run: `cd ui_test && pytest testcases/smoke/test_smoke.py -v --browser chromium`
Expected: PASS。若 FAIL（出现"登录"链接而非"我的"），说明 storageState 未生效——检查后端后门是否开启、seed 账号是否存在、前端是否在 5173。

- [ ] **Step 4: Commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add ui_test/pages/base_page.py ui_test/testcases/smoke/test_smoke.py
git commit -m "test(ui-test): base_page + 登录注入自证冒烟"
```

---

## Task 5: 购物前段 Page Objects（首页 / 详情 / 购物车）

**Files:**
- Create: `ui_test/pages/home_page.py`, `ui_test/pages/product_detail_page.py`, `ui_test/pages/cart_page.py`

- [ ] **Step 1: 写 `ui_test/pages/home_page.py`**

```python
from __future__ import annotations

from playwright.sync_api import expect

from pages.base_page import BasePage


class HomePage(BasePage):
    path = "/"

    def open_first_product(self):
        """点击第一张商品卡片进入详情页。返回 ProductDetailPage。"""
        from pages.product_detail_page import ProductDetailPage
        card = self.page.locator(".kw-product-card").first
        expect(card).to_be_visible()
        card.click()
        self.page.wait_for_url("**/products/**")
        return ProductDetailPage(self.page)
```

- [ ] **Step 2: 写 `ui_test/pages/product_detail_page.py`**

```python
from __future__ import annotations

from playwright.sync_api import expect

from pages.base_page import BasePage


class ProductDetailPage(BasePage):
    def add_to_cart(self):
        """点击"加入购物车"。前端加购成功后按钮文案从"加入中…"恢复为"加入购物车"。"""
        btn = self.page.get_by_role("button", name="加入购物车")
        expect(btn).to_be_visible()
        btn.click()
        # 等待加购完成（按钮从"加入中…"恢复）
        expect(self.page.get_by_role("button", name="加入购物车")).to_be_enabled()
        return self
```

- [ ] **Step 3: 写 `ui_test/pages/cart_page.py`**

```python
from __future__ import annotations

from playwright.sync_api import expect

from pages.base_page import BasePage


class CartPage(BasePage):
    path = "/cart"

    def expect_not_empty(self):
        """购物车有商品时存在"去结算"按钮（空车时显示"去逛逛"）。"""
        expect(self.page.get_by_role("button", name="去结算")).to_be_visible()
        return self

    def goto_checkout(self):
        from pages.checkout_page import CheckoutPage
        self.page.get_by_role("button", name="去结算").click()
        self.page.wait_for_url("**/checkout")
        return CheckoutPage(self.page)
```

- [ ] **Step 4: 静态校验导入无误**

Run: `cd ui_test && python -c "import sys; sys.path.insert(0,'.'); from pages.home_page import HomePage; from pages.product_detail_page import ProductDetailPage; from pages.cart_page import CartPage; print('ok')"`
Expected: 输出 `ok`

- [ ] **Step 5: Commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add ui_test/pages/home_page.py ui_test/pages/product_detail_page.py ui_test/pages/cart_page.py
git commit -m "feat(ui-test): Page Objects 首页/详情/购物车"
```

---

## Task 6: 购物后段 Page Objects（结算 / 订单详情含支付退款）

**Files:**
- Create: `ui_test/pages/checkout_page.py`, `ui_test/pages/order_detail_page.py`

- [ ] **Step 1: 写 `ui_test/pages/checkout_page.py`**

```python
from __future__ import annotations

from playwright.sync_api import expect

from pages.base_page import BasePage


class CheckoutPage(BasePage):
    path = "/checkout"

    def select_first_address(self):
        """选中第一个收货地址（seed 账号已带默认地址）。"""
        radio = self.page.locator(".kw-radio").first
        expect(radio).to_be_visible()
        radio.click()
        return self

    def place_order(self):
        """提交订单，成功后前端跳转 /orders/:id。返回 OrderDetailPage。"""
        from pages.order_detail_page import OrderDetailPage
        self.page.get_by_role("button", name="提交订单").click()
        self.page.wait_for_url("**/orders/**")
        return OrderDetailPage(self.page)
```

- [ ] **Step 2: 写 `ui_test/pages/order_detail_page.py`**

```python
from __future__ import annotations

from playwright.sync_api import Locator, expect

from pages.base_page import BasePage


class OrderDetailPage(BasePage):
    def status_badge(self) -> Locator:
        """订单状态 badge（OrderStatusTag 渲染为 .kw-badge）。"""
        return self.page.locator(".kw-badge").first

    def pay(self):
        """点击"模拟付款"（PENDING_PAYMENT 状态可见）。"""
        self.page.get_by_role("button", name="模拟付款").click()
        return self

    def apply_refund(self, reason: str):
        """PAID 状态点"申请退款"→ 弹窗填原因 → "提交申请"。"""
        self.page.get_by_role("button", name="申请退款").click()
        textarea = self.page.locator("textarea")
        expect(textarea).to_be_visible()
        textarea.fill(reason)
        self.page.get_by_role("button", name="提交申请").click()
        return self
```

- [ ] **Step 3: 静态校验导入无误**

Run: `cd ui_test && python -c "import sys; sys.path.insert(0,'.'); from pages.checkout_page import CheckoutPage; from pages.order_detail_page import OrderDetailPage; print('ok')"`
Expected: 输出 `ok`

- [ ] **Step 4: Commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add ui_test/pages/checkout_page.py ui_test/pages/order_detail_page.py
git commit -m "feat(ui-test): Page Objects 结算/订单详情（含支付退款）"
```

---

## Task 7: 端到端购物主流程用例

**Files:**
- Create: `ui_test/testcases/scenarios/test_shopping_flow.py`

- [ ] **Step 1: 写端到端用例 `ui_test/testcases/scenarios/test_shopping_flow.py`**

```python
import allure
import pytest
from playwright.sync_api import Page, expect

from pages.home_page import HomePage
from pages.cart_page import CartPage


@allure.feature("购物主流程")
@pytest.mark.scenario
def test_browse_to_refund(page: Page, env):
    """浏览 → 加购 → 下单 → 支付 → 退款，全程纯 UI 断言。"""
    # 浏览 → 加购
    detail = HomePage(page).open().open_first_product()
    detail.add_to_cart()

    # 购物车 → 结算下单
    checkout = CartPage(page).open().expect_not_empty().goto_checkout()
    order = checkout.select_first_address().place_order()

    # 下单后：待付款
    expect(order.status_badge()).to_have_text("待付款")

    # 支付 → 已付款
    order.pay()
    expect(order.status_badge()).to_have_text("已付款")

    # 退款 → 退款中
    order.apply_refund(reason=env.test_data["refund_reason"])
    expect(order.status_badge()).to_have_text("退款中")
```

- [ ] **Step 2: 运行端到端用例**

Run: `cd ui_test && pytest testcases/scenarios/test_shopping_flow.py -v --browser chromium`
Expected: PASS（1 passed）。若某步定位失败，用 `pytest ... --headed --slowmo 500` 观察，并用 `playwright codegen http://localhost:5173` 校准对应选择器。

- [ ] **Step 3: Commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add ui_test/testcases/scenarios/test_shopping_flow.py
git commit -m "test(ui-test): 端到端购物主流程（浏览→加购→下单→支付→退款）"
```

---

## Task 8: 登录页 Page Object + 真实登录用例

**Files:**
- Create: `ui_test/pages/login_page.py`, `ui_test/testcases/scenarios/test_login.py`

- [ ] **Step 1: 写 `ui_test/pages/login_page.py`**

```python
from __future__ import annotations

from pages.base_page import BasePage


class LoginPage(BasePage):
    path = "/login"

    def login(self, phone: str, password: str):
        """走真实登录表单（不走 storageState 注入）。"""
        self.page.get_by_placeholder("13800000000").fill(phone)
        self.page.get_by_placeholder("请输入密码").fill(password)
        self.page.get_by_role("button", name="登录").click()
        self.page.wait_for_url("**/")
        return self
```

- [ ] **Step 2: 写真实登录用例 `ui_test/testcases/scenarios/test_login.py`**

真实登录用例不能用注入的 storageState，需用干净 context。通过覆盖 `browser_context_args` 去掉 storage_state：

```python
import allure
import pytest
from playwright.sync_api import Page, expect

from pages.login_page import LoginPage


@pytest.fixture
def browser_context_args(browser_context_args, env):
    """本文件用干净 context（无登录态），以验证真实登录流程。"""
    args = dict(browser_context_args)
    args.pop("storage_state", None)
    args["base_url"] = env.frontend_url
    return args


@allure.feature("登录")
@pytest.mark.login
def test_real_login_success(page: Page, env):
    LoginPage(page).open().login(
        phone=env.users["normal"]["phone"],
        password=env.users["normal"]["password"],
    )
    expect(page.get_by_role("button", name="我的")).to_be_visible()


@allure.feature("登录")
@pytest.mark.login
def test_real_login_wrong_password_stays(page: Page, env):
    page.goto("/login")
    page.get_by_placeholder("13800000000").fill(env.users["normal"]["phone"])
    page.get_by_placeholder("请输入密码").fill("WrongPass999")
    page.get_by_role("button", name="登录").click()
    # 密码错误：仍停留在登录页，登录按钮可见
    expect(page.get_by_role("button", name="登录")).to_be_visible()
```

- [ ] **Step 3: 运行登录用例**

Run: `cd ui_test && pytest testcases/scenarios/test_login.py -v --browser chromium`
Expected: 2 passed

- [ ] **Step 4: Commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add ui_test/pages/login_page.py ui_test/testcases/scenarios/test_login.py
git commit -m "test(ui-test): 登录页 Page Object + 真实登录用例"
```

---

## Task 9: Allure + Playwright 诊断桥接

**Files:**
- Create: `ui_test/core/reporting/allure_pw.py`
- Modify: `ui_test/conftest.py`（导入并注册 hook）

- [ ] **Step 1: 写 `ui_test/core/reporting/allure_pw.py`**

```python
from __future__ import annotations

from pathlib import Path

import allure
import pytest


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """用例失败时，把 pytest-playwright 产出的 trace/截图/video 附进 Allure。

    pytest-playwright 在 --tracing/--video/--screenshot 开启时，把产物写到
    `test-results/<test-id>/` 下。这里失败后扫描该目录做 allure.attach。
    """
    outcome = yield
    report = outcome.get_result()
    if report.when != "call" or not report.failed:
        return

    results_dir = Path(item.config.rootpath) / "test-results"
    if not results_dir.exists():
        return

    # 取最近修改的产物目录（对应当前失败用例）
    candidates = sorted(results_dir.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not candidates:
        return
    art_dir = candidates[0]

    for png in art_dir.rglob("*.png"):
        _attach(png, allure.attachment_type.PNG)
    for webm in art_dir.rglob("*.webm"):
        _attach(webm, allure.attachment_type.WEBM)
    for zipf in art_dir.rglob("trace.zip"):
        _attach(zipf, None, name="playwright-trace.zip")


def _attach(path: Path, attachment_type, name: str | None = None):
    try:
        allure.attach.file(
            str(path),
            name=name or path.name,
            attachment_type=attachment_type,
        )
    except Exception:
        pass
```

- [ ] **Step 2: 在 `ui_test/conftest.py` 顶部注册 hook**

在 `import pytest` 之后追加一行，使 hook 被加载：

```python
from core.reporting import allure_pw  # noqa: E402,F401  注册失败诊断 hook
```

并在文件中新增一个把 hook 转发给 pytest 的桥接（conftest 必须暴露 hook 函数）。在 conftest.py 末尾追加：

```python
def pytest_runtest_makereport(item, call):
    # 委托给 reporting 模块的实现（hookwrapper）
    return None
```

> 说明：pytest 只在 conftest/插件顶层收集 hook。为确保 `allure_pw` 的 hookwrapper 生效，改为在 conftest 中直接定义。删除上面的占位转发，改用 Step 3。

- [ ] **Step 3: 修正——直接把 hook 定义在 conftest（删除 Step 2 的占位转发）**

把 `allure_pw.py` 的 `pytest_runtest_makereport` 函数体整体复制进 `conftest.py` 末尾（pytest 保证收集 conftest 顶层 hook），并在 conftest 顶部加 `import allure` 与 `from pathlib import Path`。最终 conftest.py 末尾内容：

```python
import allure  # noqa: E402
from pathlib import Path as _Path  # noqa: E402


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when != "call" or not report.failed:
        return
    results_dir = _Path(item.config.rootpath) / "test-results"
    if not results_dir.exists():
        return
    candidates = sorted(results_dir.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not candidates:
        return
    art_dir = candidates[0]
    for png in art_dir.rglob("*.png"):
        _attach_file(png, allure.attachment_type.PNG)
    for webm in art_dir.rglob("*.webm"):
        _attach_file(webm, allure.attachment_type.WEBM)
    for zipf in art_dir.rglob("trace.zip"):
        _attach_file(zipf, None, name="playwright-trace.zip")


def _attach_file(path, attachment_type, name=None):
    try:
        allure.attach.file(str(path), name=name or path.name, attachment_type=attachment_type)
    except Exception:
        pass
```

> `core/reporting/allure_pw.py` 保留作为文档/可复用参考；实际生效的是 conftest 中的副本。`from core.reporting import allure_pw` 那行可移除以避免重复注册。

- [ ] **Step 4: 制造一个临时失败验证诊断产物入 Allure**

Run:
```bash
cd ui_test
pytest testcases/smoke/test_smoke.py -v --browser chromium \
  --tracing=retain-on-failure --video=retain-on-failure --screenshot=only-on-failure \
  --alluredir=reports/allure-results -k test_injected_session_is_logged_in
```
Expected: 该用例 PASS（无产物）。再临时把断言改成 `name="不存在的按钮"` 跑一次，确认 FAIL 且 `reports/allure-results` 内出现附件；验证后改回。

- [ ] **Step 5: Commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add ui_test/core/reporting/allure_pw.py ui_test/conftest.py
git commit -m "feat(ui-test): Allure 桥接 Playwright trace/截图/video"
```

---

## Task 10: 可选飞书通知 + README + 验收

**Files:**
- Create: `ui_test/core/reporting/lark_notifier.py`, `ui_test/README.md`
- Modify: `ui_test/conftest.py`（sessionfinish 调用）

- [ ] **Step 1: 写 `ui_test/core/reporting/lark_notifier.py`**

```python
from __future__ import annotations

import os

import requests


def maybe_notify(session, env_name: str):
    """session 结束汇总卡片。默认关闭，仅 --lark-notify=on 且配置了 webhook 时发送。"""
    if session.config.getoption("--lark-notify") != "on":
        return
    webhook = os.getenv("NOTIFY_LARK_WEBHOOK", "").strip()
    if not webhook:
        return
    reporter = session.config.pluginmanager.get_plugin("terminalreporter")
    stats = reporter.stats if reporter else {}
    passed = len(stats.get("passed", []))
    failed = len(stats.get("failed", []))
    text = f"[UI 自动化 · {env_name}] 通过 {passed} · 失败 {failed}"
    try:
        requests.post(webhook, json={"msg_type": "text", "content": {"text": text}}, timeout=10)
    except Exception:
        pass
```

- [ ] **Step 2: 在 `ui_test/conftest.py` 末尾追加 sessionfinish**

```python
def pytest_sessionfinish(session, exitstatus):
    try:
        from core.reporting.lark_notifier import maybe_notify
        env_name = session.config.getoption("--env") or "test"
        maybe_notify(session, env_name)
    except Exception:
        pass
```

- [ ] **Step 3: 写 `ui_test/README.md`**

````markdown
# ui_test — UI 自动化测试框架

基于 **pytest + pytest-playwright + Allure** 的 UI E2E 框架，针对 `ecommerce-web`。
沿用 `api_test` 的多环境配置、后门免密登录、Allure 报告理念，代码独立。

设计文档：`docs/superpowers/specs/2026-06-03-ui-test-framework-design.md`

## 运行前提
1. 后端带后门启动在 8082：test profile + `--ecommerce.test-backdoor.enabled=true`
2. 前端 dev 起在 5173：`cd ecommerce-web && npm run dev`
3. seed 账号：`mysql -uroot -proot < api_test/scripts/seed_users.sql`

## 安装
```bash
cd ui_test && python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

## 运行
```bash
pytest --env=test                                   # 全量
pytest --env=test -m smoke                          # 冒烟
pytest --env=test -m scenario                       # 端到端购物主流程
pytest --env=test --headed --slowmo 300             # 有头调试
pytest --env=test --browser firefox                 # 跨浏览器
pytest --env=test --tracing=retain-on-failure \
  --video=retain-on-failure --screenshot=only-on-failure \
  --alluredir=reports/allure-results                # 带诊断 + Allure
allure serve reports/allure-results
```

## 设计要点
- **登录态注入**：后门 `login-as` 换 token → storageState 写 localStorage，秒级已登录。
- **Page Object**：`pages/` 每页一个类，方法=用户动作；业务断言留用例。
- **纯 UI 断言**：`expect(locator)` web-first，自动等待，零 sleep。
- **多环境**：`--env` + `config/{default,test}.yaml` + 环境变量覆盖。
````

- [ ] **Step 4: 全量验收回归**

Run:
```bash
cd ui_test
pytest --env=test --browser chromium \
  --tracing=retain-on-failure --screenshot=only-on-failure \
  --alluredir=reports/allure-results
```
Expected：smoke 1 + scenario 1 + login 2 全绿。对照 v1 验收清单（spec 第 11 节）。

- [ ] **Step 5: Commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add ui_test/core/reporting/lark_notifier.py ui_test/conftest.py ui_test/README.md
git commit -m "feat(ui-test): 可选飞书通知 + README + 验收回归"
```

---

## Self-Review（计划编写者已执行）

**Spec coverage：**
- D1 Python 独立 pytest-playwright → Task 0；D2 后门注入+真实登录 → Task 2/3/4 + Task 8；D3 用户端购物主流程 → Task 5/6/7；D4 纯 UI 断言 → 全用例用 `expect`，无 db 层；D5 Allure+PW 诊断+可选飞书 → Task 9/10。多环境 → Task 1。✓ 全覆盖。

**Placeholder scan：** 无 TBD/TODO；所有步骤含真实代码、命令、预期输出。Task 9 Step 2→3 是“先给直观写法再修正为正确写法”的有意演进，最终代码完整。

**Type consistency：** `Env` 属性（frontend_url/backend_url/test_login_path/users/test_data/name）在 loader 定义、conftest 与用例一致使用；`build_storage_state` 签名 Task 2 定义、Task 3 调用一致；Page Object 方法名（open/open_first_product/add_to_cart/expect_not_empty/goto_checkout/select_first_address/place_order/status_badge/pay/apply_refund/login）在定义与用例引用处一致。✓

**已知风险（执行时留意）：** 真实选择器以源码勘探为准，若前端有改动需用 `playwright codegen` 校准；订单状态文案以 OrderStatusTag 实际渲染为准（待付款/已付款/退款中）。
