# API 接口自动化测试框架设计文档

**日期：** 2026-06-26
**版本：** 1.0

---

## 1. 目标

基于 Python 3.10+ / pytest 构建纯后端接口自动化测试框架，覆盖当前 ecommerce 电商项目的全部 6 个业务模块。

核心能力：
- **双模式**：代码模式（pytest + fixture）为主，YAML 数据驱动为辅
- **双协议**：HTTP 完整实现，gRPC 框架预留
- **跨存储断言**：接口测试不止于响应体，必须验证 MySQL / Redis 的最终状态
- **多环境多账号**：dev/test/staging/prod 环境隔离，角色一键切换
- **CI 友好**：可命令行启动、可指定环境、可输出标准化报告

---

## 2. 架构总览

```
api_test/
│
├── 📁 用例层 (testcases/)
│   ├── http/          # HTTP 接口用例（pytest 代码模式，主）
│   ├── scenarios/     # 多接口编排场景
│   └── grpc/          # gRPC 用例（目录预留）
│
├── 📁 数据驱动层 (data/)
│   └── *.yaml         # YAML 数据驱动用例（辅）
│
├── 📁 编排层 (conftest.py + fixtures/)
│   ├── token 池       # session 级，按角色缓存
│   ├── client factory  # client(role="admin") 一行切换
│   └── 业务 fixtures   # 数据准备/清理
│
├── 📁 基础设施层 (core/)
│   ├── client/        # BaseClient → HttpClient (gRPC预留)
│   ├── auth/          # 后门登录 / Token 自动刷新 / 角色切换
│   ├── db/            # MySQL 连接池 + Redis 客户端
│   ├── assertions/    # JSONPath / JSONSchema / 自定义断言
│   ├── config/        # 多环境 YAML 配置 + 优先级合并
│   ├── data/          # YAML 加载器 / Faker 数据工厂
│   └── reporting/     # Allure 附件 / curl 命令输出
│
├── 📁 配置层 (config/)
│   ├── default.yaml   # 公共配置
│   ├── dev.yaml       # 开发环境
│   ├── test.yaml      # 测试环境
│   └── prod.yaml      # 线上（只读）
│
└── 📁 CI/通知层
    ├── FlyBook 通知   # 飞书卡片推送
    └── CI 流水线门禁  # P0 失败阻断 / 成功率<95%阻断
```

**核心流程：**
```
启动 → 加载配置 → 建立 DB/Redis 连接池
     → session 级 token_pool 调后门换 token
     → 用例层 client(role="admin").post("/api/orders", ...)
     → 断言响应 + MySQL 状态 + Redis 状态
     → 失败自动附 curl + SQL + Redis 命令到 Allure 报告
```

---

## 3. 模块设计

### 模块 1+2：协议客户端 + 账号认证

**BaseClient 抽象：**
```python
class BaseClient(ABC):
    def request(method, path, **kwargs) -> Response: ...
    def get/post/put/delete(path, **kwargs) -> Response: ...
```

**HttpClient（第一版实现）：**
- 基于 `httpx.Client`（同步），连接池复用
- base_url + token 注入，自动附加 Authorization Header
- 自动解析 Result<T> 响应体
- 401 检测 → 触发 token 自动刷新 → 自动重试一次（对用例透明）
- 请求/响应自动记录，失败时输出 curl 命令

**账号认证（后门免密登录）：**
```yaml
accounts:
  admin:       { userId: 1 }
  user_normal: { userId: 3 }
```

```python
# 一行切换角色
admin = client(role="admin")
user = client(role="user_normal")
```

Token 生命周期：首次调用 → 调后门接口 → 缓存到 session 结束；401 自动清除重取。

### 模块 3+4：环境配置 + 数据源/中间件

**配置优先级：** CLI 参数 > 环境变量 > YAML 文件 > default.yaml

**MySQL：**
- 连接池（PyMySQL），每个环境独立 DSN
- `mysql_session` fixture：自动回滚，适合断言
- `mysql_runner` fixture：执行前置/后置脚本

**Redis：** redis-py，session 级连接复用

**跨存储断言示例：**
```python
def test_create_order_updates_db_and_redis(client, mysql_session, redis_client):
    resp = client(role="user_normal").post("/api/orders", json={...})
    assert resp.code == 0
    # MySQL 断言
    order = mysql_session.execute("SELECT * FROM orders WHERE ...").fetchone()
    assert order.status == "PENDING_PAYMENT"
    # Redis 断言
    stock = redis_client.get("inventory:available:1")
    assert int(stock) == 98
```

### 模块 5+6：测试数据管理 + 断言体系

**数据管理：**
- `@parametrize_from_yaml("xxx.yaml")` 装饰器驱动数据用例
- Faker 数据工厂生成随机合法业务数据
- fixture 前置创建数据 + 后置自动清理

**断言体系：**
- status_code / code 断言
- JSONPath 表达式断言（`$.data.token`, `$.code`）
- JSONSchema 完整结构校验
- response_time 性能断言（< 3s）
- 自定义：正则匹配 / 数值容差

### 模块 7+8：运行调度 + 报告 + CI/CD

**运行调度：**
- pytest-xdist 多进程并行
- pytest-rerunfailures 失败重试 2 次
- 标签筛选：`pytest -m "smoke and p0"`

**Allure 报告：**
- 每用例自动附加 curl 命令
- 自动附加 SQL/Redis 操作日志
- 历史趋势：成功率、耗时、Top 失败用例

**飞书通知 + CI 门禁：**
- 失败立即告警 → 飞书卡片
- 日报/周报定时推送
- P0 失败 → 阻断发布；成功率 < 95% → 阻断发布

---

## 4. 项目目录结构

```
api_test/
├── pyproject.toml
├── pytest.ini
├── conftest.py
├── config/
│   ├── default.yaml
│   ├── dev.yaml
│   ├── test.yaml
│   └── prod.yaml
├── core/
│   ├── client/          # base.py, http_client.py, grpc_client.py(预留)
│   ├── auth/            # token_manager.py
│   ├── db/              # mysql.py, redis_client.py
│   ├── assertions/      # status.py, jsonpath.py, performance.py, custom.py
│   ├── config/          # loader.py
│   ├── data/            # yaml_loader.py, parametrize.py, factory.py
│   └── reporting/       # allure_utils.py, flybook.py
├── testcases/
│   ├── http/            # test_user.py, test_product.py, test_order.py 等
│   └── scenarios/       # test_shopping_flow.py, test_refund_flow.py
├── data/                # YAML 数据驱动用例
├── fixtures/            # 业务 fixture
├── scripts/             # 工具脚本
└── reports/             # Allure 报告输出
```

---

## 5. 技术选型

| 组件 | 技术 | 版本 |
|------|------|------|
| 语言 | Python | >= 3.10 |
| 测试框架 | pytest | >= 8.x |
| HTTP 客户端 | httpx | >= 0.27 |
| gRPC 客户端 | grpcio | 预留 |
| MySQL | PyMySQL | >= 1.1 |
| Redis | redis-py | >= 5.0 |
| 并行执行 | pytest-xdist | >= 3.x |
| 失败重试 | pytest-rerunfailures | >= 13.x |
| 报告 | allure-pytest | >= 2.13 |
| 数据生成 | Faker | >= 25.x |
| 配置管理 | PyYAML | >= 6.x |
| 飞书通知 | requests (webhook) | - |

---

## 6. 设计原则

1. **协议解耦**：BaseClient 统一抽象，用例层无感切换
2. **配置分层**：敏感信息加密，多环境隔离，CI 可注入
3. **fixture 优先**：环境/账号/DB 连接全部 fixture 化，用例只声明依赖
4. **跨存储断言**：不止于 HTTP 响应体，必须验证 DB/Redis 最终状态
5. **失败可复现**：每个失败用例附带完整 curl + SQL + 数据快照
6. **YAGNI**：gRPC 目录预留但不实现，后续按需扩展
```

---

## 7. 当前 ecommerce 项目对接

已确认的后门接口：
- `POST /api/internal/test/login-as?userId={userId}`
- 三重隔离保证不上 prod：`@Profile({"dev","test"})` + `@ConditionalOnProperty` + `@PostConstruct` 校验
- 启动命令：`mvn spring-boot:run -Dspring-boot.run.profiles=test --ecommerce.test-backdoor.enabled=true`
