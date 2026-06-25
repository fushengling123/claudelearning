---
飞书文档URL: https://gqwdmfwk7m2.feishu.cn/docx/WHnwdgq6eoScXqxTAKScAoaRnNg
创建日期: 2026-05-23
模块: 订单流程
版本: v1.0
对应PRD: docs/prd/PRD-05-订单流程.md
---

# TRD-05 订单流程技术需求文档

## 1. 模块技术概述

订单流程模块覆盖下单→付款→发货→完成的完整交易闭环，包含7状态状态机、价格快照和地址快照。

**核心技术决策：**
- **订单号格式：** `yyyyMMddHHmmss` + userId后6位（不足补0） + 4位随机数字（共24位）
- **价格快照：** 下单时将商品当前价格写入 `order_item.price`，后续改价不影响此订单
- **地址快照：** 下单时将收货地址序列化为 JSON 存入 `order.address_snapshot`
- **库存扣减：** 调用库存模块内部方法（`InventoryService.deduct()`），所有商品全成功或全回滚（`@Transactional` 保证）
- **购物车清除：** 下单成功后，调用购物车模块内部方法删除已下单商品（`CartService.removeItems()`）
- **订单总金额：** `Σ(order_item.price × order_item.quantity)`

**订单状态枚举：**
- `PENDING_PAYMENT`（待付款）→ `PAID`（已付款）→ `SHIPPED`（已发货）→ `COMPLETED`（已完成）
- `PENDING_PAYMENT` → `CANCELLED`（已取消）
- `PAID` → `REFUNDING`（退款中，由退款模块触发）→ `REFUNDED`（已退款）或回到 `PAID`（退款驳回）

## 2. 数据库表设计

### 2.1 `orders` 表

> **注意：** `order` 是 MySQL 保留字，表名使用 `orders` 以避免 ORM/迁移工具兼容性问题。

```sql
CREATE TABLE `orders` (
  `id`               BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT  COMMENT '订单ID',
  `order_no`         VARCHAR(24)      NOT NULL                 COMMENT '订单号（24位：yyyyMMddHHmmss(14)+userId后6位(6)+随机4位(4)）',
  `user_id`          BIGINT UNSIGNED  NOT NULL                 COMMENT '买家用户ID',
  `total_amount`     DECIMAL(10,2)    NOT NULL                 COMMENT '订单总金额（下单时计算，快照）',
  `status`           VARCHAR(20)      NOT NULL DEFAULT 'PENDING_PAYMENT'  COMMENT '订单状态：PENDING_PAYMENT/PAID/SHIPPED/COMPLETED/CANCELLED/REFUNDING/REFUNDED',
  `address_snapshot` JSON             NOT NULL                 COMMENT '收货地址快照（含receiverName/receiverPhone/province/city/district/detail）',
  `cancel_reason`    VARCHAR(200)     DEFAULT NULL             COMMENT '取消原因',
  `paid_at`          DATETIME         DEFAULT NULL             COMMENT '付款时间',
  `shipped_at`       DATETIME         DEFAULT NULL             COMMENT '发货时间',
  `completed_at`     DATETIME         DEFAULT NULL             COMMENT '完成时间',
  `created_at`       DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at`       DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_order_no` (`order_no`),
  KEY `idx_user_id` (`user_id`),
  KEY `idx_status` (`status`),
  KEY `idx_created_at` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='订单主表（MySQL >= 5.7，使用 JSON 类型）';
```

### 2.2 order_item 表

```sql
CREATE TABLE `order_item` (
  `id`           BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT  COMMENT '明细ID',
  `order_id`     BIGINT UNSIGNED  NOT NULL                 COMMENT '订单ID',
  `product_id`   BIGINT UNSIGNED  NOT NULL                 COMMENT '商品ID',
  `product_name` VARCHAR(200)     NOT NULL                 COMMENT '商品名称快照（下单时复制）',
  `price`        DECIMAL(10,2)    NOT NULL                 COMMENT '商品单价快照（下单时复制）',
  `quantity`     INT              NOT NULL                 COMMENT '购买数量',
  `subtotal`     DECIMAL(10,2)    NOT NULL                 COMMENT '小计 = price × quantity',
  `created_at`   DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_order_id` (`order_id`),
  KEY `idx_product_id` (`product_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='订单明细表';
```

### 2.3 order_status_log 表

```sql
CREATE TABLE `order_status_log` (
  `id`          BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT  COMMENT '日志ID',
  `order_id`    BIGINT UNSIGNED  NOT NULL                 COMMENT '订单ID',
  `from_status` VARCHAR(20)      DEFAULT NULL             COMMENT '变更前状态（首次创建为NULL）',
  `to_status`   VARCHAR(20)      NOT NULL                 COMMENT '变更后状态',
  `operator`    VARCHAR(50)      NOT NULL                 COMMENT '操作人，格式：普通用户填 userId字符串（如"1"），管理员填 "ADMIN:<userId>"（如"ADMIN:2"），系统触发填 "system"',
  `remark`      VARCHAR(200)     DEFAULT NULL             COMMENT '备注',
  `created_at`  DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP  COMMENT '操作时间',
  PRIMARY KEY (`id`),
  KEY `idx_order_id_created` (`order_id`, `created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='订单状态变更日志表';
```

## 3. Redis 数据结构

本模块无独立 Redis 数据结构。库存扣减/回滚委托给库存模块（`InventoryService`），购物车清除委托给购物车模块（`CartService`）。

## 4. API 接口列表

> **全局鉴权错误说明：** 所有标注 `Auth: Bearer Token` 的接口，未携带有效 Token 返回 `{"code": 11006, "msg": "请先登录", "data": null}`，不再单独列出。

### 4.1 创建订单

- **Method:** `POST`  **Path:** `/api/orders`  **Auth:** Bearer Token

**Request Body:**
```json
{
  "productIds": [101, 102],
  "addressId": 1
}
```

> `productIds`：用户选择要下单的商品ID列表（至少1个）；商品数量从购物车读取（HGET cart:{userId} {productId}）。PRD 描述"从购物车选择商品下单"，本 TRD 实现为：下单必须先将商品加入购物车，购物车中的数量即为订单数量。

**Response 200:**
```json
{
  "code": 0,
  "msg": "success",
  "data": {
    "orderId": 1,
    "orderNo": "202605231000000000011234",
    "totalAmount": 13797.00,
    "status": "PENDING_PAYMENT"
  }
}
```

**创建订单流程（`@Transactional`，任一步骤异常自动回滚）：**
```
1. 校验 productIds 非空（至少1个），否则返回 15001
   去重 productIds（转 LinkedHashSet），保留原有顺序；若有重复则在后续步骤中每个商品只处理一次
2. 查询 addressId，校验存在（否则 15004）且属于当前用户（否则 15005）
3. 批量从购物车获取数量：HGET cart:{userId} {productId}
   → 若某 productId 不在购物车中：返回 14004
   → 购物车数量由 TRD-04 4.2 保证（quantity<=0 时触发 HDEL），此处断言数量 > 0
4. 批量查询商品信息，校验均为 ON_SALE 状态
   → 若某商品非 ON_SALE：返回 15002（含商品名称）
5. 按顺序逐个扣减库存：InventoryService.deduct(productId, quantity, orderNo)
   → 任一扣减失败（库存不足）：主动调用 InventoryService.rollback 逆序回滚已成功扣减的商品（Redis 回滚），返回 15003（含商品名称）
   → 注意：MySQL 层由 @Transactional 回滚，但 Redis DECRBY 不在事务内，需显式 INCRBY 回滚（TRD-03 5.1 已定义此逻辑）
6. 生成订单号（yyyyMMddHHmmss + userId后6位补零 + 4位随机数）
7. 构建 address_snapshot JSON（见 5.3）
8. 计算 totalAmount = Σ(product.price × cartQuantity)
9. INSERT order（status=PENDING_PAYMENT）
10. INSERT order_item 列表（快照 productName、price，计算 subtotal）
11. INSERT order_status_log（fromStatus=NULL, toStatus=PENDING_PAYMENT, operator=userId, remark="创建订单"）
12. CartService.removeItems(userId, productIds)（清除购物车中已下单商品）
```

**Error Responses:**
```json
{"code": 15001, "msg": "请至少选择一件商品", "data": null}
{"code": 15004, "msg": "收货地址不存在", "data": null}
{"code": 15005, "msg": "无权限使用该收货地址", "data": null}
{"code": 14004, "msg": "指定商品不在购物车中", "data": null}
{"code": 15002, "msg": "商品[iPhone 15]已下架或不存在", "data": null}
{"code": 15003, "msg": "商品[iPhone 15]库存不足", "data": null}
```

---

### 4.2 查询订单列表

- **Method:** `GET`  **Path:** `/api/orders`  **Auth:** Bearer Token
- **Query Params:** `status`（可选，枚举值过滤）、`page`（默认0）、`size`（默认20，最大100）

> **PRD 偏差说明：** PRD 3.2 写"默认每页10条"，本 TRD 统一为 20（与其他列表接口一致）。

**Response 200:**
```json
{
  "code": 0,
  "msg": "success",
  "data": {
    "total": 3,
    "page": 0,
    "size": 20,
    "items": [
      {
        "orderId": 1,
        "orderNo": "202605231000000000011234",
        "totalAmount": 13797.00,
        "status": "PENDING_PAYMENT",
        "createdAt": "2026-05-23T10:00:01",
        "firstProductName": "iPhone 15",
        "firstProductMainImage": "https://example.com/img/iphone15.jpg"
      }
    ]
  }
}
```

> `firstProductName`：该订单第一条 order_item 的 product_name。`firstProductMainImage`：从 product_image 表查询该商品的 MAIN 类型图片 URL（无则 null）。仅返回当前用户自己的订单，按 `created_at DESC` 排序。

---

### 4.3 查询订单详情

- **Method:** `GET`  **Path:** `/api/orders/{orderId}`  **Auth:** Bearer Token

**Response 200:**
```json
{
  "code": 0,
  "msg": "success",
  "data": {
    "orderId": 1,
    "orderNo": "202605231000000000011234",
    "userId": 1,
    "totalAmount": 13797.00,
    "status": "PENDING_PAYMENT",
    "addressSnapshot": {
      "receiverName": "张三",
      "receiverPhone": "13812345678",
      "province": "广东省",
      "city": "深圳市",
      "district": "南山区",
      "detail": "科技园路1号"
    },
    "cancelReason": null,
    "createdAt": "2026-05-23T10:00:01",
    "paidAt": null,
    "shippedAt": null,
    "completedAt": null,
    "items": [
      {
        "orderItemId": 1,
        "productId": 101,
        "productName": "iPhone 15",
        "price": 5999.00,
        "quantity": 2,
        "subtotal": 11998.00
      },
      {
        "orderItemId": 2,
        "productId": 102,
        "productName": "AirPods Pro",
        "price": 1799.00,
        "quantity": 1,
        "subtotal": 1799.00
      }
    ]
  }
}
```

**Error Responses:**
```json
{"code": 15006, "msg": "订单不存在", "data": null}
{"code": 15007, "msg": "无权限操作该订单", "data": null}
```

---

### 4.4 取消订单

- **Method:** `PUT`  **Path:** `/api/orders/{orderId}/cancel`  **Auth:** Bearer Token

**Request Body:**
```json
{
  "cancelReason": "不想要了"
}
```

> **扩展说明：** PRD 未定义取消原因字段；本 TRD 新增可选字段 `cancelReason`（VARCHAR(200)，可为 null）存入 `order.cancel_reason` 和状态日志 remark，便于后续追溯。前端可不传，后端不强校验。

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**取消流程（`@Transactional`）：**
```
1. 查订单，校验存在（否则 15006）且属于当前用户（否则 15007）
2. 校验状态 == PENDING_PAYMENT（否则返回 15008）
3. UPDATE orders SET status='CANCELLED', cancel_reason=? WHERE id=?
4. INSERT order_status_log（fromStatus=PENDING_PAYMENT, toStatus=CANCELLED, operator=userId, remark=cancelReason）
5. @Transactional 提交后（或事务内最后），逐个回滚库存：
   InventoryService.rollback(productId, quantity, orderNo)
   → MySQL available_stock + quantity（在独立事务内）
   → INCRBY inventory:available:{productId} quantity（Redis，不在 @Transactional 内）
   → INSERT inventory_log（ROLLBACK 流水）
```

> **事务边界说明：** 步骤 3-4 在 createOrder 的 @Transactional 内；步骤 5 的库存回滚调用 InventoryService.rollback，该方法内部开启独立事务（@Transactional(propagation=REQUIRES_NEW)）确保库存流水写入不被外层事务回滚。Redis 操作不在任何事务内。

**Error Responses:**
```json
{"code": 15006, "msg": "订单不存在", "data": null}
{"code": 15007, "msg": "无权限操作该订单", "data": null}
{"code": 15008, "msg": "当前订单状态不允许此操作", "data": null}
```

---

### 4.5 模拟付款

- **Method:** `PUT`  **Path:** `/api/orders/{orderId}/pay`  **Auth:** Bearer Token

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**付款流程：**
```
1. 查订单，校验存在（否则 15006）且属于当前用户（否则 15007）
2. 校验状态 == PENDING_PAYMENT（否则返回 15008）
3. UPDATE orders SET status='PAID', paid_at=NOW() WHERE id=?
4. INSERT order_status_log（fromStatus=PENDING_PAYMENT, toStatus=PAID, operator=userId, remark="模拟付款"）
```

**Error Responses:**
```json
{"code": 15006, "msg": "订单不存在", "data": null}
{"code": 15007, "msg": "无权限操作该订单", "data": null}
{"code": 15008, "msg": "当前订单状态不允许此操作", "data": null}
```

---

### 4.6 发货（管理员）

- **Method:** `PUT`  **Path:** `/api/admin/orders/{orderId}/ship`  **Auth:** ADMIN

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**发货流程：**
```
1. 查订单，校验存在（否则 15006）
2. 校验状态 == PAID（否则返回 15008）
3. UPDATE orders SET status='SHIPPED', shipped_at=NOW() WHERE id=?
4. INSERT order_status_log（fromStatus=PAID, toStatus=SHIPPED, operator=adminUserId, remark="管理员发货"）
```

**Error Responses:**
```json
{"code": 15006, "msg": "订单不存在", "data": null}
{"code": 15008, "msg": "当前订单状态不允许此操作", "data": null}
```

---

### 4.7 确认收货

- **Method:** `PUT`  **Path:** `/api/orders/{orderId}/confirm`  **Auth:** Bearer Token

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**确认收货流程：**
```
1. 查订单，校验存在（否则 15006）且属于当前用户（否则 15007）
2. 校验状态 == SHIPPED（否则返回 15008）
3. UPDATE orders SET status='COMPLETED', completed_at=NOW() WHERE id=?
4. INSERT order_status_log（fromStatus=SHIPPED, toStatus=COMPLETED, operator=userId, remark="确认收货"）
```

**Error Responses:**
```json
{"code": 15006, "msg": "订单不存在", "data": null}
{"code": 15007, "msg": "无权限操作该订单", "data": null}
{"code": 15008, "msg": "当前订单状态不允许此操作", "data": null}
```

---

### 4.8 查询订单状态历史

- **Method:** `GET`  **Path:** `/api/orders/{orderId}/status-logs`  **Auth:** Bearer Token

**Response 200:**
```json
{
  "code": 0,
  "msg": "success",
  "data": [
    {
      "fromStatus": null,
      "toStatus": "PENDING_PAYMENT",
      "operator": "1",
      "remark": "创建订单",
      "createdAt": "2026-05-23T10:00:01"
    },
    {
      "fromStatus": "PENDING_PAYMENT",
      "toStatus": "PAID",
      "operator": "1",
      "remark": "模拟付款",
      "createdAt": "2026-05-23T10:05:00"
    }
  ]
}
```

**Error Responses:**
```json
{"code": 15006, "msg": "订单不存在", "data": null}
{"code": 15007, "msg": "无权限操作该订单", "data": null}
```

---

### 4.9 管理员查询所有订单

- **Method:** `GET`  **Path:** `/api/admin/orders`  **Auth:** ADMIN
- **Query Params:** `userId`（可选，按用户筛选）、`status`（可选）、`page`（默认0）、`size`（默认20，最大100）
- 按 `created_at DESC` 排序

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
        "orderId": 1,
        "orderNo": "202605231000000000011234",
        "userId": 1,
        "totalAmount": 13797.00,
        "status": "PENDING_PAYMENT",
        "createdAt": "2026-05-23T10:00:01",
        "firstProductName": "iPhone 15",
        "firstProductMainImage": "https://example.com/img/iphone15.jpg"
      }
    ]
  }
}
```

## 5. 关键流程说明

### 5.1 订单状态机

```
[PENDING_PAYMENT] --用户取消--> [CANCELLED]
[PENDING_PAYMENT] --用户付款--> [PAID]
[PAID]            --管理员发货--> [SHIPPED]
[SHIPPED]         --用户确认收货--> [COMPLETED]
[PAID]            --用户申请退款（退款模块触发）--> [REFUNDING]
[REFUNDING]       --管理员通过退款（退款模块触发）--> [REFUNDED]
[REFUNDING]       --管理员驳回退款（退款模块触发）--> [PAID]
```

**非法转换示例（均返回 15008）：**
- `COMPLETED` → 任何状态
- `CANCELLED` → 任何状态
- `REFUNDED` → 任何状态
- `PAID` → `CANCELLED`（已付款不能直接取消）
- `SHIPPED` → `CANCELLED`

### 5.2 下单原子性保证

```java
@Transactional
public CreateOrderResponse createOrder(Long userId, List<Long> productIds, Long addressId) {
    // 步骤1-12（见 4.1 创建订单流程）
    // @Transactional 保证：INSERT orders、INSERT order_item、INSERT order_status_log 全部成功或全部回滚
    // 库存 Redis 扣减不在 @Transactional 范围内；扣减失败时需显式调用 InventoryService.rollback 回滚已成功的 Redis Key
    // CartService.removeItems() 操作 Redis，在 @Transactional 之外、最后执行
}
```

> **事务边界：**
> - **MySQL（@Transactional 内）：** INSERT orders / order_item / order_status_log；库存 MySQL `UPDATE available_stock`（在 InventoryService.deduct 的独立事务内）
> - **Redis（@Transactional 外）：** `DECRBY inventory:available:{productId}`（不在事务内，失败需手动 INCRBY 回滚）；`CartService.removeItems` 的 `HDEL cart:{userId} fields`
> - 若 CartService.removeItems 失败，不影响订单，购物车保持旧状态，用户可手动清除。

### 5.3 地址快照 JSON 结构

下单时从 `user_address` 表读取地址，序列化为如下 JSON 存入 `order.address_snapshot`：

```json
{
  "receiverName": "张三",
  "receiverPhone": "13812345678",
  "province": "广东省",
  "city": "深圳市",
  "district": "南山区",
  "detail": "科技园路1号"
}
```

> 即使用户后续修改或删除了收货地址，订单的地址快照也不变。

### 5.4 订单号生成算法

```java
// 格式：yyyyMMddHHmmss（14位）+ userId后6位（补0，6位）+ 随机数（0000~9999，4位）= 24位
// 示例：userId=1，时间=2026-05-23 10:00:00，随机=1234
// 结果：20260523100000000001 1234 → "202605231000000000011234"
String orderNo = LocalDateTime.now().format(DateTimeFormatter.ofPattern("yyyyMMddHHmmss"))
    + String.format("%06d", userId % 1000000)
    + String.format("%04d", ThreadLocalRandom.current().nextInt(10000));
```

## 6. 错误码清单

| 错误码 | HTTP状态码 | 错误信息 | 触发场景 |
|--------|-----------|---------|---------|
| 14004 | 400 | 指定商品不在购物车中 | 下单时选择了未加入购物车的 productId（来自购物车模块） |
| 15001 | 400 | 请至少选择一件商品 | productIds 为空 |
| 15002 | 400 | 商品[xxx]已下架或不存在 | 下单时商品非 ON_SALE |
| 15003 | 400 | 商品[xxx]库存不足 | 下单时库存不足（InventoryService.deduct 返回失败） |
| 15004 | 400 | 收货地址不存在 | 指定 addressId 不存在（PRD: HTTP 400） |
| 15005 | 403 | 无权限使用该收货地址 | 使用他人地址下单 |
| 15006 | 404 | 订单不存在 | 操作不存在的 orderId |
| 15007 | 403 | 无权限操作该订单 | 普通用户操作他人订单 |
| 15008 | 400 | 当前订单状态不允许此操作 | 非法状态转换 |
