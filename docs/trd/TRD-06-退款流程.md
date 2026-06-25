---
飞书文档URL: https://gqwdmfwk7m2.feishu.cn/docx/NUwJd8GMmo3mlNx4XEdcMozanVb
创建日期: 2026-05-23
模块: 退款流程
版本: v1.0
对应PRD: docs/prd/PRD-06-退款流程.md
---

# TRD-06 退款流程技术需求文档

## 1. 模块技术概述

退款流程模块负责订单的逆向流程管理，包括用户申请、管理员审核（通过/驳回）和退款完成后的库存回滚。

**核心技术决策：**
- **仅支持全单退款：** 退款金额 = 订单 `total_amount`，退款明细 = 全部 `order_item` 的快照
- **触发条件：** 仅 `PAID` 状态订单可申请退款（不支持已发货、已完成退款）
- **一单一退：** 同一订单同一时刻只能有一个 `APPLYING` 状态的退款单
- **退款号格式：** `RF` + `yyyyMMddHHmmss` + 4位随机数字（共20位）
- **审核通过（事务内）：** 退款单 → `COMPLETED`，订单 → `REFUNDED`，逐条回滚库存（`InventoryService.rollback`），写订单状态日志
- **审核驳回（事务内）：** 退款单 → `REJECTED`，订单 → `PAID`（恢复可继续操作状态），写订单状态日志
- **库存回滚：** 委托给 `InventoryService.rollback(productId, quantity, refundNo)`，内部使用独立事务（REQUIRES_NEW）

**退款状态枚举（TRD 命名 → PRD 对应值）：**
- `APPLYING`（申请中，对应 PRD `PENDING`）→ `COMPLETED`（已完成，对应 PRD `APPROVED`）/ `REJECTED`（已驳回，与 PRD 一致）

> **PRD 偏差汇总（状态命名）：** PRD BR-R04 定义枚举为 `PENDING/APPROVED/REJECTED`，本 TRD 改为 `APPLYING/COMPLETED/REJECTED`。原因：APPLYING 更准确描述"申请中"的等待状态；COMPLETED 比 APPROVED 更准确表达"退款已执行完毕"。数据库 `status` 列存储 TRD 命名（`APPLYING/COMPLETED/REJECTED`），API 响应也使用 TRD 命名。

> **PRD 偏差汇总（API 路径）：** PRD §3.1 定义申请退款为 `POST /api/refunds`（请求体含 orderId），本 TRD 改为 `POST /api/orders/{orderId}/refunds`（orderId 在路径中）。原因：RESTful 资源嵌套更清晰，保持与 `/api/orders/{orderId}/status-logs` 一致的路径风格。PRD §3.2 定义 `GET /api/refunds/{refundId}` 在 TRD 中保留（见 4.4）并额外提供 `GET /api/orders/{orderId}/refunds` 便捷查询（见 4.5）。

> **PRD 偏差汇总（BR-R05）：** PRD BR-R05 要求"库存回滚与状态更新在同一事务"。本 TRD 使用 `InventoryService.rollback` 的 `REQUIRES_NEW` 独立事务，原因：库存回滚涉及 Redis 操作（不在 MySQL 事务内），强行同事务反而导致一致性假象；演示系统接受此简化，已知在外层事务回滚时 inventory_log 流水可能已提交。

## 2. 数据库表设计

### 2.1 refund 表

```sql
CREATE TABLE `refund` (
  `id`            BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT  COMMENT '退款单ID',
  `refund_no`     VARCHAR(20)      NOT NULL                 COMMENT '退款单号（RF+yyyyMMddHHmmss+4位随机数，共20位）',
  `order_id`      BIGINT UNSIGNED  NOT NULL                 COMMENT '关联订单ID',
  `user_id`       BIGINT UNSIGNED  NOT NULL                 COMMENT '申请用户ID',
  `refund_amount` DECIMAL(10,2)    NOT NULL                 COMMENT '退款总金额（= 订单total_amount快照）',
  `status`        VARCHAR(20)      NOT NULL DEFAULT 'APPLYING'  COMMENT '退款状态：APPLYING申请中 COMPLETED已完成 REJECTED已驳回',
  `reason`        VARCHAR(500)     NOT NULL                 COMMENT '退款原因（用户填写，不能为空）',
  `reject_reason` VARCHAR(200)     DEFAULT NULL             COMMENT '驳回原因（管理员驳回时填写）',
  `processed_at`  DATETIME         DEFAULT NULL             COMMENT '审核处理时间（通过或驳回时更新）',
  `created_at`    DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at`    DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_refund_no` (`refund_no`),
  KEY `idx_order_status` (`order_id`, `status`),
  KEY `idx_user_id` (`user_id`),
  KEY `idx_created_at` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='退款单表';
```

### 2.2 refund_item 表

```sql
CREATE TABLE `refund_item` (
  `id`            BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT  COMMENT '退款明细ID',
  `refund_id`     BIGINT UNSIGNED  NOT NULL                 COMMENT '退款单ID',
  `order_item_id` BIGINT UNSIGNED  NOT NULL                 COMMENT '对应订单明细ID',
  `product_id`    BIGINT UNSIGNED  NOT NULL                 COMMENT '商品ID',
  `product_name`  VARCHAR(200)     NOT NULL                 COMMENT '商品名称（复制自order_item.product_name）',
  `price`         DECIMAL(10,2)    NOT NULL                 COMMENT '退款单价（复制自order_item.price）',
  `quantity`      INT              NOT NULL                 COMMENT '退款数量（复制自order_item.quantity）',
  `created_at`    DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_refund_id` (`refund_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='退款明细表（全量快照，不支持部分退款）';
```

## 3. Redis 数据结构

本模块无独立 Redis 数据结构。库存回滚操作委托给库存模块（`InventoryService.rollback()`），Redis 操作在库存模块内部执行。

## 4. API 接口列表

> **全局鉴权错误说明：** 所有标注 `Auth: Bearer Token` 的接口，未携带有效 Token 返回 `{"code": 11006, "msg": "请先登录", "data": null}`，不再单独列出。

### 4.1 申请退款

- **Method:** `POST`  **Path:** `/api/orders/{orderId}/refunds`  **Auth:** Bearer Token

**Request Body:**
```json
{
  "reason": "商品质量问题，申请全额退款"
}
```

**Response 200:**
```json
{
  "code": 0,
  "msg": "success",
  "data": {
    "refundId": 1,
    "refundNo": "RF202605231000001234",
    "refundAmount": 13797.00,
    "status": "APPLYING"
  }
}
```

**申请退款流程（`@Transactional`）：**
```
1. 查订单，校验存在（否则 15006）且属于当前用户（否则 15007）；用 SELECT ... FOR UPDATE 加行锁（防并发竞态）
2. 校验订单状态 == PAID（否则返回 16001）
3. 查询该订单是否已有 APPLYING 状态退款单（WHERE order_id=? AND status='APPLYING'）→ 存在返回 16002
4. 生成退款单号：RF + yyyyMMddHHmmss + 4位随机数
5. INSERT refund（refund_amount=order.total_amount, status=APPLYING, reason=reason）
6. 查询 order_item 列表，逐条 INSERT refund_item（复制 product_id/product_name/price/quantity）
7. UPDATE orders SET status='REFUNDING' WHERE id=orderId AND status='PAID'
   → 受影响行数 = 0（并发竞争丢失）：返回 16002（或重试一次）
8. INSERT order_status_log（fromStatus=PAID, toStatus=REFUNDING, operator=userId字符串, remark="申请退款"）
```

**Error Responses:**
```json
{"code": 15006, "msg": "订单不存在", "data": null}
{"code": 15007, "msg": "无权限操作该订单", "data": null}
{"code": 16001, "msg": "当前订单状态不支持退款", "data": null}
{"code": 16002, "msg": "该订单已有退款申请正在处理中", "data": null}
```

---

### 4.2 审核通过退款（管理员）

- **Method:** `PUT`  **Path:** `/api/admin/refunds/{refundId}/approve`  **Auth:** ADMIN

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**审核通过流程（`@Transactional`）：**
```
1. 查退款单，校验存在（否则 16003）
2. 校验 refund.status == APPLYING（否则返回 16005）
3. UPDATE refund SET status='COMPLETED', processed_at=NOW() WHERE id=refundId
4. UPDATE orders SET status='REFUNDED' WHERE id=refund.orderId AND status='REFUNDING'
   → 受影响行数 = 0：说明订单不在 REFUNDING 状态（数据不一致），抛出异常触发外层 @Transactional 回滚，返回 16006
5. INSERT order_status_log（fromStatus=REFUNDING, toStatus=REFUNDED, operator="ADMIN:<adminUserId>", remark="退款审核通过"）
6. （在 @Transactional 提交后或提交前均可）遍历 refund_item，逐条调用 InventoryService.rollback(productId, quantity, refundNo)
   → 每次 rollback 使用 REQUIRES_NEW 独立事务，任一失败记录告警日志，返回 16006
   → 注意：步骤 3-5 已提交（外层事务），步骤 6 的 Redis+inventory_log 若部分失败，需人工对账
```

**Error Responses:**
```json
{"code": 16003, "msg": "退款单不存在", "data": null}
{"code": 16005, "msg": "该退款单已处理，无法重复审核", "data": null}
{"code": 16006, "msg": "退款处理失败，请重试", "data": null}
```

---

### 4.3 驳回退款（管理员）

- **Method:** `PUT`  **Path:** `/api/admin/refunds/{refundId}/reject`  **Auth:** ADMIN

**Request Body:**
```json
{
  "rejectReason": "商品无质量问题，驳回申请"
}
```

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**驳回流程（`@Transactional`）：**
```
1. 查退款单，校验存在（否则 16003）
2. 校验 refund.status == APPLYING（否则返回 16005）
3. UPDATE refund SET status='REJECTED', reject_reason=rejectReason, processed_at=NOW() WHERE id=refundId
4. UPDATE orders SET status='PAID' WHERE id=refund.orderId AND status='REFUNDING'
   → 受影响行数 = 0：数据不一致，抛出异常触发回滚，返回 16006
5. INSERT order_status_log（fromStatus=REFUNDING, toStatus=PAID, operator="ADMIN:<adminUserId>", remark="退款申请驳回"）
```

> **驳回不回滚库存：** 驳回时订单回到 PAID 状态，商品库存在下单时已扣减且为实际减少，驳回不做任何库存操作。

**Error Responses:**
```json
{"code": 16003, "msg": "退款单不存在", "data": null}
{"code": 16005, "msg": "该退款单已处理，无法重复审核", "data": null}
```

---

### 4.4 查询退款单详情（用户）

- **Method:** `GET`  **Path:** `/api/refunds/{refundId}`  **Auth:** Bearer Token

**Response 200:**
```json
{
  "code": 0,
  "msg": "success",
  "data": {
    "refundId": 1,
    "refundNo": "RF202605231000001234",
    "orderId": 1,
    "refundAmount": 13797.00,
    "status": "APPLYING",
    "reason": "商品质量问题，申请全额退款",
    "rejectReason": null,
    "createdAt": "2026-05-23T10:30:00",
    "processedAt": null,
    "items": [
      {
        "refundItemId": 1,
        "productId": 101,
        "productName": "iPhone 15",
        "price": 5999.00,
        "quantity": 2
      }
    ]
  }
}
```

**逻辑步骤：**
```
1. 查退款单，校验存在（否则 16003）
2. 校验 refund.user_id == 当前用户 userId（否则返回 16004）
3. 查询 refund_item 列表
4. 组装并返回
```

**Error Responses:**
```json
{"code": 16003, "msg": "退款单不存在", "data": null}
{"code": 16004, "msg": "无权限操作该退款", "data": null}
```

---

### 4.5 查询订单的最新退款信息

- **Method:** `GET`  **Path:** `/api/orders/{orderId}/refunds/latest`  **Auth:** Bearer Token

**Response 200（有退款记录时）：**
```json
{
  "code": 0,
  "msg": "success",
  "data": {
    "refundId": 1,
    "refundNo": "RF202605231000001234",
    "orderId": 1,
    "refundAmount": 13797.00,
    "status": "APPLYING",
    "reason": "商品质量问题，申请全额退款",
    "rejectReason": null,
    "createdAt": "2026-05-23T10:30:00",
    "processedAt": null,
    "items": [
      {
        "refundItemId": 1,
        "productId": 101,
        "productName": "iPhone 15",
        "price": 5999.00,
        "quantity": 2
      },
      {
        "refundItemId": 2,
        "productId": 102,
        "productName": "AirPods Pro",
        "price": 1799.00,
        "quantity": 1
      }
    ]
  }
}
```

**Response 200（无退款记录时）：**
```json
{"code": 0, "msg": "success", "data": null}
```

> 无退款记录时 data 返回 null（不报错）。同一订单可能有多次退款申请（前一次 REJECTED 后可再次申请），此接口返回**最新一条**退款记录。

**Error Responses:**
```json
{"code": 15006, "msg": "订单不存在", "data": null}
{"code": 15007, "msg": "无权限操作该订单", "data": null}
```

---

### 4.6 管理员查询退款列表

- **Method:** `GET`  **Path:** `/api/admin/refunds`  **Auth:** ADMIN
- **Query Params:** `status`（可选，枚举值：APPLYING/COMPLETED/REJECTED）、`userId`（可选，按申请人筛选）、`page`（默认0）、`size`（默认20，最大100）
- 按 `created_at DESC` 排序

> **PRD 偏差：** PRD 列表接口默认 10 条，本 TRD 统一为 20（与其他列表接口一致）。status 枚举传参使用 TRD 命名（APPLYING/COMPLETED/REJECTED），非 PRD 的 PENDING/APPROVED/REJECTED。

**Response 200:**
```json
{
  "code": 0,
  "msg": "success",
  "data": {
    "total": 5,
    "page": 0,
    "size": 20,
    "items": [
      {
        "refundId": 1,
        "refundNo": "RF202605231000001234",
        "orderId": 1,
        "userId": 1,
        "refundAmount": 13797.00,
        "status": "APPLYING",
        "reason": "商品质量问题",
        "createdAt": "2026-05-23T10:30:00",
        "processedAt": null
      }
    ]
  }
}
```

## 5. 关键流程说明

### 5.1 退款状态机

```
[APPLYING]  --管理员审核通过--> [COMPLETED]
[APPLYING]  --管理员审核驳回--> [REJECTED]
[COMPLETED] --任何操作--> ❌ 不允许（终态）
[REJECTED]  --任何操作--> ❌ 不允许（终态）
```

### 5.2 退款与订单状态联动

```
用户申请退款:   orders.PAID      → orders.REFUNDING  + refund.APPLYING
管理员通过退款: orders.REFUNDING → orders.REFUNDED   + refund.COMPLETED + 逐条库存回滚
管理员驳回退款: orders.REFUNDING → orders.PAID        + refund.REJECTED（不回滚库存）
```

### 5.3 重复申请场景处理

同一订单的退款被驳回（`REJECTED`）后，订单状态恢复为 `PAID`，用户可以再次申请退款。4.1 中只检测 `APPLYING` 状态的退款单，已 `REJECTED` 的不阻止重新申请。同一时刻只允许一个 `APPLYING` 状态。

### 5.4 库存回滚（委托库存模块，独立事务）

退款审核通过时，遍历 `refund_item` 逐条调用：

```java
// RefundService.approve() 内
for (RefundItem item : refundItems) {
    inventoryService.rollback(item.getProductId(), item.getQuantity(), refund.getRefundNo());
}
```

`InventoryService.rollback` 使用 `@Transactional(propagation=REQUIRES_NEW)` 独立事务，确保每条回滚流水独立提交，外层审核事务失败不会级联回滚已写入的 inventory_log。如需精确一致性，可改为最终一致（补偿事务），演示系统不做此优化。

## 6. 错误码清单

| 错误码 | HTTP状态码 | 错误信息 | 触发场景 |
|--------|-----------|---------|---------|
| 15006 | 404 | 订单不存在 | 查退款时订单不存在（来自订单模块） |
| 15007 | 403 | 无权限操作该订单 | 查/申请他人订单退款（来自订单模块） |
| 16001 | 400 | 当前订单状态不支持退款 | 订单非 PAID 状态时申请退款（对齐 PRD §5） |
| 16002 | 400 | 该订单已有退款申请正在处理中 | 同一订单已有 APPLYING 状态退款单（对齐 PRD §5） |
| 16003 | 404 | 退款单不存在 | 操作不存在的 refundId（对齐 PRD §5） |
| 16004 | 403 | 无权限操作该退款 | 用户查询他人退款单（4.4 接口） |
| 16005 | 400 | 该退款单已处理，无法重复审核 | 对已处理退款单（COMPLETED/REJECTED）执行审核（对齐 PRD §5） |
| 16006 | 500 | 退款处理失败，请重试 | 审核通过时库存回滚异常（对齐 PRD §5 "库存回滚失败"场景） |
