# 电商演示系统 Web 前端设计文档

## 概述

为已完成的电商后端（Spring Boot 3.2.5，运行于 http://localhost:8082）配套一个浏览器端 Web UI，覆盖用户购物端与管理后台两个角色，实现完整的电商操作闭环。

**技术栈：** Vue 3 + Vite + TypeScript + Element Plus + Pinia + Vue Router 4 + axios

**项目位置：** `ecommerce-web/`（与后端 `ecommerce/` 并列于仓库根目录）

---

## 架构方案

采用**单 SPA + 路由分区**方案：一个 Vue 3 应用，内部分两个布局区：

- `/` 路由组 → `UserLayout`（顶部导航栏 + Footer）
- `/admin` 路由组 → `AdminLayout`（左侧菜单 + 顶部面包屑）
- `/login` → 无 Layout 的独立页面

登录成功后根据 JWT `role` 字段决定跳转目标：`ADMIN` → `/admin/dashboard`，`USER` → `/`。

---

## 目录结构

```
ecommerce-web/
├── index.html
├── vite.config.ts
├── tsconfig.json
├── package.json
└── src/
    ├── main.ts                  # 挂载 App，注册 Pinia + Router
    ├── App.vue                  # 顶层 <RouterView>
    │
    ├── api/                     # axios 封装 + 各模块 API
    │   ├── request.ts           # axios 实例、JWT 拦截器、401 自动跳转
    │   ├── user.ts              # 注册、登录、登出、地址 CRUD
    │   ├── product.ts           # 商品列表、详情、分类树
    │   ├── cart.ts              # 购物车增删查
    │   ├── order.ts             # 订单创建、列表、详情、付款/确认/取消
    │   ├── refund.ts            # 申请退款、查询退款详情
    │   └── admin.ts             # /api/admin/* 全部接口
    │
    ├── stores/
    │   ├── auth.ts              # token / userId / role，持久化 localStorage
    │   └── cart.ts              # 购物车商品种数（导航栏徽标）
    │
    ├── router/
    │   └── index.ts             # 路由表 + beforeEach 守卫
    │
    ├── layouts/
    │   ├── UserLayout.vue       # 顶部导航（Logo、分类、搜索框、购物车图标、头像菜单）+ Footer
    │   └── AdminLayout.vue      # 左侧 ElMenu + 顶部面包屑 + 用户信息
    │
    ├── views/
    │   ├── auth/
    │   │   └── LoginPage.vue        # 登录/注册 Tab 切换
    │   ├── user/
    │   │   ├── HomePage.vue         # 商品列表 + 分类筛选 + 关键词搜索 + 分页
    │   │   ├── ProductDetailPage.vue # 商品详情 + 加入购物车
    │   │   ├── CartPage.vue         # 购物车（数量调整、删除、总价）
    │   │   ├── CheckoutPage.vue     # 选收货地址 + 商品确认 + 提交订单
    │   │   ├── OrderListPage.vue    # 我的订单（状态 Tab 筛选）
    │   │   ├── OrderDetailPage.vue  # 订单详情 + 状态时间线 + 操作按钮
    │   │   └── ProfilePage.vue      # 地址管理 + 修改密码
    │   └── admin/
    │       ├── DashboardPage.vue    # 概览：快捷入口卡片
    │       ├── ProductListPage.vue  # 商品表格 + 新建弹窗 + 上/下架
    │       ├── InventoryPage.vue    # 库存查询 + 初始化 + 补货
    │       ├── OrderListPage.vue    # 订单表格 + 状态筛选 + 发货
    │       └── RefundListPage.vue   # 退款列表 + 详情 + 通过/拒绝
    │
    └── components/
        ├── ProductCard.vue          # 商品卡片（图片/名称/价格）
        ├── OrderStatusTag.vue       # 状态 Tag（颜色映射）
        └── AddressForm.vue          # 地址新增/编辑表单
```

---

## 页面功能详细说明

### 用户端

#### LoginPage `/login`
- 两个 Tab：「登录」（手机号 + 密码）、「注册」（手机号 + 密码 + 确认密码 + 用户名）
- 登录成功后写 auth store，按 role 跳转

#### HomePage `/`
- 左侧：分类树（GET /api/categories/tree），点击分类筛选商品
- 右侧：商品卡片网格，支持关键词搜索（query 参数）
- 底部：分页（ElPagination）
- 点击商品卡片进入详情页

#### ProductDetailPage `/products/:id`
- 商品主图（暂用占位图）、名称、描述、价格、当前库存数
- 数量选择器（1 ~ 库存上限）
- 「加入购物车」按钮 → POST /api/cart/items → cart store +1

#### CartPage `/cart`
- ElTable 展示购物车商品（名称、单价、数量输入框、小计、删除）
- 右侧：总价汇总 + 「去结算」按钮 → 跳 /checkout

#### CheckoutPage `/checkout`
- 收货地址列表（单选），支持「新增地址」
- 商品清单确认（来自购物车）
- 「提交订单」→ POST /api/orders { productIds, addressId }
- 成功后 cart store 清零 → router.push('/orders/:newOrderId')

#### OrderListPage `/orders`
- 状态 Tab：全部 / 待付款 / 已付款 / 已发货 / 已完成 / 已取消 / 退款中 / 已退款
- 订单卡片列表，显示订单号、金额、时间、状态 Tag、操作入口

#### OrderDetailPage `/orders/:id`
- 商品明细（名称、数量、单价、小计）
- 收货地址快照
- 状态时间线（根据当前状态推导已完成节点）
- 操作按钮（条件显示）：
  - PENDING_PAYMENT → 「模拟付款」（PUT /api/orders/:id/pay）+ 「取消订单」
  - PAID → 无用户操作（等待商家发货）
  - SHIPPED → 「确认收货」（PUT /api/orders/:id/confirm）
  - COMPLETED → 「申请退款」→ 弹窗填写原因 → POST /api/refunds

#### ProfilePage `/profile`
- 地址列表（GET /api/users/addresses）：设为默认、删除
- 「新增地址」按钮 → AddressForm 弹窗
- 修改密码表单（旧密码 + 新密码 + 确认）

---

### 管理后台

#### DashboardPage `/admin/dashboard`
- 顶部欢迎语（显示登录用户名）
- 快捷入口卡片：商品管理、库存管理、订单管理、退款审核

#### ProductListPage `/admin/products`
- ElTable：商品名、分类、价格、状态（Tag）、库存（来自库存接口）、操作列
- 操作：上架（PUT /api/admin/products/:id/on-sale）/ 下架（PUT /api/admin/products/:id/off-sale）
- 「新建商品」按钮 → ElDialog 表单（分类、名称、描述、价格）→ POST /api/admin/products

#### InventoryPage `/admin/inventory`
- 按商品 ID 查询当前库存（GET /api/admin/inventory/:productId）
- 初始化库存（POST /api/admin/inventory，首次设置）
- 补货（PUT /api/admin/inventory/:productId/add，填写补货数量）

#### OrderListPage `/admin/orders`
- ElTable：订单号、用户ID、金额、状态、创建时间、操作
- 状态筛选下拉
- PAID 状态订单显示「发货」按钮 → PUT /api/admin/orders/:id/ship

#### RefundListPage `/admin/refunds`
- Tab：待审核 / 已处理
- 每行显示：退款单号、订单号、金额、申请原因、申请时间
- 「查看详情」→ 侧边 Drawer 展示明细
- 操作：「通过」（PUT /api/admin/refunds/:id/approve）/ 「拒绝」（PUT /api/admin/refunds/:id/reject，填写拒绝原因）

---

## 数据流 & 状态管理

### Auth Store（`stores/auth.ts`）

```typescript
interface AuthState {
  token: string | null
  userId: number | null
  role: 'USER' | 'ADMIN' | null
}

// actions
login(phone: string, password: string): Promise<void>
logout(): Promise<void>
restoreFromStorage(): void   // main.ts 启动时调用
```

token 写入 `localStorage.token`，页面刷新后通过 `restoreFromStorage()` 恢复。

### Cart Store（`stores/cart.ts`）

```typescript
interface CartState {
  count: number   // 购物车商品种数，用于导航栏购物车图标徽标
}

// actions
fetchCount(): Promise<void>   // 调 GET /api/cart，取 items.length
increment(): void             // 本地 +1（加入购物车后避免重复请求）
clear(): void                 // 结算成功后清零
```

### axios 请求拦截器（`api/request.ts`）

- **Request 拦截**：从 auth store 取 token，附加 `Authorization: Bearer <token>`
- **Response 拦截**：
  - `code === 0` → 返回 `response.data.data`（调用方直接拿业务数据）
  - `code !== 0` → `ElMessage.error(response.data.msg)`，Promise.reject
  - HTTP 401 → 清空 auth store → `router.push('/login')`

### 路由守卫（`router/index.ts`）

```
beforeEach:
  if meta.requireAuth === false → 放行
  if !auth.token → router.push('/login?redirect=当前路由')
  if meta.requireAdmin && role !== 'ADMIN' → router.push('/')
  else → 放行
```

---

## 订单状态 Tag 颜色映射

| 状态 | Element Plus type | 显示文字 |
|------|------------------|---------|
| PENDING_PAYMENT | warning | 待付款 |
| PAID | primary | 已付款 |
| SHIPPED | primary | 已发货 |
| COMPLETED | success | 已完成 |
| CANCELLED | info | 已取消 |
| REFUNDING | warning | 退款中 |
| REFUNDED | info | 已退款 |

---

## 后端接口对照（Base URL: http://localhost:8082）

| 前端操作 | HTTP 方法 | 接口路径 |
|---------|----------|---------|
| 注册 | POST | /api/users/register |
| 登录 | POST | /api/users/login |
| 退出登录 | POST | /api/users/logout |
| 获取地址列表 | GET | /api/users/addresses |
| 新增地址 | POST | /api/users/addresses |
| 删除地址 | DELETE | /api/users/addresses/:id |
| 获取分类树 | GET | /api/categories/tree |
| 商品列表 | GET | /api/products?page=&size=&categoryId=&keyword= |
| 商品详情 | GET | /api/products/:id |
| 查询库存 | GET | /api/inventory/:productId |
| 购物车列表 | GET | /api/cart |
| 加入购物车 | POST | /api/cart/items |
| 更新购物车数量 | PUT | /api/cart/items/:productId |
| 删除购物车商品 | DELETE | /api/cart/items/:productId |
| 创建订单 | POST | /api/orders |
| 我的订单列表 | GET | /api/orders?page=&size=&status= |
| 订单详情 | GET | /api/orders/:id |
| 付款 | PUT | /api/orders/:id/pay |
| 确认收货 | PUT | /api/orders/:id/confirm |
| 取消订单 | PUT | /api/orders/:id/cancel |
| 申请退款 | POST | /api/refunds |
| 我的退款详情 | GET | /api/refunds/order/:orderId |
| [Admin] 商品列表 | GET | /api/admin/products |
| [Admin] 新建商品 | POST | /api/admin/products |
| [Admin] 上架 | PUT | /api/admin/products/:id/on-sale |
| [Admin] 下架 | PUT | /api/admin/products/:id/off-sale |
| [Admin] 初始化库存 | POST | /api/admin/inventory |
| [Admin] 补货 | PUT | /api/admin/inventory/:productId/add |
| [Admin] 订单列表 | GET | /api/admin/orders |
| [Admin] 发货 | PUT | /api/admin/orders/:id/ship |
| [Admin] 退款列表 | GET | /api/admin/refunds |
| [Admin] 审核退款 | PUT | /api/admin/refunds/:id/approve 或 /reject |

---

## 非功能性说明

- **跨域**：Vite dev server 配置 proxy，将 `/api` 转发到 `http://localhost:8082`，避免 CORS
- **付款**：演示系统直接调 PUT /pay，无真实支付网关
- **图片**：商品图片使用 Element Plus 的 `el-image` + 默认占位图（后端未实现图片上传）
- **错误处理**：统一在 axios 拦截器中 `ElMessage.error`，页面组件只处理成功态
- **TypeScript**：全量 TS，API 返回类型与后端 DTO 对齐
