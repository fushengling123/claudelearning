# UI 自动化测试框架设计（ui_test）

- 日期：2026-06-03
- 状态：设计已确认，待转实施计划
- 范围：基于 `api_test` 的架构理念，新建独立的 Playwright UI 自动化框架，针对 `ecommerce-web`（Vue 3 + Vite SPA）

---

## 1. 背景与目标

仓库已有成熟的接口自动化框架 `api_test`（pytest + requests/gRPC + Allure + 跨存储断言）。现需要一套 **UI 自动化框架**，对 `ecommerce-web` 前端做端到端验证。

要求：
- **基于 `api_test` 的架构理念**：多环境配置分层、Allure 报告、后门免密登录，三者照搬其设计。
- **Page Object 模式**：每个页面一个类，方法 = 用户动作。
- **最大程度使用 Playwright 原生特性**：浏览器生命周期、自动等待、web-first 断言、trace/video/screenshot、跨浏览器、storageState 登录态复用，全部用原生能力，不重复造轮子。

非目标（v1 不做）：登录/注册以外的真实表单流程深测、管理后台、个人中心、跨存储（MySQL/Redis）断言、并发执行、CI 实际接入。

---

## 2. 设计决策记录

| # | 决策 | 选择 | 理由 |
|---|------|------|------|
| D1 | 语言 / 集成方式 | **Python + pytest-playwright，独立项目** | 与 `api_test` 同栈、风格一致；独立目录互不影响。"基于 api_test" = 沿用架构与模式，代码各自独立。 |
| D2 | 登录态建立 | **后门注入为主 + 少量真实登录** | 多数用例用后门 `login-as` 换 token 注入 localStorage，秒级进入已登录态；另留少量用例走真实登录页验证登录流程本身。 |
| D3 | v1 覆盖范围 | **仅用户端购物主流程** | 商品列表/详情 → 加购 → 结算下单 → 支付 → 订单详情 → 退款。对齐 api_test 的端到端 scenario，价值最高，范围可控。 |
| D4 | 断言深度 | **纯 UI 断言** | 只验证页面元素/文案/URL/跳转，不直连后端存储。职责单一，`ui_test` 无需 db 层。 |
| D5 | 报告 / 诊断 | **Allure + Playwright trace/截图/video + 可选飞书** | 报告体验与 api_test 一致；失败时 PW 诊断产物桥接进 Allure。 |

---

## 3. 架构总览

技术栈：Python `pytest` + `pytest-playwright`（官方插件，同步 API）+ `allure-pytest`。

**“参考 api_test” vs “用 Playwright 原生” 的边界：**

| 能力 | 来源 | 说明 |
|------|------|------|
| 多环境配置分层 | 照搬 api_test | `--env` + `config/{default,dev,test}.yaml` + `.env`；新增 `frontend.base_url` |
| 后门免密登录 | 照搬 api_test | 复用 `login-as` 后门换 token 的理念，重写一份 |
| Allure 报告 | 照搬 api_test | 失败附诊断，`core/reporting/` |
| 飞书汇总通知 | 照搬 api_test | 可选，默认关 |
| 浏览器生命周期 / context / page | Playwright 原生 | `page` fixture，不自管 |
| 登录态复用 | Playwright 原生 | `storageState` 注入 `browser_context_args` |
| 失败截图 / video / trace | Playwright 原生 | `--screenshot/--video/--tracing` 开关，再桥接进 Allure |
| 自动等待 / web-first 断言 | Playwright 原生 | `expect(locator).to_be_visible()`，杜绝 sleep |
| 跨浏览器 | Playwright 原生 | `--browser chromium/firefox/webkit` |
| 并发 | Playwright 原生 | `pytest-xdist`，v1 不开（留接口） |

**原则**：`core/` 只重建 api_test 独有的增量封装；凡 Playwright/pytest-playwright 已经做好的，一律用原生开关。

---

## 4. 目录结构

```
ui_test/
├── conftest.py                    # fixtures（对照 api_test/conftest.py）
├── pytest.ini  requirements.txt  .env.example  .gitignore
├── config/{default,dev,test}.yaml # 多环境（含 frontend.base_url / 账号 / 商品id）
├── core/                          # 只放 api_test 独有的增量封装
│   ├── config/loader.py           # 多环境加载（照搬思路）
│   ├── auth/session_factory.py    # 后门换 token → storageState
│   ├── reporting/allure_pw.py     # 把 PW 的 trace/截图/video 桥接进 Allure
│   ├── reporting/lark_notifier.py # 可选飞书汇总
│   └── errors.py
├── pages/                         # Page Object（对照 api_test 的 api/）
│   ├── base_page.py
│   ├── product_list_page.py  product_detail_page.py
│   ├── cart_page.py  checkout_page.py  order_detail_page.py  refund_page.py
│   └── login_page.py              # 真实登录用例用
├── testcases/
│   ├── smoke/test_smoke.py        # 已登录态秒进的冒烟
│   └── scenarios/test_shopping_flow.py  # 端到端购物主流程 + 真实登录
└── reports/                       # Allure 输出（gitignore）
```

---

## 5. 登录态机制（后门 → storageState）

前端登录态 = `localStorage` 的三个 key：`token` / `userId` / `role`；`main.ts` 启动时 `restoreFromStorage()` 读取。因此：

`core/auth/session_factory.py`：
```python
def backdoor_token(env, user_id) -> str:
    # 照搬 api_test：POST {backend}/api/internal/test/login-as?userId=X → data.token
    r = requests.post(f"{env.backend_url}{env.test_login_path}", params={"userId": user_id})
    return r.json()["data"]["token"]

def build_storage_state(*, frontend_url, token, user_id, role) -> dict:
    return {"cookies": [], "origins": [{
        "origin": frontend_url,
        "localStorage": [
            {"name": "token",  "value": token},
            {"name": "userId", "value": str(user_id)},
            {"name": "role",   "value": role},
        ],
    }]}
```

**role 来源说明**：`token` 来自后门；`userId / role` 取自 YAML 账号元数据（已知，不依赖后门返回）。三者凑齐 = 前端恢复登录态所需。page 一打开即已登录。

---

## 6. Page Object 与用例形态

**职责边界（对照 api_test 的 API Object）**：Page Object 只负责定位 + 动作 + 导航；业务断言留在用例里。区别：“等待型断言”（确认动作完成，如加购后等 toast）放 Page Object 内作同步点；“校验型断言”放用例。

`base_page.py`：
```python
class BasePage:
    path: str = "/"
    def __init__(self, page, base_url):
        self.page, self.base_url = page, base_url.rstrip("/")
    def open(self):
        self.page.goto(f"{self.base_url}{self.path}")
        return self
```

`cart_page.py`（样例）：
```python
class CartPage(BasePage):
    path = "/cart"
    def _row(self, name): return self.page.get_by_role("row", name=name)
    def set_quantity(self, name, qty):
        self._row(name).get_by_role("spinbutton").fill(str(qty)); return self
    def goto_checkout(self):
        self.page.get_by_role("button", name="去结算").click()
        return CheckoutPage(self.page, self.base_url)
    def expect_item_present(self, name):            # 等待型同步点
        expect(self._row(name)).to_be_visible(); return self
```

端到端用例 `testcases/scenarios/test_shopping_flow.py`：
```python
@allure.feature("购物主流程")
def test_browse_to_refund(shop_pages):
    products, cart, orders = shop_pages
    products.open().search("有机苹果").add_to_cart("有机苹果")
    checkout = cart.open().expect_item_present("有机苹果").goto_checkout()
    order = checkout.select_address("默认地址").place_order()
    expect(order.status_badge()).to_have_text("待支付")   # 业务断言留用例
    order.pay()
    expect(order.status_badge()).to_have_text("已支付")
    order.apply_refund(reason="不想要了")
    expect(order.refund_status()).to_have_text("退款中")
```

真实登录用例（少量，不走注入）：
```python
@allure.feature("登录")
def test_real_login_success(page, env):
    home = LoginPage(page, env.frontend_url).open().login("13800000100", "Admin1234")
    expect(home.user_menu()).to_be_visible()
```

**定位策略**：优先 role/text-based locator（抗重构）；Element Plus 难定位处，实施时用 `playwright codegen http://localhost:5173` 录制校准，必要时建议前端补少量 `data-testid`（独立 PR，不混入框架）。

---

## 7. fixture 体系

关键技巧：override `pytest-playwright` 原生的 `browser_context_args`，注入 `base_url` + 默认角色 storageState —— context 仍由插件托管，`--tracing/--video/--screenshot` 自动生效。

```python
@pytest.fixture(scope="session")
def env(request): return load_config(request.config.getoption("--env"))

@pytest.fixture(scope="session")
def storage_states(env):                      # 每个 yaml 账号换一次 token，session 缓存
    return {k: build_storage_state(frontend_url=env.frontend_url,
                token=backdoor_token(env, m["id"]), user_id=m["id"], role=m["role"])
            for k, m in env.users.items()}

@pytest.fixture
def browser_context_args(browser_context_args, env, storage_states):
    return {**browser_context_args, "base_url": env.frontend_url,
            "storage_state": storage_states["normal"]}

@pytest.fixture
def shop_pages(page, env):                    # page 来自插件，已带 storageState
    return (ProductListPage(page, env.frontend_url),
            CartPage(page, env.frontend_url),
            OrderDetailPage(page, env.frontend_url))
```

- **默认 normal 角色**：购物主流程用例直接拿插件原生 `page`，诊断产物自动托管。
- **切其他角色（admin/vip）**：提供 `logged_in_page(role)` 工厂（`browser.new_context(storage_state=...)`），这种自建 context 需手动 `context.tracing.start/stop`；v1 用户端主流程基本单角色，属少数派。
- **真实登录用例**：用插件原生 `page` fixture（干净 context），走 LoginPage 表单。

---

## 8. 多环境配置

`config/test.yaml`：
```yaml
frontend:
  base_url: http://localhost:5173      # Vite dev，代理 /api → 8082
backend:
  http_base_url: http://localhost:8082 # 后门换 token 用
  test_login_path: /api/internal/test/login-as
users:                                  # 只存环境数据，不含断言（照搬 api_test 原则）
  normal: { id: 100, role: USER,  phone: "13800000100", password: Admin1234 }
  vip:    { id: 200, role: USER,  phone: "13800000200", password: Admin1234 }
  admin:  { id: 1,   role: ADMIN, phone: "13800000000", password: Admin1234 }
test_data:
  product_name: "有机苹果"
  address_label: "默认地址"
```

优先级（照搬 api_test）：`CLI --env` > 环境变量 > `config/{env}.yaml` 覆盖 `default.yaml` > 默认值。`.env` 放敏感值、进 gitignore。

---

## 9. 报告与失败诊断

- **Allure**（照搬 api_test）：`pytest --alluredir=reports/allure-results` → `allure serve`。
- **Playwright 原生诊断**：`--tracing=retain-on-failure`、`--video=retain-on-failure`、`--screenshot=only-on-failure`，失败才留产物。
- **桥接（`core/reporting/allure_pw.py`）**：`pytest_runtest_makereport` hook（照搬 api_test 失败 hook 思路）在用例失败时把 PW 产物（trace.zip/截图/video）`allure.attach` 到对应用例。
- **可选飞书**（默认关）：`--lark-notify=on` 时 session 结束推汇总卡片。

---

## 10. 运行方式与启动前提

运行：
```bash
cd ui_test
playwright install chromium
pytest --env=test --alluredir=reports/allure-results
pytest --env=test -m smoke
pytest --env=test --headed --slowmo 300        # 有头调试
pytest --env=test --browser firefox            # 跨浏览器
allure serve reports/allure-results
```

E2E 运行前提（写进 README）：
1. **后端带后门启动**（test profile + `test-backdoor.enabled=true`）；
2. **前端 Vite dev 起在 5173**（`npm run dev`，代理 `/api`→8082）；
3. **seed 账号**：`mysql -uroot -proot < api_test/scripts/seed_users.sql`（复用 api_test 的 userId 100/200，框架间共享账号约定）。

---

## 11. 测试策略与 v1 验收清单

**框架自证**：先写 1 个最小冒烟 —— storageState 注入后打开首页，`expect(user_menu).to_be_visible()` 断言已登录。它跑通 = 登录注入 + 配置 + 报告全链路打通，作为后续用例地基。

v1 验收清单（对照 api_test）：
- [ ] `pytest -m smoke` 全绿（已登录态秒进）
- [ ] 端到端购物主流程 `test_browse_to_refund` 全绿
- [ ] 至少 1 个真实登录页用例
- [ ] 失败用例 Allure 内含 trace/截图/video
- [ ] 多环境 `--env` 生效（dev/test 切换）

---

## 12. CI 接入示例（snippet，v1 不实际接入）

照搬 api_test 做法：起后端（后门）+ 前端 dev + seed + `playwright install` + `pytest`，产物 `reports/allure-results` 归档。

---

## 13. 未来扩展（非 v1）

- 管理后台、个人中心/地址管理用例
- 跨存储断言（操作后查 MySQL/Redis）—— 届时引入 db 层
- `pytest-xdist` 并发（需先按 worker 分发不同商品 id 解决数据竞态）
- 跨浏览器矩阵（firefox/webkit）纳入 CI
- CI 实际接入
