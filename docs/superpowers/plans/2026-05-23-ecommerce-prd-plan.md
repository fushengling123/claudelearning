# 电商演示系统 - PRD 文档生成计划（Plan 1/3）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为电商演示系统的6个业务模块各创建一份 PRD 需求文档，本地保存为 Markdown 文件并同步创建飞书文档。

**Architecture:** 每个模块一份 PRD，统一结构（背景→用户角色→功能需求→业务规则→异常场景）。先写本地 Markdown，再通过 lark-doc skill 同步到飞书，飞书 URL 回写到本地文件 frontmatter。

**Tech Stack:** Markdown, 飞书云文档（lark-doc skill）

---

## Task 0: 初始化目录与 Git 仓库

**Files:**
- Create dir: `docs/prd/`

- [ ] **Step 1: 初始化 Git 仓库**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git init
git add docs/superpowers/specs/2026-05-23-ecommerce-demo-design.md
git commit -m "chore: init repo, add design spec"
```

Expected: `Initialized empty Git repository` 和第一个 commit 成功

- [ ] **Step 2: 确认 docs/prd 目录存在**

```bash
mkdir -p /Users/tester/PycharmProjects/Ai学习/docs/prd
ls /Users/tester/PycharmProjects/Ai学习/docs/prd
```

Expected: 目录存在（可为空）

---

## Task 1: PRD-01-用户体系

**Files:**
- Create: `docs/prd/PRD-01-用户体系.md`
- Feishu Doc: 通过 lark-doc skill 创建，标题"PRD-01-用户体系需求文档"

- [ ] **Step 1: 写入本地 PRD 文件**

写入 `/Users/tester/PycharmProjects/Ai学习/docs/prd/PRD-01-用户体系.md`：

```markdown
---
飞书文档URL: （待创建后填写）
创建日期: 2026-05-23
模块: 用户体系
版本: v1.0
---

# PRD-01 用户体系需求文档

## 1. 模块背景与目标

用户体系是整个电商系统的基础模块，负责用户注册、认证、鉴权及收货地址管理。本模块为其他所有业务模块提供身份识别和权限控制能力，所有需要登录的接口均依赖本模块的 JWT Token。

**目标：**
- 支持用户通过手机号注册和登录，获取 JWT Token
- 支持退出登录，Token 即时失效
- 提供收货地址的增删改查与默认地址管理

## 2. 用户角色

| 角色 | 说明 | 权限范围 |
|------|------|---------|
| 普通用户（买家） | 通过注册创建，可进行购物全流程 | 商品浏览、购物车、下单、退款申请 |
| 管理员 | 系统预置账号，角色标记为 ADMIN | 商品管理、库存补货、订单发货、退款审核 |
| 未登录访客 | 未携带 Token 的请求 | 仅可查看商品列表和详情 |

## 3. 功能需求

### 3.1 用户注册

**描述：** 用户通过手机号和密码完成账号注册。

**操作步骤：**
1. 用户提交：手机号、密码、确认密码、用户名（可选）
2. 系统校验手机号格式（11位，1开头，第2位3-9）
3. 系统校验手机号未被注册
4. 系统校验密码格式（8-20位字母数字组合）
5. 系统校验密码与确认密码一致
6. 密码 bcrypt 加密存储
7. 注册成功，返回用户ID和用户名

**接口要求：**
- Method: POST `/api/users/register`
- 无需鉴权

### 3.2 用户登录

**描述：** 用户通过手机号和密码登录，获取 JWT Token。

**操作步骤：**
1. 用户提交：手机号、密码
2. 系统查询用户，校验账号存在且状态正常
3. 校验密码（bcrypt 比对）
4. 生成 JWT Token（payload含userId、role、passwordVersion、签发时间）
5. 返回 Token（有效期24小时）

**接口要求：**
- Method: POST `/api/users/login`
- 无需鉴权

### 3.3 退出登录

**描述：** 用户主动退出，当前 Token 加入 Redis 黑名单立即失效。

**操作步骤：**
1. 用户携带有效 Token 请求退出
2. 解析 Token 获取 jti（唯一标识）和过期时间
3. 将 jti 存入 Redis Set（key: `token:blacklist`），TTL = Token 剩余有效期
4. 返回退出成功

**接口要求：**
- Method: POST `/api/users/logout`
- 需要鉴权：Bearer Token

### 3.4 修改密码

**描述：** 已登录用户修改密码，修改后所有已签发 Token 失效。

**操作步骤：**
1. 用户提交：旧密码、新密码、确认新密码
2. 校验旧密码正确
3. 校验新密码格式
4. 更新密码，同时 `password_version` 字段 +1
5. JWT 过滤器验证时比对 passwordVersion，版本不匹配则拒绝（无需维护黑名单）

**接口要求：**
- Method: PUT `/api/users/password`
- 需要鉴权：Bearer Token

### 3.5 查询当前用户信息

**描述：** 获取当前已登录用户的基本信息（不含密码）。

**返回字段：** userId, phone（中间4位脱敏为`****`）, username, role, createdAt

**接口要求：**
- Method: GET `/api/users/me`
- 需要鉴权：Bearer Token

### 3.6 收货地址管理

#### 3.6.1 新增收货地址
- 字段：收货人姓名、手机号（11位）、省、市、区、详细地址、是否设为默认
- 设为默认时，自动取消原默认地址
- Method: POST `/api/users/addresses`，需要鉴权

#### 3.6.2 修改收货地址
- 可修改任意字段（收货人、手机、省市区、详细地址、是否默认）
- 只能修改自己的地址
- Method: PUT `/api/users/addresses/{addressId}`，需要鉴权

#### 3.6.3 删除收货地址
- 删除指定地址，若为默认地址，删除后该用户暂无默认地址
- Method: DELETE `/api/users/addresses/{addressId}`，需要鉴权

#### 3.6.4 查询地址列表
- 返回当前用户所有地址，默认地址排在第一位
- Method: GET `/api/users/addresses`，需要鉴权

#### 3.6.5 设为默认地址
- 将指定地址设为默认，原默认地址自动变为非默认
- Method: PUT `/api/users/addresses/{addressId}/default`，需要鉴权

## 4. 业务规则

| 编号 | 规则 |
|------|------|
| BR-U01 | 手机号格式：11位数字，正则 `^1[3-9]\d{9}$` |
| BR-U02 | 密码：8-20位，必须同时包含字母和数字，正则 `^(?=.*[A-Za-z])(?=.*\d)[A-Za-z\d]{8,20}$` |
| BR-U03 | 同一手机号不允许重复注册 |
| BR-U04 | JWT Token 有效期 24 小时，使用 HS256 签名 |
| BR-U05 | 退出登录后 Token 加入黑名单，即时失效 |
| BR-U06 | 修改密码后 passwordVersion +1，所有旧 Token 失效 |
| BR-U07 | 每个用户最多 5 个收货地址 |
| BR-U08 | 同一用户只能有一个默认地址，设置新默认时原默认自动取消 |
| BR-U09 | 用户只能操作自己的收货地址，跨用户操作返回 403 |

## 5. 异常场景

| 场景 | 触发条件 | HTTP状态码 | 错误信息 |
|------|---------|-----------|---------|
| 手机号格式错误 | 注册/登录时手机号不符合正则 | 400 | 手机号格式不正确 |
| 手机号已注册 | 注册时手机号已存在 | 400 | 该手机号已注册 |
| 密码格式错误 | 注册/修改密码时不符合规则 | 400 | 密码须为8-20位字母数字组合 |
| 两次密码不一致 | 注册/修改密码时确认密码不匹配 | 400 | 两次输入的密码不一致 |
| 账号或密码错误 | 登录时密码不匹配 | 401 | 账号或密码错误 |
| Token 未提供 | 未携带 Token 访问需鉴权接口 | 401 | 请先登录 |
| Token 过期 | 携带过期 Token | 401 | 登录已过期，请重新登录 |
| Token 已失效 | 携带黑名单中的 Token | 401 | 登录已过期，请重新登录 |
| Token 版本失效 | 修改密码后使用旧 Token | 401 | 登录已过期，请重新登录 |
| 地址数量超限 | 新增时已有 5 个地址 | 400 | 收货地址最多保存5个 |
| 地址不存在 | 操作不存在的 addressId | 404 | 地址不存在 |
| 跨用户操作地址 | 操作他人地址 | 403 | 无权限操作 |
| 旧密码错误 | 修改密码时旧密码不匹配 | 400 | 原密码不正确 |
| 用户不存在 | 操作不存在的 userId | 404 | 用户不存在 |
```

- [ ] **Step 2: 验证本地文件内容完整**

```bash
wc -l /Users/tester/PycharmProjects/Ai学习/docs/prd/PRD-01-用户体系.md
```

Expected: 行数 > 80（内容完整）

- [ ] **Step 3: 通过 lark-doc skill 创建飞书文档**

在 Claude Code 中使用 lark-doc skill，执行以下操作：
1. 创建飞书文档，标题："PRD-01-用户体系需求文档"
2. 将本地文件内容（去掉 frontmatter 头部，即去掉 `---`之间的内容）写入飞书文档
3. 获取文档 URL

```
调用 lark-doc skill：
"请创建一个飞书文档，标题为'PRD-01-用户体系需求文档'，
内容来自 docs/prd/PRD-01-用户体系.md（跳过 frontmatter 部分）。
创建完成后返回文档 URL。"
```

Expected: 获得飞书文档 URL，格式类似 `https://xxx.feishu.cn/docx/xxxxxxx`

- [ ] **Step 4: 将飞书 URL 回写到本地文件**

将 Step 3 获得的 URL 替换本地文件 frontmatter 中的占位符：

```
飞书文档URL: https://xxx.feishu.cn/docx/xxxxxxx  ← 替换为实际 URL
```

- [ ] **Step 5: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add docs/prd/PRD-01-用户体系.md
git commit -m "docs: add PRD-01 用户体系需求文档"
```

Expected: commit 成功，显示新增文件

---

## Task 2: PRD-02-商品管理

**Files:**
- Create: `docs/prd/PRD-02-商品管理.md`
- Feishu Doc: 通过 lark-doc skill 创建，标题"PRD-02-商品管理需求文档"

- [ ] **Step 1: 写入本地 PRD 文件**

写入 `/Users/tester/PycharmProjects/Ai学习/docs/prd/PRD-02-商品管理.md`：

```markdown
---
飞书文档URL: （待创建后填写）
创建日期: 2026-05-23
模块: 商品管理
版本: v1.0
---

# PRD-02 商品管理需求文档

## 1. 模块背景与目标

商品管理模块负责电商系统中商品信息的全生命周期管理，包括商品分类、商品上下架、商品图片等核心功能。本模块对外提供商品查询能力供用户浏览，对内提供管理员维护商品信息的能力。

**目标：**
- 支持二级商品分类的管理
- 支持商品的创建、编辑、上下架全流程
- 支持用户按分类浏览商品和查看商品详情

## 2. 用户角色

| 角色 | 权限 |
|------|------|
| 普通用户/访客 | 查看商品列表、商品详情（仅上架商品） |
| 管理员 | 分类 CRUD、商品 CRUD、商品上下架 |

## 3. 功能需求

### 3.1 商品分类管理（管理员）

#### 3.1.1 创建分类
- 字段：分类名称、父分类ID（为空则为一级分类）、排序值
- Method: POST `/api/admin/categories`，需要 ADMIN 权限

#### 3.1.2 修改分类
- 可修改：分类名称、排序值（不允许修改父级关系）
- Method: PUT `/api/admin/categories/{categoryId}`，需要 ADMIN 权限

#### 3.1.3 删除分类
- 该分类下没有商品且没有子分类时才能删除
- Method: DELETE `/api/admin/categories/{categoryId}`，需要 ADMIN 权限

#### 3.1.4 查询分类树
- 返回完整的二级分类树结构（一级分类含其子分类列表）
- Method: GET `/api/categories/tree`，无需鉴权

### 3.2 商品管理（管理员）

#### 3.2.1 创建商品
- 字段：商品名称、分类ID、描述、价格、主图URL、详情图URL列表
- 创建后默认状态为"下架"
- 同步在 inventory 表初始化库存记录（初始库存为0）
- Method: POST `/api/admin/products`，需要 ADMIN 权限

#### 3.2.2 修改商品
- 可修改：名称、分类、描述、价格、图片
- 价格修改只影响后续新订单，不影响已下单的价格快照
- Method: PUT `/api/admin/products/{productId}`，需要 ADMIN 权限

#### 3.2.3 商品上架
- 将商品状态从"下架"改为"上架"
- 库存为0时允许上架（库存不足会在下单时拦截）
- Method: PUT `/api/admin/products/{productId}/on-sale`，需要 ADMIN 权限

#### 3.2.4 商品下架
- 将商品状态从"上架"改为"下架"
- 下架后该商品无法加入购物车、无法下单
- 已在购物车中的该商品，查询时标记为"已下架"状态
- Method: PUT `/api/admin/products/{productId}/off-sale`，需要 ADMIN 权限

#### 3.2.5 删除商品（逻辑删除）
- 将商品状态改为"已删除"，不物理删除
- 有未完成订单的商品不能删除
- Method: DELETE `/api/admin/products/{productId}`，需要 ADMIN 权限

### 3.3 商品查询（用户/访客）

#### 3.3.1 商品列表（分页）
- 支持按分类ID筛选（传入一级分类ID时自动包含其下所有子分类）
- 支持关键词搜索（匹配商品名称）
- 只返回"上架"状态的商品
- 分页：默认每页20条，支持自定义（最大100条）
- 排序：默认按创建时间降序
- Method: GET `/api/products?categoryId=&keyword=&page=&size=`，无需鉴权

#### 3.3.2 商品详情
- 返回商品完整信息（含分类名称、所有图片）
- 只有"上架"商品可被普通用户查看
- Method: GET `/api/products/{productId}`，无需鉴权

## 4. 业务规则

| 编号 | 规则 |
|------|------|
| BR-P01 | 分类最多2级，子分类不允许再有子分类 |
| BR-P02 | 有商品的分类不能删除；有子分类的一级分类不能删除 |
| BR-P03 | 商品价格必须 > 0，精度两位小数，单位：元 |
| BR-P04 | 商品状态枚举：ON_SALE（上架）、OFF_SALE（下架）、DELETED（已删除） |
| BR-P05 | 只有上架商品才能被普通用户查看、加入购物车、下单 |
| BR-P06 | 商品主图必填，详情图最多9张 |
| BR-P07 | 创建商品时自动在 inventory 表初始化一条库存记录（available=0, frozen=0） |
| BR-P08 | 下架商品不能上架跳过"下架"直接变"删除"，必须先下架再删除 |

## 5. 异常场景

| 场景 | 触发条件 | HTTP状态码 | 错误信息 |
|------|---------|-----------|---------|
| 分类不存在 | 操作不存在的 categoryId | 404 | 分类不存在 |
| 分类层级超限 | 创建子分类时父分类已是二级分类 | 400 | 分类层级最多2级 |
| 分类有商品 | 删除有商品的分类 | 400 | 该分类下存在商品，无法删除 |
| 分类有子分类 | 删除有子分类的一级分类 | 400 | 该分类下存在子分类，无法删除 |
| 商品不存在 | 操作不存在的 productId | 404 | 商品不存在 |
| 商品已上架 | 对已上架商品执行上架操作 | 400 | 商品已是上架状态 |
| 商品已下架 | 对已下架商品执行下架操作 | 400 | 商品已是下架状态 |
| 商品已删除 | 操作已删除的商品 | 404 | 商品不存在 |
| 有未完成订单 | 删除有进行中订单的商品 | 400 | 商品存在未完成订单，无法删除 |
| 价格格式错误 | 价格 ≤ 0 或格式非法 | 400 | 商品价格必须大于0 |
| 无管理员权限 | 非ADMIN角色调用管理接口 | 403 | 无操作权限 |
```

- [ ] **Step 2: 验证本地文件内容完整**

```bash
wc -l /Users/tester/PycharmProjects/Ai学习/docs/prd/PRD-02-商品管理.md
```

Expected: 行数 > 80

- [ ] **Step 3: 通过 lark-doc skill 创建飞书文档**

```
调用 lark-doc skill：
"请创建一个飞书文档，标题为'PRD-02-商品管理需求文档'，
内容来自 docs/prd/PRD-02-商品管理.md（跳过 frontmatter 部分）。
创建完成后返回文档 URL。"
```

Expected: 获得飞书文档 URL

- [ ] **Step 4: 将飞书 URL 回写到本地文件**

将获得的 URL 填入 `docs/prd/PRD-02-商品管理.md` frontmatter 的 `飞书文档URL` 字段。

- [ ] **Step 5: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add docs/prd/PRD-02-商品管理.md
git commit -m "docs: add PRD-02 商品管理需求文档"
```

---

## Task 3: PRD-03-库存管理

**Files:**
- Create: `docs/prd/PRD-03-库存管理.md`
- Feishu Doc: 标题"PRD-03-库存管理需求文档"

- [ ] **Step 1: 写入本地 PRD 文件**

写入 `/Users/tester/PycharmProjects/Ai学习/docs/prd/PRD-03-库存管理.md`：

```markdown
---
飞书文档URL: （待创建后填写）
创建日期: 2026-05-23
模块: 库存管理
版本: v1.0
---

# PRD-03 库存管理需求文档

## 1. 模块背景与目标

库存管理模块负责商品库存的实时维护，是电商系统中并发敏感度最高的模块。采用 Redis 预扣减 + MySQL 同步落库的双层防超卖机制，确保高并发场景下库存数据的准确性。

**目标：**
- 提供实时准确的库存查询能力
- 实现下单扣库存、取消/退款回滚库存的原子操作
- 记录完整的库存变更流水，便于追溯

## 2. 用户角色

| 角色 | 权限 |
|------|------|
| 系统内部调用 | 下单时扣减、退款/取消时回滚（不对外暴露接口，由订单/退款模块调用） |
| 管理员 | 查询库存、补充库存 |
| 普通用户 | 查询指定商品库存（用于前端展示） |

## 3. 功能需求

### 3.1 查询商品库存（用户）

- 返回：商品ID、可用库存数量
- Method: GET `/api/products/{productId}/inventory`，无需鉴权

### 3.2 管理员补充库存

- 管理员填写：商品ID、补充数量（正整数）、备注
- 同步更新 Redis 和 MySQL 的可用库存
- 记录一条 inventory_log 流水（类型：RESTOCK）
- Method: POST `/api/admin/inventory/restock`，需要 ADMIN 权限

### 3.3 库存扣减（内部接口，下单时调用）

**执行步骤：**
1. 使用 Redis `DECRBY` 原子操作扣减可用库存
2. 若 Redis 扣减后值 < 0，执行 `INCRBY` 回滚，返回库存不足
3. Redis 扣减成功后，同步更新 MySQL（available -= quantity, frozen += quantity）
4. 记录 inventory_log（类型：DEDUCT，关联单据号：订单ID）

### 3.4 库存回滚（内部接口，取消订单/退款时调用）

**执行步骤：**
1. 同步更新 MySQL（available += quantity, frozen -= quantity）
2. 使用 Redis `INCRBY` 恢复可用库存
3. 记录 inventory_log（类型：ROLLBACK，关联单据号：订单ID/退款单ID）

### 3.5 查询库存变更记录（管理员）

- 按商品ID查询库存变更流水，分页返回
- 字段：变更时间、变更类型、变更数量、变更前后库存、关联单据号
- Method: GET `/api/admin/inventory/{productId}/logs?page=&size=`，需要 ADMIN 权限

## 4. 业务规则

| 编号 | 规则 |
|------|------|
| BR-I01 | 库存扣减必须先操作 Redis，再操作 MySQL，顺序不可颠倒 |
| BR-I02 | Redis 库存扣减使用 DECRBY 原子操作，不使用 GET+SET |
| BR-I03 | Redis 扣减后值 < 0，视为库存不足，必须立即回滚 Redis |
| BR-I04 | 可用库存（available）不能为负数 |
| BR-I05 | 补充库存数量必须 > 0 |
| BR-I06 | 每次库存变更必须记录 inventory_log 流水 |
| BR-I07 | Redis 库存 key 格式：`inventory:available:{productId}` |
| BR-I08 | 系统启动时，将 MySQL 中的 available 库存同步到 Redis |

## 5. 异常场景

| 场景 | 触发条件 | HTTP状态码 | 错误信息 |
|------|---------|-----------|---------|
| 库存不足 | 扣减时可用库存 < 需求数量 | 400 | 库存不足，无法下单 |
| 商品不存在 | 操作不存在商品的库存 | 404 | 商品不存在 |
| 补充数量非法 | 补充库存数量 ≤ 0 | 400 | 补充数量必须大于0 |
| 并发超卖 | 多个请求同时扣减导致超卖 | 400 | 库存不足，无法下单（Redis 原子操作保证此场景不会真正超卖） |
| 无管理员权限 | 非 ADMIN 调用管理接口 | 403 | 无操作权限 |
```

- [ ] **Step 2: 验证本地文件内容完整**

```bash
wc -l /Users/tester/PycharmProjects/Ai学习/docs/prd/PRD-03-库存管理.md
```

Expected: 行数 > 60

- [ ] **Step 3: 通过 lark-doc skill 创建飞书文档**

```
调用 lark-doc skill：
"请创建一个飞书文档，标题为'PRD-03-库存管理需求文档'，
内容来自 docs/prd/PRD-03-库存管理.md（跳过 frontmatter 部分）。
创建完成后返回文档 URL。"
```

- [ ] **Step 4: 将飞书 URL 回写到本地文件**

将 URL 填入 `docs/prd/PRD-03-库存管理.md` frontmatter 的 `飞书文档URL` 字段。

- [ ] **Step 5: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add docs/prd/PRD-03-库存管理.md
git commit -m "docs: add PRD-03 库存管理需求文档"
```

---

## Task 4: PRD-04-购物车

**Files:**
- Create: `docs/prd/PRD-04-购物车.md`
- Feishu Doc: 标题"PRD-04-购物车需求文档"

- [ ] **Step 1: 写入本地 PRD 文件**

写入 `/Users/tester/PycharmProjects/Ai学习/docs/prd/PRD-04-购物车.md`：

```markdown
---
飞书文档URL: （待创建后填写）
创建日期: 2026-05-23
模块: 购物车
版本: v1.0
---

# PRD-04 购物车需求文档

## 1. 模块背景与目标

购物车模块为用户提供商品暂存和批量下单能力。购物车数据存储在 Redis 中，不落 MySQL，适合高频读写的特点。

**目标：**
- 支持用户将上架商品加入购物车
- 支持数量调整、删除、清空操作
- 查询时实时获取商品最新信息（价格、库存、上架状态）

## 2. 用户角色

| 角色 | 权限 |
|------|------|
| 已登录用户 | 购物车全部功能 |
| 未登录访客 | 无权限，所有购物车接口返回 401 |

## 3. 功能需求

### 3.1 加入购物车

- 用户选择商品和数量，添加到购物车
- 若该商品已在购物车，数量累加（不替换）
- 加入时校验：商品存在且上架、加入数量 ≥ 1 且 ≤ 999、累加后总数量 ≤ 999
- Method: POST `/api/cart/items`，需要鉴权

### 3.2 修改商品数量

- 修改购物车中指定商品的数量
- 新数量范围：1 ≤ quantity ≤ 999
- Method: PUT `/api/cart/items/{productId}`，需要鉴权

### 3.3 删除购物车商品

- 从购物车中移除指定商品
- Method: DELETE `/api/cart/items/{productId}`，需要鉴权

### 3.4 清空购物车

- 删除当前用户购物车中所有商品
- 下单成功后系统自动调用此接口清空已下单商品
- Method: DELETE `/api/cart`，需要鉴权

### 3.5 查询购物车列表

- 返回购物车中所有商品及实时信息
- 返回字段：productId、商品名称、主图、**当前价格**（实时从商品表获取）、数量、商品状态（上架/下架）、当前库存
- 若商品已下架，仍返回该条目但标记 status=OFF_SALE，前端可提示用户
- Method: GET `/api/cart`，需要鉴权

## 4. 业务规则

| 编号 | 规则 |
|------|------|
| BR-C01 | 购物车数据存储在 Redis，key: `cart:{userId}`，数据结构：Hash（field: productId, value: quantity） |
| BR-C02 | 购物车 Redis key TTL：7天（每次操作后重置） |
| BR-C03 | 只有上架商品可以加入购物车，下架商品加入时返回错误 |
| BR-C04 | 单个商品在购物车中的数量上限为 999 |
| BR-C05 | 同一商品多次 Add 则数量累加，不重复创建条目 |
| BR-C06 | 查询时实时从商品表获取最新价格，不存储价格快照（价格快照在下单时生成） |
| BR-C07 | 购物车不校验库存（库存校验在下单时进行） |

## 5. 异常场景

| 场景 | 触发条件 | HTTP状态码 | 错误信息 |
|------|---------|-----------|---------|
| 未登录 | 未携带 Token | 401 | 请先登录 |
| 商品不存在 | 添加不存在的商品 | 404 | 商品不存在 |
| 商品已下架 | 添加下架商品到购物车 | 400 | 该商品已下架，无法加入购物车 |
| 数量超限 | 数量 < 1 或 > 999 | 400 | 商品数量须在1-999之间 |
| 累加后超限 | 已有数量 + 新增数量 > 999 | 400 | 该商品在购物车中的数量不能超过999 |
| 商品不在购物车 | 修改/删除不在购物车中的商品 | 404 | 购物车中不存在该商品 |
| 购物车为空 | 查询时购物车无商品 | 200 | 返回空列表（不报错） |
```

- [ ] **Step 2: 验证本地文件内容完整**

```bash
wc -l /Users/tester/PycharmProjects/Ai学习/docs/prd/PRD-04-购物车.md
```

Expected: 行数 > 55

- [ ] **Step 3: 通过 lark-doc skill 创建飞书文档**

```
调用 lark-doc skill：
"请创建一个飞书文档，标题为'PRD-04-购物车需求文档'，
内容来自 docs/prd/PRD-04-购物车.md（跳过 frontmatter 部分）。
创建完成后返回文档 URL。"
```

- [ ] **Step 4: 将飞书 URL 回写到本地文件**

将 URL 填入 `docs/prd/PRD-04-购物车.md` frontmatter 的 `飞书文档URL` 字段。

- [ ] **Step 5: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add docs/prd/PRD-04-购物车.md
git commit -m "docs: add PRD-04 购物车需求文档"
```

---

## Task 5: PRD-05-订单流程

**Files:**
- Create: `docs/prd/PRD-05-订单流程.md`
- Feishu Doc: 标题"PRD-05-订单流程需求文档"

- [ ] **Step 1: 写入本地 PRD 文件**

写入 `/Users/tester/PycharmProjects/Ai学习/docs/prd/PRD-05-订单流程.md`：

```markdown
---
飞书文档URL: （待创建后填写）
创建日期: 2026-05-23
模块: 订单流程
版本: v1.0
---

# PRD-05 订单流程需求文档

## 1. 模块背景与目标

订单流程是电商系统的核心业务模块，覆盖从下单到完成的完整交易闭环。本模块涉及库存扣减、价格快照、状态机流转等核心业务逻辑，是测试用例最丰富的模块。

**目标：**
- 支持用户从购物车选择商品下单
- 实现订单6状态的完整状态机流转
- 保证下单时价格快照和库存扣减的原子性

## 2. 用户角色

| 角色 | 权限 |
|------|------|
| 普通用户 | 创建订单、查询自己的订单、取消待付款订单、付款、确认收货 |
| 管理员 | 查询所有订单、执行发货操作 |

## 3. 功能需求

### 3.1 创建订单

**描述：** 用户从购物车选择部分或全部商品下单。

**操作步骤：**
1. 用户提交：选中的商品ID列表（至少1个）、收货地址ID
2. 系统校验所有商品均为上架状态
3. 系统对每个商品执行库存扣减（Redis预扣 + MySQL同步落库）
4. 生成订单主记录（状态：待付款），快照收货地址（JSON存储）
5. 生成订单明细（快照下单时的商品名称和价格）
6. 记录订单状态日志（NULL → 待付款）
7. 返回订单ID和订单总金额

**接口要求：**
- Method: POST `/api/orders`，需要鉴权

### 3.2 查询订单列表

- 返回当前用户所有订单，按创建时间降序
- 支持按订单状态筛选
- 分页：默认每页10条
- 返回字段：订单ID、总金额、状态、创建时间、第一个商品名称+图片（摘要）
- Method: GET `/api/orders?status=&page=&size=`，需要鉴权

### 3.3 查询订单详情

- 返回订单完整信息：订单信息 + 收货地址快照 + 所有订单明细
- 普通用户只能查自己的订单
- Method: GET `/api/orders/{orderId}`，需要鉴权

### 3.4 取消订单

- 只有状态为"待付款"的订单可以取消
- 取消时回滚所有商品库存
- 订单状态变为"已取消"，记录状态日志
- Method: PUT `/api/orders/{orderId}/cancel`，需要鉴权

### 3.5 模拟付款

- 将"待付款"订单状态改为"已付款"
- 实际项目中此处对接支付网关，本演示系统直接调用接口即模拟付款成功
- 记录状态日志（待付款 → 已付款）
- Method: PUT `/api/orders/{orderId}/pay`，需要鉴权

### 3.6 模拟发货（管理员）

- 将"已付款"订单状态改为"已发货"
- 记录状态日志（已付款 → 已发货）
- Method: PUT `/api/admin/orders/{orderId}/ship`，需要 ADMIN 权限

### 3.7 确认收货

- 将"已发货"订单状态改为"已完成"
- 记录状态日志（已发货 → 已完成）
- Method: PUT `/api/orders/{orderId}/confirm`，需要鉴权

### 3.8 查询订单状态历史

- 返回指定订单的所有状态变更记录
- 字段：原状态、新状态、操作时间、操作人
- Method: GET `/api/orders/{orderId}/status-logs`，需要鉴权

## 4. 业务规则与状态机

### 4.1 订单状态机

```
[待付款] --用户取消/超时--> [已取消]
[待付款] --用户付款-------> [已付款]
[已付款] --管理员发货-----> [已发货]
[已发货] --用户确认收货---> [已完成]
[已付款] --用户申请退款---> [退款中]  （由退款模块触发）
[退款中] --退款审核通过---> [已退款]  （由退款模块触发）
[退款中] --退款审核拒绝---> [已付款]  （由退款模块触发）
```

**状态枚举：** PENDING_PAYMENT, PAID, SHIPPED, COMPLETED, CANCELLED, REFUNDING, REFUNDED

### 4.2 业务规则

| 编号 | 规则 |
|------|------|
| BR-O01 | 下单时对每个商品的价格做快照，存入 order_item.price，后续商品改价不影响此订单 |
| BR-O02 | 订单总金额 = 所有 order_item 的 price × quantity 之和 |
| BR-O03 | 下单时必须成功扣减所有商品库存，任一商品库存不足则整单失败并回滚已扣库存 |
| BR-O04 | 收货地址以 JSON 快照存储在 order 表，后续修改地址不影响此订单 |
| BR-O05 | 非法状态转换必须拒绝，如：已完成的订单不能取消 |
| BR-O06 | 普通用户只能操作自己的订单，跨用户操作返回 403 |
| BR-O07 | 每次状态变更必须记录 order_status_log |

## 5. 异常场景

| 场景 | 触发条件 | HTTP状态码 | 错误信息 |
|------|---------|-----------|---------|
| 商品不存在或已下架 | 下单时包含下架/删除商品 | 400 | 商品[xxx]已下架或不存在 |
| 库存不足 | 下单时某商品库存不足 | 400 | 商品[xxx]库存不足 |
| 地址不存在 | 下单时收货地址ID无效 | 400 | 收货地址不存在 |
| 地址非本人 | 使用他人收货地址下单 | 403 | 无权限使用该收货地址 |
| 订单不存在 | 操作不存在的订单ID | 404 | 订单不存在 |
| 无权操作订单 | 普通用户操作他人订单 | 403 | 无权限操作该订单 |
| 非法状态转换 | 如：对已完成订单执行取消 | 400 | 当前订单状态不允许此操作 |
| 空购物车下单 | 提交的商品ID列表为空 | 400 | 请至少选择一件商品 |
```

- [ ] **Step 2: 验证本地文件内容完整**

```bash
wc -l /Users/tester/PycharmProjects/Ai学习/docs/prd/PRD-05-订单流程.md
```

Expected: 行数 > 80

- [ ] **Step 3: 通过 lark-doc skill 创建飞书文档**

```
调用 lark-doc skill：
"请创建一个飞书文档，标题为'PRD-05-订单流程需求文档'，
内容来自 docs/prd/PRD-05-订单流程.md（跳过 frontmatter 部分）。
创建完成后返回文档 URL。"
```

- [ ] **Step 4: 将飞书 URL 回写到本地文件**

将 URL 填入 `docs/prd/PRD-05-订单流程.md` frontmatter 的 `飞书文档URL` 字段。

- [ ] **Step 5: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add docs/prd/PRD-05-订单流程.md
git commit -m "docs: add PRD-05 订单流程需求文档"
```

---

## Task 6: PRD-06-退款流程

**Files:**
- Create: `docs/prd/PRD-06-退款流程.md`
- Feishu Doc: 标题"PRD-06-退款流程需求文档"

- [ ] **Step 1: 写入本地 PRD 文件**

写入 `/Users/tester/PycharmProjects/Ai学习/docs/prd/PRD-06-退款流程.md`：

```markdown
---
飞书文档URL: （待创建后填写）
创建日期: 2026-05-23
模块: 退款流程
版本: v1.0
---

# PRD-06 退款流程需求文档

## 1. 模块背景与目标

退款流程是订单逆向流程的核心，覆盖退款申请、管理员审核、退款完成及库存回滚的完整链路。本模块与订单模块、库存模块紧密联动。

**目标：**
- 支持用户对"已付款"状态订单发起退款申请
- 管理员可审核退款（同意/拒绝）
- 退款完成时自动回滚库存并更新订单状态

## 2. 用户角色

| 角色 | 权限 |
|------|------|
| 普通用户 | 申请退款、查询退款状态 |
| 管理员 | 查询所有退款单、审核退款（同意/拒绝） |

## 3. 功能需求

### 3.1 申请退款

**描述：** 用户对已付款订单发起退款申请。

**操作步骤：**
1. 用户提交：订单ID、退款原因
2. 系统校验订单属于当前用户
3. 系统校验订单状态为"已付款"
4. 系统校验该订单无进行中的退款单
5. 创建退款单（状态：待审核）
6. 同步将订单状态变为"退款中"，记录订单状态日志

**接口要求：**
- Method: POST `/api/refunds`，需要鉴权

### 3.2 查询退款单详情（用户）

- 用户查询自己的退款单详情
- 返回：退款单ID、关联订单ID、退款金额、状态、申请原因、申请时间、处理时间
- Method: GET `/api/refunds/{refundId}`，需要鉴权

### 3.3 查询退款列表（管理员）

- 管理员查询所有退款单，支持按状态筛选，分页
- Method: GET `/api/admin/refunds?status=&page=&size=`，需要 ADMIN 权限

### 3.4 审核退款 - 同意（管理员）

**操作步骤：**
1. 管理员提交：退款单ID
2. 系统校验退款单状态为"待审核"
3. 退款单状态 → "已退款"
4. 关联订单状态 → "已退款"，记录订单状态日志
5. 调用库存模块，回滚该订单所有商品的库存
6. 返回处理结果

**接口要求：**
- Method: PUT `/api/admin/refunds/{refundId}/approve`，需要 ADMIN 权限

### 3.5 审核退款 - 拒绝（管理员）

**操作步骤：**
1. 管理员提交：退款单ID、拒绝原因
2. 系统校验退款单状态为"待审核"
3. 退款单状态 → "已拒绝"
4. 关联订单状态 → "已付款"（恢复），记录订单状态日志
5. 返回处理结果

**接口要求：**
- Method: PUT `/api/admin/refunds/{refundId}/reject`，需要 ADMIN 权限

## 4. 业务规则

| 编号 | 规则 |
|------|------|
| BR-R01 | 只有"已付款"状态的订单可以申请退款 |
| BR-R02 | 每个订单同时只能有一个进行中的退款单（待审核状态） |
| BR-R03 | 退款金额 = 订单总金额（全额退款，不支持部分退款） |
| BR-R04 | 退款单状态枚举：PENDING（待审核）、APPROVED（已退款）、REJECTED（已拒绝） |
| BR-R05 | 审核同意时，库存回滚必须成功，否则退款操作整体回滚 |
| BR-R06 | 用户只能查询自己的退款单，跨用户操作返回 403 |
| BR-R07 | 已处理（同意/拒绝）的退款单不能再次审核 |

## 5. 异常场景

| 场景 | 触发条件 | HTTP状态码 | 错误信息 |
|------|---------|-----------|---------|
| 订单状态不允许退款 | 订单不是"已付款"状态 | 400 | 当前订单状态不支持退款 |
| 重复申请退款 | 该订单已有待审核的退款单 | 400 | 该订单已有退款申请正在处理中 |
| 订单不存在 | 提交不存在的订单ID | 404 | 订单不存在 |
| 无权限操作订单 | 申请他人订单的退款 | 403 | 无权限操作该订单 |
| 退款单不存在 | 操作不存在的退款单ID | 404 | 退款单不存在 |
| 退款单已处理 | 对已同意/拒绝的退款单再次审核 | 400 | 该退款单已处理，无法重复审核 |
| 无管理员权限 | 非 ADMIN 调用审核接口 | 403 | 无操作权限 |
```

- [ ] **Step 2: 验证本地文件内容完整**

```bash
wc -l /Users/tester/PycharmProjects/Ai学习/docs/prd/PRD-06-退款流程.md
```

Expected: 行数 > 65

- [ ] **Step 3: 通过 lark-doc skill 创建飞书文档**

```
调用 lark-doc skill：
"请创建一个飞书文档，标题为'PRD-06-退款流程需求文档'，
内容来自 docs/prd/PRD-06-退款流程.md（跳过 frontmatter 部分）。
创建完成后返回文档 URL。"
```

- [ ] **Step 4: 将飞书 URL 回写到本地文件**

将 URL 填入 `docs/prd/PRD-06-退款流程.md` frontmatter 的 `飞书文档URL` 字段。

- [ ] **Step 5: 最终验证所有 PRD 文件**

```bash
ls -la /Users/tester/PycharmProjects/Ai学习/docs/prd/
```

Expected: 看到 6 个 .md 文件，每个文件的 `飞书文档URL` 字段均已填写真实 URL（不含"待创建后填写"字样）

```bash
grep "待创建后填写" /Users/tester/PycharmProjects/Ai学习/docs/prd/*.md
```

Expected: 无任何输出（说明所有飞书 URL 都已回写）

- [ ] **Step 6: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add docs/prd/PRD-06-退款流程.md
git commit -m "docs: add PRD-06 退款流程需求文档，PRD阶段完成"
```
