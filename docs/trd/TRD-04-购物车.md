---
飞书文档URL: https://gqwdmfwk7m2.feishu.cn/docx/Hfjpd328yoJE0lx2QXvcZqTwn6e
创建日期: 2026-05-23
模块: 购物车
版本: v1.0
对应PRD: docs/prd/PRD-04-购物车.md
---

# TRD-04 购物车技术需求文档

## 1. 模块技术概述

购物车模块完全基于 Redis Hash 实现，不涉及 MySQL 持久化。

**核心技术决策：**
- **存储结构：** Redis Hash，Key = `cart:{userId}`，Field = `productId`（字符串），Value = 数量（字符串）
- **TTL：** 7 天（604800 秒），每次读写购物车时重置 TTL
- **不校验库存：** 加购时只检查商品是否上架，不检查库存数量（库存在下单时校验）
- **数量上限：** 单商品 1~999，超过返回 14003
- **下单后清除：** 订单模块下单成功后，调用购物车 `removeItems(userId, productIds)` 内部方法删除已下单商品
- **无 MySQL 表：** 购物车数据不持久化，Redis 重启后丢失（符合演示系统定位）

## 2. 数据库表设计

本模块无 MySQL 表。

## 3. Redis 数据结构

| Key 格式 | 类型 | Field | Value | TTL |
|---------|------|-------|-------|-----|
| `cart:{userId}` | Hash | `{productId}`（字符串） | 数量（字符串，如 `"2"`） | 7天（604800秒），每次读写重置 |

**操作示意：**
```
HSET cart:1 "101" "2"      // 加购商品101，数量设为2
HSET cart:1 "102" "1"      // 加购商品102，数量设为1
HGETALL cart:1             // 获取全部：{"101":"2","102":"1"}
HINCRBY cart:1 "101" 1     // 仅示意，实际业务逻辑使用 HGET + HSET（见4.1），不使用HINCRBY
HDEL cart:1 "101"          // 删除商品101
DEL cart:1                 // 清空购物车
EXPIRE cart:1 604800       // 重置TTL（每次读写后执行）
```

## 4. API 接口列表

> **全局鉴权错误说明：** 所有接口均标注 `Auth: Bearer Token`，未携带有效 Token 返回 `{"code": 11006, "msg": "请先登录", "data": null}`，不再单独列出。

### 4.1 添加商品到购物车

- **Method:** `POST`  **Path:** `/api/cart/items`  **Auth:** Bearer Token

**Request Body:**
```json
{
  "productId": 101,
  "quantity": 2
}
```

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**逻辑步骤：**
```
1. 校验商品存在且状态为 ON_SALE（查 product 表）
2. 校验 quantity >= 1（否则返回 14003）
3. currentQty = HGET cart:{userId} {productId}（不存在则视为 0）
4. newQty = currentQty + quantity
5. if newQty > 999: 返回 14003
6. HSET cart:{userId} {productId} newQty
7. EXPIRE cart:{userId} 604800
```

**Error Responses:**
```json
{"code": 14001, "msg": "商品不存在或已下架", "data": null}
{"code": 14003, "msg": "单个商品数量不能超过999", "data": null}
```

> **设计说明：** PRD 将"商品不存在"（404）和"商品已下架"（400）作为独立错误处理；本 TRD 合并为 14001（HTTP 400），简化演示系统实现。商品查询和状态校验在同一步骤完成，无需区分。

---

### 4.2 更新购物车商品数量

- **Method:** `PUT`  **Path:** `/api/cart/items/{productId}`  **Auth:** Bearer Token

**Request Body:**
```json
{
  "quantity": 5
}
```

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**逻辑步骤：**
```
1. if quantity <= 0:
     HDEL cart:{userId} {productId}（视为删除）
     若购物车非空（HLEN > 0）：EXPIRE cart:{userId} 604800
     返回成功
2. if quantity > 999: 返回 14003
3. HSET cart:{userId} {productId} quantity（直接覆盖，不累加）
4. EXPIRE cart:{userId} 604800
```

**Error Responses:**
```json
{"code": 14003, "msg": "单个商品数量不能超过999", "data": null}
```

> **注意：** PUT 接口不校验商品是否上架，仅更新数量或删除；不应通过 PUT 将已删除商品重新写入（调用方应确保 productId 已在购物车中）。若购物车中不存在该 productId，直接写入，不报错。

---

### 4.3 删除购物车商品

- **Method:** `DELETE`  **Path:** `/api/cart/items/{productId}`  **Auth:** Bearer Token

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**逻辑步骤：**
```
1. HDEL cart:{userId} {productId}
2. 若购物车非空（HLEN > 0）：EXPIRE cart:{userId} 604800
```

> 幂等操作：删除不存在的商品也返回成功。

---

### 4.4 查询购物车

- **Method:** `GET`  **Path:** `/api/cart`  **Auth:** Bearer Token

**Response 200:**
```json
{
  "code": 0,
  "msg": "success",
  "data": {
    "items": [
      {
        "productId": 101,
        "productName": "iPhone 15",
        "price": 5999.00,
        "status": "ON_SALE",
        "mainImage": "https://example.com/img/iphone15.jpg",
        "quantity": 2,
        "subtotal": 11998.00
      },
      {
        "productId": 102,
        "productName": "AirPods Pro",
        "price": 1799.00,
        "status": "ON_SALE",
        "mainImage": null,
        "quantity": 1,
        "subtotal": 1799.00
      }
    ],
    "totalAmount": 13797.00
  }
}
```

**逻辑步骤：**
```
1. HGETALL cart:{userId} → 得到 Map<productId, quantity>
2. 若 Map 为空：返回 {items: [], totalAmount: 0.00}
3. 批量查询 product 表（IN 条件）获取：name、price、status、主图URL
4. 组装响应（已下架商品也返回，subtotal=price×quantity）
5. totalAmount = Σ(price × quantity)（仅 ON_SALE 商品计入）
6. EXPIRE cart:{userId} 604800
```

> **PRD 偏差说明：** PRD Section 3.5 中响应字段包含 `stock`（当前可用库存），本 TRD 有意省略：购物车展示不应实时查询库存（避免每次查购物车都击穿库存缓存），库存校验推迟至下单时执行。演示系统简化实现。

---

### 4.5 清空购物车

- **Method:** `DELETE`  **Path:** `/api/cart`  **Auth:** Bearer Token

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**逻辑步骤：**
```
1. DEL cart:{userId}
```

> 幂等：购物车本就为空时也返回成功。

## 5. 关键流程说明

### 5.1 下单后购物车清除（内部方法，由 OrderService 调用）

> **PRD 偏差说明：** PRD Section 3.4 描述为"下单成功后系统自动调用此接口清空已下单商品"，措辞为"清空"。本 TRD 实现为 **选择性删除**（仅删除已下单的 productId），保留购物车中其余商品。这与实际电商体验一致：用户往往一次只结算部分商品。

```java
// CartService 内部方法（非 HTTP API），由 OrderService.createOrder() 调用
public void removeItems(Long userId, List<Long> productIds) {
    if (productIds == null || productIds.isEmpty()) return;
    String key = "cart:" + userId;
    String[] fields = productIds.stream().map(String::valueOf).toArray(String[]::new);
    redisTemplate.opsForHash().delete(key, (Object[]) fields);
    Long size = redisTemplate.opsForHash().size(key);
    if (size != null && size > 0) {
        redisTemplate.expire(key, 7, TimeUnit.DAYS);
    }
}
```

### 5.2 TTL 重置策略

每次调用购物车的**任意** API（增/删/改/查）后，均执行 `EXPIRE cart:{userId} 604800`。目的：只要用户保持活跃，购物车就不过期；7天内完全不访问才失效。

### 5.3 数量校验范围

| 场景 | 校验 |
|------|------|
| 加购（4.1） | `1 ≤ quantity ≤ 999`；且 `已有数量 + quantity ≤ 999` |
| 更新（4.2） | `quantity ≤ 0` → 删除该商品；`1 ≤ quantity ≤ 999` → 直接设置 |
| 删除（4.3） | 无数量校验 |

## 6. 错误码清单

| 错误码 | HTTP状态码 | 错误信息 | 触发场景 |
|--------|-----------|---------|---------|
| 14001 | 400 | 商品不存在或已下架 | 加购时商品不存在或非 ON_SALE |
| 14002 | 400 | 购物车为空 | 下单时购物车中无选中商品（由订单模块抛出） |
| 14003 | 400 | 单个商品数量不能超过999 | 加购/更新后数量超限 |
| 14004 | 400 | 指定商品不在购物车中 | 下单时选择了未加购的 productId（由订单模块抛出） |
