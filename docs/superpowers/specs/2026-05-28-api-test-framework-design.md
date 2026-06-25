# 接口自动化测试框架 设计文档（spec）

- **状态**：Approved（pending implementation plan）
- **作者**：小小小帅哥
- **创建时间**：2026-05-28
- **代号目录**：`api_test/`
- **基线需求文档**：飞书 wiki [设计一个接口自动化框架](https://gqwdmfwk7m2.feishu.cn/wiki/GAwCwz2bMiRvAgkl5Q5cgE3InKf)

---

## 1. 目标与范围

为本仓库的电商演示系统（Spring Boot 后端 + Vue 前端）配套一个**纯后端接口自动化测试框架**，满足以下条件：

- 基于 **Python 3.10+ / pytest** 构建
- 同时支持 **HTTP / gRPC** 双协议测试
- 支持 **MySQL / Redis 跨存储断言**
- 多环境（dev / test / staging）、多账号
- 报告产出走 **Allure**，可选 **飞书 webhook** 通知
- 用例与 AI 协作友好：所有用例信息显式可见，便于阅读和生成
- 与现有 `ecommerce/` 后端 `test-backdoor` 后门接口（`POST /api/internal/test/login-as?userId=...`）集成，免密换 token

### 1.1 v1 范围

- 覆盖后端 **6 个业务域**（user / product / cart / order / inventory / refund）的 HTTP 接口
- 同时打通 **gRPC** 通道（项目 gRPC 服务端口 19090，开启 reflection），通过运行时 reflection 动态拉取 proto 描述
- Allure 报告 + 失败可复现机制
- 飞书 webhook 通知（默认关，需显式开启）

### 1.2 v1 明确不做（Out of Scope）

下列功能保留扩展点但 v1 不实现，避免 scope 蔓延：

- SOPS / Vault / KMS 配置加密（明文 yaml + `.env` + gitignore 足够当前阶段）
- MQ / WebSocket 客户端（连占位文件都不建）
- Faker 之外的业务数据工厂大全
- pytest-xdist 并发执行
- pytest-rerunfailures 失败重试
- Jenkins / GitLab CI / GitHub Actions 真实流水线接入（README 仅放 snippet 示例）
- 按用例 owner @ 人通知路由
- Allure 历史趋势图、Flaky 用例榜
- JSONSchema 强制校验所有响应（仅按需启用）

### 1.3 与原需求文档的偏离及理由

| 偏离点 | 原文档 | 本设计 | 理由 |
|--------|--------|--------|------|
| YAML 数据驱动用例 | 提供 `request` + `asserts[]` 驱动模式 | **取消**该模式，YAML 仅承载环境数据 | 用户反馈：YAML 驱动无法表达多接口串联场景，且参数和断言分散到 YAML 后调试困难。改用 API Object + 代码模式后理解和扩展都更直接 |
| HTTP 客户端 | 表中未给定（`httpx` 在示例中出现） | `requests` | 用户选定 |
| 依赖管理 | poetry / uv 二选一 | `pip + requirements.txt` | 用户选定，最小学习成本 |
| 配置加密 | SOPS / Vault / KMS 三选一 | 明文 yaml + `.env` | 项目当前为本地演示，敏感数据不出本机；保留 ConfigLoader 解密钩子位 |
| proto 加载 | "根据环境自动生成 proto 文件" | 运行时 gRPC reflection 动态拉取 | 项目后端已启用 reflection（`application.yml` 中 `grpc.server.reflection.enabled: true`），无需本地维护 proto |

---

## 2. 整体架构

```
testcases/                  用例层（pytest 函数 + API Object 顺序调用）
  ↓ 声明依赖
fixtures + conftest         编排层（session / module / function 级 fixture）
  ↓ 调用
api/                        API Object 层（每业务域一个类，方法=业务动作）
  ↓ 使用
core/                       基础设施层
  client/   http / grpc                  ← 协议
  auth/     token_pool / login_backdoor  ← 鉴权
  config/   loader（layered yaml）       ← 多环境
  db/       mysql / redis                ← 跨存储断言
  assertions/  jsonpath / schema / db    ← 断言扩展
  data/     yaml loader / faker / factory ← 数据驱动
  reporting/  allure / lark_webhook      ← 报告通知
```

**分层原则**：
- `testcases/` 只关心业务断言，不关心 URL / payload / 基本成功断言
- `api/` 封装业务动作，吸收基本成功断言（`assert_ok`），把关键 id 写 `context`
- `core/` 与业务解耦，只对 `api/` 提供协议、鉴权、配置、DB、断言、报告能力

---

## 3. 目录结构

```
api_test/
├── conftest.py                # 顶层 fixture（config / token_pool / clients / request_context / test_data）
├── pytest.ini                 # pytest 配置（marker 注册 / log / allure）
├── requirements.txt           # 依赖锁定
├── README.md
├── .env.example               # 敏感变量样本（真正的 .env 进 gitignore）
├── config/
│   ├── default.yaml           # 公共配置
│   ├── dev.yaml               # 开发环境
│   └── test.yaml              # 测试环境
├── core/
│   ├── client/
│   │   ├── base.py            # BaseClient 抽象
│   │   ├── http_client.py     # requests 实现
│   │   └── grpc_client.py     # grpcio + reflection 动态加载
│   ├── auth/
│   │   └── token_pool.py      # 后门换 token + 缓存
│   ├── config/
│   │   └── loader.py          # 多层级配置合并 + .env 加载
│   ├── db/
│   │   ├── mysql.py           # PyMySQL 连接池 + query helper
│   │   └── redis.py           # redis-py + RedisRecorder
│   ├── assertions/
│   │   ├── jsonpath.py
│   │   ├── jsonschema.py
│   │   └── db.py              # MySQL / Redis 断言
│   ├── data/
│   │   ├── yaml_loader.py     # 加载 config / test_data
│   │   └── factory.py         # Faker + 业务模板
│   ├── reporting/
│   │   ├── allure_hooks.py    # pytest 钩子，请求/响应自动 step
│   │   └── lark_notifier.py   # session_finish 钩子，可选
│   └── errors.py              # ApiClientError / AuthError / BizError
├── api/                       # API Object（业务动作封装）
│   ├── base.py                # BaseApi（持 client + context + assert_ok）
│   ├── user_api.py
│   ├── product_api.py
│   ├── cart_api.py
│   ├── order_api.py
│   ├── inventory_api.py
│   └── refund_api.py
├── fixtures/                  # 业务向 fixture（按域拆，可选）
│   └── ...                    # 复杂前置数据准备时单独拆分
├── testcases/
│   ├── http/
│   │   ├── test_user.py
│   │   ├── test_product.py
│   │   ├── test_cart.py
│   │   ├── test_order.py
│   │   ├── test_inventory.py
│   │   └── test_refund.py
│   ├── grpc/
│   │   └── test_user_grpc.py
│   └── scenarios/
│       └── test_full_payment_flow.py
├── scripts/
│   └── seed_data.sql          # 测试基础数据（admin / user_normal / user_vip 账号、商品）
└── reports/                   # Allure 结果输出（gitignore）
```

---

## 4. 协议客户端

### 4.1 BaseClient（`core/client/base.py`）

抽象出 `request(method, target, **kwargs) -> Response` 单方法，HTTP / gRPC 子类各自实现。统一异常族：

- `ApiClientError`：连接 / 超时 / 协议级失败
- `AuthError`：401 / token 过期
- `BizError(code, msg)`：业务码非 0（由 `BaseApi.assert_ok` 解析后抛出，供"应失败"用例 `pytest.raises` 捕获）

### 4.2 HTTP Client（`core/client/http_client.py`）

- 基于 `requests.Session`，连接池复用、cookie 持久
- 默认 5s connect / 30s read 超时；可配置覆盖
- 自动注入 `Authorization: Bearer <token>`（token 由构造参数传入，来自 token_pool）
- 每次请求记录 `elapsed_ms`，自动落 Allure step（见 §8）
- 不实现自动重试（v1 用户已确认不上 pytest-rerunfailures）

### 4.3 gRPC Client（`core/client/grpc_client.py`）

- 基于 `grpcio` + `grpc_reflection.v1alpha`
- 启动时连接 `<config.grpc_endpoint>`，调用 `ServerReflection.ServerReflectionInfo` 获取 `FileDescriptorProto`
- 通过 `google.protobuf.descriptor_pool.DescriptorPool` + `descriptor_pb2` + `symbol_database` 动态构造 message 类，**缓存在进程内**
- 调用形式（dict-in / dict-out）：

```python
resp = grpc_client.call("user.UserService", "Login", {"username": "...", "password": "..."})
```

- 通过 metadata 注入 token：`("authorization", f"Bearer {token}")`，与项目 `JwtServerInterceptor` 配合
- 与 HTTP 相同的 Allure step 行为（见 §8）

**dict-in/dict-out 的权衡**：
- 优点：proto 变更对用例透明；用例与 proto 解耦
- 缺点：IDE 没有补全；非法字段在调用时才报错

---

## 5. 认证体系

### 5.1 Token Pool（`core/auth/token_pool.py`）

- session 级单例 fixture
- 角色 → userId 映射来自 `config["accounts"]`
- 首次访问某角色时调用后门接口换 token，结果缓存：
  - HTTP：`POST {http_base_url}{test_login_path}?userId={uid}`
  - 期望响应：`{"code": 0, "data": {"token": "...", "userId": ..., "role": "..."}}`
- 检测到 401 或业务码 `11005`（token expired）时**自动重新换 token 重试一次**；连续失败抛 `AuthError`
- 默认提供三个角色：`admin`、`user_normal`、`user_vip`（与 `config["accounts"]` 一致）

### 5.2 真实登录用例

`testcases/http/test_user.py::test_real_login_*` 走 `/api/users/login` 真实路径，**不走后门**，覆盖：
- 密码正确登录成功
- 密码错误返回 `11002`
- 修改密码后旧 token 因 passwordVersion 变更立即失效

**边界约束**：后门只是测试辅助，**不能替代真实登录链路的用例覆盖**——spec 里写明，避免日后误删。

---

## 6. 多环境配置

### 6.1 优先级（高 → 低）

1. CLI 参数：`pytest --env=test --base-url=...`
2. 环境变量：`API_TEST_ENV`、`ECOMMERCE_BASE_URL` 等
3. YAML：`config/{env}.yaml` 覆盖 `config/default.yaml`
4. 框架默认值

### 6.2 YAML 结构（test.yaml 样例）

```yaml
backend:
  http_base_url: http://localhost:8082
  grpc_endpoint: localhost:19090
  test_login_path: /api/internal/test/login-as
  http_timeout: { connect: 5, read: 30 }

mysql:
  host: localhost
  port: 3306
  user: root
  password: root          # 本机演示；远端环境通过 .env 覆盖
  database: ecommerce_demo

redis:
  host: localhost
  port: 6379
  db: 0
  snapshot_keys:           # 用例前后 snapshot/restore 的 key 通配（见 §8.2）
    - "inventory:available:*"
    - "cart:*"

accounts:
  admin:       { userId: 1 }
  user_normal: { userId: 100 }
  user_vip:    { userId: 200 }

test_data:                # 用例可读的环境绑定变量
  products:
    default: 1
    out_of_stock: 99
    multi_spec: 7
  addresses:
    default: 1
  orders:
    pre_paid: ""          # 由 seed 脚本/用例自行填充

notify:
  lark_webhook: ""        # 进 .env，默认空
```

### 6.3 敏感处理

- `.env` 覆盖 `MYSQL_PASSWORD` / `REDIS_PASSWORD` / `LARK_WEBHOOK` 等
- `loader.py` 使用 `python-dotenv` 加载
- **`.env` → yaml 映射规则**：环境变量以 SCREAMING_SNAKE 命名，下划线作为 yaml 路径分隔符，例：`MYSQL_PASSWORD` → `mysql.password`、`NOTIFY_LARK_WEBHOOK` → `notify.lark_webhook`。映射表集中在 `loader.py` 顶部，避免散落
- `.env` 进 `.gitignore`，`.env.example` 进 git
- **未来接 SOPS** 只需在 `loader.py` 加一个解密钩子，不影响用例与 fixture

---

## 7. 用例编写模式

### 7.1 API Object：每业务域一个类

```python
# api/base.py
class BaseApi:
    def __init__(self, client, context):
        self.client = client
        self.context = context

    def assert_ok(self, resp):
        body = resp.json()
        if body.get("code") != 0:
            raise BizError(code=body["code"], msg=body.get("msg"))
        return body

# api/order_api.py
class OrderApi(BaseApi):
    def create_order(self, *, product_ids, address_id, **overrides):
        """对应 POST /api/orders；前置：所选 product_ids 必须已在购物车中。"""
        payload = {"productIds": product_ids, "addressId": address_id, **overrides}
        resp = self.client.post("/api/orders", json=payload)
        body = self.assert_ok(resp)
        order = body["data"]   # {orderId, orderNo, totalAmount, status}
        self.context["last_order_id"] = order["orderId"]
        self.context["last_order_no"] = order["orderNo"]
        return order

    def get_order(self, order_id=None):
        order_id = order_id or self.context["last_order_id"]
        resp = self.client.get(f"/api/orders/{order_id}")
        return self.assert_ok(resp)["data"]

    def pay_order(self, order_id=None):
        order_id = order_id or self.context["last_order_id"]
        resp = self.client.put(f"/api/orders/{order_id}/pay")
        return self.assert_ok(resp).get("data")
    ...
```

**ApiObject 职责**：组装 payload / 调接口 / 基本成功断言（`assert_ok`） / 把关键 id 写 `context` / 返回业务数据。**不藏业务断言**，业务断言全在用例文件里。

### 7.2 用例：顺序方法调用 + context 跨方法传值

```python
# testcases/http/test_order_flow.py
def test_create_and_query_order(order_api, cart_api):
    # 下单前必须先加入购物车（后端 CreateOrderReq 仅接受 productIds + addressId）
    cart_api.add_item(product_id=1, quantity=2)

    order = order_api.create_order(product_ids=[1], address_id=1)   # A 方法
    assert order["status"] == "PENDING_PAYMENT"
    assert float(order["totalAmount"]) > 0

    detail = order_api.get_order()                                   # B 方法自动用 context["last_order_id"]
    assert detail["items"][0]["productId"] == 1


def test_full_payment_flow(order_api, cart_api, inventory_api, mysql_runner):
    initial_stock = inventory_api.get_stock(product_id=1)

    cart_api.add_item(product_id=1, quantity=2)
    order_api.create_order(product_ids=[1], address_id=1)
    order_api.pay_order()

    assert inventory_api.get_stock(product_id=1) == initial_stock - 2
    assert mysql_runner.query_one(
        "SELECT status FROM orders WHERE id=%(id)s",
        id=order_api.context["last_order_id"],
    )["status"] == "PAID"
```

### 7.3 共享 `request_context`（同用例内多个 ApiObject 互通）

```python
# conftest.py
@pytest.fixture
def request_context():
    return {}  # function 级，每用例一个干净的 dict

@pytest.fixture
def order_api(http_client, request_context):
    return OrderApi(client=http_client("user_normal"), context=request_context)

@pytest.fixture
def inventory_api(http_client, request_context):
    return InventoryApi(client=http_client("user_normal"), context=request_context)
```

**机制**：pytest 在同一测试节点 + 同一 scope 内对同名 fixture 的调用结果会被缓存复用（默认 function scope）。因此当一个用例同时声明 `order_api`、`inventory_api` 时，二者构造时拿到的 `request_context` 是**同一个 dict 实例**。这是 ApiObject 跨域串联的关键。

### 7.4 边界值参数化：用 pytest 原生 parametrize

```python
@pytest.mark.parametrize("qty, expected_code", [
    (0,     15002),
    (-1,    15002),
    (99999, 13002),
])
def test_create_order_invalid_qty(order_api, qty, expected_code):
    with pytest.raises(BizError) as e:
        order_api.create_order(product_id=1, qty=qty)
    assert e.value.code == expected_code
```

**所有用例信息都在同一个文件**——参数 + 断言显式可见，调试时无需跨文件跳转。

### 7.5 YAML 角色：只存"环境数据"

YAML **不**承载 request 结构、**不**承载 asserts 数组。只承载：

- `accounts`：角色 → userId 映射
- `test_data`：商品 id / 地址 id / 预置订单号等环境绑定数据

```python
@pytest.fixture
def test_data(config):
    return config["test_data"]


def test_create_order_with_env_product(order_api, test_data):
    order = order_api.create_order(
        product_id=test_data["products"]["default"],
        qty=2,
    )
    assert order["status"] == "PENDING_PAYMENT"
```

切环境只换 `--env=staging`，所有用例里"商品 1""用户 100"等绑定值自动跟着变。

---

## 8. 数据源与跨存储断言

### 8.1 MySQL（`core/db/mysql.py`）

提供两个 fixture，**各司其职**：

| fixture | 作用域 | 行为 | 适用场景 |
|---------|--------|------|----------|
| `mysql_session` | function | 事务包裹，结束自动 ROLLBACK | "我自己 setup 测试数据" |
| `mysql_runner` | session | 直接 commit；用例结束手动清扫 | "断言接口写了什么"（被测接口在另一连接 commit，事务隔离下 `mysql_session` 读不到，必须用 `mysql_runner`） |

**辅助 API**：`mysql_runner.query_one(sql, **params) -> dict`、`mysql_runner.query_all(sql, **params) -> list[dict]`，避免每个用例都写 `fetchone()` + `cursor.description` 解构。

### 8.2 Redis（`core/db/redis.py`）

- fixture `redis_client`（function 级）
- 内部用 `RedisRecorder` 包装 redis-py 客户端
- **清扫机制**：
  - 用例直接通过 `redis_client.set(key, ...)` 写入的 key —— RedisRecorder 自动记录，用例结束自动 DEL
  - 被测接口在自己进程内写入的 key（如 `inventory:available:1`）—— 通过 `snapshot_keys` 配置在 yaml 声明，每用例前 snapshot、后 restore

```yaml
# config/test.yaml
redis:
  snapshot_keys:
    - "inventory:available:*"
    - "cart:*"
```

### 8.3 跨存储断言示例

```python
def test_create_order_decrements_redis_stock(order_api, cart_api, mysql_runner, redis_client):
    before = int(redis_client.get("inventory:available:1") or 0)

    cart_api.add_item(product_id=1, quantity=2)
    order = order_api.create_order(product_ids=[1], address_id=1)

    # MySQL 断言：订单已写入，状态正确（order 表，主键为 id；orderNo 是字符串展示号）
    row = mysql_runner.query_one(
        "SELECT status, total_amount FROM orders WHERE id=%(id)s",
        id=order["orderId"],
    )
    assert row["status"] == "PENDING_PAYMENT"

    # Redis 断言：库存已扣减
    assert int(redis_client.get("inventory:available:1")) == before - 2
```

---

## 9. 断言体系

| 维度 | 函数 | 说明 |
|------|------|------|
| HTTP 状态码 | `assert_status(resp, 200)` | 直接断言 `resp.status_code` |
| 响应时间 | `assert_elapsed_lt(resp, ms=500)` | SLA 校验 |
| 业务码 | `assert_biz_code(resp, 0)` | 已被 `BaseApi.assert_ok` 内置 |
| JSONPath | `assert_jsonpath(resp, "$.data.id", 5)` | 含 `op: exists/regex/contains/gt/lt/between` |
| JSONSchema | `assert_schema(resp, schema_dict)` | 显式按需启用 |
| MySQL | `assert_mysql_row(mysql_runner, sql, params, expected_dict, ignore=[...])` | 跨存储 |
| Redis | `assert_redis_key(redis_client, key, expected, op="eq")` | 跨存储 |

**辅助语义**：
- 数值容差 `tolerance=0.01`
- 忽略字段 `ignore=["created_at", "id"]`
- 模糊匹配 `op="regex"` / `"contains"`

**JSONSchema 来源约定**：
- 不默认对所有响应校验 schema
- schema 文件放 `data/schemas/<module>/<endpoint>.json`
- 用例显式 `assert_schema(resp, load_schema("order/create.json"))` 才校验
- 保留能力，避免维护成本拖累用例编写

---

## 10. Allure 报告

### 10.1 自动 step 注入

`core/reporting/allure_hooks.py` 注册 pytest 钩子，每次接口/DB 调用自动落一个 Allure step。

**HTTP step 内容**（无 curl）：
```
[step] POST /api/orders   (87ms, 200 OK)
    request:
        headers: { Authorization: Bearer ***, Content-Type: application/json }
        body: { "productId": 1, "qty": 2 }
    response:
        body: { "code": 0, "data": { "orderNo": "...", "id": 123, ... } }
```

- step 标题：`<METHOD> <PATH>  (<elapsed>, <status>)`；连接失败 / 超时时 status 显示 `ERR: <exception class>`
- step 体：request（headers / body） + response（body）两块；无响应时 response 段记录异常 traceback
- `Authorization` 自动遮成 `Bearer ***`

**gRPC step**：
```
[step] order.OrderService/CreateOrder   (102ms, OK)
    request:  { product_id: 1, qty: 2 }
    response: { order_no: "...", status: "PENDING_PAYMENT" }
```

**MySQL/Redis step**：
```
[step] mysql.query_one
    SELECT status FROM orders WHERE order_no=%(no)s   {"no": "..."}
    → {"status": "PAID"}

[step] redis.get
    GET inventory:available:1
    → "98"
```

### 10.2 失败附件

- 当前用例所有请求/响应原始 JSON 作为 attachment（便于 diff）
- `request_context` dump（看到失败前流程跑到哪一步、积累了哪些 id）
- 失败时日志最后 50 行
- **可选** `--snapshot-on-fail`：失败时拉取相关 MySQL 行 + Redis key 当前值，默认关

### 10.3 用例分级 marker

`pytest.ini` 注册：

```
markers =
    smoke: 冒烟用例（< 5 分钟）
    regression: 全量回归
    p0: 优先级 P0
    p1: 优先级 P1
    p2: 优先级 P2
```

marker 自动转 Allure epic / feature / severity 标签。

---

## 11. 通知与日志

### 11.1 飞书 webhook（`core/reporting/lark_notifier.py`）

- 在 `pytest_sessionfinish` 钩子触发**一次**汇总通知（不在每个失败用例都发）
- 触发条件：`--lark-notify=on` 或环境变量 `API_TEST_LARK_NOTIFY=on`，**默认关**
- webhook URL 从 `config["notify"]["lark_webhook"]` 读，**进 .env，不进 git**
- 卡片字段：
  - 环境标识、git commit、触发人
  - 总数 / 通过 / 失败 / 跳过 / 耗时
  - Allure 报告链接（CI 上线后生效；本地运行退化成"本地报告"占位）
  - 失败用例 Top 5：用例 id + 失败断言一句话 + 失败 step
- **不**做按用例 owner @ 人（单人项目，YAGNI）

### 11.2 日志

- 统一 logger：`logging.getLogger("api_test")`
- 禁用 print
- 控制台 INFO；文件 DEBUG 写 `reports/api_test.log`，按 size rotate
- 用例失败时日志最后 50 行自动挂 Allure

---

## 12. 实施路径

按 §1.1 范围，分 5 个 Phase **垂直切片**推进：

### Phase 1：垂直切片打通
1. 目录骨架 + `requirements.txt` + `pytest.ini` + `conftest.py` 空壳
2. `core/config/loader.py`（多层级合并 + `.env`）
3. `core/client/http_client.py`（Session、超时、Authorization 注入、Allure step hook）
4. `core/auth/token_pool.py`（后门换 token + session 缓存）
5. `api/base.py` + `api/user_api.py`
6. `core/reporting/allure_hooks.py`
7. 第一个真实用例：`test_real_login` + `test_get_user_info_with_backdoor_token`，Allure 报告中能看到完整 step

### Phase 2：横向铺开
- `core/db/mysql.py` + `mysql_session` / `mysql_runner` fixture
- `core/db/redis.py` + `redis_client` + RedisRecorder + snapshot/restore
- `core/assertions/`：jsonpath / jsonschema / mysql / redis
- `core/data/factory.py`：Faker + 业务模板
- 跨存储断言用例 `test_create_order_decrements_redis_stock` 跑通

### Phase 3：补全 6 个业务域 ApiObject + 用例
- `product_api`、`cart_api`、`order_api`、`inventory_api`、`refund_api`
- 每个域至少一个 happy-path + 一个错误码用例
- 跨域 scenario：`test_full_payment_flow`（下单 → 支付 → 库存校验 → 申请退款 → 库存恢复）

### Phase 4：gRPC 通道
- `core/client/grpc_client.py`（reflection 拉取 FileDescriptor + DescriptorPool 缓存）
- gRPC fixture（注入 metadata token）
- 一个 gRPC 用例 `testcases/grpc/test_user_grpc.py::test_user_login_grpc`，与 HTTP 用例形成对照

### Phase 5：报告与通知收尾
- 失败 attachment dump（request_context、`--snapshot-on-fail`）
- 飞书 webhook 通知（默认关）
- README 写实施进度、运行命令、CI 接入示例（snippet 仅供参考）

---

## 13. v1 验收标准

收尾时下列 8 条必须全部满足：

1. `cd api_test && pytest --env=test -m smoke` —— smoke 用例（≤ 10 个）全绿
2. `cd api_test && pytest --env=test` —— 全量回归全绿
3. `cd api_test && pytest --env=test --alluredir=reports/allure-results && allure serve reports/allure-results` —— 报告能开，每个用例 step 里能看到请求/响应
4. 一个用例故意 fail，能在 Allure 看到：失败 assertion、最近一次请求/响应、`request_context` dump
5. 6 个业务域每个至少一个 happy-path HTTP 用例
6. 至少一个跨存储断言用例（接口 + MySQL + Redis 三者）
7. 至少一个 gRPC 用例
8. 至少一个 scenario 用例（下单 → 支付 → 退款全链路）

---

## 14. 框架自身测试策略

- **冒烟自测**：`pytest --collect-only` 必须无收集错误
- `test_real_login` 作为 v1 验收的最小 smoke
- **不**给框架核心模块写"框架的单元测试"——MVP 阶段过度投入，core/client、core/auth 由真实用例的存在间接验证；Phase 6+ 按需补

---

## 15. 技术选型清单

| 能力 | 选型 |
|------|------|
| 测试框架 | pytest + allure-pytest |
| HTTP 客户端 | requests |
| gRPC | grpcio + grpcio-reflection |
| MySQL | PyMySQL |
| Redis | redis-py |
| 配置 | pyyaml + python-dotenv |
| 数据工厂 | Faker |
| 报告 | Allure + 飞书机器人 webhook（可选） |
| 依赖管理 | pip + requirements.txt |
| 代码风格 | （v1 不强制，README 留 black + ruff 推荐） |

---

## 16. 与后端的契约依赖

| 依赖项 | 说明 |
|--------|------|
| 后门接口 | `POST /api/internal/test/login-as?userId=<>` 启动时 `--ecommerce.test-backdoor.enabled=true` 且 profile=`dev`/`test` |
| 统一响应 | 所有接口返回 `Result<T>`：`{"code": 0, "msg": "...", "data": ...}` |
| 错误码范围 | 11xxx 用户 / 12xxx 商品 / 13xxx 库存 / 14xxx 购物车 / 15xxx 订单 / 16xxx 退款 / 10002 无权限 |
| JWT | `Authorization: Bearer <token>`，HS256，含 `userId` + `passwordVersion` 字段 |
| gRPC 端口 | `localhost:19090`，开启 reflection |
| MySQL | `localhost:3306` / `ecommerce_demo`，root/root |
| Redis | `localhost:6379` / db 0，无密码 |
| 关键 Redis key | `inventory:available:{productId}` / `cart:{userId}` / `token:blacklist:{jti}` |

---

## 17. 设计原则

1. **协议解耦**：HTTP / gRPC 客户端统一 BaseClient 抽象，用例层无感切换
2. **API Object 模式**：业务动作集中在 `api/<domain>_api.py`，用例只串方法
3. **配置分层**：CLI > env > yaml > 默认值；敏感数据 `.env`，可选未来接 SOPS
4. **fixture 优先**：环境、账号、客户端、DB 连接、context 全部 fixture 化，用例只声明依赖
5. **跨存储断言**：接口测试不止于响应体，必须验证 DB / Redis 的最终状态
6. **失败可复现**：每个用例失败时 Allure 都带请求/响应 + context dump
7. **可扩展性**：以插件方式（钩子、yaml 配置项）支持新协议、新断言、新签名算法，不改框架核心
8. **CI 友好**：可命令行启动、可指定环境、可输出标准化 Allure 报告

---

## 附录 A：与原飞书 wiki 文档的偏离汇总

| § | 偏离项 | 原文档 | 本设计 |
|---|--------|--------|--------|
| 1.3 | YAML 数据驱动 | 提供 request + asserts[] 驱动 | 取消，YAML 仅承载环境数据 |
| 1.3 | HTTP 库 | 未给定 | requests |
| 1.3 | 依赖管理 | poetry / uv | pip + requirements.txt |
| 1.3 | 配置加密 | SOPS / Vault / KMS | 明文 yaml + .env（保留解密钩子位） |
| 1.3 | proto 加载 | "自动生成 proto" | 运行时 reflection 动态拉取 |
| 1.2 | MQ / WebSocket | 列在客户端目录 | 不实现，连占位文件都不建 |
| 1.2 | 并发执行（xdist） | 已列入 | 不上 |
| 1.2 | 失败重试（rerunfailures） | 已列入 | 不上 |
| 1.2 | CI 流水线接入 | Jenkins / GitLab / GHA | 仅 README snippet |
| 11.1 | 通知 owner 路由 | 已列入 | 不上（单人项目） |
