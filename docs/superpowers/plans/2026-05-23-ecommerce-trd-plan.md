# 电商演示系统 TRD 文档生成计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为电商演示系统的 6 个业务模块各生成一份 TRD 技术需求文档（本地 Markdown + 飞书文档），每份包含完整 DDL、Redis 数据结构、全量 API 规范（含请求/响应 JSON 示例）和错误码清单。

**Architecture:** 按模块逐个执行（Task 1 → Task 6），每个 Task 独立完成：① 写本地 Markdown → ② lark-doc skill 同步飞书 → ③ 把飞书 URL 写回 frontmatter → ④ git commit。任务间无依赖。

**Tech Stack:** Markdown, superpowers:lark-doc skill, git

---

## 文件结构

```
docs/trd/
├── TRD-01-用户体系.md      ← Task 1
├── TRD-02-商品管理.md      ← Task 2
├── TRD-03-库存管理.md      ← Task 3
├── TRD-04-购物车.md        ← Task 4
├── TRD-05-订单流程.md      ← Task 5
└── TRD-06-退款流程.md      ← Task 6
```

## 全局约定（所有 TRD 共享）

- **工作目录：** `/Users/tester/PycharmProjects/Ai学习`
- **统一响应格式（成功）：** `{"code": 0, "msg": "success", "data": <object or null>}`
- **统一响应格式（失败）：** `{"code": <非0>, "msg": "<错误信息>", "data": null}`
- **鉴权方式：** 请求头 `Authorization: Bearer <JWT Token>`
- **管理员接口路径前缀：** `/api/admin/`（需 ADMIN 角色）
- **用户接口路径前缀：** `/api/`（需 USER 或 ADMIN 角色）
- **公开接口：** 无需 Token

### 全局错误码

| 错误码 | HTTP 状态码 | 说明 |
|--------|------------|------|
| 10001 | 400 | 请求参数校验失败 |
| 10002 | 403 | 无权限操作 |
| 10003 | 404 | 资源不存在 |
| 11001~11011 | 4xx | 用户模块错误（见 TRD-01） |
| 12001~12008 | 4xx | 商品模块错误（见 TRD-02） |
| 13001~13003 | 4xx | 库存模块错误（见 TRD-03） |
| 14001~14004 | 4xx | 购物车模块错误（见 TRD-04） |
| 15001~15009 | 4xx | 订单模块错误（见 TRD-05） |
| 16001~16005 | 4xx | 退款模块错误（见 TRD-06） |

---

### Task 1: TRD-01 用户体系

**Files:**
- Create: `docs/trd/TRD-01-用户体系.md`

- [ ] **Step 1: 写入本地 TRD-01 文件**

将以下完整内容写入 `/Users/tester/PycharmProjects/Ai学习/docs/trd/TRD-01-用户体系.md`：

````markdown
---
飞书文档URL: 待创建后填写
创建日期: 2026-05-23
模块: 用户体系
版本: v1.0
对应PRD: docs/prd/PRD-01-用户体系.md
---

# TRD-01 用户体系技术需求文档

## 1. 模块技术概述

用户体系模块负责用户注册、登录、JWT 无状态鉴权及收货地址管理。

**核心技术决策：**
- **认证方式：** JWT（HS256 签名），Token 有效期 24 小时
- **JWT Payload：** `userId`、`role`、`passwordVersion`、`jti`（UUID，全局唯一标识）
- **退出登录：** 将 jti 写入 Redis（String Key），TTL = Token 剩余有效期，实现即时黑名单
- **密码修改失效：** `password_version` 字段自增，JWT 过滤器每次从 DB 读取并比对，旧 Token 全部失效，无需维护黑名单
- **密码加密：** BCrypt（Spring Security，cost=10）
- **手机号正则：** `^1[3-9]\d{9}$`
- **密码正则：** `^(?=.*[A-Za-z])(?=.*\d)[A-Za-z\d]{8,20}$`

## 2. 数据库表设计

### 2.1 user 表

```sql
CREATE TABLE `user` (
  `id`               BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT     COMMENT '用户ID',
  `phone`            VARCHAR(11)      NOT NULL                    COMMENT '手机号（唯一，11位）',
  `username`         VARCHAR(50)      DEFAULT NULL                COMMENT '用户名（可选）',
  `password`         VARCHAR(100)     NOT NULL                    COMMENT '密码（BCrypt加密）',
  `password_version` INT              NOT NULL DEFAULT 1          COMMENT '密码版本号，每次修改密码+1',
  `role`             VARCHAR(10)      NOT NULL DEFAULT 'USER'     COMMENT '角色：USER / ADMIN',
  `status`           TINYINT          NOT NULL DEFAULT 1          COMMENT '账号状态：1正常 0禁用',
  `created_at`       DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP            COMMENT '创建时间',
  `updated_at`       DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_phone` (`phone`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户表';
```

### 2.2 user_address 表

```sql
CREATE TABLE `user_address` (
  `id`             BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT  COMMENT '地址ID',
  `user_id`        BIGINT UNSIGNED  NOT NULL                 COMMENT '所属用户ID',
  `receiver_name`  VARCHAR(50)      NOT NULL                 COMMENT '收货人姓名',
  `receiver_phone` VARCHAR(11)      NOT NULL                 COMMENT '收货人手机号',
  `province`       VARCHAR(30)      NOT NULL                 COMMENT '省份',
  `city`           VARCHAR(30)      NOT NULL                 COMMENT '城市',
  `district`       VARCHAR(30)      NOT NULL                 COMMENT '区/县',
  `detail`         VARCHAR(200)     NOT NULL                 COMMENT '详细地址',
  `is_default`     TINYINT(1)       NOT NULL DEFAULT 0       COMMENT '是否默认地址：1是 0否',
  `created_at`     DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at`     DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_user_id` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户收货地址表';
```

## 3. Redis 数据结构

| Key 格式 | 类型 | Value | TTL | 用途 |
|---------|------|-------|-----|------|
| `token:blacklist:<jti>` | String | `"1"` | Token 剩余有效期（秒） | 退出登录黑名单 |

**写入时机：** POST /api/users/logout 成功后  
**校验时机：** JWT 过滤器拦截每个需鉴权请求，先验签，再 EXISTS `token:blacklist:<jti>`，存在则返回 401

## 4. API 接口列表

### 4.1 用户注册

- **Method:** `POST`  **Path:** `/api/users/register`  **Auth:** 无

**Request Body:**
```json
{
  "phone": "13812345678",
  "password": "Pass1234",
  "confirmPassword": "Pass1234",
  "username": "张三"
}
```

**Response 200:**
```json
{
  "code": 0,
  "msg": "success",
  "data": {
    "userId": 1,
    "username": "张三",
    "phone": "138****5678"
  }
}
```

**Error Responses:**
```json
{"code": 11001, "msg": "手机号格式不正确", "data": null}
{"code": 11002, "msg": "该手机号已注册", "data": null}
{"code": 11003, "msg": "密码须为8-20位字母数字组合", "data": null}
{"code": 11004, "msg": "两次输入的密码不一致", "data": null}
```

---

### 4.2 用户登录

- **Method:** `POST`  **Path:** `/api/users/login`  **Auth:** 无

**Request Body:**
```json
{
  "phone": "13812345678",
  "password": "Pass1234"
}
```

**Response 200:**
```json
{
  "code": 0,
  "msg": "success",
  "data": {
    "token": "eyJhbGciOiJIUzI1NiJ9.eyJ1c2VySWQiOjEsInJvbGUiOiJVU0VSIiwicGFzc3dvcmRWZXJzaW9uIjoxLCJqdGkiOiJhYmNkLTEyMzQiLCJpYXQiOjE3MTY0NTAwMDAsImV4cCI6MTcxNjUzNjQwMH0.signature",
    "userId": 1,
    "username": "张三",
    "role": "USER"
  }
}
```

**Error Responses:**
```json
{"code": 11005, "msg": "账号或密码错误", "data": null}
```

---

### 4.3 退出登录

- **Method:** `POST`  **Path:** `/api/users/logout`  **Auth:** Bearer Token

**Request Header:** `Authorization: Bearer <token>`  
**Request Body:** 无

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

---

### 4.4 修改密码

- **Method:** `PUT`  **Path:** `/api/users/password`  **Auth:** Bearer Token

**Request Body:**
```json
{
  "oldPassword": "Pass1234",
  "newPassword": "NewPass5678",
  "confirmPassword": "NewPass5678"
}
```

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**Error Responses:**
```json
{"code": 11010, "msg": "原密码不正确", "data": null}
{"code": 11003, "msg": "密码须为8-20位字母数字组合", "data": null}
{"code": 11004, "msg": "两次输入的密码不一致", "data": null}
```

---

### 4.5 获取当前用户信息

- **Method:** `GET`  **Path:** `/api/users/me`  **Auth:** Bearer Token

**Response 200:**
```json
{
  "code": 0,
  "msg": "success",
  "data": {
    "userId": 1,
    "phone": "138****5678",
    "username": "张三",
    "role": "USER",
    "createdAt": "2026-05-23T10:00:00"
  }
}
```

---

### 4.6 查询收货地址列表

- **Method:** `GET`  **Path:** `/api/users/addresses`  **Auth:** Bearer Token

**Response 200:**
```json
{
  "code": 0,
  "msg": "success",
  "data": [
    {
      "addressId": 1,
      "receiverName": "张三",
      "receiverPhone": "13812345678",
      "province": "广东省",
      "city": "深圳市",
      "district": "南山区",
      "detail": "科技园路1号",
      "isDefault": true
    }
  ]
}
```

---

### 4.7 新增收货地址

- **Method:** `POST`  **Path:** `/api/users/addresses`  **Auth:** Bearer Token

**Request Body:**
```json
{
  "receiverName": "李四",
  "receiverPhone": "13987654321",
  "province": "北京市",
  "city": "北京市",
  "district": "朝阳区",
  "detail": "建国路88号",
  "isDefault": false
}
```

**Response 200:**
```json
{"code": 0, "msg": "success", "data": {"addressId": 2}}
```

**Error Responses:**
```json
{"code": 11008, "msg": "收货地址最多保存5个", "data": null}
```

---

### 4.8 修改收货地址

- **Method:** `PUT`  **Path:** `/api/users/addresses/{addressId}`  **Auth:** Bearer Token

**Request Body:**（字段均为可选，仅传需修改的字段）
```json
{
  "receiverName": "李四",
  "receiverPhone": "13987654321",
  "province": "北京市",
  "city": "北京市",
  "district": "朝阳区",
  "detail": "建国路99号",
  "isDefault": true
}
```

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**Error Responses:**
```json
{"code": 11009, "msg": "地址不存在", "data": null}
{"code": 10002, "msg": "无权限操作", "data": null}
```

---

### 4.9 删除收货地址

- **Method:** `DELETE`  **Path:** `/api/users/addresses/{addressId}`  **Auth:** Bearer Token

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**Error Responses:**
```json
{"code": 11009, "msg": "地址不存在", "data": null}
{"code": 10002, "msg": "无权限操作", "data": null}
```

---

### 4.10 设为默认地址

- **Method:** `PUT`  **Path:** `/api/users/addresses/{addressId}/default`  **Auth:** Bearer Token

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**Error Responses:**
```json
{"code": 11009, "msg": "地址不存在", "data": null}
{"code": 10002, "msg": "无权限操作", "data": null}
```

## 5. 关键流程说明

### 5.1 JWT 鉴权过滤器逻辑

```
每次请求到达受保护接口时：
1. 提取 Header: Authorization: Bearer <token>
2. 验证签名（HS256）、检查过期时间
3. 解析 jti，查 Redis：EXISTS token:blacklist:<jti>
   → 存在：返回 401（登录已过期，请重新登录）
4. 解析 passwordVersion，查 DB：SELECT password_version FROM user WHERE id=?
   → DB值 != Token中值：返回 401（登录已过期，请重新登录）
5. 通过：将 userId、role 写入 SecurityContext，放行
```

### 5.2 设置默认地址（事务内两步更新）

```sql
-- 步骤1：取消原有默认地址
UPDATE user_address SET is_default = 0 WHERE user_id = ? AND is_default = 1;
-- 步骤2：设置新默认地址
UPDATE user_address SET is_default = 1 WHERE id = ? AND user_id = ?;
```

> 两步操作在同一 `@Transactional` 方法中执行。

## 6. 错误码清单

| 错误码 | HTTP状态码 | 错误信息 | 触发场景 |
|--------|-----------|---------|---------|
| 0 | 200 | success | 成功 |
| 10002 | 403 | 无权限操作 | 跨用户操作地址 |
| 11001 | 400 | 手机号格式不正确 | 注册/登录时手机号不匹配 `^1[3-9]\d{9}$` |
| 11002 | 400 | 该手机号已注册 | 注册时手机号已存在 |
| 11003 | 400 | 密码须为8-20位字母数字组合 | 密码不匹配 `^(?=.*[A-Za-z])(?=.*\d)[A-Za-z\d]{8,20}$` |
| 11004 | 400 | 两次输入的密码不一致 | 确认密码不匹配 |
| 11005 | 401 | 账号或密码错误 | 登录时密码不匹配 |
| 11006 | 401 | 请先登录 | 未携带 Token 访问需鉴权接口 |
| 11007 | 401 | 登录已过期，请重新登录 | Token 过期 / 黑名单 / 版本失效 |
| 11008 | 400 | 收货地址最多保存5个 | 新增地址时已有 5 个 |
| 11009 | 404 | 地址不存在 | 操作不存在的 addressId |
| 11010 | 400 | 原密码不正确 | 修改密码时旧密码不匹配 |
| 11011 | 404 | 用户不存在 | 操作不存在的 userId |
````

- [ ] **Step 2: 确认文件写入成功**

```bash
wc -l /Users/tester/PycharmProjects/Ai学习/docs/trd/TRD-01-用户体系.md
```

预期：行数 > 150

- [ ] **Step 3: 使用 lark-doc skill 将内容同步到飞书**

调用 `superpowers:lark-doc` skill，将 `docs/trd/TRD-01-用户体系.md` 同步为飞书文档，标题：`TRD-01 用户体系技术需求文档`。记录返回的飞书文档 URL。

- [ ] **Step 4: 把飞书 URL 写回文件 frontmatter**

将文件第 2 行的 `待创建后填写` 替换为 Step 3 得到的实际飞书 URL：

```
飞书文档URL: https://xxx.feishu.cn/docx/xxx
```

验证写回成功：
```bash
head -3 /Users/tester/PycharmProjects/Ai学习/docs/trd/TRD-01-用户体系.md
```

预期：第 2 行包含实际飞书 URL（不含"待创建后填写"）

- [ ] **Step 5: git commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add docs/trd/TRD-01-用户体系.md
git commit -m "docs: add TRD-01 用户体系技术需求文档

- DDL: user、user_address 两张表
- Redis: token:blacklist:<jti> JWT黑名单
- API: 10个接口（注册/登录/登出/改密/用户信息/地址CRUD）
- 错误码: 11001~11011"
```

---

### Task 2: TRD-02 商品管理

**Files:**
- Create: `docs/trd/TRD-02-商品管理.md`

- [ ] **Step 1: 写入本地 TRD-02 文件**

将以下完整内容写入 `/Users/tester/PycharmProjects/Ai学习/docs/trd/TRD-02-商品管理.md`：

````markdown
---
飞书文档URL: 待创建后填写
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
```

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

- **Method:** `GET`  **Path:** `/api/categories`  **Auth:** 无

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

---

### 4.6 修改商品（管理员）

- **Method:** `PUT`  **Path:** `/api/admin/products/{productId}`  **Auth:** ADMIN

**Request Body:**（字段均可选）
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
{"code": 12009, "msg": "商品当前状态不允许上架", "data": null}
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
{"code": 12009, "msg": "商品当前状态不允许下架", "data": null}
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
```

> 逻辑删除：将 status 改为 `DELETED`，不物理删除数据。

---

### 4.10 查询商品列表（公开）

- **Method:** `GET`  **Path:** `/api/products`  **Auth:** 无  
- **Query Params:** `categoryId`（可选）、`keyword`（可选）、`page`（默认0）、`size`（默认10）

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
2. 将所有分类按 id 建立 Map
3. 遍历分类列表，parent_id == 0 的为根节点，parent_id != 0 的追加到父节点的 children 列表
4. 返回根节点列表（即一级分类列表，每个含 children）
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
````

- [ ] **Step 2: 确认文件写入成功**

```bash
wc -l /Users/tester/PycharmProjects/Ai学习/docs/trd/TRD-02-商品管理.md
```

预期：行数 > 180

- [ ] **Step 3: 使用 lark-doc skill 同步到飞书**

调用 `superpowers:lark-doc` skill，将 `docs/trd/TRD-02-商品管理.md` 同步为飞书文档，标题：`TRD-02 商品管理技术需求文档`。记录返回的飞书文档 URL。

- [ ] **Step 4: 把飞书 URL 写回文件 frontmatter**

将文件第 2 行的 `待创建后填写` 替换为实际飞书 URL，验证：

```bash
head -3 /Users/tester/PycharmProjects/Ai学习/docs/trd/TRD-02-商品管理.md
```

- [ ] **Step 5: git commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add docs/trd/TRD-02-商品管理.md
git commit -m "docs: add TRD-02 商品管理技术需求文档

- DDL: category、product、product_image 三张表
- API: 13个接口（分类CRUD+树查询、商品CRUD+上下架+删除、图片增删）
- 状态机: OFF_SALE/ON_SALE/DELETED
- 错误码: 12001~12011"
```

---

### Task 3: TRD-03 库存管理

**Files:**
- Create: `docs/trd/TRD-03-库存管理.md`

- [ ] **Step 1: 写入本地 TRD-03 文件**

将以下完整内容写入 `/Users/tester/PycharmProjects/Ai学习/docs/trd/TRD-03-库存管理.md`：

````markdown
---
飞书文档URL: 待创建后填写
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
- **冻结库存：** 下单时 `frozen += quantity`，发货/完成时 `frozen -= quantity`（本期简化：下单后直接扣减，不区分冻结）
- **Redis 初始化：** Spring Boot 启动时将 MySQL 中所有商品的 `available_stock` 同步到 Redis
- **变更流水：** 每次库存变动记录 `inventory_log`，变更类型：`RESTOCK`（补货）、`DEDUCT`（扣减）、`ROLLBACK`（回滚）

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
  `order_no`        VARCHAR(64)      DEFAULT NULL             COMMENT '关联单据号（订单ID字符串或退款单号）',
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

**初始化方式（ApplicationStarted 事件）：**
```java
// 伪代码：应用启动时执行
List<Inventory> list = inventoryMapper.selectList(null);
for (Inventory inv : list) {
    String key = "inventory:available:" + inv.getProductId();
    redisTemplate.opsForValue().set(key, String.valueOf(inv.getAvailableStock()));
}
```

## 4. API 接口列表

### 4.1 初始化商品库存（管理员）

- **Method:** `POST`  **Path:** `/api/admin/inventories`  **Auth:** ADMIN  
- **说明：** 新商品上线后，管理员设置初始库存（每个商品只能初始化一次）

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
{"code": 13002, "msg": "初始库存数量必须大于0", "data": null}
```

---

### 4.2 补充库存（管理员）

- **Method:** `PUT`  **Path:** `/api/admin/inventories/{productId}/restock`  **Auth:** ADMIN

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
{"code": 13002, "msg": "补货数量必须大于0", "data": null}
```

**补货逻辑（同步执行）：**
```
1. UPDATE inventory SET available_stock += quantity, total_stock += quantity WHERE product_id = ?
2. INCRBY inventory:available:{productId} quantity
3. INSERT inventory_log (change_type=RESTOCK, change_quantity=+quantity, ...)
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

> 读取 Redis `inventory:available:{productId}`；若 Key 不存在则查 MySQL 并回填 Redis。

**Error Responses:**
```json
{"code": 13001, "msg": "商品库存记录不存在", "data": null}
```

---

### 4.4 查询库存变更记录（管理员）

- **Method:** `GET`  **Path:** `/api/admin/inventories/{productId}/logs`  **Auth:** ADMIN  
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
        "orderNo": "20260523100001001234",
        "remark": "订单扣减",
        "createdAt": "2026-05-23T10:00:01"
      }
    ]
  }
}
```

## 5. 关键流程说明

### 5.1 下单库存扣减（内部调用，由订单模块执行）

```
输入：productId, quantity, orderNo

1. DECRBY inventory:available:{productId} quantity
   → 返回值 newVal
2. if newVal < 0:
     INCRBY inventory:available:{productId} quantity  // 回滚 Redis
     throw BusinessException(13003, "库存不足")
3. UPDATE inventory SET available_stock = available_stock - quantity WHERE product_id = ?
4. INSERT inventory_log (change_type='DEDUCT', change_quantity=-quantity, order_no=orderNo, ...)
```

### 5.2 取消/退款库存回滚（内部调用）

```
输入：productId, quantity, orderNo

1. UPDATE inventory SET available_stock = available_stock + quantity WHERE product_id = ?
2. INCRBY inventory:available:{productId} quantity
3. INSERT inventory_log (change_type='ROLLBACK', change_quantity=+quantity, order_no=orderNo, ...)
```

### 5.3 并发超卖防护示意

```
T1: DECRBY inventory:available:1 2  → 返回 98  (成功)
T2: DECRBY inventory:available:1 99 → 返回 -1  (失败，立即 INCRBY 99 回滚)
T3: DECRBY inventory:available:1 1  → 返回 97  (成功)

Redis 保证 DECRBY 的原子性，多个并发请求不会同时看到正值后都成功。
```

## 6. 错误码清单

| 错误码 | HTTP状态码 | 错误信息 | 触发场景 |
|--------|-----------|---------|---------|
| 13001 | 404 | 商品库存记录不存在 | 操作未初始化库存的商品 |
| 13002 | 400 | 补货数量必须大于0 | 补货/初始化时数量 ≤ 0 |
| 13003 | 400 | 库存不足 | 下单时 Redis DECRBY 结果 < 0 |
| 13004 | 400 | 该商品库存已初始化 | 重复初始化同一商品库存 |
````

- [ ] **Step 2: 确认文件写入成功**

```bash
wc -l /Users/tester/PycharmProjects/Ai学习/docs/trd/TRD-03-库存管理.md
```

预期：行数 > 150

- [ ] **Step 3: 使用 lark-doc skill 同步到飞书**

调用 `superpowers:lark-doc` skill，将 `docs/trd/TRD-03-库存管理.md` 同步为飞书文档，标题：`TRD-03 库存管理技术需求文档`。记录飞书 URL。

- [ ] **Step 4: 把飞书 URL 写回文件 frontmatter**

将第 2 行 `待创建后填写` 替换为实际 URL，验证：

```bash
head -3 /Users/tester/PycharmProjects/Ai学习/docs/trd/TRD-03-库存管理.md
```

- [ ] **Step 5: git commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add docs/trd/TRD-03-库存管理.md
git commit -m "docs: add TRD-03 库存管理技术需求文档

- DDL: inventory、inventory_log 两张表
- Redis: inventory:available:{productId} 原子预扣减
- 内部流程: DECRBY预扣/INCRBY回滚/RESTOCK补货
- 错误码: 13001~13004"
```

---

### Task 4: TRD-04 购物车

**Files:**
- Create: `docs/trd/TRD-04-购物车.md`

- [ ] **Step 1: 写入本地 TRD-04 文件**

将以下完整内容写入 `/Users/tester/PycharmProjects/Ai学习/docs/trd/TRD-04-购物车.md`：

````markdown
---
飞书文档URL: 待创建后填写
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
- **TTL：** 7 天，每次 **读写** 购物车时重置 TTL（`EXPIRE cart:{userId} 604800`）
- **不校验库存：** 加购时只检查商品是否上架，不检查库存数量
- **数量上限：** 单个商品 1~999，超过返回 14003
- **下单后清除：** 订单模块下单成功后，调用购物车 `removeItems(userId, productIds)` 方法删除已下单商品
- **无 MySQL 表：** 购物车数据不持久化，Redis 重启后丢失（符合演示系统定位）

## 2. 数据库表设计

本模块无 MySQL 表。

## 3. Redis 数据结构

| Key 格式 | 类型 | Field | Value | TTL |
|---------|------|-------|-------|-----|
| `cart:{userId}` | Hash | `{productId}` | 数量字符串（如 `"2"`） | 7天（604800秒），每次读写重置 |

**操作示意：**
```
HSET cart:1 "101" "2"      // 加购商品101，数量2
HSET cart:1 "102" "1"      // 加购商品102，数量1
HGETALL cart:1             // 获取全部：{"101":"2","102":"1"}
HDEL cart:1 "101"          // 删除商品101
DEL cart:1                 // 清空购物车
EXPIRE cart:1 604800       // 重置TTL（每次读写后执行）
```

## 4. API 接口列表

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

**逻辑说明：**
```
1. 校验商品存在且状态为 ON_SALE（查 product 表）
2. 获取购物车现有数量：HGET cart:{userId} {productId}（无则为0）
3. 新数量 = 已有数量 + quantity
4. if 新数量 > 999: 返回 14003
5. HSET cart:{userId} {productId} 新数量
6. EXPIRE cart:{userId} 604800
```

**Error Responses:**
```json
{"code": 14001, "msg": "商品不存在或已下架", "data": null}
{"code": 14003, "msg": "单个商品数量不能超过999", "data": null}
{"code": 10001, "msg": "数量必须大于0", "data": null}
```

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

**逻辑说明：**
```
1. if quantity <= 0: 视为删除该商品（调用 HDEL）
2. if quantity > 999: 返回 14003
3. HSET cart:{userId} {productId} quantity
4. EXPIRE cart:{userId} 604800
```

**Error Responses:**
```json
{"code": 14003, "msg": "单个商品数量不能超过999", "data": null}
```

> 若购物车中不存在该商品，直接写入（相当于加购）。

---

### 4.3 删除购物车商品

- **Method:** `DELETE`  **Path:** `/api/cart/items/{productId}`  **Auth:** Bearer Token

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**逻辑说明：**
```
1. HDEL cart:{userId} {productId}
2. EXPIRE cart:{userId} 604800（若购物车非空）
```

> 删除不存在的商品也返回成功（幂等）。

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

**逻辑说明：**
```
1. HGETALL cart:{userId} → 获取 {productId: quantity} Map
2. 若 Map 为空：返回 data: {items: [], totalAmount: 0.00}
3. 批量查询 product 表获取名称、价格、状态、主图
4. 组装响应（已下架商品也返回，前端标记不可购买）
5. EXPIRE cart:{userId} 604800
```

---

### 4.5 清空购物车

- **Method:** `DELETE`  **Path:** `/api/cart`  **Auth:** Bearer Token

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**逻辑说明：**
```
1. DEL cart:{userId}
```

> 幂等操作，购物车本就为空时也返回成功。

## 5. 关键流程说明

### 5.1 下单后购物车清除（内部调用）

订单模块下单成功后，调用购物车服务的内部方法（非 HTTP API）：

```java
// CartService 内部方法，由 OrderService 调用
public void removeItems(Long userId, List<Long> productIds) {
    String key = "cart:" + userId;
    String[] fields = productIds.stream().map(String::valueOf).toArray(String[]::new);
    redisTemplate.opsForHash().delete(key, (Object[]) fields);
    // 如果购物车还有商品，重置TTL
    Long size = redisTemplate.opsForHash().size(key);
    if (size != null && size > 0) {
        redisTemplate.expire(key, 7, TimeUnit.DAYS);
    }
}
```

### 5.2 TTL 重置策略

每次读写购物车（增/删/改/查）后，均执行 `EXPIRE cart:{userId} 604800`，确保活跃用户的购物车不会过期。

## 6. 错误码清单

| 错误码 | HTTP状态码 | 错误信息 | 触发场景 |
|--------|-----------|---------|---------|
| 14001 | 400 | 商品不存在或已下架 | 加购时商品不存在或非 ON_SALE |
| 14002 | 400 | 购物车为空 | 下单时购物车中无选中商品（由订单模块抛出） |
| 14003 | 400 | 单个商品数量不能超过999 | 加购/更新数量超限 |
| 14004 | 400 | 指定商品不在购物车中 | 下单时选择了未加购的 productId（由订单模块抛出） |
````

- [ ] **Step 2: 确认文件写入成功**

```bash
wc -l /Users/tester/PycharmProjects/Ai学习/docs/trd/TRD-04-购物车.md
```

预期：行数 > 140

- [ ] **Step 3: 使用 lark-doc skill 同步到飞书**

调用 `superpowers:lark-doc` skill，将 `docs/trd/TRD-04-购物车.md` 同步为飞书文档，标题：`TRD-04 购物车技术需求文档`。记录飞书 URL。

- [ ] **Step 4: 把飞书 URL 写回文件 frontmatter**

将第 2 行 `待创建后填写` 替换为实际 URL，验证：

```bash
head -3 /Users/tester/PycharmProjects/Ai学习/docs/trd/TRD-04-购物车.md
```

- [ ] **Step 5: git commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add docs/trd/TRD-04-购物车.md
git commit -m "docs: add TRD-04 购物车技术需求文档

- 无MySQL表，纯Redis Hash实现
- Redis: cart:{userId} Hash, TTL 7天
- API: 5个接口（加购/更新数量/删除/查询/清空）
- 错误码: 14001~14004"
```

---

### Task 5: TRD-05 订单流程

**Files:**
- Create: `docs/trd/TRD-05-订单流程.md`

- [ ] **Step 1: 写入本地 TRD-05 文件**

将以下完整内容写入 `/Users/tester/PycharmProjects/Ai学习/docs/trd/TRD-05-订单流程.md`：

````markdown
---
飞书文档URL: 待创建后填写
创建日期: 2026-05-23
模块: 订单流程
版本: v1.0
对应PRD: docs/prd/PRD-05-订单流程.md
---

# TRD-05 订单流程技术需求文档

## 1. 模块技术概述

订单流程模块覆盖下单→付款→发货→完成的完整交易闭环，包含7状态状态机、价格快照和地址快照。

**核心技术决策：**
- **订单号格式：** `yyyyMMddHHmmss` + userId后6位（不足补0） + 4位随机数字（共22位）
- **价格快照：** 下单时将商品当前价格写入 `order_item.price`，后续改价不影响此订单
- **地址快照：** 下单时将收货地址序列化为 JSON 存入 `order.address_snapshot`
- **库存扣减：** 调用库存模块内部方法，所有商品全成功或全回滚（事务保证）
- **购物车清除：** 下单成功后，调用购物车模块内部方法删除已下单商品
- **订单总金额：** `Σ(order_item.price × order_item.quantity)`

**订单状态枚举：**
`PENDING_PAYMENT`（待付款）→ `PAID`（已付款）→ `SHIPPED`（已发货）→ `COMPLETED`（已完成）  
`PENDING_PAYMENT` → `CANCELLED`（已取消）  
`PAID` → `REFUNDING`（退款中）→ `REFUNDED`（已退款）  
`REFUNDING` → `PAID`（退款驳回，回到已付款）

## 2. 数据库表设计

### 2.1 `order` 表

```sql
CREATE TABLE `order` (
  `id`               BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT  COMMENT '订单ID',
  `order_no`         VARCHAR(22)      NOT NULL                 COMMENT '订单号（22位：yyyyMMddHHmmss+userId后6位+随机4位）',
  `user_id`          BIGINT UNSIGNED  NOT NULL                 COMMENT '买家用户ID',
  `total_amount`     DECIMAL(10,2)    NOT NULL                 COMMENT '订单总金额（下单时计算，快照）',
  `status`           VARCHAR(20)      NOT NULL DEFAULT 'PENDING_PAYMENT'  COMMENT '订单状态枚举',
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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='订单主表';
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
  `operator`    VARCHAR(50)      NOT NULL                 COMMENT '操作人（userId或"system"）',
  `remark`      VARCHAR(200)     DEFAULT NULL             COMMENT '备注',
  `created_at`  DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP  COMMENT '操作时间',
  PRIMARY KEY (`id`),
  KEY `idx_order_id` (`order_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='订单状态变更日志表';
```

## 3. Redis 数据结构

本模块无独立 Redis 数据结构（库存操作委托给库存模块，购物车操作委托给购物车模块）。

## 4. API 接口列表

### 4.1 创建订单

- **Method:** `POST`  **Path:** `/api/orders`  **Auth:** Bearer Token

**Request Body:**
```json
{
  "productIds": [101, 102],
  "addressId": 1
}
```

> `productIds`：用户选择要下单的商品ID列表（至少1个）；购物车中对应商品的数量将作为订单数量。

**Response 200:**
```json
{
  "code": 0,
  "msg": "success",
  "data": {
    "orderId": 1,
    "orderNo": "2026052310000000000112",
    "totalAmount": 13797.00,
    "status": "PENDING_PAYMENT"
  }
}
```

**创建订单流程（同一事务）：**
```
1. 校验 productIds 非空（至少1个）
2. 校验 addressId 属于当前用户
3. 获取购物车中 productIds 对应的数量（HGET cart:{userId} productId）
   → 若某 productId 不在购物车中：返回 14004
4. 批量查询商品信息，校验均为 ON_SALE 状态
5. 批量扣减库存（逐个调用 InventoryService.deduct()）
   → 任一商品库存不足：回滚已扣库存，返回 15003
6. 生成订单号
7. 查询地址，构建 address_snapshot JSON
8. 计算 totalAmount = Σ(product.price × cartQuantity)
9. 插入 order 记录（status=PENDING_PAYMENT）
10. 插入 order_item 记录（快照 productName 和 price）
11. 插入 order_status_log（fromStatus=NULL, toStatus=PENDING_PAYMENT）
12. 删除购物车中已下单商品（CartService.removeItems(userId, productIds)）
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
- **Query Params:** `status`（可选，枚举值）、`page`（默认0）、`size`（默认10）

**Response 200:**
```json
{
  "code": 0,
  "msg": "success",
  "data": {
    "total": 3,
    "page": 0,
    "size": 10,
    "items": [
      {
        "orderId": 1,
        "orderNo": "2026052310000000000112",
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
    "orderNo": "2026052310000000000112",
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

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**取消流程：**
```
1. 查订单，校验存在且属于当前用户
2. 校验状态 == PENDING_PAYMENT（否则返回 15008）
3. 回滚每个 order_item 的库存（InventoryService.rollback()）
4. UPDATE order SET status='CANCELLED', cancel_reason=? WHERE id=?
5. INSERT order_status_log（from=PENDING_PAYMENT, to=CANCELLED）
```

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
1. 查订单，校验存在且属于当前用户
2. 校验状态 == PENDING_PAYMENT
3. UPDATE order SET status='PAID', paid_at=NOW() WHERE id=?
4. INSERT order_status_log（from=PENDING_PAYMENT, to=PAID）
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
1. 查订单，校验存在
2. 校验状态 == PAID
3. UPDATE order SET status='SHIPPED', shipped_at=NOW() WHERE id=?
4. INSERT order_status_log（from=PAID, to=SHIPPED, operator=adminUserId）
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

**确认流程：**
```
1. 查订单，校验存在且属于当前用户
2. 校验状态 == SHIPPED
3. UPDATE order SET status='COMPLETED', completed_at=NOW() WHERE id=?
4. INSERT order_status_log（from=SHIPPED, to=COMPLETED）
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
    {"fromStatus": null, "toStatus": "PENDING_PAYMENT", "operator": "1", "remark": "创建订单", "createdAt": "2026-05-23T10:00:01"},
    {"fromStatus": "PENDING_PAYMENT", "toStatus": "PAID", "operator": "1", "remark": "模拟付款", "createdAt": "2026-05-23T10:05:00"}
  ]
}
```

---

### 4.9 管理员查询所有订单

- **Method:** `GET`  **Path:** `/api/admin/orders`  **Auth:** ADMIN  
- **Query Params:** `userId`（可选）、`status`（可选）、`page`（默认0）、`size`（默认10）

**Response 200:**（同 4.2，含所有用户订单）

## 5. 关键流程说明

### 5.1 订单状态机

```
[PENDING_PAYMENT] --用户取消--> [CANCELLED]
[PENDING_PAYMENT] --用户付款--> [PAID]
[PAID]            --管理员发货-> [SHIPPED]
[SHIPPED]         --用户确认--> [COMPLETED]
[PAID]            --用户申请退款-> [REFUNDING]  (由退款模块触发)
[REFUNDING]       --退款完成--> [REFUNDED]     (由退款模块触发)
[REFUNDING]       --退款驳回--> [PAID]          (由退款模块触发)
```

**非法转换示例（均返回 15008）：**
- COMPLETED → CANCELLED
- PAID → CANCELLED
- SHIPPED → CANCELLED
- CANCELLED → PAID

### 5.2 下单原子性保证

```java
@Transactional
public CreateOrderResponse createOrder(Long userId, List<Long> productIds, Long addressId) {
    // 步骤1-12（见 4.1 创建订单流程）
    // 若任一步骤抛出 BusinessException，@Transactional 自动回滚
    // 库存回滚：已扣减的逐一调用 inventoryService.rollback()
}
```

### 5.3 地址快照 JSON 结构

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

## 6. 错误码清单

| 错误码 | HTTP状态码 | 错误信息 | 触发场景 |
|--------|-----------|---------|---------|
| 15001 | 400 | 请至少选择一件商品 | productIds 为空 |
| 15002 | 400 | 商品[xxx]已下架或不存在 | 下单时商品非 ON_SALE |
| 15003 | 400 | 商品[xxx]库存不足 | 下单时库存不足 |
| 15004 | 404 | 收货地址不存在 | 指定 addressId 不存在 |
| 15005 | 403 | 无权限使用该收货地址 | 使用他人地址下单 |
| 15006 | 404 | 订单不存在 | 操作不存在的 orderId |
| 15007 | 403 | 无权限操作该订单 | 普通用户操作他人订单 |
| 15008 | 400 | 当前订单状态不允许此操作 | 非法状态转换 |
| 15009 | 400 | 指定商品不在购物车中 | 下单时选择未加购商品 |
````

- [ ] **Step 2: 确认文件写入成功**

```bash
wc -l /Users/tester/PycharmProjects/Ai学习/docs/trd/TRD-05-订单流程.md
```

预期：行数 > 220

- [ ] **Step 3: 使用 lark-doc skill 同步到飞书**

调用 `superpowers:lark-doc` skill，将 `docs/trd/TRD-05-订单流程.md` 同步为飞书文档，标题：`TRD-05 订单流程技术需求文档`。记录飞书 URL。

- [ ] **Step 4: 把飞书 URL 写回文件 frontmatter**

将第 2 行 `待创建后填写` 替换为实际 URL，验证：

```bash
head -3 /Users/tester/PycharmProjects/Ai学习/docs/trd/TRD-05-订单流程.md
```

- [ ] **Step 5: git commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add docs/trd/TRD-05-订单流程.md
git commit -m "docs: add TRD-05 订单流程技术需求文档

- DDL: order、order_item、order_status_log 三张表
- 7状态状态机，价格快照+地址快照
- API: 9个接口（下单/查询/取消/付款/发货/收货/状态历史）
- 错误码: 15001~15009"
```

---

### Task 6: TRD-06 退款流程

**Files:**
- Create: `docs/trd/TRD-06-退款流程.md`

- [ ] **Step 1: 写入本地 TRD-06 文件**

将以下完整内容写入 `/Users/tester/PycharmProjects/Ai学习/docs/trd/TRD-06-退款流程.md`：

````markdown
---
飞书文档URL: 待创建后填写
创建日期: 2026-05-23
模块: 退款流程
版本: v1.0
对应PRD: docs/prd/PRD-06-退款流程.md
---

# TRD-06 退款流程技术需求文档

## 1. 模块技术概述

退款流程模块负责订单的逆向流程管理，包括用户申请、管理员审核（通过/驳回）和退款完成后的库存回滚。

**核心技术决策：**
- **仅支持全单退款：** 退款金额 = 订单 `total_amount`，退款明细 = 所有 `order_item`
- **触发条件：** 仅 `PAID` 状态订单可申请退款（不支持已发货、已完成退款）
- **一单一退：** 同一订单同一时刻只能有一个 `APPLYING` 状态的退款单
- **退款号格式：** `RF` + `yyyyMMddHHmmss` + 4位随机数（共20位）
- **审核通过流程（事务内）：** 退款单 → `COMPLETED`，订单 → `REFUNDED`，逐条回滚库存
- **审核驳回流程（事务内）：** 退款单 → `REJECTED`，订单 → `PAID`（恢复可购买退款状态）

**退款状态枚举：** `APPLYING`（申请中）→ `COMPLETED`（已完成）/ `REJECTED`（已驳回）

## 2. 数据库表设计

### 2.1 refund 表

```sql
CREATE TABLE `refund` (
  `id`            BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT  COMMENT '退款单ID',
  `refund_no`     VARCHAR(20)      NOT NULL                 COMMENT '退款单号（RF+yyyyMMddHHmmss+4位随机数）',
  `order_id`      BIGINT UNSIGNED  NOT NULL                 COMMENT '关联订单ID',
  `user_id`       BIGINT UNSIGNED  NOT NULL                 COMMENT '申请用户ID',
  `refund_amount` DECIMAL(10,2)    NOT NULL                 COMMENT '退款总金额（= 订单total_amount）',
  `status`        VARCHAR(10)      NOT NULL DEFAULT 'APPLYING'  COMMENT '退款状态：APPLYING申请中 COMPLETED已完成 REJECTED已驳回',
  `reason`        VARCHAR(500)     NOT NULL                 COMMENT '退款原因',
  `reject_reason` VARCHAR(200)     DEFAULT NULL             COMMENT '驳回原因（驳回时填写）',
  `processed_at`  DATETIME         DEFAULT NULL             COMMENT '审核处理时间',
  `created_at`    DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at`    DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_refund_no` (`refund_no`),
  KEY `idx_order_id` (`order_id`),
  KEY `idx_user_id` (`user_id`),
  KEY `idx_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='退款单表';
```

### 2.2 refund_item 表

```sql
CREATE TABLE `refund_item` (
  `id`            BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT  COMMENT '退款明细ID',
  `refund_id`     BIGINT UNSIGNED  NOT NULL                 COMMENT '退款单ID',
  `order_item_id` BIGINT UNSIGNED  NOT NULL                 COMMENT '对应订单明细ID',
  `product_id`    BIGINT UNSIGNED  NOT NULL                 COMMENT '商品ID',
  `product_name`  VARCHAR(200)     NOT NULL                 COMMENT '商品名称快照（复制自order_item）',
  `price`         DECIMAL(10,2)    NOT NULL                 COMMENT '退款单价（复制自order_item.price）',
  `quantity`      INT              NOT NULL                 COMMENT '退款数量（复制自order_item.quantity）',
  `created_at`    DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_refund_id` (`refund_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='退款明细表';
```

## 3. Redis 数据结构

本模块无独立 Redis 数据结构。库存回滚操作委托给库存模块（`InventoryService.rollback()`）。

## 4. API 接口列表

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

**申请退款流程（同一事务）：**
```
1. 查订单，校验存在且属于当前用户
2. 校验订单状态 == PAID（否则返回 16001）
3. 查询是否存在 APPLYING 状态退款单（同一 orderId）→ 存在返回 16002
4. 生成退款单号
5. 插入 refund 记录（refund_amount = order.total_amount, status=APPLYING）
6. 将 order.order_item 逐条复制为 refund_item
7. UPDATE order SET status='REFUNDING' WHERE id=?
8. INSERT order_status_log（from=PAID, to=REFUNDING, operator=userId）
```

**Error Responses:**
```json
{"code": 15006, "msg": "订单不存在", "data": null}
{"code": 15007, "msg": "无权限操作该订单", "data": null}
{"code": 16001, "msg": "当前订单状态不支持申请退款", "data": null}
{"code": 16002, "msg": "该订单已有进行中的退款申请", "data": null}
```

---

### 4.2 审核通过退款（管理员）

- **Method:** `PUT`  **Path:** `/api/admin/refunds/{refundId}/approve`  **Auth:** ADMIN

**Response 200:**
```json
{"code": 0, "msg": "success", "data": null}
```

**审核通过流程（同一事务）：**
```
1. 查退款单，校验存在
2. 校验 refund.status == APPLYING（否则返回 16005）
3. UPDATE refund SET status='COMPLETED', processed_at=NOW() WHERE id=?
4. 根据 refund_item 逐条调用 InventoryService.rollback(productId, quantity, refundNo)
5. UPDATE order SET status='REFUNDED' WHERE id=refund.orderId
6. INSERT order_status_log（from=REFUNDING, to=REFUNDED, operator=adminUserId, remark="退款审核通过"）
```

**Error Responses:**
```json
{"code": 16003, "msg": "退款申请不存在", "data": null}
{"code": 16005, "msg": "当前退款状态不允许此操作", "data": null}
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

**驳回流程（同一事务）：**
```
1. 查退款单，校验存在
2. 校验 refund.status == APPLYING
3. UPDATE refund SET status='REJECTED', reject_reason=?, processed_at=NOW() WHERE id=?
4. UPDATE order SET status='PAID' WHERE id=refund.orderId
5. INSERT order_status_log（from=REFUNDING, to=PAID, operator=adminUserId, remark="退款申请驳回"）
```

**Error Responses:**
```json
{"code": 16003, "msg": "退款申请不存在", "data": null}
{"code": 16005, "msg": "当前退款状态不允许此操作", "data": null}
```

---

### 4.4 查询订单退款信息

- **Method:** `GET`  **Path:** `/api/orders/{orderId}/refunds`  **Auth:** Bearer Token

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
        "productId": 101,
        "productName": "iPhone 15",
        "price": 5999.00,
        "quantity": 2
      },
      {
        "productId": 102,
        "productName": "AirPods Pro",
        "price": 1799.00,
        "quantity": 1
      }
    ]
  }
}
```

> 若该订单无退款记录，返回 `data: null`（不报错）。

**Error Responses:**
```json
{"code": 15006, "msg": "订单不存在", "data": null}
{"code": 15007, "msg": "无权限操作该订单", "data": null}
```

---

### 4.5 管理员查询退款列表

- **Method:** `GET`  **Path:** `/api/admin/refunds`  **Auth:** ADMIN  
- **Query Params:** `status`（可选）、`userId`（可选）、`page`（默认0）、`size`（默认10）

**Response 200:**
```json
{
  "code": 0,
  "msg": "success",
  "data": {
    "total": 5,
    "page": 0,
    "size": 10,
    "items": [
      {
        "refundId": 1,
        "refundNo": "RF202605231000001234",
        "orderId": 1,
        "userId": 1,
        "refundAmount": 13797.00,
        "status": "APPLYING",
        "reason": "商品质量问题",
        "createdAt": "2026-05-23T10:30:00"
      }
    ]
  }
}
```

## 5. 关键流程说明

### 5.1 退款状态机

```
[APPLYING] --管理员通过--> [COMPLETED]
[APPLYING] --管理员驳回--> [REJECTED]
[COMPLETED] --任何操作--> ❌ 不允许
[REJECTED]  --任何操作--> ❌ 不允许
```

### 5.2 退款与订单状态联动

```
用户申请退款:   order.PAID       → order.REFUNDING   + refund.APPLYING
管理员通过退款: order.REFUNDING  → order.REFUNDED    + refund.COMPLETED + 库存回滚
管理员驳回退款: order.REFUNDING  → order.PAID        + refund.REJECTED
```

### 5.3 库存回滚（委托库存模块）

退款审核通过时，遍历 `refund_item` 中每条记录，调用库存服务：

```java
for (RefundItem item : refundItems) {
    inventoryService.rollback(item.getProductId(), item.getQuantity(), refund.getRefundNo());
}
```

库存服务内部：
```
UPDATE inventory SET available_stock = available_stock + quantity WHERE product_id = ?
INCRBY inventory:available:{productId} quantity
INSERT inventory_log (change_type='ROLLBACK', change_quantity=+quantity, order_no=refundNo)
```

## 6. 错误码清单

| 错误码 | HTTP状态码 | 错误信息 | 触发场景 |
|--------|-----------|---------|---------|
| 16001 | 400 | 当前订单状态不支持申请退款 | 订单非 PAID 状态时申请退款 |
| 16002 | 400 | 该订单已有进行中的退款申请 | 同一订单重复申请（已有APPLYING） |
| 16003 | 404 | 退款申请不存在 | 操作不存在的 refundId |
| 16004 | 403 | 无权限操作该退款 | 普通用户操作他人退款（当前接口不涉及） |
| 16005 | 400 | 当前退款状态不允许此操作 | 审核已处理的退款单（COMPLETED/REJECTED） |
````

- [ ] **Step 2: 确认文件写入成功**

```bash
wc -l /Users/tester/PycharmProjects/Ai学习/docs/trd/TRD-06-退款流程.md
```

预期：行数 > 180

- [ ] **Step 3: 使用 lark-doc skill 同步到飞书**

调用 `superpowers:lark-doc` skill，将 `docs/trd/TRD-06-退款流程.md` 同步为飞书文档，标题：`TRD-06 退款流程技术需求文档`。记录飞书 URL。

- [ ] **Step 4: 把飞书 URL 写回文件 frontmatter**

将第 2 行 `待创建后填写` 替换为实际 URL，验证：

```bash
head -3 /Users/tester/PycharmProjects/Ai学习/docs/trd/TRD-06-退款流程.md
```

- [ ] **Step 5: git commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add docs/trd/TRD-06-退款流程.md
git commit -m "docs: add TRD-06 退款流程技术需求文档

- DDL: refund、refund_item 两张表
- 3状态机: APPLYING/COMPLETED/REJECTED
- API: 5个接口（申请/通过/驳回/查询/管理员列表）
- 审核通过后触发库存回滚
- 错误码: 16001~16005"
```
