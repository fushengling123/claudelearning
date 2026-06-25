---
飞书文档URL: https://gqwdmfwk7m2.feishu.cn/docx/MTnLd5UyOoauguxJSB3cPaSVnEg
创建日期: 2026-05-23
模块: 商品管理
版本: v1.0
对应PRD: docs/prd/PRD-02-商品管理.md
---

# TRD-02 商品管理技术需求文档

## 1. 模块技术概述

商品管理模块负责商品分类（二级）、商品信息 CRUD 及图片管理。商品状态采用枚举：`ON_SALE`（上架）、`OFF_SALE`（下架）、`DELETED`（已删除）。分类支持两级树形结构（`parent_id=0` 为一级分类）。

**核心技术决策：**
- 商品状态机：创建时默认 `OFF_SALE`，需手动上架；删除前必须先下架
- 分类树：查询时从 DB 拉取所有启用分类，在内存中组装树结构
- 商品列表（公开）：仅返回 `ON_SALE` 状态商品，支持按分类ID筛选和关键字搜索
- 图片分主图（MAIN）和详情图（DETAIL），主图最多 1 张，详情图不限

## 2. 数据库表设计

### 2.1 category 表

```sql
CREATE TABLE `category` (
  `id`         BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT   COMMENT '分类ID',
  `name`       VARCHAR(50)      NOT NULL                  COMMENT '分类名称',
  `parent_id`  BIGINT UNSIGNED  NOT NULL DEFAULT 0        COMMENT '父分类ID，0表示一级分类',
  `sort`       INT              NOT NULL DEFAULT 0         COMMENT '排序序号，越小越靠前',
  `status`     TINYINT          NOT NULL DEFAULT 1         COMMENT '状态：1启用 0禁用',
  `created_at` DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_parent_id` (`parent_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='商品分类表（支持二级分类）';
```

### 2.2 product 表

```sql
CREATE TABLE `product` (
  `id`          BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT    COMMENT '商品ID',
  `category_id` BIGINT UNSIGNED  NOT NULL                   COMMENT '所属分类ID（必须为二级分类）',
  `name`        VARCHAR(200)     NOT NULL                   COMMENT '商品名称',
  `description` TEXT             DEFAULT NULL               COMMENT '商品描述',
  `price`       DECIMAL(10,2)    NOT NULL                   COMMENT '商品价格（单位：元）',
  `status`      VARCHAR(10)      NOT NULL DEFAULT 'OFF_SALE' COMMENT '状态：ON_SALE上架 OFF_SALE下架 DELETED已删除',
  `created_at`  DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at`  DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_category_id` (`category_id`),
  KEY `idx_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='商品表';
```

### 2.3 product_image 表

```sql
CREATE TABLE `product_image` (
  `id`         BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT  COMMENT '图片ID',
  `product_id` BIGINT UNSIGNED  NOT NULL                 COMMENT '所属商品ID',
  `url`        VARCHAR(500)     NOT NULL                 COMMENT '图片URL',
  `type`       VARCHAR(10)      NOT NULL DEFAULT 'DETAIL' COMMENT '图片类型：MAIN主图 DETAIL详情图',
  `sort`       INT              NOT NULL DEFAULT 0         COMMENT '排序序号，越小越靠前',
  `created_at` DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_product_id` (`product_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='商品图片表';
```

## 3. Redis 数据结构

本模块无 Redis 数据结构。商品详情直接查询 MySQL，高频读取可在后续优化中加缓存（当前不实现）。

## 4. API 接口列表

> **全局鉴权错误说明：** 所有标注 `Auth: Bearer Token / ADMIN` 的接口若未携带有效 Token 或权限不足，返回 `{"code": 11006, "msg": "请先登录", "data": null}` 或 `{"code": 10002, "msg": "无权限操作", "data": null}`，各 API 小节不再单独列出。

### 4.1 创建分类（管理员）

- **Method:** `POST`  **Path:** `/api/admin/categories`  **Auth:** ADMIN

**Request Body:**
```json
{
  "name": "手机",
  "parentId": 1,
  "sort": 0
}
```

**Response 200:**
```json
{"code": 0, "msg": "success", "data": {"categoryId": 3}}
```

**Error Responses:**
```json
{"code": 12001, "msg": "分类名称已存在", "data": null}
{"code": 12002, "msg": "父分类不存在", "data": null}
{"code": 12013, "msg": "分类层级最多2级", "data": null}
```

> `parentId` 可选，缺省或传 0 均表示创建一级分类。若 parentId 指向的分类本身是二级分类（parent_id != 0），则返回 12013。

---

### 4.2 修改分类（管理员）

- **Method:** `PUT`  **Path:** `/api/admin/categories/{categoryId}`  **Auth:** ADMIN

**Request Body:**
```json
{
  "name": "智能手机",
  "sort": 1,
  "status": 1
}
```

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**Error Responses:**
```json
{"code": 12003, "msg": "分类不存在", "data": null}
```

---

### 4.3 删除分类（管理员）

- **Method:** `DELETE`  **Path:** `/api/admin/categories/{categoryId}`  **Auth:** ADMIN

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**Error Responses:**
```json
{"code": 12003, "msg": "分类不存在", "data": null}
{"code": 12004, "msg": "该分类下有子分类，无法删除", "data": null}
{"code": 12005, "msg": "该分类下有商品，无法删除", "data": null}
```

---

### 4.4 获取分类树（公开）

- **Method:** `GET`  **Path:** `/api/categories/tree`  **Auth:** 无

**Response 200:**
```json
{
  "code": 0,
  "msg": "success",
  "data": [
    {
      "categoryId": 1,
      "name": "电子产品",
      "sort": 0,
      "status": 1,
      "children": [
        {"categoryId": 3, "name": "手机", "sort": 0, "status": 1, "children": []}
      ]
    },
    {
      "categoryId": 2,
      "name": "服装",
      "sort": 1,
      "status": 1,
      "children": []
    }
  ]
}
```

---

### 4.5 创建商品（管理员）

- **Method:** `POST`  **Path:** `/api/admin/products`  **Auth:** ADMIN

**Request Body:**
```json
{
  "categoryId": 3,
  "name": "iPhone 15",
  "description": "Apple iPhone 15 128GB",
  "price": 5999.00
}
```

**Response 200:**
```json
{"code": 0, "msg": "success", "data": {"productId": 1}}
```

**Error Responses:**
```json
{"code": 12003, "msg": "分类不存在", "data": null}
{"code": 12006, "msg": "必须指定二级分类", "data": null}
```

> 商品创建后默认状态为 `OFF_SALE`（下架），需单独调用上架接口。
> **副作用（BR-P07）：** 创建成功后，同步在 `inventory` 表插入一条记录（`product_id`=新商品ID, `available_stock=0`, `frozen_stock=0`, `total_stock=0`），并将 Redis Key `inventory:available:{productId}` 初始化为 `"0"`。

---

### 4.6 修改商品（管理员）

- **Method:** `PUT`  **Path:** `/api/admin/products/{productId}`  **Auth:** ADMIN

**Request Body:**（字段均可选，仅传需修改的字段）
```json
{
  "categoryId": 3,
  "name": "iPhone 15 Pro",
  "description": "Apple iPhone 15 Pro 256GB",
  "price": 7999.00
}
```

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**Error Responses:**
```json
{"code": 12007, "msg": "商品不存在", "data": null}
{"code": 12008, "msg": "已上架商品不允许修改价格", "data": null}
```

---

### 4.7 上架商品（管理员）

- **Method:** `PUT`  **Path:** `/api/admin/products/{productId}/on-sale`  **Auth:** ADMIN

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**Error Responses:**
```json
{"code": 12007, "msg": "商品不存在", "data": null}
{"code": 12009, "msg": "商品当前状态不允许该操作", "data": null}
```

> 只有 `OFF_SALE` 状态可上架；`DELETED` 状态不可上架。

---

### 4.8 下架商品（管理员）

- **Method:** `PUT`  **Path:** `/api/admin/products/{productId}/off-sale`  **Auth:** ADMIN

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**Error Responses:**
```json
{"code": 12007, "msg": "商品不存在", "data": null}
{"code": 12009, "msg": "商品当前状态不允许该操作", "data": null}
```

> 只有 `ON_SALE` 状态可下架。

---

### 4.9 删除商品（管理员）

- **Method:** `DELETE`  **Path:** `/api/admin/products/{productId}`  **Auth:** ADMIN

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**Error Responses:**
```json
{"code": 12007, "msg": "商品不存在", "data": null}
{"code": 12010, "msg": "请先下架商品再删除", "data": null}
{"code": 12012, "msg": "商品存在未完成订单，无法删除", "data": null}
```

> 逻辑删除：将 status 改为 `DELETED`，不物理删除数据。
> 删除前检查顺序：① status == ON_SALE → 返回 12010；② 存在 status IN ('PENDING_PAYMENT','PAID','SHIPPED','REFUNDING') 的订单 → 返回 12012；③ 通过则执行逻辑删除。

---

### 4.10 查询商品列表（公开）

- **Method:** `GET`  **Path:** `/api/products`  **Auth:** 无
- **Query Params:** `categoryId`（可选）、`keyword`（可选）、`page`（默认0）、`size`（默认20，最大100）

**Response 200:**
```json
{
  "code": 0,
  "msg": "success",
  "data": {
    "total": 100,
    "page": 0,
    "size": 10,
    "items": [
      {
        "productId": 1,
        "name": "iPhone 15",
        "price": 5999.00,
        "status": "ON_SALE",
        "mainImage": "https://example.com/images/iphone15.jpg"
      }
    ]
  }
}
```

> 只返回 `ON_SALE` 状态商品；mainImage 为 type=MAIN 的第一张图片 URL（无图则为 null）。
> **categoryId 过滤规则：** 若传入一级分类ID，自动包含其下所有子分类商品（SQL：`WHERE category_id IN (SELECT id FROM category WHERE id=? OR parent_id=?)`）。

---

### 4.11 查询商品详情（公开）

- **Method:** `GET`  **Path:** `/api/products/{productId}`  **Auth:** 无

**Response 200:**
```json
{
  "code": 0,
  "msg": "success",
  "data": {
    "productId": 1,
    "categoryId": 3,
    "categoryName": "手机",
    "name": "iPhone 15",
    "description": "Apple iPhone 15 128GB",
    "price": 5999.00,
    "status": "ON_SALE",
    "images": [
      {"imageId": 1, "url": "https://example.com/images/main.jpg", "type": "MAIN", "sort": 0},
      {"imageId": 2, "url": "https://example.com/images/detail1.jpg", "type": "DETAIL", "sort": 0}
    ]
  }
}
```

**Error Responses:**
```json
{"code": 12007, "msg": "商品不存在", "data": null}
```

> 下架和删除状态的商品，普通用户访问返回 12007；ADMIN 可查看任意状态。

---

### 4.12 新增商品图片（管理员）

- **Method:** `POST`  **Path:** `/api/admin/products/{productId}/images`  **Auth:** ADMIN

**Request Body:**
```json
{
  "url": "https://example.com/images/new.jpg",
  "type": "DETAIL",
  "sort": 1
}
```

**Response 200:**
```json
{"code": 0, "msg": "success", "data": {"imageId": 3}}
```

**Error Responses:**
```json
{"code": 12007, "msg": "商品不存在", "data": null}
```

---

### 4.13 删除商品图片（管理员）

- **Method:** `DELETE`  **Path:** `/api/admin/products/{productId}/images/{imageId}`  **Auth:** ADMIN

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**Error Responses:**
```json
{"code": 12007, "msg": "商品不存在", "data": null}
{"code": 12011, "msg": "商品图片不存在", "data": null}
```

## 5. 关键流程说明

### 5.1 商品状态流转

```
[OFF_SALE] --上架--> [ON_SALE]
[ON_SALE]  --下架--> [OFF_SALE]
[OFF_SALE] --删除--> [DELETED]
[ON_SALE]  --删除--> ❌ 不允许（必须先下架）
[DELETED]  --任何操作--> ❌ 不允许
```

### 5.2 分类树组装算法

```
1. SELECT * FROM category WHERE status = 1 ORDER BY sort ASC
2. 将所有分类按 id 建立 Map<id, CategoryNode>
3. 遍历分类列表：
   - parent_id == 0：加入根节点列表
   - parent_id != 0：追加到父节点的 children 列表
4. 返回根节点列表（一级分类，每个含 children）
```

### 5.3 商品分类层级约束

```
创建商品时 categoryId 对应的分类 parent_id 必须 != 0（即必须是二级分类）
一级分类（parent_id=0）不可直接挂商品
```

## 6. 错误码清单

| 错误码 | HTTP状态码 | 错误信息 | 触发场景 |
|--------|-----------|---------|---------|
| 12001 | 400 | 分类名称已存在 | 创建同名分类 |
| 12002 | 400 | 父分类不存在 | 指定不存在的 parentId |
| 12003 | 404 | 分类不存在 | 操作不存在的 categoryId |
| 12004 | 400 | 该分类下有子分类，无法删除 | 删除含子分类的一级分类 |
| 12005 | 400 | 该分类下有商品，无法删除 | 删除含商品的分类 |
| 12006 | 400 | 必须指定二级分类 | 创建商品时 categoryId 为一级分类 |
| 12007 | 404 | 商品不存在 | 操作不存在/已删除的 productId |
| 12008 | 400 | 已上架商品不允许修改价格 | ON_SALE 状态下修改价格 |
| 12009 | 400 | 商品当前状态不允许该操作 | 非法状态变更（如 DELETED 上架） |
| 12010 | 400 | 请先下架商品再删除 | ON_SALE 状态直接删除 |
| 12011 | 404 | 商品图片不存在 | 删除不存在的 imageId |
| 12012 | 400 | 商品存在未完成订单，无法删除 | 删除商品时存在进行中订单 |
| 12013 | 400 | 分类层级最多2级 | 创建子分类时父分类已是二级分类 |
