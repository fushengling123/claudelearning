---
飞书文档URL: https://gqwdmfwk7m2.feishu.cn/docx/UwYGdxm8roMfCwxVydjcdzJVn9c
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

> **全局鉴权错误说明：** 所有标注 `Auth: Bearer Token` 的接口均可能返回以下错误，各 API 小节不再单独列出：
> - `{"code": 11006, "msg": "请先登录", "data": null}` — 未携带 Token
> - `{"code": 11007, "msg": "登录已过期，请重新登录", "data": null}` — Token 过期 / 已在黑名单 / passwordVersion 不匹配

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

**Request Body:**（采用局部更新策略：请求体中包含的非 null 字段才会被更新，未传或为 null 的字段保持原值不变）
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
| 11001 | 400 | 手机号格式不正确 | 注册时手机号不匹配 `^1[3-9]\d{9}$` |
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
