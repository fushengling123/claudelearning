# 电商 QA 知识库 Skill 设计（ecommerce-knowledge）

- 日期：2026-06-23
- 状态：待评审
- 种子来源：飞书文档《知识库》(https://gqwdmfwk7m2.feishu.cn/wiki/Me4gwU7t2iaW5zkoTmCcd4EQnge)，提纲为「①数据库总览，造数据 ②查数据，查逻辑 ③供 QA 全流程使用」

## 1. 目标与定位

把当前电商系统的"数据库结构 + 业务逻辑 + 造数/查数方法"沉淀成一个**可主动调用的项目级 skill**：`ecommerce-knowledge`。

它不只服务 `qa-flow` / `qa-workflow`，也供日常直接调用。三大能力：

- **查逻辑** —— 回答业务规则、状态机、金额/库存口径等问题。
- **查数据** —— 真连库只读查询（MySQL / Redis），返回结果。
- **造数** —— 按场景造测试数据；**接口/gRPC 优先，满足不了再回退 SQL/Redis**；写操作先确认。

设计原则：知识源是一批**结构化 Markdown**（既是人读文档，也是 skill 的 `references/`），单一数据源、不做生成器、不双份维护。

## 2. 形态与目录结构

项目级 skill，放在 `.claude/skills/ecommerce-knowledge/`（与现有 `ai-hot-news`、`generate-test-cases`、`incremental-coverage` 同级，随仓库提交）。

```
.claude/skills/ecommerce-knowledge/
  SKILL.md                 # 入口：触发描述 + 三能力路由 + 连接信息 + 造数优先级协议
  references/
    00-数据库总览.md         # 12 表清单 + ER 关系 + Redis 权威源说明 + 命名/错误码约定
    modules/
      01-用户体系.md   (user, user_address)
      02-商品管理.md   (category, product, product_image)
      03-库存管理.md   (inventory, inventory_log + Redis inventory:available:{id})
      04-购物车.md     (纯 Redis cart:{userId}，无表)
      05-订单流程.md   (orders, order_item, order_status_log)
      06-退款流程.md   (refund, refund_item)
```

按业务模块组织，与现有 `docs/prd`、`docs/trd` 对齐；顶层加一份数据库总览。

## 3. 模块文件模板

每个模块 `.md` 用 frontmatter + 固定小节，便于 skill 精确定位与人快速速查：

```markdown
---
module: 订单流程
tables: [orders, order_item, order_status_log]
redis_keys: []
apis: [POST /api/orders, POST /api/orders/{id}/pay, ...]
grpc: [...]
related_docs: [PRD-05, TRD-05]
---
## 1. 概览            模块职责 + 关键业务规则（如订单 7 状态机）
## 2. 数据表 schema    逐表：字段/类型/约束/含义/关键索引（与 init.sql 严格对齐）
## 3. 表间关系与依赖    外键、插入顺序、与 Redis 的关系
## 4. 造数配方 ★       场景化，分层（见 §4）
## 5. 查数 / 查逻辑     常用查询 SQL + 业务逻辑速查（状态流转/金额/库存口径）
## 6. 坑与注意         QA 易错点（如库存看 Redis 不看 MySQL）
```

`frontmatter` 的 `tables / redis_keys / apis / grpc` 字段，让 skill 在造数/查数时能精确决定用哪个接口或哪张表/键。

## 4. 造数配方（接口/gRPC 优先 → SQL 回退）

每个常见 QA 场景一个条目，开箱即用，分层给出：

```markdown
### 场景：一个可退款订单（已支付）
鉴权：POST /api/internal/test/login-as?userId=...   （测试免密后门换 token）
推荐(接口)：① POST /api/orders 下单 → ② POST /api/orders/{id}/pay 支付
前置：商品 + 库存（见商品/库存模块配方）
回退(SQL)：接口无法构造该状态时 →
  INSERT INTO orders(... , status='PAID', ...) VALUES (...);
  INSERT INTO order_item(...) VALUES (...);
  库存联动 → redis DECRBY inventory:available:{pid} n
校验：GET /api/orders/{id} 返回 status=PAID 且可申请退款
```

覆盖的典型场景（示例，最终以各模块实际为准）：待支付订单、可退款订单、已完成订单、库存为 0 的商品、含多收货地址的用户、购物车含 N 件商品等。

**造数优先级协议（写进 SKILL.md）**：
1. 优先调用真实 HTTP 接口或 gRPC 构造数据（顺带验证后端校验逻辑，贴合黑盒）。
2. 接口/gRPC 无法构造目标状态时，回退直接插 SQL / 写 Redis。
3. 所有造数配方在编写时需在真实库实际跑通验证。

## 5. 连接与执行约定（写进 SKILL.md）

- 后端：`localhost:8082`
- 数据库：`ecommerce_demo`（`root/root@localhost:3306`）
- Redis：`localhost:6379`，database 0
- 鉴权：测试免密后门 `POST /api/internal/test/login-as?userId=`（需后端以 test profile + `--ecommerce.test-backdoor.enabled=true` 启动）
- 执行方式：
  - **查数据 / 查逻辑 = 只读，直接执行**（mysql / redis 查询）并返回结果。
  - **造数 = 先展示将调用的接口请求或将执行的 SQL/Redis 命令让用户确认，再真执行并校验。**

## 6. 与 qa-flow 的关系

`qa-flow` 的 `qa-api-test-author`（阶段5，MySQL 智能造数）等 agent 可引用本 skill 的造数配方与查数约定。本设计先把 skill 建好并自洽；是否在 qa-flow agent 定义里显式加引用，作为后续可选增强，不在本期强约束。

## 7. 实施节奏（增量）

1. 先做 `SKILL.md + 00-数据库总览 + 订单模块（05）`——订单最复杂，含状态机、Redis 联动、接口造数，最能验证模板与造数配方质量。
2. 用户评审标杆满意后，按同一模板批量铺其余 5 个模块（用户体系/商品管理/库存管理/购物车/退款流程）。
3. Authoring 时实读 `ecommerce/sql/init.sql`、各模块 `service` 实现、`controller` 与 gRPC 定义，保证 schema 与接口准确；造数配方实际跑通验证。
4. 构建时用 `skill-creator` 规范化 SKILL.md 结构与触发描述。

## 8. 验收标准

- skill 可被主动触发（描述命中"查电商数据库/查业务逻辑/造测试数据"等意图）。
- 查逻辑：能就订单状态机、库存权威源、退款规则等给出与代码一致的答案。
- 查数据：能对真实库执行只读查询并返回结果。
- 造数：能按场景优先用接口/gRPC 造出目标状态数据，接口不满足时回退 SQL/Redis，写操作前有确认，造数后有校验。
- schema 小节与 `init.sql` 一致；造数配方经实际执行验证。

## 9. 明确不做（YAGNI）

- 不写"结构化源 → 人读文档"的生成器脚本（结构化 Markdown 即唯一源）。
- 不做可视化页面 / 独立查询服务 / 独立 MCP server。
- 不在本期改 qa-flow agent 定义（列为可选增强）。
