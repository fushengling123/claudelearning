---
飞书文档URL: https://gqwdmfwk7m2.feishu.cn/docx/Ea4ld6Bc7o3IrLxMqVocZwIDneg
创建日期: 2026-05-23
模块: 库存管理
版本: v1.0
对应PRD: docs/prd/PRD-03-库存管理.md
---

# TRD-03 库存管理技术需求文档

## 1. 模块技术概述

库存管理模块是电商系统中并发敏感度最高的模块，采用 **Redis 原子预扣减 + MySQL 同步落库** 的双层防超卖机制。

**核心技术决策：**
- **预扣减方案：** Redis `DECRBY` 原子操作扣减可用库存，成功后同步更新 MySQL，不引入 MQ
- **超卖防护：** Redis DECRBY 结果 < 0 时立即 INCRBY 回滚，返回库存不足
- **Redis 初始化：** Spring Boot 启动时（ApplicationReadyEvent）将 MySQL 所有商品 `available_stock` 同步到 Redis；若 Redis 不可用，应用正常启动但记录 ERROR 日志，此时库存查询降级为直接读 MySQL（不走 DECRBY 原子路径，可能有超卖风险，属已知降级行为）
- **变更流水：** 每次库存变动记录 `inventory_log`，变更类型：`RESTOCK`（补货）、`DEDUCT`（扣减）、`ROLLBACK`（回滚）
- **外部接口：** 仅提供查询和补货接口；扣减/回滚为内部方法，由订单/退款模块调用
- **frozen_stock 说明：** PRD 中提及冻结库存概念，本期简化实现：下单时只减少 `available_stock`，`frozen_stock` 固定为 0，不参与业务逻辑（预留字段，后续迭代可启用）

## 2. 数据库表设计

### 2.1 inventory 表

```sql
CREATE TABLE `inventory` (
  `id`              BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT  COMMENT '库存ID',
  `product_id`      BIGINT UNSIGNED  NOT NULL                 COMMENT '商品ID（唯一）',
  `total_stock`     INT              NOT NULL DEFAULT 0        COMMENT '总库存',
  `available_stock` INT              NOT NULL DEFAULT 0        COMMENT '可用库存（下单预扣后减少）',
  `frozen_stock`    INT              NOT NULL DEFAULT 0        COMMENT '冻结库存（预留字段，本期固定为0）',
  `version`         INT              NOT NULL DEFAULT 0        COMMENT '乐观锁版本号（备用）',
  `created_at`      DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at`      DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_product_id` (`product_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='商品库存表';
```

### 2.2 inventory_log 表

```sql
CREATE TABLE `inventory_log` (
  `id`              BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT  COMMENT '流水ID',
  `product_id`      BIGINT UNSIGNED  NOT NULL                 COMMENT '商品ID',
  `change_type`     VARCHAR(20)      NOT NULL                 COMMENT '变更类型：RESTOCK补货 DEDUCT扣减 ROLLBACK回滚',
  `change_quantity` INT              NOT NULL                 COMMENT '变更数量（正数增加，负数减少）',
  `before_stock`    INT              NOT NULL                 COMMENT '变更前可用库存',
  `after_stock`     INT              NOT NULL                 COMMENT '变更后可用库存',
  `order_no`        VARCHAR(64)      DEFAULT NULL             COMMENT '关联单据号（订单号或退款单号）',
  `remark`          VARCHAR(200)     DEFAULT NULL             COMMENT '备注',
  `created_at`      DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP  COMMENT '操作时间',
  PRIMARY KEY (`id`),
  KEY `idx_product_id` (`product_id`),
  KEY `idx_order_no` (`order_no`),
  KEY `idx_created_at` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='库存变更流水表';
```

## 3. Redis 数据结构

| Key 格式 | 类型 | Value | TTL | 用途 |
|---------|------|-------|-----|------|
| `inventory:available:{productId}` | String | 可用库存整数（如 `"100"`） | 无（永久） | 商品可用库存缓存，原子扣减 |

**初始化（ApplicationReadyEvent）：**
```java
// 应用启动完成后执行，将 MySQL available_stock 全量同步到 Redis
List<Inventory> list = inventoryMapper.selectList(null);
for (Inventory inv : list) {
    redisTemplate.opsForValue().set(
        "inventory:available:" + inv.getProductId(),
        String.valueOf(inv.getAvailableStock())
    );
}
```

**Redis Key 读取（商品库存查询）：**
```
GET inventory:available:{productId}
→ 若 Key 不存在：查 MySQL available_stock，回填 Redis，返回结果
→ 若 Key 存在：直接返回
```

## 4. API 接口列表

> **说明：** 库存扣减（DEDUCT）和回滚（ROLLBACK）为内部方法，不对外暴露 HTTP 接口，由订单/退款服务在同一 JVM 内直接调用 InventoryService。

### 4.1 初始化商品库存（管理员）

- **Method:** `POST`  **Path:** `/api/admin/inventory`  **Auth:** ADMIN
- **说明：** 管理员手动设置初始库存（> 0）。注意：商品创建时（ProductService 调用 InventoryService 内部方法）会自动写入一条 available=0 的记录，本接口用于后续设置实际初始库存。

**Request Body:**
```json
{
  "productId": 1,
  "quantity": 100
}
```

**Response 200:**
```json
{"code": 0, "msg": "success", "data": {"inventoryId": 1}}
```

**Error Responses:**
```json
{"code": 12007, "msg": "商品不存在", "data": null}
{"code": 13004, "msg": "该商品库存已初始化", "data": null}
{"code": 13002, "msg": "操作数量必须大于0", "data": null}
```

---

### 4.2 补充库存（管理员）

- **Method:** `PUT`  **Path:** `/api/admin/inventory/{productId}/restock`  **Auth:** ADMIN

**Request Body:**
```json
{
  "quantity": 50,
  "remark": "补货入库"
}
```

**Response 200:**
```json
{
  "code": 0,
  "msg": "success",
  "data": {
    "productId": 1,
    "beforeStock": 30,
    "afterStock": 80
  }
}
```

**Error Responses:**
```json
{"code": 13001, "msg": "商品库存记录不存在", "data": null}
{"code": 13002, "msg": "操作数量必须大于0", "data": null}
```

**补货操作步骤（同步执行）：**
```
1. 查询 inventory.available_stock 作为 beforeStock
2. UPDATE inventory SET available_stock = available_stock + quantity,
                        total_stock = total_stock + quantity
   WHERE product_id = ?
3. INCRBY inventory:available:{productId} quantity
4. INSERT inventory_log (change_type='RESTOCK', change_quantity=+quantity,
                          before_stock=beforeStock, after_stock=beforeStock+quantity, ...)
```

---

### 4.3 查询商品库存（公开）

- **Method:** `GET`  **Path:** `/api/products/{productId}/inventory`  **Auth:** 无

**Response 200:**
```json
{
  "code": 0,
  "msg": "success",
  "data": {
    "productId": 1,
    "availableStock": 80
  }
}
```

**Error Responses:**
```json
{"code": 13001, "msg": "商品库存记录不存在", "data": null}
```

> 优先读 Redis `inventory:available:{productId}`；Key 不存在则查 MySQL 并回填 Redis。

---

### 4.4 查询库存变更记录（管理员）

- **Method:** `GET`  **Path:** `/api/admin/inventory/{productId}/logs`  **Auth:** ADMIN
- **Query Params:** `page`（默认0）、`size`（默认20）

**Response 200:**
```json
{
  "code": 0,
  "msg": "success",
  "data": {
    "total": 50,
    "page": 0,
    "size": 20,
    "items": [
      {
        "logId": 1,
        "productId": 1,
        "changeType": "DEDUCT",
        "changeQuantity": -2,
        "beforeStock": 80,
        "afterStock": 78,
        "orderNo": "202605231000000000011234",
        "remark": "订单扣减",
        "createdAt": "2026-05-23T10:00:01"
      }
    ]
  }
}
```

## 5. 关键流程说明

### 5.1 下单库存扣减（内部方法，由 OrderService 调用）

```
输入：productId, quantity, orderNo

前置检查：
  if NOT EXISTS inventory:available:{productId}:
    从 MySQL 查询 available_stock 并回填 Redis（防止 Key 缺失时 DECRBY 从 0 起算导致误判）

1. newVal = DECRBY inventory:available:{productId} quantity
   // DECRBY 是 Redis 原子操作，无需额外 GET；beforeStock 由返回值推算
2. if newVal < 0:
     INCRBY inventory:available:{productId} quantity   // 立即回滚 Redis
     throw BusinessException(13003, "库存不足")
3. beforeStock = newVal + quantity   // 从 DECRBY 返回值推算，无竞争
4. UPDATE inventory SET available_stock = available_stock - quantity
   WHERE product_id = ?
   // 若 MySQL UPDATE 失败：执行 INCRBY inventory:available:{productId} quantity 回滚 Redis，抛出异常
5. INSERT inventory_log (change_type='DEDUCT', change_quantity=-quantity,
                          before_stock=beforeStock, after_stock=newVal,
                          order_no=orderNo, remark='订单扣减')
```

### 5.2 取消/退款库存回滚（内部方法，由 OrderService/RefundService 调用）

```
输入：productId, quantity, orderNo

1. beforeStock = 当前 available_stock（查 DB）
2. UPDATE inventory SET available_stock = available_stock + quantity
   WHERE product_id = ?
3. INCRBY inventory:available:{productId} quantity
4. INSERT inventory_log (change_type='ROLLBACK', change_quantity=+quantity,
                          before_stock=beforeStock, after_stock=beforeStock+quantity,
                          order_no=orderNo, remark='库存回滚')
```

### 5.3 并发超卖防护示意

```
初始库存：inventory:available:1 = "10"

T1: DECRBY inventory:available:1 8  → 返回 2   ✓ 扣减成功
T2: DECRBY inventory:available:1 5  → 返回 -3  ✗ 立即 INCRBY 5 回滚，返回库存不足
T3: DECRBY inventory:available:1 2  → 返回 0   ✓ 扣减成功

Redis DECRBY 保证原子性，多并发请求不会出现超卖。
```

## 6. 错误码清单

| 错误码 | HTTP状态码 | 错误信息 | 触发场景 |
|--------|-----------|---------|---------|
| 13001 | 404 | 商品库存记录不存在 | 操作未初始化库存的商品 |
| 13002 | 400 | 操作数量必须大于0 | 初始化/补货时数量 ≤ 0 |
| 13003 | 400 | 库存不足 | 下单时 Redis DECRBY 结果 < 0（由订单模块返回给用户） |
| 13004 | 400 | 该商品库存已初始化 | 重复初始化同一商品库存 |
