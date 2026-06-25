# ecommerce-knowledge Skill 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建一个可主动调用的项目级 skill `ecommerce-knowledge`，沉淀电商系统的数据库结构与业务逻辑，提供「查逻辑 / 查数据 / 造数」三能力，造数接口/gRPC 优先、回退 SQL，写操作先确认。

**Architecture:** 知识源是一批结构化 Markdown（`references/`，人机共用单一源）；`SKILL.md` 负责触发描述、三能力路由、连接信息与造数优先级协议。先建标杆模块（订单）评审通过，再按同模板铺其余 5 模块。

**Tech Stack:** Claude Code 项目级 skill（`.claude/skills/`）；后端 Spring Boot `localhost:8082`、gRPC `localhost:19090`；MySQL `ecommerce_demo`（`root/root@localhost:3306`）；Redis `localhost:6379`；测试免密后门 `POST /api/internal/test/login-as?userId=`。

**Spec:** `docs/superpowers/specs/2026-06-23-ecommerce-knowledge-skill-design.md`

---

## 验证环境前置（每次跑「真执行」验证步骤前确认）

后端需以 test profile + 后门启动，否则验证步骤降级为「只核对 schema/接口与源码一致」：

```bash
cd ecommerce && JAVA_HOME=/usr/local/Cellar/openjdk@17/17.0.8/libexec/openjdk.jdk/Contents/Home \
  mvn spring-boot:run -Dspring-boot.run.profiles=test \
  -Dspring-boot.run.arguments="--ecommerce.test-backdoor.enabled=true"
# 探活：curl -s localhost:8082/api/products | head -c 200
# DB 探活：mysql -uroot -proot ecommerce_demo -e "SELECT COUNT(*) FROM product;"
```

如后端/DB 不可达：仍可完成所有文件编写；造数/查数的「真跑」验证记为「降级：仅源码核对」，并在该任务备注说明，留待环境就绪后补验。

---

## 文件结构（一次性确定边界）

```
.claude/skills/ecommerce-knowledge/
  SKILL.md                       # 入口：YAML frontmatter + 三能力路由 + 连接 + 造数协议
  references/
    00-数据库总览.md              # 全局：12 表清单 + ER 关系 + Redis 权威源 + 命名/错误码
    modules/
      01-用户体系.md   (user, user_address)
      02-商品管理.md   (category, product, product_image)
      03-库存管理.md   (inventory, inventory_log + Redis inventory:available:{id})
      04-购物车.md     (纯 Redis cart:{userId}，无表)
      05-订单流程.md   (orders, order_item, order_status_log)   ← 标杆，最先做
      06-退款流程.md   (refund, refund_item)
```

每文件单一职责（一个模块/总览一份）。模块文件统一模板见 Task 3。

---

## Task 1: 搭建 skill 骨架与 SKILL.md

**Files:**
- Create: `.claude/skills/ecommerce-knowledge/SKILL.md`

- [ ] **Step 1: 创建 SKILL.md（完整内容如下，照抄）**

````markdown
---
name: ecommerce-knowledge
description: 电商系统 QA 知识库。当需要了解电商系统的数据库结构/表字段、查询电商业务逻辑（订单状态机、库存权威源、退款规则、金额口径等）、对电商库做只读数据查询、或为测试造数据（优先调真实接口/gRPC，回退插 SQL/Redis）时使用。供 qa-workflow/qa-flow 与日常直接调用。触发词：电商数据库、查逻辑、查数据、造数、测试数据、订单状态、库存、退款。
---

# 电商系统知识库（ecommerce-knowledge）

本 skill 提供电商演示系统的「查逻辑 / 查数据 / 造数」三能力。知识源在 `references/`，
每个业务模块一份，含表 schema、业务规则、造数配方、查数模板。

## 何时用本 skill
- 问「某张表有哪些字段 / 某模块的业务规则 / 状态机怎么流转」→ 查逻辑
- 要「查某用户的订单 / 某商品库存 / 退款记录」→ 查数据（只读）
- 要「造一个待支付订单 / 可退款订单 / 库存为 0 的商品」等测试数据 → 造数

## 连接信息
- 后端 HTTP：`http://localhost:8082`
- 后端 gRPC：`localhost:19090`
- MySQL：`ecommerce_demo`（`root` / `root` @ `localhost:3306`）
  - 命令行：`mysql -uroot -proot ecommerce_demo -e "<SQL>"`
- Redis：`localhost:6379` database 0（`redis-cli`）
- 鉴权（造数走接口时）：测试免密后门，需后端以 test profile + `--ecommerce.test-backdoor.enabled=true` 启动
  - 换 token：`curl -s -X POST "http://localhost:8082/api/internal/test/login-as?userId=<id>"`
  - 之后请求带 `-H "Authorization: Bearer <token>"`

## 三能力路由
1. **查逻辑**：根据问题命中的模块，读 `references/modules/<模块>.md` 的「概览 / 查数·查逻辑 / 坑与注意」小节作答；跨模块或全局问题先读 `references/00-数据库总览.md`。
2. **查数据（只读，直接执行）**：从目标模块 frontmatter 的 `tables` / `redis_keys` 定位，直接跑 `mysql ... -e "SELECT ..."` 或 `redis-cli`，返回结果。**只读，无需确认。**
3. **造数（写操作，先确认）**：见下方协议。

## 造数优先级协议（强制）
1. **接口/gRPC 优先**：先用模块「造数配方」里的「推荐(接口)」步骤，调真实 HTTP/gRPC 构造数据（顺带验证后端校验逻辑）。
2. **回退 SQL/Redis**：接口/gRPC 无法构造目标状态时，才用配方里的「回退(SQL)」直接插库/写 Redis。
3. **写操作先确认**：执行任何写操作（POST/PUT/DELETE 接口、INSERT/UPDATE SQL、Redis 写命令）前，先把将要执行的具体请求或命令展示给用户，得到确认后再执行。
4. **造数后校验**：执行后用只读查询或 GET 接口确认数据已达目标状态。

## 模块索引
| 模块 | 文件 | 覆盖表 / Redis |
|------|------|----------------|
| 数据库总览 | `references/00-数据库总览.md` | 全部 12 表 + ER 关系 |
| 用户体系 | `references/modules/01-用户体系.md` | user, user_address |
| 商品管理 | `references/modules/02-商品管理.md` | category, product, product_image |
| 库存管理 | `references/modules/03-库存管理.md` | inventory, inventory_log, Redis `inventory:available:{id}` |
| 购物车 | `references/modules/04-购物车.md` | Redis `cart:{userId}`（无表） |
| 订单流程 | `references/modules/05-订单流程.md` | orders, order_item, order_status_log |
| 退款流程 | `references/modules/06-退款流程.md` | refund, refund_item |
````

- [ ] **Step 2: 校验目录与文件就位**

Run: `ls -R .claude/skills/ecommerce-knowledge`
Expected: 显示 `SKILL.md`（references 目录后续任务创建）

- [ ] **Step 3: 校验 frontmatter 合法**

Run: `head -3 .claude/skills/ecommerce-knowledge/SKILL.md`
Expected: 第 1 行 `---`、第 2 行 `name: ecommerce-knowledge`

- [ ] **Step 4: Commit**

```bash
git add .claude/skills/ecommerce-knowledge/SKILL.md
git commit -m "feat(skill): ecommerce-knowledge 骨架与 SKILL.md 路由"
```

---

## Task 2: 编写 00-数据库总览.md

**Files:**
- Create: `.claude/skills/ecommerce-knowledge/references/00-数据库总览.md`
- 参考源（authoring 时实读）：`ecommerce/sql/init.sql`、`CLAUDE.md`、`ecommerce/CLAUDE.md`

- [ ] **Step 1: 写总览文件**

按以下骨架填写（schema 数字与 `init.sql` 严格一致；下方表清单已据 init.sql 核对）：

```markdown
---
doc: 数据库总览
tables: [user, user_address, category, product, product_image, inventory, inventory_log, orders, order_item, order_status_log, refund, refund_item]
redis_keys: ["inventory:available:{productId}", "cart:{userId}", "token:blacklist:{jti}"]
---
## 1. 表清单（12 张，MySQL ecommerce_demo）
| # | 表 | 模块 | 说明 | 主键/唯一键 |
|---|----|------|------|-------------|
| 1 | user | 用户 | 用户表 | PK id, UK phone |
| 2 | user_address | 用户 | 收货地址 | PK id, idx user_id |
| 3 | category | 商品 | 商品分类(parent_id=0 为一级) | PK id, idx parent_id |
| 4 | product | 商品 | 商品(status ON_SALE/OFF_SALE/DELETED) | PK id |
| 5 | product_image | 商品 | 商品图片(type MAIN/DETAIL) | PK id |
| 6 | inventory | 库存 | 库存(MySQL 为备份, Redis 权威) | PK id, UK product_id |
| 7 | inventory_log | 库存 | 库存流水(RESTOCK/DEDUCT/ROLLBACK) | PK id |
| 8 | orders | 订单 | 订单主表(7 状态机) | PK id, UK order_no |
| 9 | order_item | 订单 | 订单明细(商品名/单价快照) | PK id |
| 10 | order_status_log | 订单 | 状态变更日志 | PK id |
| 11 | refund | 退款 | 退款单(APPLYING/COMPLETED/REJECTED) | PK id, UK refund_no |
| 12 | refund_item | 退款 | 退款明细 | PK id |

## 2. ER 关系与依赖（造数插入顺序）
user → user_address(user_id)
category → product(category_id) → product_image(product_id) / inventory(product_id)
user + product(+address) → orders → order_item(order_id, product_id) / order_status_log(order_id)
orders → refund(order_id, user_id) → refund_item(refund_id, order_item_id, product_id)
> 造数时按上述箭头从左到右建，先建被依赖方。

## 3. Redis 权威源与键
- `inventory:available:{productId}`：库存权威源，`DECRBY` 原子扣减；MySQL inventory 仅备份/流水。启动时从 MySQL 同步到 Redis。
- `cart:{userId}`：购物车（Hash，field=productId，value=数量），无 MySQL 表，TTL 7 天，下单后清对应商品。
- `token:blacklist:{jti}`：退出登录黑名单。

## 4. 命名与约定
- 金额 DECIMAL(10,2)；时间 DATETIME，created_at/updated_at 自动维护。
- 订单号 order_no：24 位 `yyyyMMddHHmmss + userId(4位) + 随机(6位)`；退款号 refund_no：`RF + yyyyMMddHHmmss + 4位随机`。
- order/refund 的 status 为字符串枚举（见各模块）。

## 5. 错误码范围
| 范围 | 模块 | | 范围 | 模块 |
|------|------|-|------|------|
| 10002 | 全局无权限 | | 14xxx | 购物车 |
| 11xxx | 用户 | | 15xxx | 订单 |
| 12xxx | 商品 | | 16xxx | 退款 |
| 13xxx | 库存 | | | |

## 6. 关键坑（QA 必读）
- 库存看 Redis 不看 MySQL（`redis-cli GET inventory:available:{pid}`）。
- 购物车无表，只在 Redis（`redis-cli HGETALL cart:{userId}`）。
- orders.address_snapshot 是下单时地址 JSON 快照，改地址不影响历史订单。
```

- [ ] **Step 2: 核对 schema 与 init.sql 一致**

Run: `grep -c "CREATE TABLE" ecommerce/sql/init.sql`
Expected: `12`（表清单数量必须吻合）

- [ ] **Step 3: Commit**

```bash
git add .claude/skills/ecommerce-knowledge/references/00-数据库总览.md
git commit -m "docs(skill): ecommerce-knowledge 数据库总览"
```

---

## Task 3: 编写标杆模块 05-订单流程.md（统一模板）

**Files:**
- Create: `.claude/skills/ecommerce-knowledge/references/modules/05-订单流程.md`
- 参考源（authoring 时实读，保证 schema/接口/逻辑准确）：
  - `ecommerce/sql/init.sql`（orders / order_item / order_status_log 段）
  - `ecommerce/src/main/java/com/ecommerce/order/controller/`（接口签名）
  - `ecommerce/src/main/java/com/ecommerce/order/service/impl/OrderServiceImpl.java`（状态机/金额/库存联动）
  - `ecommerce/src/main/java/com/ecommerce/order/dto/CreateOrderReq.java`（下单入参：`productIds: List<Long>`, `addressId: Long`）
  - `ecommerce/src/main/proto/order.proto`（gRPC：CreateOrder/PayOrder/CancelOrder/GetOrder/ListOrders）

- [ ] **Step 1: 写订单模块文件（完整模板，其余模块照此结构）**

```markdown
---
module: 订单流程
tables: [orders, order_item, order_status_log]
redis_keys: ["inventory:available:{productId}"]
apis:
  - POST /api/orders                         # 下单(productIds + addressId)
  - GET  /api/orders                         # 我的订单列表
  - GET  /api/orders/{orderId}               # 订单详情
  - PUT  /api/orders/{orderId}/pay           # 支付
  - PUT  /api/orders/{orderId}/cancel        # 取消(仅 PENDING_PAYMENT)
  - PUT  /api/orders/{orderId}/confirm       # 确认收货
  - GET  /api/orders/{orderId}/status-logs   # 状态日志
  - PUT  /api/admin/orders/{orderId}/ship    # 发货(管理员)
  - GET  /api/admin/orders                   # 订单列表(管理员)
grpc:
  - OrderService.CreateOrder / PayOrder / CancelOrder / GetOrder / ListOrders
related_docs: [PRD-05, TRD-05]
---
## 1. 概览
订单 7 状态机：PENDING_PAYMENT → PAID → SHIPPED → COMPLETED；
另有 CANCELLED（PENDING_PAYMENT 可取消）、REFUNDING/REFUNDED（PAID 后走退款）。
下单从 productIds 取商品 + addressId 收货地址，写 address_snapshot 快照；
扣库存走 Redis DECRBY。错误码 15xxx。

## 2. 数据表 schema
### orders（订单主表）
| 字段 | 类型 | 约束/说明 |
|------|------|-----------|
| id | BIGINT UNSIGNED | PK, 自增 |
| order_no | VARCHAR(24) | UK, 24 位订单号 |
| user_id | BIGINT UNSIGNED | idx |
| total_amount | DECIMAL(10,2) | 订单总额 |
| status | VARCHAR(20) | 默认 PENDING_PAYMENT；枚举见概览 |
| address_snapshot | JSON | NOT NULL，下单地址快照 |
| cancel_reason | VARCHAR(200) | 可空 |
| paid_at / shipped_at / completed_at | DATETIME | 可空 |
| created_at / updated_at | DATETIME | 自动 |
### order_item（明细）
order_id, product_id, product_name(快照), price(快照), quantity, subtotal, created_at
### order_status_log（状态日志）
order_id, from_status(可空), to_status, operator(userId/ADMIN:<id>/system), remark, created_at

## 3. 表间关系与依赖
orders.user_id→user.id；orders 需 address（取 user_address 生成 snapshot）；
order_item.order_id→orders.id，order_item.product_id→product.id；
order_status_log.order_id→orders.id。
造数前置：user + product + inventory（+ user_address 若走接口）。

## 4. 造数配方
### 场景 A：一个待支付订单（PENDING_PAYMENT）
前置：user(id=U) + 已上架 product(id=P) + 该商品 Redis 库存>0 + user 有收货地址(addressId=A)
推荐(接口)：
  TOKEN=$(curl -s -X POST "http://localhost:8082/api/internal/test/login-as?userId=U" | sed 's/.*"data":"//;s/".*//')
  curl -s -X POST http://localhost:8082/api/orders -H "Authorization: Bearer $TOKEN" \
    -H "Content-Type: application/json" -d '{"productIds":[P],"addressId":A}'
回退(SQL)（接口不可用时）：
  INSERT INTO orders(order_no,user_id,total_amount,status,address_snapshot,created_at,updated_at)
    VALUES (CONCAT(DATE_FORMAT(NOW(),'%Y%m%d%H%i%s'),LPAD(U,4,'0'),LPAD(FLOOR(RAND()*1000000),6,'0')),
            U, 99.00, 'PENDING_PAYMENT', JSON_OBJECT('receiverName','测试','province','广东','city','深圳','district','南山','detail','科技园'), NOW(), NOW());
  SET @oid := LAST_INSERT_ID();
  INSERT INTO order_item(order_id,product_id,product_name,price,quantity,subtotal,created_at)
    VALUES (@oid, P, '测试商品', 99.00, 1, 99.00, NOW());
校验：curl -s http://localhost:8082/api/orders/<id> -H "Authorization: Bearer $TOKEN"  # status=PENDING_PAYMENT

### 场景 B：一个可退款订单（PAID）
推荐(接口)：先按场景 A 下单得 orderId → PUT /api/orders/{orderId}/pay
  curl -s -X PUT http://localhost:8082/api/orders/<orderId>/pay -H "Authorization: Bearer $TOKEN"
回退(SQL)：场景 A 的 INSERT 中把 status 改 'PAID' 且 `paid_at=NOW()`。
校验：GET /api/orders/{orderId} 返回 PAID（PAID 才可申请退款）。

### 场景 C：一个已完成订单（COMPLETED）
推荐(接口)：A 下单 → pay → 管理员 ship → confirm。管理员 token 用 userId=1（默认 admin）换。
回退(SQL)：status='COMPLETED' 且 paid_at/shipped_at/completed_at 均置 NOW()。

## 5. 查数 / 查逻辑
- 查某用户全部订单：
  mysql -uroot -proot ecommerce_demo -e "SELECT id,order_no,status,total_amount FROM orders WHERE user_id=U ORDER BY created_at DESC;"
- 查某用户「可退款」订单（PAID）：
  mysql -uroot -proot ecommerce_demo -e "SELECT id,order_no FROM orders WHERE user_id=U AND status='PAID';"
- 查订单明细：`... -e "SELECT * FROM order_item WHERE order_id=<id>;"`
- 查状态流转：`... -e "SELECT from_status,to_status,operator,created_at FROM order_status_log WHERE order_id=<id> ORDER BY created_at;"`
- 逻辑速查：仅 PENDING_PAYMENT 可 cancel；仅 PAID 可申请退款；total_amount=Σ subtotal。

## 6. 坑与注意
- 下单扣的是 Redis 库存，SQL 直插订单不会自动扣 Redis（按需 `redis-cli DECRBY inventory:available:P n`）。
- address_snapshot 必填且为合法 JSON，SQL 造数勿置 NULL。
- order_no 唯一，SQL 造数用上面表达式避免重复。
```

- [ ] **Step 2: 核对接口/字段与源码一致**

Run: `grep -E "Mapping\(" ecommerce/src/main/java/com/ecommerce/order/controller/*.java`
Expected: 输出的接口与 frontmatter `apis` 列表一一对应

- [ ] **Step 3: Commit**

```bash
git add .claude/skills/ecommerce-knowledge/references/modules/05-订单流程.md
git commit -m "docs(skill): ecommerce-knowledge 订单流程模块(标杆)"
```

---

## Task 4: 标杆评审 + 真执行验证（REVIEW CHECKPOINT）

**Files:** 无新增；验证 Task 1-3 产物。

- [ ] **Step 1: skill 触发自检**

确认 `SKILL.md` 的 `description` 能命中「查电商订单状态 / 造一个可退款订单 / 查某用户订单」类意图（人工朗读 description，确认关键词覆盖三能力）。

- [ ] **Step 2: 查数据真执行（只读）**

确认环境就绪（见顶部前置）后：
Run: `mysql -uroot -proot ecommerce_demo -e "SELECT id,order_no,status FROM orders LIMIT 3;"`
Expected: 正常返回（空表也算通过，命令不报错即可）。环境不可达 → 记「降级：仅源码核对」。

- [ ] **Step 3: 造数真执行（接口优先，写操作演示确认流程）**

按场景 A 的「推荐(接口)」实际跑一遍（先换 token 再下单），下单前把将执行的 curl 展示确认；
Run（示例，U/P/A 用真实存在的 id）: 见 05 文件场景 A 接口命令
Expected: 返回 `{"code":0,...,"data":{"orderId":...,"status":"PENDING_PAYMENT"}}`；
随后 GET 校验状态。环境不可达 → 记「降级：仅源码核对」。

- [ ] **Step 4: 暂停评审**

向用户汇报：标杆模块（SKILL + 总览 + 订单）已完成，模板/造数配方质量是否满意？经确认后再批量铺其余 5 模块（Task 5-9）。**得到用户确认前不继续。**

---

## Task 5: 编写 01-用户体系.md

**Files:**
- Create: `.claude/skills/ecommerce-knowledge/references/modules/01-用户体系.md`
- 参考源：`init.sql`(user/user_address 段)、`user/controller/`、`user/service/impl/`、`user/dto/`

- [ ] **Step 1: 按 Task 3 同一模板写文件**，关键内容：
  - frontmatter：`tables: [user, user_address]`，`apis:` 含 `POST /api/users/register`、`POST /api/users/login`、`POST /api/users/logout`、`PUT /api/users/password`、`GET /api/users/me`、`GET/POST /api/users/addresses`、`PUT/DELETE /api/users/addresses/{addressId}`、`PUT /api/users/addresses/{addressId}/default`；`grpc: UserService`。
  - schema：user(id, phone UK, username, password BCrypt, password_version, role USER/ADMIN, status)、user_address(user_id, receiver_name/phone, province/city/district/detail, is_default)。
  - 造数配方场景：①普通用户（推荐：POST /api/users/register；回退 SQL：INSERT user，password 用已知 BCrypt 串）②含默认收货地址的用户（推荐：register → login 换 token → POST /api/users/addresses；回退 SQL INSERT user_address, is_default=1）。
  - 查数：按 phone 查用户、查某用户地址列表、查默认地址。
  - 坑：phone 唯一；改密后 password_version+1 旧 token 失效；默认管理员 phone=13800000000 / Admin1234。

- [ ] **Step 2: 核对接口**
Run: `grep -E "Mapping\(" ecommerce/src/main/java/com/ecommerce/user/controller/*.java`
Expected: 与 frontmatter apis 一致

- [ ] **Step 3: Commit**
```bash
git add .claude/skills/ecommerce-knowledge/references/modules/01-用户体系.md
git commit -m "docs(skill): ecommerce-knowledge 用户体系模块"
```

---

## Task 6: 编写 02-商品管理.md

**Files:**
- Create: `.claude/skills/ecommerce-knowledge/references/modules/02-商品管理.md`
- 参考源：`init.sql`(category/product/product_image 段)、`product/controller/`、`product/service/impl/`

- [ ] **Step 1: 按模板写文件**，关键内容：
  - frontmatter：`tables: [category, product, product_image]`；`apis:` 含 `GET /api/products`、`GET /api/products/{productId}`、`GET /api/categories/tree`、`POST/PUT/DELETE /api/admin/products...`、`PUT /api/admin/products/{id}/on-sale|off-sale`、`POST/DELETE /api/admin/products/{id}/images...`、`POST/PUT/DELETE /api/admin/categories...`；`grpc: ProductService`。
  - schema：category(name, parent_id 0=一级, sort, status)、product(category_id, name, price DECIMAL, status ON_SALE/OFF_SALE/DELETED)、product_image(product_id, url, type MAIN/DETAIL, sort)。
  - 造数配方场景：①一个在售商品（推荐：admin token → POST /api/admin/products → PUT .../on-sale；回退 SQL：INSERT product status='ON_SALE'，category_id 用 seed 的 1~5）②一个下架商品（status OFF_SALE）。注意：商品造完通常需配套库存（见 03 模块）。
  - 查数：按分类查在售商品、查商品详情+图片、查分类树（parent_id）。
  - 坑：status 字符串枚举；GET /api/products/** 公开无需鉴权；写接口需 ADMIN。

- [ ] **Step 2: 核对接口**
Run: `grep -E "Mapping\(" ecommerce/src/main/java/com/ecommerce/product/controller/*.java`
Expected: 与 frontmatter apis 一致

- [ ] **Step 3: Commit**
```bash
git add .claude/skills/ecommerce-knowledge/references/modules/02-商品管理.md
git commit -m "docs(skill): ecommerce-knowledge 商品管理模块"
```

---

## Task 7: 编写 03-库存管理.md

**Files:**
- Create: `.claude/skills/ecommerce-knowledge/references/modules/03-库存管理.md`
- 参考源：`init.sql`(inventory/inventory_log 段)、`inventory/controller/`、`inventory/service/impl/`、`proto/inventory.proto`

- [ ] **Step 1: 按模板写文件**，关键内容：
  - frontmatter：`tables: [inventory, inventory_log]`，`redis_keys: ["inventory:available:{productId}"]`；`apis:` 含 `POST /api/admin/inventory`、`PUT /api/admin/inventory/{productId}/restock`、`GET /api/products/{productId}/inventory`、`GET /api/admin/inventory/{productId}/logs`；`grpc: InventoryService.GetStock/Restock/GetInventoryLogs`。
  - schema：inventory(product_id UK, total_stock, available_stock, frozen_stock 本期固定0, version 乐观锁备用)、inventory_log(product_id, change_type RESTOCK/DEDUCT/ROLLBACK, change_quantity, before_stock, after_stock, order_no, remark)。
  - **重点强调**：Redis `inventory:available:{productId}` 是权威源；启动时从 MySQL 同步。
  - 造数配方场景：①给商品设库存 N（推荐：admin → POST /api/admin/inventory 或 PUT .../restock，会同时落 MySQL+Redis；回退：INSERT inventory + `redis-cli SET inventory:available:P N`）②库存为 0 的商品（推荐：restock 到 0 或不建；回退 SQL+`redis-cli SET inventory:available:P 0`）。
  - 查数：查某商品可用库存（**先 `redis-cli GET inventory:available:P`**，再 MySQL inventory 对比）、查库存流水。
  - 坑：只改 MySQL inventory 不改 Redis 会导致下单读到旧库存；务必同步改 Redis。

- [ ] **Step 2: 核对接口**
Run: `grep -E "Mapping\(" ecommerce/src/main/java/com/ecommerce/inventory/controller/*.java`
Expected: 与 frontmatter apis 一致

- [ ] **Step 3: Commit**
```bash
git add .claude/skills/ecommerce-knowledge/references/modules/03-库存管理.md
git commit -m "docs(skill): ecommerce-knowledge 库存管理模块"
```

---

## Task 8: 编写 04-购物车.md

**Files:**
- Create: `.claude/skills/ecommerce-knowledge/references/modules/04-购物车.md`
- 参考源：`cart/controller/`、`cart/service/impl/`、`proto/cart.proto`（**无 MySQL 表**）

- [ ] **Step 1: 按模板写文件**（schema 小节改为「Redis 结构」），关键内容：
  - frontmatter：`tables: []`，`redis_keys: ["cart:{userId}"]`；`apis:` 含 `POST /api/cart/items`、`PUT /api/cart/items/{productId}`、`DELETE /api/cart/items/{productId}`、`GET /api/cart`、`DELETE /api/cart`；`grpc: CartService`。
  - 「数据结构」小节：Redis Hash `cart:{userId}`，field=productId，value=数量字符串，TTL 7 天，无 MySQL 表，下单后清对应商品。
  - 造数配方场景：①购物车含 N 件商品（推荐：login 换 token → POST /api/cart/items；回退：`redis-cli HSET cart:U P1 2 P2 1` 并 `redis-cli EXPIRE cart:U 604800`）。
  - 查数：`redis-cli HGETALL cart:U`。
  - 坑：纯 Redis 无表，别去 MySQL 找购物车；userId 即当前登录用户。

- [ ] **Step 2: 核对接口**
Run: `grep -E "Mapping\(" ecommerce/src/main/java/com/ecommerce/cart/controller/*.java`
Expected: 与 frontmatter apis 一致（注意类级 `@RequestMapping("/api/cart")` 前缀）

- [ ] **Step 3: Commit**
```bash
git add .claude/skills/ecommerce-knowledge/references/modules/04-购物车.md
git commit -m "docs(skill): ecommerce-knowledge 购物车模块"
```

---

## Task 9: 编写 06-退款流程.md

**Files:**
- Create: `.claude/skills/ecommerce-knowledge/references/modules/06-退款流程.md`
- 参考源：`init.sql`(refund/refund_item 段)、`refund/controller/`、`refund/service/impl/RefundServiceImpl.java`、`proto/refund.proto`

- [ ] **Step 1: 按模板写文件**，关键内容：
  - frontmatter：`tables: [refund, refund_item]`；`apis:` 含 `POST /api/orders/{orderId}/refunds`、`GET /api/refunds/{refundId}`、`GET /api/orders/{orderId}/refunds/latest`、`PUT /api/admin/refunds/{refundId}/approve`、`PUT /api/admin/refunds/{refundId}/reject`、`GET /api/admin/refunds`；`grpc: RefundService.ApplyRefund/GetRefund/ListRefunds`。
  - schema：refund(refund_no UK `RF+...`, order_id, user_id, refund_amount, status APPLYING/COMPLETED/REJECTED, reason, reject_reason, processed_at)、refund_item(refund_id, order_item_id, product_id, product_name, price, quantity)。
  - 造数配方场景：①一个申请中的退款（前置：一个 PAID 订单，见 05 场景 B；推荐：login → POST /api/orders/{orderId}/refunds；回退 SQL：INSERT refund status='APPLYING'+refund_item）②一个已完成退款（推荐：申请后 admin approve；回退 SQL status='COMPLETED'）。
  - 查数：查某订单最新退款、查退款明细、按用户查退款。
  - 坑：仅 PAID 订单可申请退款；`SELECT FOR UPDATE` 防并发重复申请；approve 会经 InventoryService(REQUIRES_NEW) 恢复库存（SQL 直造退款不会自动回补 Redis 库存）。

- [ ] **Step 2: 核对接口**
Run: `grep -E "Mapping\(" ecommerce/src/main/java/com/ecommerce/refund/controller/*.java`
Expected: 与 frontmatter apis 一致

- [ ] **Step 3: Commit**
```bash
git add .claude/skills/ecommerce-knowledge/references/modules/06-退款流程.md
git commit -m "docs(skill): ecommerce-knowledge 退款流程模块"
```

---

## Task 10: 全量集成验证

**Files:** 无新增；校验全套。

- [ ] **Step 1: 文件齐备性**
Run: `ls .claude/skills/ecommerce-knowledge/references/modules/`
Expected: 01~06 六个 `.md` 全部存在；外加 `references/00-数据库总览.md` 与 `SKILL.md`。

- [ ] **Step 2: frontmatter 接口与源码总核对**
Run: `for m in user product inventory cart order refund; do echo "== $m =="; grep -hE "Mapping\(" ecommerce/src/main/java/com/ecommerce/$m/controller/*.java; done`
Expected: 每个模块输出的接口均能在对应模块 `.md` 的 frontmatter `apis` 中找到。

- [ ] **Step 3: 端到端串场（环境就绪时）**
按「商品(02)→库存(03)→用户+地址(01)→下单(05场景A)→支付(05场景B)→申请退款(06)」串一条接口造数链，验证跨模块配方可串联。环境不可达 → 记「降级：仅源码核对」。

- [ ] **Step 4: 更新仓库 README 索引（可选）**
若 `ecommerce/README.md` 或根 `README.md` 有文档索引区，加一行指向本 skill；无则跳过。

- [ ] **Step 5: 终验 Commit（如有 README 改动）**
```bash
git add -A && git commit -m "docs(skill): ecommerce-knowledge 集成校验与索引"
```

---

## 完成定义（Definition of Done）
- `.claude/skills/ecommerce-knowledge/` 下 SKILL.md + 00 总览 + 6 模块文件齐备。
- 每个模块 frontmatter 的 `apis` 与对应 controller 实际接口一致；schema 与 init.sql 一致。
- 造数配方均「接口/gRPC 优先 + SQL 回退」分层，写操作流程含确认与造数后校验。
- 标杆模块经用户评审通过；环境就绪时查数/造数真执行验证通过（否则明确标注降级项待补验）。

## 可选增强（不在本期强约束）
- 在 `.claude/plugins/qa-flow/agents/qa-api-test-author.md` 造数步骤加一行：造数前先查 `ecommerce-knowledge` 对应模块配方。
