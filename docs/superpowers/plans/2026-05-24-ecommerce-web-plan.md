# 电商演示系统 Web 前端实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为运行在 http://localhost:8082 的 Spring Boot 电商后端构建完整的 Vue 3 Web 前端，涵盖用户购物端和管理后台。

**Architecture:** 单 SPA，Vue 3 + Vite + TypeScript。内部通过路由分区实现用户端（UserLayout）和管理端（AdminLayout）隔离。Pinia 管理 Auth Token 和购物车徽标状态，axios 拦截器统一处理 JWT 附加与错误弹窗。Vite proxy 将 /api 转发到 http://localhost:8082 解决跨域。

**Tech Stack:** Node.js 18+, Vue 3.4, Vite 5, TypeScript 5, Element Plus 2.8, Pinia 2.1, Vue Router 4.3, axios 1.7, Vitest 1.6

**Spec:** `docs/superpowers/specs/2026-05-24-ecommerce-web-design.md`

---

## 文件结构总览

```
ecommerce-web/
├── index.html
├── vite.config.ts
├── tsconfig.json
├── tsconfig.node.json
├── package.json
└── src/
    ├── main.ts
    ├── App.vue
    ├── api/
    │   ├── request.ts
    │   ├── user.ts
    │   ├── product.ts
    │   ├── cart.ts
    │   ├── order.ts
    │   ├── refund.ts
    │   └── admin.ts
    ├── stores/
    │   ├── auth.ts
    │   └── cart.ts
    ├── router/
    │   └── index.ts
    ├── layouts/
    │   ├── UserLayout.vue
    │   └── AdminLayout.vue
    ├── views/
    │   ├── auth/LoginPage.vue
    │   ├── user/
    │   │   ├── HomePage.vue
    │   │   ├── ProductDetailPage.vue
    │   │   ├── CartPage.vue
    │   │   ├── CheckoutPage.vue
    │   │   ├── OrderListPage.vue
    │   │   ├── OrderDetailPage.vue
    │   │   └── ProfilePage.vue
    │   └── admin/
    │       ├── DashboardPage.vue
    │       ├── ProductListPage.vue
    │       ├── InventoryPage.vue
    │       ├── OrderListPage.vue
    │       └── RefundListPage.vue
    └── components/
        ├── ProductCard.vue
        ├── OrderStatusTag.vue
        └── AddressForm.vue
```

---

### Task 0: 项目初始化

**Files:**
- Create: `ecommerce-web/` (整个目录结构)
- Create: `ecommerce-web/vite.config.ts`
- Create: `ecommerce-web/tsconfig.json`
- Create: `ecommerce-web/tsconfig.node.json`
- Create: `ecommerce-web/src/main.ts`
- Create: `ecommerce-web/src/App.vue`

- [ ] **Step 1: 检查 Node.js 版本**

```bash
node --version   # 需要 18+
npm --version    # 需要 8+
```

Expected: `v18.x.x` 或更高

- [ ] **Step 2: 用 Vite 脚手架初始化项目**

```bash
cd /Users/tester/PycharmProjects/Ai学习
npm create vite@latest ecommerce-web -- --template vue-ts
cd ecommerce-web
npm install
```

Expected: `node_modules` 目录生成

- [ ] **Step 3: 安装运行时依赖**

```bash
npm install element-plus @element-plus/icons-vue pinia vue-router@4 axios
```

- [ ] **Step 4: 安装开发依赖**

```bash
npm install -D vitest @vue/test-utils happy-dom
```

- [ ] **Step 5: 覆盖 vite.config.ts**

```typescript
// ecommerce-web/vite.config.ts
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { resolve } from 'path'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': resolve(__dirname, 'src')
    }
  },
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8082',
        changeOrigin: true
      }
    }
  },
  test: {
    environment: 'happy-dom',
    globals: true
  }
})
```

- [ ] **Step 6: 覆盖 tsconfig.json**

```json
{
  "compilerOptions": {
    "target": "ES2020",
    "useDefineForClassFields": true,
    "module": "ESNext",
    "lib": ["ES2020", "DOM", "DOM.Iterable"],
    "skipLibCheck": true,
    "moduleResolution": "bundler",
    "allowImportingTsExtensions": true,
    "resolveJsonModule": true,
    "isolatedModules": true,
    "noEmit": true,
    "jsx": "preserve",
    "strict": true,
    "noUnusedLocals": false,
    "noUnusedParameters": false,
    "noFallthroughCasesInSwitch": true,
    "paths": {
      "@/*": ["./src/*"]
    },
    "types": ["vitest/globals"]
  },
  "include": ["src/**/*.ts", "src/**/*.tsx", "src/**/*.vue"],
  "references": [{ "path": "./tsconfig.node.json" }]
}
```

- [ ] **Step 7: 覆盖 tsconfig.node.json**

```json
{
  "compilerOptions": {
    "composite": true,
    "skipLibCheck": true,
    "module": "ESNext",
    "moduleResolution": "bundler",
    "allowSyntheticDefaultImports": true
  },
  "include": ["vite.config.ts"]
}
```

- [ ] **Step 8: 更新 package.json 的 scripts**

在 `ecommerce-web/package.json` 的 `scripts` 中添加 test 脚本：

```json
{
  "scripts": {
    "dev": "vite",
    "build": "vue-tsc && vite build",
    "preview": "vite preview",
    "test": "vitest run",
    "test:watch": "vitest"
  }
}
```

- [ ] **Step 9: 覆盖 src/main.ts**

```typescript
// ecommerce-web/src/main.ts
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'
import App from './App.vue'
import router from './router'
import { useAuthStore } from './stores/auth'

const app = createApp(App)
const pinia = createPinia()

app.use(pinia)
app.use(router)
app.use(ElementPlus)

for (const [key, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(key, component)
}

const authStore = useAuthStore()
authStore.restoreFromStorage()

app.mount('#app')
```

- [ ] **Step 10: 覆盖 src/App.vue**

```vue
<!-- ecommerce-web/src/App.vue -->
<template>
  <RouterView />
</template>
```

- [ ] **Step 11: 更新 index.html 标题**

将 `ecommerce-web/index.html` 中 `<title>` 改为：

```html
<title>电商演示系统</title>
```

- [ ] **Step 12: 验证开发服务器启动**

```bash
cd ecommerce-web && npm run dev
```

Expected: `Local: http://localhost:5173/` 输出，浏览器可访问（显示 Vite 默认页面）

- [ ] **Step 13: 删除脚手架生成的无用文件**

```bash
rm -f src/components/HelloWorld.vue src/assets/vue.svg src/style.css
```

- [ ] **Step 14: Commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add ecommerce-web/
git commit -m "feat(web): init Vue 3 + Vite + Element Plus project scaffold"
```

---

### Task 1: API 层

**Files:**
- Create: `ecommerce-web/src/api/request.ts`
- Create: `ecommerce-web/src/api/user.ts`
- Create: `ecommerce-web/src/api/product.ts`
- Create: `ecommerce-web/src/api/cart.ts`
- Create: `ecommerce-web/src/api/order.ts`
- Create: `ecommerce-web/src/api/refund.ts`
- Create: `ecommerce-web/src/api/admin.ts`

- [ ] **Step 1: 创建 api/request.ts**

```typescript
// ecommerce-web/src/api/request.ts
import axios from 'axios'
import { ElMessage } from 'element-plus'

const request = axios.create({
  baseURL: '/api',
  timeout: 10000
})

request.interceptors.request.use(config => {
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

request.interceptors.response.use(
  response => {
    const res = response.data
    if (res.code === 0) {
      return res.data
    }
    ElMessage.error(res.msg || '请求失败')
    return Promise.reject(new Error(res.msg || '请求失败'))
  },
  error => {
    if (error.response?.status === 401) {
      localStorage.removeItem('token')
      localStorage.removeItem('userId')
      localStorage.removeItem('role')
      window.location.href = '/login'
    } else {
      ElMessage.error(error.response?.data?.msg || '网络错误，请稍后重试')
    }
    return Promise.reject(error)
  }
)

export default request
```

- [ ] **Step 2: 创建 api/user.ts**

```typescript
// ecommerce-web/src/api/user.ts
import request from './request'

export interface LoginResult {
  token: string
  userId: number
  role: string
}

export interface Address {
  id: number
  receiverName: string
  receiverPhone: string
  province: string
  city: string
  district: string
  detail: string
  isDefault: boolean
}

export type AddressInput = Omit<Address, 'id'>

export const userApi = {
  login: (phone: string, password: string): Promise<LoginResult> =>
    request.post('/users/login', { phone, password }),

  register: (data: {
    phone: string
    password: string
    confirmPassword: string
    username: string
  }): Promise<void> => request.post('/users/register', data),

  logout: (): Promise<void> => request.post('/users/logout'),

  getAddresses: (): Promise<Address[]> => request.get('/users/addresses'),

  addAddress: (data: AddressInput): Promise<void> =>
    request.post('/users/addresses', data),

  deleteAddress: (id: number): Promise<void> =>
    request.delete(`/users/addresses/${id}`),

  changePassword: (data: {
    oldPassword: string
    newPassword: string
    confirmPassword: string
  }): Promise<void> => request.put('/users/password', data)
}
```

- [ ] **Step 3: 创建 api/product.ts**

```typescript
// ecommerce-web/src/api/product.ts
import request from './request'

export interface Category {
  id: number
  name: string
  level: number
  children?: Category[]
}

export interface Product {
  id: number
  categoryId: number
  name: string
  description: string
  price: number
  status: 'ON_SALE' | 'OFF_SALE' | 'DELETED'
}

export interface PageResult<T> {
  records: T[]
  total: number
  pages: number
  current: number
  size: number
}

export const productApi = {
  getCategoryTree: (): Promise<Category[]> =>
    request.get('/categories/tree'),

  getProducts: (params: {
    page?: number
    size?: number
    categoryId?: number
    keyword?: string
  }): Promise<PageResult<Product>> =>
    request.get('/products', { params }),

  getProductDetail: (id: number): Promise<Product> =>
    request.get(`/products/${id}`),

  getInventory: (productId: number): Promise<{ available: number }> =>
    request.get(`/inventory/${productId}`)
}
```

- [ ] **Step 4: 创建 api/cart.ts**

```typescript
// ecommerce-web/src/api/cart.ts
import request from './request'

export interface CartItem {
  productId: number
  productName: string
  price: number
  quantity: number
  subtotal: number
}

export interface CartResult {
  items: CartItem[]
  totalAmount: number
}

export const cartApi = {
  getCart: (): Promise<CartResult> =>
    request.get('/cart'),

  addItem: (productId: number, quantity: number): Promise<void> =>
    request.post('/cart/items', { productId, quantity }),

  updateItem: (productId: number, quantity: number): Promise<void> =>
    request.put(`/cart/items/${productId}`, { quantity }),

  removeItem: (productId: number): Promise<void> =>
    request.delete(`/cart/items/${productId}`)
}
```

- [ ] **Step 5: 创建 api/order.ts**

```typescript
// ecommerce-web/src/api/order.ts
import request from './request'
import type { PageResult } from './product'

export type OrderStatus =
  | 'PENDING_PAYMENT'
  | 'PAID'
  | 'SHIPPED'
  | 'COMPLETED'
  | 'CANCELLED'
  | 'REFUNDING'
  | 'REFUNDED'

export interface OrderItem {
  productId: number
  productName: string
  price: number
  quantity: number
  subtotal: number
}

export interface Order {
  id: number
  orderNo: string
  userId: number
  totalAmount: number
  status: OrderStatus
  addressSnapshot: string
  createdAt: string
  updatedAt: string
  items: OrderItem[]
}

export { PageResult }

export const orderApi = {
  createOrder: (data: {
    productIds: number[]
    addressId: number
  }): Promise<{ orderId: number; orderNo: string }> =>
    request.post('/orders', data),

  getOrders: (params: {
    page?: number
    size?: number
    status?: OrderStatus | ''
  }): Promise<PageResult<Order>> =>
    request.get('/orders', { params }),

  getOrderDetail: (id: number): Promise<Order> =>
    request.get(`/orders/${id}`),

  payOrder: (id: number): Promise<void> =>
    request.put(`/orders/${id}/pay`),

  confirmOrder: (id: number): Promise<void> =>
    request.put(`/orders/${id}/confirm`),

  cancelOrder: (id: number): Promise<void> =>
    request.put(`/orders/${id}/cancel`)
}
```

- [ ] **Step 6: 创建 api/refund.ts**

```typescript
// ecommerce-web/src/api/refund.ts
import request from './request'

export interface Refund {
  id: number
  refundNo: string
  orderId: number
  orderNo: string
  totalAmount: number
  reason: string
  status: 'APPLYING' | 'APPROVED' | 'REJECTED'
  rejectReason?: string
  createdAt: string
}

export const refundApi = {
  applyRefund: (data: {
    orderId: number
    reason: string
  }): Promise<void> =>
    request.post('/refunds', data),

  getRefundByOrder: (orderId: number): Promise<Refund> =>
    request.get(`/refunds/order/${orderId}`)
}
```

- [ ] **Step 7: 创建 api/admin.ts**

```typescript
// ecommerce-web/src/api/admin.ts
import request from './request'
import type { Product, PageResult } from './product'
import type { Order } from './order'
import type { Refund } from './refund'

export const adminApi = {
  // --- 商品 ---
  getProducts: (params: {
    page?: number
    size?: number
  }): Promise<PageResult<Product>> =>
    request.get('/admin/products', { params }),

  createProduct: (data: {
    categoryId: number
    name: string
    description: string
    price: number
  }): Promise<void> =>
    request.post('/admin/products', data),

  onSale: (id: number): Promise<void> =>
    request.put(`/admin/products/${id}/on-sale`),

  offSale: (id: number): Promise<void> =>
    request.put(`/admin/products/${id}/off-sale`),

  // --- 库存 ---
  getInventory: (productId: number): Promise<{ available: number }> =>
    request.get(`/inventory/${productId}`),

  initInventory: (data: {
    productId: number
    quantity: number
  }): Promise<void> =>
    request.post('/admin/inventory', data),

  addInventory: (productId: number, quantity: number): Promise<void> =>
    request.put(`/admin/inventory/${productId}/add`, { quantity }),

  // --- 订单 ---
  getOrders: (params: {
    page?: number
    size?: number
    status?: string
  }): Promise<PageResult<Order>> =>
    request.get('/admin/orders', { params }),

  shipOrder: (id: number): Promise<void> =>
    request.put(`/admin/orders/${id}/ship`),

  // --- 退款 ---
  getRefunds: (params: {
    page?: number
    size?: number
    status?: string
  }): Promise<PageResult<Refund>> =>
    request.get('/admin/refunds', { params }),

  approveRefund: (id: number): Promise<void> =>
    request.put(`/admin/refunds/${id}/approve`),

  rejectRefund: (id: number, reason: string): Promise<void> =>
    request.put(`/admin/refunds/${id}/reject`, { reason })
}
```

- [ ] **Step 8: Commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add ecommerce-web/src/api/
git commit -m "feat(web): add axios request layer and all API modules"
```

---

### Task 2: Pinia Store + Vitest 测试

**Files:**
- Create: `ecommerce-web/src/stores/auth.ts`
- Create: `ecommerce-web/src/stores/cart.ts`
- Create: `ecommerce-web/src/__tests__/stores/auth.spec.ts`
- Create: `ecommerce-web/src/__tests__/stores/cart.spec.ts`

- [ ] **Step 1: 创建 stores/auth.ts**

```typescript
// ecommerce-web/src/stores/auth.ts
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { userApi } from '../api/user'

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string | null>(null)
  const userId = ref<number | null>(null)
  const role = ref<'USER' | 'ADMIN' | null>(null)

  const isLoggedIn = computed(() => !!token.value)
  const isAdmin = computed(() => role.value === 'ADMIN')

  function restoreFromStorage() {
    token.value = localStorage.getItem('token')
    const uid = localStorage.getItem('userId')
    userId.value = uid ? Number(uid) : null
    const r = localStorage.getItem('role')
    role.value = (r === 'USER' || r === 'ADMIN') ? r : null
  }

  async function login(phone: string, password: string) {
    const result = await userApi.login(phone, password)
    token.value = result.token
    userId.value = result.userId
    role.value = result.role as 'USER' | 'ADMIN'
    localStorage.setItem('token', result.token)
    localStorage.setItem('userId', String(result.userId))
    localStorage.setItem('role', result.role)
  }

  async function logout() {
    try {
      await userApi.logout()
    } finally {
      token.value = null
      userId.value = null
      role.value = null
      localStorage.removeItem('token')
      localStorage.removeItem('userId')
      localStorage.removeItem('role')
    }
  }

  return { token, userId, role, isLoggedIn, isAdmin, restoreFromStorage, login, logout }
})
```

- [ ] **Step 2: 创建 stores/cart.ts**

```typescript
// ecommerce-web/src/stores/cart.ts
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { cartApi } from '../api/cart'

export const useCartStore = defineStore('cart', () => {
  const count = ref(0)

  async function fetchCount() {
    try {
      const result = await cartApi.getCart()
      count.value = result.items ? result.items.length : 0
    } catch {
      count.value = 0
    }
  }

  function increment() {
    count.value++
  }

  function clear() {
    count.value = 0
  }

  return { count, fetchCount, increment, clear }
})
```

- [ ] **Step 3: 创建测试文件 src/__tests__/stores/auth.spec.ts**

```typescript
// ecommerce-web/src/__tests__/stores/auth.spec.ts
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useAuthStore } from '../../stores/auth'

vi.mock('../../api/user', () => ({
  userApi: {
    login: vi.fn(),
    logout: vi.fn()
  }
}))

import { userApi } from '../../api/user'

describe('auth store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    localStorage.clear()
    vi.clearAllMocks()
  })

  it('初始状态：token/userId/role 均为 null', () => {
    const store = useAuthStore()
    expect(store.token).toBeNull()
    expect(store.isLoggedIn).toBe(false)
    expect(store.isAdmin).toBe(false)
  })

  it('restoreFromStorage: 从 localStorage 恢复 USER 角色', () => {
    localStorage.setItem('token', 'tok-abc')
    localStorage.setItem('userId', '42')
    localStorage.setItem('role', 'USER')
    const store = useAuthStore()
    store.restoreFromStorage()
    expect(store.token).toBe('tok-abc')
    expect(store.userId).toBe(42)
    expect(store.role).toBe('USER')
    expect(store.isLoggedIn).toBe(true)
    expect(store.isAdmin).toBe(false)
  })

  it('restoreFromStorage: 从 localStorage 恢复 ADMIN 角色', () => {
    localStorage.setItem('token', 'tok-admin')
    localStorage.setItem('userId', '1')
    localStorage.setItem('role', 'ADMIN')
    const store = useAuthStore()
    store.restoreFromStorage()
    expect(store.isAdmin).toBe(true)
  })

  it('login: 成功后写入 state 和 localStorage', async () => {
    vi.mocked(userApi.login).mockResolvedValue({
      token: 'jwt-xyz',
      userId: 5,
      role: 'USER'
    })
    const store = useAuthStore()
    await store.login('13900000000', 'Pass1234')
    expect(store.token).toBe('jwt-xyz')
    expect(store.userId).toBe(5)
    expect(store.isLoggedIn).toBe(true)
    expect(localStorage.getItem('token')).toBe('jwt-xyz')
    expect(localStorage.getItem('userId')).toBe('5')
  })

  it('logout: 清空 state 和 localStorage（即使 API 报错也清空）', async () => {
    vi.mocked(userApi.logout).mockRejectedValue(new Error('network'))
    const store = useAuthStore()
    store.token = 'tok'
    store.userId = 1
    store.role = 'USER'
    localStorage.setItem('token', 'tok')
    await store.logout()
    expect(store.token).toBeNull()
    expect(store.isLoggedIn).toBe(false)
    expect(localStorage.getItem('token')).toBeNull()
  })
})
```

- [ ] **Step 4: 运行 auth store 测试，确认全部通过**

```bash
cd ecommerce-web && npm run test -- --reporter=verbose
```

Expected: `5 passed`（所有 auth store 测试通过）

- [ ] **Step 5: 创建测试文件 src/__tests__/stores/cart.spec.ts**

```typescript
// ecommerce-web/src/__tests__/stores/cart.spec.ts
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useCartStore } from '../../stores/cart'

vi.mock('../../api/cart', () => ({
  cartApi: {
    getCart: vi.fn()
  }
}))

import { cartApi } from '../../api/cart'

describe('cart store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('初始 count 为 0', () => {
    const store = useCartStore()
    expect(store.count).toBe(0)
  })

  it('fetchCount: 从 API 取到商品种数', async () => {
    vi.mocked(cartApi.getCart).mockResolvedValue({
      items: [
        { productId: 1, productName: 'A', price: 10, quantity: 2, subtotal: 20 },
        { productId: 2, productName: 'B', price: 5, quantity: 1, subtotal: 5 }
      ],
      totalAmount: 25
    })
    const store = useCartStore()
    await store.fetchCount()
    expect(store.count).toBe(2)
  })

  it('fetchCount: API 报错时 count 置 0', async () => {
    vi.mocked(cartApi.getCart).mockRejectedValue(new Error('500'))
    const store = useCartStore()
    store.count = 5
    await store.fetchCount()
    expect(store.count).toBe(0)
  })

  it('increment: count +1', () => {
    const store = useCartStore()
    store.increment()
    store.increment()
    expect(store.count).toBe(2)
  })

  it('clear: count 归零', () => {
    const store = useCartStore()
    store.count = 99
    store.clear()
    expect(store.count).toBe(0)
  })
})
```

- [ ] **Step 6: 运行全部测试，确认通过**

```bash
npm run test
```

Expected: `10 passed`（auth 5 + cart 5，全部通过）

- [ ] **Step 7: Commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add ecommerce-web/src/stores/ ecommerce-web/src/__tests__/
git commit -m "feat(web): add auth/cart Pinia stores with Vitest unit tests"
```

---

### Task 3: 路由配置

**Files:**
- Create: `ecommerce-web/src/router/index.ts`

- [ ] **Step 1: 创建 router/index.ts**

```typescript
// ecommerce-web/src/router/index.ts
import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    // 登录（无 layout）
    {
      path: '/login',
      name: 'Login',
      component: () => import('../views/auth/LoginPage.vue'),
      meta: { requireAuth: false }
    },
    // 用户端（UserLayout 包裹）
    {
      path: '/',
      component: () => import('../layouts/UserLayout.vue'),
      meta: { requireAuth: true },
      children: [
        {
          path: '',
          name: 'Home',
          component: () => import('../views/user/HomePage.vue')
        },
        {
          path: 'products/:id',
          name: 'ProductDetail',
          component: () => import('../views/user/ProductDetailPage.vue')
        },
        {
          path: 'cart',
          name: 'Cart',
          component: () => import('../views/user/CartPage.vue')
        },
        {
          path: 'checkout',
          name: 'Checkout',
          component: () => import('../views/user/CheckoutPage.vue')
        },
        {
          path: 'orders',
          name: 'OrderList',
          component: () => import('../views/user/OrderListPage.vue')
        },
        {
          path: 'orders/:id',
          name: 'OrderDetail',
          component: () => import('../views/user/OrderDetailPage.vue')
        },
        {
          path: 'profile',
          name: 'Profile',
          component: () => import('../views/user/ProfilePage.vue')
        }
      ]
    },
    // 管理后台（AdminLayout 包裹）
    {
      path: '/admin',
      component: () => import('../layouts/AdminLayout.vue'),
      meta: { requireAuth: true, requireAdmin: true },
      children: [
        {
          path: '',
          redirect: '/admin/dashboard'
        },
        {
          path: 'dashboard',
          name: 'AdminDashboard',
          component: () => import('../views/admin/DashboardPage.vue')
        },
        {
          path: 'products',
          name: 'AdminProducts',
          component: () => import('../views/admin/ProductListPage.vue')
        },
        {
          path: 'inventory',
          name: 'AdminInventory',
          component: () => import('../views/admin/InventoryPage.vue')
        },
        {
          path: 'orders',
          name: 'AdminOrders',
          component: () => import('../views/admin/OrderListPage.vue')
        },
        {
          path: 'refunds',
          name: 'AdminRefunds',
          component: () => import('../views/admin/RefundListPage.vue')
        }
      ]
    },
    // 捕获所有未知路由
    {
      path: '/:pathMatch(.*)*',
      redirect: '/'
    }
  ]
})

router.beforeEach(to => {
  const authStore = useAuthStore()

  if (to.meta.requireAuth === false) {
    return true
  }

  if (!authStore.token) {
    return { path: '/login', query: { redirect: to.fullPath } }
  }

  if (to.meta.requireAdmin && !authStore.isAdmin) {
    return { path: '/' }
  }

  return true
})

export default router
```

- [ ] **Step 2: Commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add ecommerce-web/src/router/
git commit -m "feat(web): add Vue Router with auth/admin route guards"
```

---

### Task 4: 布局组件 + 公共组件

**Files:**
- Create: `ecommerce-web/src/layouts/UserLayout.vue`
- Create: `ecommerce-web/src/layouts/AdminLayout.vue`
- Create: `ecommerce-web/src/components/ProductCard.vue`
- Create: `ecommerce-web/src/components/OrderStatusTag.vue`
- Create: `ecommerce-web/src/components/AddressForm.vue`

- [ ] **Step 1: 创建 layouts/UserLayout.vue**

```vue
<!-- ecommerce-web/src/layouts/UserLayout.vue -->
<template>
  <el-container direction="vertical" style="min-height: 100vh">
    <!-- 顶部导航 -->
    <el-header style="background: #409eff; color: #fff; display: flex; align-items: center; gap: 16px; padding: 0 24px">
      <router-link to="/" style="color: #fff; font-size: 20px; font-weight: bold; text-decoration: none; margin-right: 16px">
        🛒 电商演示
      </router-link>

      <!-- 搜索框 -->
      <el-input
        v-model="keyword"
        placeholder="搜索商品"
        style="width: 300px"
        @keyup.enter="handleSearch"
      >
        <template #suffix>
          <el-icon style="cursor: pointer" @click="handleSearch"><Search /></el-icon>
        </template>
      </el-input>

      <div style="flex: 1" />

      <!-- 购物车 -->
      <router-link to="/cart" style="color: #fff; text-decoration: none">
        <el-badge :value="cartStore.count" :hidden="cartStore.count === 0">
          <el-icon :size="24"><ShoppingCart /></el-icon>
        </el-badge>
      </router-link>

      <!-- 用户菜单 -->
      <el-dropdown @command="handleCommand">
        <span style="color: #fff; cursor: pointer">
          {{ authStore.userId ? '我的账户' : '请登录' }} <el-icon><ArrowDown /></el-icon>
        </span>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="orders">我的订单</el-dropdown-item>
            <el-dropdown-item command="profile">个人中心</el-dropdown-item>
            <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </el-header>

    <!-- 主内容 -->
    <el-main style="background: #f5f7fa; padding: 24px">
      <RouterView />
    </el-main>

    <!-- Footer -->
    <el-footer style="background: #303133; color: #909399; text-align: center; line-height: 60px">
      电商演示系统 © 2026 — 仅供学习使用
    </el-footer>
  </el-container>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { useCartStore } from '../stores/cart'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
const cartStore = useCartStore()

const keyword = ref((route.query.keyword as string) || '')

onMounted(() => {
  if (authStore.isLoggedIn) {
    cartStore.fetchCount()
  }
})

function handleSearch() {
  router.push({ path: '/', query: { keyword: keyword.value } })
}

async function handleCommand(cmd: string) {
  if (cmd === 'logout') {
    await authStore.logout()
    router.push('/login')
  } else if (cmd === 'orders') {
    router.push('/orders')
  } else if (cmd === 'profile') {
    router.push('/profile')
  }
}
</script>
```

- [ ] **Step 2: 创建 layouts/AdminLayout.vue**

```vue
<!-- ecommerce-web/src/layouts/AdminLayout.vue -->
<template>
  <el-container style="min-height: 100vh">
    <!-- 左侧菜单 -->
    <el-aside width="220px" style="background: #304156">
      <div style="color: #fff; font-size: 18px; font-weight: bold; padding: 20px 24px; border-bottom: 1px solid #435269">
        🛠 管理后台
      </div>
      <el-menu
        :default-active="route.path"
        router
        background-color="#304156"
        text-color="#bfcbd9"
        active-text-color="#409eff"
      >
        <el-menu-item index="/admin/dashboard">
          <el-icon><DataLine /></el-icon>
          <span>控制台</span>
        </el-menu-item>
        <el-menu-item index="/admin/products">
          <el-icon><Goods /></el-icon>
          <span>商品管理</span>
        </el-menu-item>
        <el-menu-item index="/admin/inventory">
          <el-icon><Box /></el-icon>
          <span>库存管理</span>
        </el-menu-item>
        <el-menu-item index="/admin/orders">
          <el-icon><List /></el-icon>
          <span>订单管理</span>
        </el-menu-item>
        <el-menu-item index="/admin/refunds">
          <el-icon><RefreshLeft /></el-icon>
          <span>退款审核</span>
        </el-menu-item>
      </el-menu>
    </el-aside>

    <!-- 右侧内容 -->
    <el-container direction="vertical">
      <!-- 顶部 header -->
      <el-header style="background: #fff; border-bottom: 1px solid #e6e6e6; display: flex; align-items: center; justify-content: flex-end; padding: 0 24px">
        <el-dropdown @command="handleCommand">
          <span style="cursor: pointer">
            管理员 <el-icon><ArrowDown /></el-icon>
          </span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="home">进入用户端</el-dropdown-item>
              <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </el-header>
      <!-- 内容区 -->
      <el-main style="background: #f5f7fa; padding: 24px">
        <RouterView />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

async function handleCommand(cmd: string) {
  if (cmd === 'logout') {
    await authStore.logout()
    router.push('/login')
  } else if (cmd === 'home') {
    router.push('/')
  }
}
</script>
```

- [ ] **Step 3: 创建 components/ProductCard.vue**

```vue
<!-- ecommerce-web/src/components/ProductCard.vue -->
<template>
  <el-card
    style="cursor: pointer; transition: box-shadow 0.2s"
    shadow="hover"
    @click="$router.push(`/products/${product.id}`)"
  >
    <el-image
      style="width: 100%; height: 180px; object-fit: cover"
      :src="placeholder"
      fit="cover"
    />
    <div style="padding: 8px 0">
      <div style="font-size: 14px; color: #303133; margin-bottom: 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis">
        {{ product.name }}
      </div>
      <div style="font-size: 18px; color: #f56c6c; font-weight: bold">
        ¥{{ product.price.toFixed(2) }}
      </div>
    </div>
  </el-card>
</template>

<script setup lang="ts">
import type { Product } from '../api/product'

defineProps<{ product: Product }>()

const placeholder = 'https://via.placeholder.com/300x180?text=商品图片'
</script>
```

- [ ] **Step 4: 创建 components/OrderStatusTag.vue**

```vue
<!-- ecommerce-web/src/components/OrderStatusTag.vue -->
<template>
  <el-tag :type="tagType">{{ label }}</el-tag>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { OrderStatus } from '../api/order'

const props = defineProps<{ status: OrderStatus }>()

const statusMap: Record<OrderStatus, { type: '' | 'success' | 'warning' | 'info' | 'danger'; label: string }> = {
  PENDING_PAYMENT: { type: 'warning', label: '待付款' },
  PAID:            { type: '',        label: '已付款' },
  SHIPPED:         { type: '',        label: '已发货' },
  COMPLETED:       { type: 'success', label: '已完成' },
  CANCELLED:       { type: 'info',    label: '已取消' },
  REFUNDING:       { type: 'warning', label: '退款中' },
  REFUNDED:        { type: 'info',    label: '已退款' }
}

const tagType = computed(() => statusMap[props.status]?.type ?? 'info')
const label   = computed(() => statusMap[props.status]?.label ?? props.status)
</script>
```

- [ ] **Step 5: 创建 components/AddressForm.vue**

```vue
<!-- ecommerce-web/src/components/AddressForm.vue -->
<template>
  <el-dialog v-model="visible" title="新增收货地址" width="500px" @close="resetForm">
    <el-form ref="formRef" :model="form" :rules="rules" label-width="90px">
      <el-form-item label="收货人" prop="receiverName">
        <el-input v-model="form.receiverName" />
      </el-form-item>
      <el-form-item label="手机号" prop="receiverPhone">
        <el-input v-model="form.receiverPhone" />
      </el-form-item>
      <el-form-item label="省份" prop="province">
        <el-input v-model="form.province" />
      </el-form-item>
      <el-form-item label="城市" prop="city">
        <el-input v-model="form.city" />
      </el-form-item>
      <el-form-item label="区/县" prop="district">
        <el-input v-model="form.district" />
      </el-form-item>
      <el-form-item label="详细地址" prop="detail">
        <el-input v-model="form.detail" type="textarea" :rows="2" />
      </el-form-item>
      <el-form-item label="设为默认">
        <el-switch v-model="form.isDefault" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="visible = false">取消</el-button>
      <el-button type="primary" :loading="loading" @click="handleSubmit">保存</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import type { FormInstance, FormRules } from 'element-plus'
import { ElMessage } from 'element-plus'
import { userApi } from '../api/user'
import type { AddressInput } from '../api/user'

const emit = defineEmits<{ (e: 'saved'): void }>()

const visible = ref(false)
const loading = ref(false)
const formRef = ref<FormInstance>()

const form = reactive<AddressInput>({
  receiverName: '',
  receiverPhone: '',
  province: '',
  city: '',
  district: '',
  detail: '',
  isDefault: false
})

const rules: FormRules = {
  receiverName:  [{ required: true, message: '请输入收货人姓名', trigger: 'blur' }],
  receiverPhone: [{ required: true, message: '请输入手机号', trigger: 'blur' },
                  { pattern: /^1[3-9]\d{9}$/, message: '手机号格式不正确', trigger: 'blur' }],
  province:      [{ required: true, message: '请输入省份', trigger: 'blur' }],
  city:          [{ required: true, message: '请输入城市', trigger: 'blur' }],
  district:      [{ required: true, message: '请输入区/县', trigger: 'blur' }],
  detail:        [{ required: true, message: '请输入详细地址', trigger: 'blur' }]
}

function open() {
  visible.value = true
}

function resetForm() {
  Object.assign(form, {
    receiverName: '', receiverPhone: '', province: '',
    city: '', district: '', detail: '', isDefault: false
  })
}

async function handleSubmit() {
  await formRef.value?.validate()
  loading.value = true
  try {
    await userApi.addAddress({ ...form })
    ElMessage.success('地址添加成功')
    visible.value = false
    emit('saved')
  } finally {
    loading.value = false
  }
}

defineExpose({ open })
</script>
```

- [ ] **Step 6: Commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add ecommerce-web/src/layouts/ ecommerce-web/src/components/
git commit -m "feat(web): add UserLayout, AdminLayout and shared components"
```

---

### Task 5: 登录页

**Files:**
- Create: `ecommerce-web/src/views/auth/LoginPage.vue`

- [ ] **Step 1: 创建 views/auth/LoginPage.vue**

```vue
<!-- ecommerce-web/src/views/auth/LoginPage.vue -->
<template>
  <div style="min-height: 100vh; background: #f5f7fa; display: flex; align-items: center; justify-content: center">
    <el-card style="width: 420px" shadow="always">
      <div style="text-align: center; margin-bottom: 24px">
        <div style="font-size: 28px; margin-bottom: 8px">🛒</div>
        <div style="font-size: 22px; font-weight: bold; color: #303133">电商演示系统</div>
      </div>

      <el-tabs v-model="activeTab">
        <!-- 登录 Tab -->
        <el-tab-pane label="登录" name="login">
          <el-form ref="loginFormRef" :model="loginForm" :rules="loginRules" label-width="0">
            <el-form-item prop="phone">
              <el-input v-model="loginForm.phone" placeholder="手机号" prefix-icon="Phone" />
            </el-form-item>
            <el-form-item prop="password">
              <el-input v-model="loginForm.password" type="password" placeholder="密码"
                        prefix-icon="Lock" show-password @keyup.enter="handleLogin" />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" style="width: 100%" :loading="loginLoading" @click="handleLogin">
                登录
              </el-button>
            </el-form-item>
          </el-form>
          <div style="color: #909399; font-size: 12px; text-align: center">
            演示账号：13800000000 / Admin1234（管理员）
          </div>
        </el-tab-pane>

        <!-- 注册 Tab -->
        <el-tab-pane label="注册" name="register">
          <el-form ref="registerFormRef" :model="registerForm" :rules="registerRules" label-width="0">
            <el-form-item prop="username">
              <el-input v-model="registerForm.username" placeholder="用户名" prefix-icon="User" />
            </el-form-item>
            <el-form-item prop="phone">
              <el-input v-model="registerForm.phone" placeholder="手机号" prefix-icon="Phone" />
            </el-form-item>
            <el-form-item prop="password">
              <el-input v-model="registerForm.password" type="password" placeholder="密码"
                        prefix-icon="Lock" show-password />
            </el-form-item>
            <el-form-item prop="confirmPassword">
              <el-input v-model="registerForm.confirmPassword" type="password" placeholder="确认密码"
                        prefix-icon="Lock" show-password @keyup.enter="handleRegister" />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" style="width: 100%" :loading="registerLoading" @click="handleRegister">
                注册
              </el-button>
            </el-form-item>
          </el-form>
        </el-tab-pane>
      </el-tabs>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import type { FormInstance, FormRules } from 'element-plus'
import { useAuthStore } from '../../stores/auth'
import { userApi } from '../../api/user'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()

const activeTab = ref('login')
const loginLoading = ref(false)
const registerLoading = ref(false)
const loginFormRef = ref<FormInstance>()
const registerFormRef = ref<FormInstance>()

const loginForm = reactive({ phone: '', password: '' })
const registerForm = reactive({ username: '', phone: '', password: '', confirmPassword: '' })

const loginRules: FormRules = {
  phone:    [{ required: true, message: '请输入手机号', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }]
}

const registerRules: FormRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  phone:    [{ required: true, message: '请输入手机号', trigger: 'blur' },
             { pattern: /^1[3-9]\d{9}$/, message: '手机号格式不正确', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' },
             { min: 6, message: '密码至少 6 位', trigger: 'blur' }],
  confirmPassword: [
    { required: true, message: '请确认密码', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        if (value !== registerForm.password) callback(new Error('两次密码不一致'))
        else callback()
      },
      trigger: 'blur'
    }
  ]
}

async function handleLogin() {
  await loginFormRef.value?.validate()
  loginLoading.value = true
  try {
    await authStore.login(loginForm.phone, loginForm.password)
    ElMessage.success('登录成功')
    const redirect = route.query.redirect as string
    if (authStore.isAdmin) {
      router.push(redirect || '/admin/dashboard')
    } else {
      router.push(redirect || '/')
    }
  } finally {
    loginLoading.value = false
  }
}

async function handleRegister() {
  await registerFormRef.value?.validate()
  registerLoading.value = true
  try {
    await userApi.register({
      phone: registerForm.phone,
      password: registerForm.password,
      confirmPassword: registerForm.confirmPassword,
      username: registerForm.username
    })
    ElMessage.success('注册成功，请登录')
    activeTab.value = 'login'
    loginForm.phone = registerForm.phone
  } finally {
    registerLoading.value = false
  }
}
</script>
```

- [ ] **Step 2: 验证登录页**

```bash
cd ecommerce-web && npm run dev
```

访问 http://localhost:5173/login，确认页面正常显示（登录/注册两个 Tab）

- [ ] **Step 3: Commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add ecommerce-web/src/views/auth/
git commit -m "feat(web): add LoginPage with login/register tabs"
```

---

### Task 6: 用户端 — 商品列表与详情

**Files:**
- Create: `ecommerce-web/src/views/user/HomePage.vue`
- Create: `ecommerce-web/src/views/user/ProductDetailPage.vue`

- [ ] **Step 1: 创建 views/user/HomePage.vue**

```vue
<!-- ecommerce-web/src/views/user/HomePage.vue -->
<template>
  <el-container>
    <!-- 左侧分类树 -->
    <el-aside width="200px" style="margin-right: 16px">
      <el-card header="商品分类" style="height: 100%">
        <el-tree
          :data="categories"
          :props="{ label: 'name', children: 'children' }"
          node-key="id"
          highlight-current
          @node-click="handleCategoryClick"
        />
      </el-card>
    </el-aside>

    <!-- 右侧商品列表 -->
    <el-main style="padding: 0">
      <div v-if="loading" style="text-align: center; padding: 60px">
        <el-icon class="is-loading" :size="40"><Loading /></el-icon>
      </div>
      <div v-else>
        <div v-if="products.length === 0" style="text-align: center; padding: 60px; color: #909399">
          暂无商品
        </div>
        <el-row v-else :gutter="16">
          <el-col v-for="p in products" :key="p.id" :span="6" style="margin-bottom: 16px">
            <ProductCard :product="p" />
          </el-col>
        </el-row>
        <div style="text-align: center; margin-top: 16px">
          <el-pagination
            v-model:current-page="currentPage"
            v-model:page-size="pageSize"
            :total="total"
            layout="prev, pager, next"
            @current-change="fetchProducts"
          />
        </div>
      </div>
    </el-main>
  </el-container>
</template>

<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import ProductCard from '../../components/ProductCard.vue'
import { productApi } from '../../api/product'
import type { Category, Product } from '../../api/product'

const route = useRoute()

const categories = ref<Category[]>([])
const products = ref<Product[]>([])
const loading = ref(false)
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(12)
const selectedCategoryId = ref<number | undefined>()

onMounted(async () => {
  categories.value = await productApi.getCategoryTree()
  await fetchProducts()
})

watch(() => route.query.keyword, () => {
  currentPage.value = 1
  fetchProducts()
})

function handleCategoryClick(node: Category) {
  if (node.level === 2) {
    selectedCategoryId.value = node.id
  } else {
    selectedCategoryId.value = undefined
  }
  currentPage.value = 1
  fetchProducts()
}

async function fetchProducts() {
  loading.value = true
  try {
    const res = await productApi.getProducts({
      page: currentPage.value - 1,
      size: pageSize.value,
      categoryId: selectedCategoryId.value,
      keyword: route.query.keyword as string || undefined
    })
    products.value = res.records
    total.value = Number(res.total)
  } finally {
    loading.value = false
  }
}
</script>
```

- [ ] **Step 2: 创建 views/user/ProductDetailPage.vue**

```vue
<!-- ecommerce-web/src/views/user/ProductDetailPage.vue -->
<template>
  <div v-if="loading" style="text-align: center; padding: 60px">
    <el-icon class="is-loading" :size="40"><Loading /></el-icon>
  </div>
  <el-card v-else-if="product" style="max-width: 900px; margin: 0 auto">
    <el-row :gutter="32">
      <el-col :span="10">
        <el-image
          style="width: 100%; height: 320px; object-fit: cover; border-radius: 8px"
          src="https://via.placeholder.com/400x320?text=商品图片"
          fit="cover"
        />
      </el-col>
      <el-col :span="14">
        <h2 style="margin: 0 0 12px">{{ product.name }}</h2>
        <div style="font-size: 28px; color: #f56c6c; font-weight: bold; margin-bottom: 16px">
          ¥{{ product.price.toFixed(2) }}
        </div>
        <el-descriptions :column="1" border style="margin-bottom: 16px">
          <el-descriptions-item label="库存">
            <span v-if="inventory !== null">{{ inventory }} 件</span>
            <span v-else style="color: #909399">-</span>
          </el-descriptions-item>
          <el-descriptions-item label="商品描述">
            {{ product.description || '暂无描述' }}
          </el-descriptions-item>
        </el-descriptions>

        <div style="display: flex; align-items: center; gap: 16px">
          <el-input-number v-model="quantity" :min="1" :max="inventory ?? 999" />
          <el-button
            type="primary"
            size="large"
            :loading="addingToCart"
            :disabled="!inventory || inventory === 0"
            @click="handleAddToCart"
          >
            加入购物车
          </el-button>
        </div>
      </el-col>
    </el-row>
  </el-card>
  <el-empty v-else description="商品不存在" />
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { productApi } from '../../api/product'
import { cartApi } from '../../api/cart'
import { useCartStore } from '../../stores/cart'
import type { Product } from '../../api/product'

const route = useRoute()
const cartStore = useCartStore()

const product = ref<Product | null>(null)
const inventory = ref<number | null>(null)
const quantity = ref(1)
const loading = ref(false)
const addingToCart = ref(false)

onMounted(async () => {
  const id = Number(route.params.id)
  loading.value = true
  try {
    product.value = await productApi.getProductDetail(id)
    try {
      const inv = await productApi.getInventory(id)
      inventory.value = inv.available
    } catch {
      inventory.value = null
    }
  } finally {
    loading.value = false
  }
})

async function handleAddToCart() {
  addingToCart.value = true
  try {
    await cartApi.addItem(product.value!.id, quantity.value)
    cartStore.increment()
    ElMessage.success('已加入购物车')
  } finally {
    addingToCart.value = false
  }
}
</script>
```

- [ ] **Step 3: Commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add ecommerce-web/src/views/user/HomePage.vue ecommerce-web/src/views/user/ProductDetailPage.vue
git commit -m "feat(web): add HomePage (product list + category) and ProductDetailPage"
```

---

### Task 7: 用户端 — 购物车与结算

**Files:**
- Create: `ecommerce-web/src/views/user/CartPage.vue`
- Create: `ecommerce-web/src/views/user/CheckoutPage.vue`

- [ ] **Step 1: 创建 views/user/CartPage.vue**

```vue
<!-- ecommerce-web/src/views/user/CartPage.vue -->
<template>
  <div style="max-width: 960px; margin: 0 auto">
    <h2 style="margin: 0 0 20px">🛒 我的购物车</h2>
    <div v-if="loading" style="text-align: center; padding: 60px">
      <el-icon class="is-loading" :size="40"><Loading /></el-icon>
    </div>
    <el-empty v-else-if="items.length === 0" description="购物车空空如也" />
    <div v-else>
      <el-table :data="items" border>
        <el-table-column label="商品" prop="productName" />
        <el-table-column label="单价" width="120">
          <template #default="{ row }">¥{{ row.price.toFixed(2) }}</template>
        </el-table-column>
        <el-table-column label="数量" width="160">
          <template #default="{ row }">
            <el-input-number
              v-model="row.quantity"
              :min="1"
              size="small"
              @change="(val: number) => handleQuantityChange(row.productId, val)"
            />
          </template>
        </el-table-column>
        <el-table-column label="小计" width="120">
          <template #default="{ row }">¥{{ (row.price * row.quantity).toFixed(2) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="80">
          <template #default="{ row }">
            <el-button type="danger" size="small" text @click="handleRemove(row.productId)">
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div style="display: flex; justify-content: flex-end; align-items: center; gap: 24px; margin-top: 20px">
        <div style="font-size: 18px">
          合计：<span style="color: #f56c6c; font-weight: bold; font-size: 22px">
            ¥{{ totalAmount.toFixed(2) }}
          </span>
        </div>
        <el-button type="primary" size="large" @click="$router.push('/checkout')">
          去结算（{{ items.length }} 种）
        </el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { cartApi } from '../../api/cart'
import type { CartItem } from '../../api/cart'

const items = ref<CartItem[]>([])
const loading = ref(false)

const totalAmount = computed(() =>
  items.value.reduce((sum, item) => sum + item.price * item.quantity, 0)
)

onMounted(fetchCart)

async function fetchCart() {
  loading.value = true
  try {
    const res = await cartApi.getCart()
    items.value = res.items || []
  } finally {
    loading.value = false
  }
}

async function handleQuantityChange(productId: number, quantity: number) {
  await cartApi.updateItem(productId, quantity)
}

async function handleRemove(productId: number) {
  await cartApi.removeItem(productId)
  items.value = items.value.filter(i => i.productId !== productId)
  ElMessage.success('已删除')
}
</script>
```

- [ ] **Step 2: 创建 views/user/CheckoutPage.vue**

```vue
<!-- ecommerce-web/src/views/user/CheckoutPage.vue -->
<template>
  <div style="max-width: 800px; margin: 0 auto">
    <h2 style="margin: 0 0 24px">确认订单</h2>

    <!-- 收货地址 -->
    <el-card header="收货地址" style="margin-bottom: 20px">
      <div v-if="addresses.length === 0" style="margin-bottom: 12px; color: #909399">
        暂无地址，请先添加
      </div>
      <el-radio-group v-else v-model="selectedAddressId" style="display: flex; flex-direction: column; gap: 8px">
        <el-radio
          v-for="addr in addresses"
          :key="addr.id"
          :label="addr.id"
          border
        >
          {{ addr.receiverName }} {{ addr.receiverPhone }} —
          {{ addr.province }}{{ addr.city }}{{ addr.district }}{{ addr.detail }}
          <el-tag v-if="addr.isDefault" size="small" type="success" style="margin-left: 8px">默认</el-tag>
        </el-radio>
      </el-radio-group>
      <el-button style="margin-top: 12px" @click="addressFormRef?.open()">
        + 新增地址
      </el-button>
    </el-card>

    <!-- 商品清单 -->
    <el-card header="商品清单" style="margin-bottom: 20px">
      <el-table :data="cartItems" border>
        <el-table-column label="商品" prop="productName" />
        <el-table-column label="单价" width="120">
          <template #default="{ row }">¥{{ row.price.toFixed(2) }}</template>
        </el-table-column>
        <el-table-column label="数量" prop="quantity" width="80" />
        <el-table-column label="小计" width="120">
          <template #default="{ row }">¥{{ row.subtotal.toFixed(2) }}</template>
        </el-table-column>
      </el-table>
      <div style="text-align: right; margin-top: 12px; font-size: 18px">
        总计：<span style="color: #f56c6c; font-weight: bold">¥{{ totalAmount.toFixed(2) }}</span>
      </div>
    </el-card>

    <div style="text-align: right">
      <el-button
        type="primary"
        size="large"
        :loading="submitting"
        :disabled="!selectedAddressId || cartItems.length === 0"
        @click="handleSubmit"
      >
        提交订单
      </el-button>
    </div>

    <AddressForm ref="addressFormRef" @saved="loadAddresses" />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import AddressForm from '../../components/AddressForm.vue'
import { userApi } from '../../api/user'
import { cartApi } from '../../api/cart'
import { orderApi } from '../../api/order'
import { useCartStore } from '../../stores/cart'
import type { Address } from '../../api/user'
import type { CartItem } from '../../api/cart'

const router = useRouter()
const cartStore = useCartStore()

const addresses = ref<Address[]>([])
const cartItems = ref<CartItem[]>([])
const selectedAddressId = ref<number | null>(null)
const submitting = ref(false)
const addressFormRef = ref<InstanceType<typeof AddressForm>>()

const totalAmount = computed(() =>
  cartItems.value.reduce((sum, i) => sum + i.subtotal, 0)
)

onMounted(async () => {
  await Promise.all([loadAddresses(), loadCart()])
})

async function loadAddresses() {
  addresses.value = await userApi.getAddresses()
  const def = addresses.value.find(a => a.isDefault)
  if (def) selectedAddressId.value = def.id
  else if (addresses.value.length > 0) selectedAddressId.value = addresses.value[0].id
}

async function loadCart() {
  const res = await cartApi.getCart()
  cartItems.value = res.items || []
}

async function handleSubmit() {
  if (!selectedAddressId.value) {
    ElMessage.warning('请选择收货地址')
    return
  }
  submitting.value = true
  try {
    const productIds = cartItems.value.map(i => i.productId)
    const result = await orderApi.createOrder({
      productIds,
      addressId: selectedAddressId.value
    })
    cartStore.clear()
    ElMessage.success('订单创建成功')
    router.push(`/orders/${result.orderId}`)
  } finally {
    submitting.value = false
  }
}
</script>
```

- [ ] **Step 3: Commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add ecommerce-web/src/views/user/CartPage.vue ecommerce-web/src/views/user/CheckoutPage.vue
git commit -m "feat(web): add CartPage and CheckoutPage"
```

---

### Task 8: 用户端 — 订单与个人中心

**Files:**
- Create: `ecommerce-web/src/views/user/OrderListPage.vue`
- Create: `ecommerce-web/src/views/user/OrderDetailPage.vue`
- Create: `ecommerce-web/src/views/user/ProfilePage.vue`

- [ ] **Step 1: 创建 views/user/OrderListPage.vue**

```vue
<!-- ecommerce-web/src/views/user/OrderListPage.vue -->
<template>
  <div style="max-width: 900px; margin: 0 auto">
    <h2 style="margin: 0 0 20px">我的订单</h2>

    <el-tabs v-model="activeStatus" @tab-change="handleTabChange">
      <el-tab-pane label="全部" name="" />
      <el-tab-pane label="待付款" name="PENDING_PAYMENT" />
      <el-tab-pane label="已付款" name="PAID" />
      <el-tab-pane label="已发货" name="SHIPPED" />
      <el-tab-pane label="已完成" name="COMPLETED" />
      <el-tab-pane label="已取消" name="CANCELLED" />
      <el-tab-pane label="退款中" name="REFUNDING" />
      <el-tab-pane label="已退款" name="REFUNDED" />
    </el-tabs>

    <div v-if="loading" style="text-align: center; padding: 40px">
      <el-icon class="is-loading" :size="32"><Loading /></el-icon>
    </div>
    <el-empty v-else-if="orders.length === 0" description="暂无订单" />
    <div v-else>
      <el-card
        v-for="order in orders"
        :key="order.id"
        style="margin-bottom: 12px; cursor: pointer"
        @click="$router.push(`/orders/${order.id}`)"
      >
        <div style="display: flex; justify-content: space-between; align-items: center">
          <div>
            <div style="font-size: 13px; color: #909399">订单号：{{ order.orderNo }}</div>
            <div style="margin-top: 4px; font-size: 13px; color: #606266">
              {{ order.createdAt?.slice(0, 10) }}
            </div>
          </div>
          <div style="text-align: right">
            <OrderStatusTag :status="order.status" />
            <div style="margin-top: 4px; font-size: 18px; color: #f56c6c; font-weight: bold">
              ¥{{ order.totalAmount?.toFixed(2) }}
            </div>
          </div>
        </div>
      </el-card>
      <div style="text-align: center; margin-top: 16px">
        <el-pagination
          v-model:current-page="currentPage"
          :total="total"
          layout="prev, pager, next"
          @current-change="fetchOrders"
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import OrderStatusTag from '../../components/OrderStatusTag.vue'
import { orderApi } from '../../api/order'
import type { Order, OrderStatus } from '../../api/order'

const orders = ref<Order[]>([])
const loading = ref(false)
const total = ref(0)
const currentPage = ref(1)
const activeStatus = ref('')

onMounted(fetchOrders)

function handleTabChange() {
  currentPage.value = 1
  fetchOrders()
}

async function fetchOrders() {
  loading.value = true
  try {
    const res = await orderApi.getOrders({
      page: currentPage.value - 1,
      size: 10,
      status: activeStatus.value as OrderStatus || undefined
    })
    orders.value = res.records
    total.value = Number(res.total)
  } finally {
    loading.value = false
  }
}
</script>
```

- [ ] **Step 2: 创建 views/user/OrderDetailPage.vue**

```vue
<!-- ecommerce-web/src/views/user/OrderDetailPage.vue -->
<template>
  <div style="max-width: 800px; margin: 0 auto">
    <el-page-header @back="$router.push('/orders')" style="margin-bottom: 20px">
      <template #content>订单详情</template>
    </el-page-header>

    <div v-if="loading" style="text-align: center; padding: 60px">
      <el-icon class="is-loading" :size="40"><Loading /></el-icon>
    </div>
    <template v-else-if="order">
      <!-- 状态 & 操作 -->
      <el-card style="margin-bottom: 16px">
        <div style="display: flex; justify-content: space-between; align-items: center">
          <div>
            <div style="font-size: 13px; color: #909399">订单号：{{ order.orderNo }}</div>
            <div style="margin-top: 8px"><OrderStatusTag :status="order.status" /></div>
          </div>
          <div style="display: flex; gap: 12px">
            <el-button
              v-if="order.status === 'PENDING_PAYMENT'"
              type="primary"
              :loading="actionLoading"
              @click="handlePay"
            >模拟付款</el-button>
            <el-button
              v-if="order.status === 'PENDING_PAYMENT'"
              :loading="actionLoading"
              @click="handleCancel"
            >取消订单</el-button>
            <el-button
              v-if="order.status === 'SHIPPED'"
              type="success"
              :loading="actionLoading"
              @click="handleConfirm"
            >确认收货</el-button>
            <el-button
              v-if="order.status === 'PAID'"
              type="warning"
              @click="refundDialogVisible = true"
            >申请退款</el-button>
          </div>
        </div>
      </el-card>

      <!-- 商品明细 -->
      <el-card header="商品明细" style="margin-bottom: 16px">
        <el-table :data="order.items" border>
          <el-table-column label="商品" prop="productName" />
          <el-table-column label="单价" width="120">
            <template #default="{ row }">¥{{ row.price.toFixed(2) }}</template>
          </el-table-column>
          <el-table-column label="数量" prop="quantity" width="80" />
          <el-table-column label="小计" width="120">
            <template #default="{ row }">¥{{ row.subtotal.toFixed(2) }}</template>
          </el-table-column>
        </el-table>
        <div style="text-align: right; margin-top: 12px; font-size: 18px">
          合计：<span style="color: #f56c6c; font-weight: bold">¥{{ order.totalAmount.toFixed(2) }}</span>
        </div>
      </el-card>

      <!-- 收货地址 -->
      <el-card header="收货地址" style="margin-bottom: 16px">
        <div v-if="parsedAddress" style="line-height: 1.8; color: #606266">
          <div><strong>{{ parsedAddress.receiverName }}</strong>  {{ parsedAddress.receiverPhone }}</div>
          <div>{{ parsedAddress.province }}{{ parsedAddress.city }}{{ parsedAddress.district }} {{ parsedAddress.detail }}</div>
        </div>
        <div v-else style="color: #909399">{{ order.addressSnapshot }}</div>
      </el-card>
    </template>

    <!-- 申请退款弹窗 -->
    <el-dialog v-model="refundDialogVisible" title="申请退款" width="400px">
      <el-form>
        <el-form-item label="退款原因">
          <el-input v-model="refundReason" type="textarea" :rows="3" placeholder="请描述退款原因" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="refundDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="actionLoading" @click="handleRefund">提交</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import OrderStatusTag from '../../components/OrderStatusTag.vue'
import { orderApi } from '../../api/order'
import { refundApi } from '../../api/refund'
import type { Order } from '../../api/order'

const route = useRoute()
const router = useRouter()

const order = ref<Order | null>(null)
const loading = ref(false)
const actionLoading = ref(false)
const refundDialogVisible = ref(false)
const refundReason = ref('')

const parsedAddress = computed(() => {
  if (!order.value?.addressSnapshot) return null
  try { return JSON.parse(order.value.addressSnapshot) } catch { return null }
})

onMounted(async () => {
  loading.value = true
  try {
    order.value = await orderApi.getOrderDetail(Number(route.params.id))
  } finally {
    loading.value = false
  }
})

async function handlePay() {
  actionLoading.value = true
  try {
    await orderApi.payOrder(order.value!.id)
    ElMessage.success('付款成功')
    order.value = await orderApi.getOrderDetail(order.value!.id)
  } finally {
    actionLoading.value = false
  }
}

async function handleCancel() {
  await ElMessageBox.confirm('确认取消此订单？', '提示', { type: 'warning' })
  actionLoading.value = true
  try {
    await orderApi.cancelOrder(order.value!.id)
    ElMessage.success('订单已取消')
    order.value = await orderApi.getOrderDetail(order.value!.id)
  } finally {
    actionLoading.value = false
  }
}

async function handleConfirm() {
  await ElMessageBox.confirm('确认已收到货物？', '确认收货', { type: 'warning' })
  actionLoading.value = true
  try {
    await orderApi.confirmOrder(order.value!.id)
    ElMessage.success('已确认收货')
    order.value = await orderApi.getOrderDetail(order.value!.id)
  } finally {
    actionLoading.value = false
  }
}

async function handleRefund() {
  if (!refundReason.value.trim()) {
    ElMessage.warning('请填写退款原因')
    return
  }
  actionLoading.value = true
  try {
    await refundApi.applyRefund({ orderId: order.value!.id, reason: refundReason.value })
    ElMessage.success('退款申请已提交')
    refundDialogVisible.value = false
    order.value = await orderApi.getOrderDetail(order.value!.id)
  } finally {
    actionLoading.value = false
  }
}
</script>
```

- [ ] **Step 3: 创建 views/user/ProfilePage.vue**

```vue
<!-- ecommerce-web/src/views/user/ProfilePage.vue -->
<template>
  <div style="max-width: 700px; margin: 0 auto">
    <h2 style="margin: 0 0 24px">个人中心</h2>

    <!-- 地址管理 -->
    <el-card header="收货地址" style="margin-bottom: 24px">
      <div v-if="addresses.length === 0" style="color: #909399; margin-bottom: 12px">暂无地址</div>
      <div v-for="addr in addresses" :key="addr.id" style="border: 1px solid #eee; border-radius: 6px; padding: 12px; margin-bottom: 10px">
        <div style="display: flex; justify-content: space-between; align-items: flex-start">
          <div style="line-height: 1.8; color: #606266">
            <div><strong>{{ addr.receiverName }}</strong>  {{ addr.receiverPhone }}
              <el-tag v-if="addr.isDefault" size="small" type="success" style="margin-left: 8px">默认</el-tag>
            </div>
            <div>{{ addr.province }}{{ addr.city }}{{ addr.district }} {{ addr.detail }}</div>
          </div>
          <el-button type="danger" size="small" text @click="handleDeleteAddress(addr.id)">删除</el-button>
        </div>
      </div>
      <el-button @click="addressFormRef?.open()">+ 新增地址</el-button>
    </el-card>

    <!-- 修改密码 -->
    <el-card header="修改密码">
      <el-form ref="pwdFormRef" :model="pwdForm" :rules="pwdRules" label-width="90px" style="max-width: 400px">
        <el-form-item label="原密码" prop="oldPassword">
          <el-input v-model="pwdForm.oldPassword" type="password" show-password />
        </el-form-item>
        <el-form-item label="新密码" prop="newPassword">
          <el-input v-model="pwdForm.newPassword" type="password" show-password />
        </el-form-item>
        <el-form-item label="确认密码" prop="confirmPassword">
          <el-input v-model="pwdForm.confirmPassword" type="password" show-password />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="pwdLoading" @click="handleChangePassword">保存修改</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <AddressForm ref="addressFormRef" @saved="loadAddresses" />
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { FormInstance, FormRules } from 'element-plus'
import AddressForm from '../../components/AddressForm.vue'
import { userApi } from '../../api/user'
import type { Address } from '../../api/user'

const addresses = ref<Address[]>([])
const addressFormRef = ref<InstanceType<typeof AddressForm>>()
const pwdFormRef = ref<FormInstance>()
const pwdLoading = ref(false)

const pwdForm = reactive({ oldPassword: '', newPassword: '', confirmPassword: '' })
const pwdRules: FormRules = {
  oldPassword:     [{ required: true, message: '请输入原密码', trigger: 'blur' }],
  newPassword:     [{ required: true, message: '请输入新密码', trigger: 'blur' }, { min: 6, message: '至少 6 位', trigger: 'blur' }],
  confirmPassword: [
    { required: true, message: '请确认新密码', trigger: 'blur' },
    { validator: (_r, v, cb) => v !== pwdForm.newPassword ? cb(new Error('两次密码不一致')) : cb(), trigger: 'blur' }
  ]
}

onMounted(loadAddresses)

async function loadAddresses() {
  addresses.value = await userApi.getAddresses()
}

async function handleDeleteAddress(id: number) {
  await ElMessageBox.confirm('确认删除此地址？', '提示', { type: 'warning' })
  await userApi.deleteAddress(id)
  ElMessage.success('已删除')
  await loadAddresses()
}

async function handleChangePassword() {
  await pwdFormRef.value?.validate()
  pwdLoading.value = true
  try {
    await userApi.changePassword({ ...pwdForm })
    ElMessage.success('密码修改成功，请重新登录')
    Object.assign(pwdForm, { oldPassword: '', newPassword: '', confirmPassword: '' })
  } finally {
    pwdLoading.value = false
  }
}
</script>
```

- [ ] **Step 4: Commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add ecommerce-web/src/views/user/
git commit -m "feat(web): add OrderListPage, OrderDetailPage and ProfilePage"
```

---

### Task 9: 管理后台页面

**Files:**
- Create: `ecommerce-web/src/views/admin/DashboardPage.vue`
- Create: `ecommerce-web/src/views/admin/ProductListPage.vue`
- Create: `ecommerce-web/src/views/admin/InventoryPage.vue`
- Create: `ecommerce-web/src/views/admin/OrderListPage.vue`
- Create: `ecommerce-web/src/views/admin/RefundListPage.vue`

- [ ] **Step 1: 创建 views/admin/DashboardPage.vue**

```vue
<!-- ecommerce-web/src/views/admin/DashboardPage.vue -->
<template>
  <div>
    <h2 style="margin: 0 0 24px">控制台</h2>
    <el-row :gutter="20">
      <el-col :span="6" v-for="card in cards" :key="card.title">
        <el-card shadow="hover" style="cursor: pointer" @click="$router.push(card.path)">
          <div style="text-align: center; padding: 16px 0">
            <div style="font-size: 36px; margin-bottom: 8px">{{ card.icon }}</div>
            <div style="font-size: 16px; color: #303133; font-weight: bold">{{ card.title }}</div>
            <div style="font-size: 13px; color: #909399; margin-top: 4px">{{ card.desc }}</div>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
const cards = [
  { icon: '📦', title: '商品管理', desc: '新建、上下架商品', path: '/admin/products' },
  { icon: '🏭', title: '库存管理', desc: '初始化与补货', path: '/admin/inventory' },
  { icon: '📋', title: '订单管理', desc: '查看订单、发货', path: '/admin/orders' },
  { icon: '↩️', title: '退款审核', desc: '审核退款申请', path: '/admin/refunds' }
]
</script>
```

- [ ] **Step 2: 创建 views/admin/ProductListPage.vue**

```vue
<!-- ecommerce-web/src/views/admin/ProductListPage.vue -->
<template>
  <div>
    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px">
      <h2 style="margin: 0">商品管理</h2>
      <el-button type="primary" @click="dialogVisible = true">+ 新建商品</el-button>
    </div>

    <el-table v-loading="loading" :data="products" border>
      <el-table-column label="ID" prop="id" width="60" />
      <el-table-column label="商品名称" prop="name" />
      <el-table-column label="价格" width="120">
        <template #default="{ row }">¥{{ row.price.toFixed(2) }}</template>
      </el-table-column>
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="row.status === 'ON_SALE' ? 'success' : 'info'">
            {{ row.status === 'ON_SALE' ? '上架中' : '已下架' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="160">
        <template #default="{ row }">
          <el-button
            v-if="row.status === 'OFF_SALE'"
            type="success"
            size="small"
            :loading="row._loading"
            @click="handleOnSale(row)"
          >上架</el-button>
          <el-button
            v-if="row.status === 'ON_SALE'"
            type="warning"
            size="small"
            :loading="row._loading"
            @click="handleOffSale(row)"
          >下架</el-button>
        </template>
      </el-table-column>
    </el-table>

    <div style="text-align: center; margin-top: 16px">
      <el-pagination
        v-model:current-page="currentPage"
        :total="total"
        layout="prev, pager, next"
        @current-change="fetchProducts"
      />
    </div>

    <!-- 新建商品弹窗 -->
    <el-dialog v-model="dialogVisible" title="新建商品" width="480px">
      <el-form ref="formRef" :model="form" :rules="formRules" label-width="80px">
        <el-form-item label="分类" prop="categoryId">
          <el-tree-select
            v-model="form.categoryId"
            :data="categories"
            :props="{ label: 'name', value: 'id', children: 'children' }"
            placeholder="选择分类"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="商品名称" prop="name">
          <el-input v-model="form.name" />
        </el-form-item>
        <el-form-item label="描述" prop="description">
          <el-input v-model="form.description" type="textarea" :rows="3" />
        </el-form-item>
        <el-form-item label="价格" prop="price">
          <el-input-number v-model="form.price" :precision="2" :min="0.01" style="width: 100%" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="createLoading" @click="handleCreate">确认创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import type { FormInstance, FormRules } from 'element-plus'
import { adminApi } from '../../api/admin'
import { productApi } from '../../api/product'
import type { Product, Category } from '../../api/product'

const products = ref<(Product & { _loading?: boolean })[]>([])
const categories = ref<Category[]>([])
const loading = ref(false)
const total = ref(0)
const currentPage = ref(1)
const dialogVisible = ref(false)
const createLoading = ref(false)
const formRef = ref<FormInstance>()

const form = reactive({ categoryId: null as number | null, name: '', description: '', price: 9.99 })
const formRules: FormRules = {
  categoryId:  [{ required: true, message: '请选择分类', trigger: 'change' }],
  name:        [{ required: true, message: '请输入商品名称', trigger: 'blur' }],
  description: [{ required: true, message: '请输入商品描述', trigger: 'blur' }],
  price:       [{ required: true, message: '请输入价格', trigger: 'blur' }]
}

onMounted(async () => {
  categories.value = await productApi.getCategoryTree()
  await fetchProducts()
})

async function fetchProducts() {
  loading.value = true
  try {
    const res = await adminApi.getProducts({ page: currentPage.value - 1, size: 10 })
    products.value = res.records
    total.value = Number(res.total)
  } finally {
    loading.value = false
  }
}

async function handleOnSale(row: Product & { _loading?: boolean }) {
  row._loading = true
  try {
    await adminApi.onSale(row.id)
    ElMessage.success('已上架')
    await fetchProducts()
  } finally {
    row._loading = false
  }
}

async function handleOffSale(row: Product & { _loading?: boolean }) {
  row._loading = true
  try {
    await adminApi.offSale(row.id)
    ElMessage.success('已下架')
    await fetchProducts()
  } finally {
    row._loading = false
  }
}

async function handleCreate() {
  await formRef.value?.validate()
  createLoading.value = true
  try {
    await adminApi.createProduct({
      categoryId: form.categoryId!,
      name: form.name,
      description: form.description,
      price: form.price
    })
    ElMessage.success('商品创建成功')
    dialogVisible.value = false
    Object.assign(form, { categoryId: null, name: '', description: '', price: 9.99 })
    await fetchProducts()
  } finally {
    createLoading.value = false
  }
}
</script>
```

- [ ] **Step 3: 创建 views/admin/InventoryPage.vue**

```vue
<!-- ecommerce-web/src/views/admin/InventoryPage.vue -->
<template>
  <div style="max-width: 600px">
    <h2 style="margin: 0 0 24px">库存管理</h2>

    <!-- 查询库存 -->
    <el-card header="查询当前库存" style="margin-bottom: 20px">
      <div style="display: flex; gap: 12px; align-items: center">
        <el-input-number v-model="queryId" :min="1" placeholder="商品ID" style="width: 160px" />
        <el-button type="primary" :loading="queryLoading" @click="handleQuery">查询</el-button>
      </div>
      <div v-if="queryResult !== null" style="margin-top: 16px; font-size: 18px">
        商品 <strong>#{{ queryId }}</strong> 当前可用库存：
        <span style="color: #409eff; font-size: 24px; font-weight: bold">{{ queryResult }}</span> 件
      </div>
    </el-card>

    <!-- 初始化库存 -->
    <el-card header="初始化库存（首次设置）" style="margin-bottom: 20px">
      <el-form :model="initForm" label-width="80px">
        <el-form-item label="商品ID">
          <el-input-number v-model="initForm.productId" :min="1" style="width: 160px" />
        </el-form-item>
        <el-form-item label="数量">
          <el-input-number v-model="initForm.quantity" :min="1" style="width: 160px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="initLoading" @click="handleInit">初始化</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 补货 -->
    <el-card header="补货">
      <el-form :model="addForm" label-width="80px">
        <el-form-item label="商品ID">
          <el-input-number v-model="addForm.productId" :min="1" style="width: 160px" />
        </el-form-item>
        <el-form-item label="补货数量">
          <el-input-number v-model="addForm.quantity" :min="1" style="width: 160px" />
        </el-form-item>
        <el-form-item>
          <el-button type="success" :loading="addLoading" @click="handleAdd">补货</el-button>
        </el-form-item>
      </el-form>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import { ElMessage } from 'element-plus'
import { adminApi } from '../../api/admin'

const queryId = ref<number>(1)
const queryResult = ref<number | null>(null)
const queryLoading = ref(false)

const initForm = reactive({ productId: 1, quantity: 100 })
const initLoading = ref(false)

const addForm = reactive({ productId: 1, quantity: 50 })
const addLoading = ref(false)

async function handleQuery() {
  queryLoading.value = true
  try {
    const res = await adminApi.getInventory(queryId.value)
    queryResult.value = res.available
  } finally {
    queryLoading.value = false
  }
}

async function handleInit() {
  initLoading.value = true
  try {
    await adminApi.initInventory({ productId: initForm.productId, quantity: initForm.quantity })
    ElMessage.success('库存初始化成功')
  } finally {
    initLoading.value = false
  }
}

async function handleAdd() {
  addLoading.value = true
  try {
    await adminApi.addInventory(addForm.productId, addForm.quantity)
    ElMessage.success(`补货成功，新增 ${addForm.quantity} 件`)
  } finally {
    addLoading.value = false
  }
}
</script>
```

- [ ] **Step 4: 创建 views/admin/OrderListPage.vue**

```vue
<!-- ecommerce-web/src/views/admin/OrderListPage.vue -->
<template>
  <div>
    <h2 style="margin: 0 0 20px">订单管理</h2>
    <div style="margin-bottom: 16px; display: flex; gap: 12px; align-items: center">
      <el-select v-model="statusFilter" placeholder="状态筛选" clearable style="width: 160px"
                 @change="() => { currentPage = 1; fetchOrders() }">
        <el-option label="待付款" value="PENDING_PAYMENT" />
        <el-option label="已付款" value="PAID" />
        <el-option label="已发货" value="SHIPPED" />
        <el-option label="已完成" value="COMPLETED" />
        <el-option label="已取消" value="CANCELLED" />
        <el-option label="退款中" value="REFUNDING" />
        <el-option label="已退款" value="REFUNDED" />
      </el-select>
    </div>
    <el-table v-loading="loading" :data="orders" border>
      <el-table-column label="订单号" prop="orderNo" width="240" />
      <el-table-column label="用户ID" prop="userId" width="80" />
      <el-table-column label="金额" width="120">
        <template #default="{ row }">¥{{ row.totalAmount?.toFixed(2) }}</template>
      </el-table-column>
      <el-table-column label="状态" width="100">
        <template #default="{ row }"><OrderStatusTag :status="row.status" /></template>
      </el-table-column>
      <el-table-column label="创建时间" width="180">
        <template #default="{ row }">{{ row.createdAt?.slice(0, 19).replace('T', ' ') }}</template>
      </el-table-column>
      <el-table-column label="操作" width="100">
        <template #default="{ row }">
          <el-button
            v-if="row.status === 'PAID'"
            type="primary"
            size="small"
            :loading="row._loading"
            @click="handleShip(row)"
          >发货</el-button>
        </template>
      </el-table-column>
    </el-table>
    <div style="text-align: center; margin-top: 16px">
      <el-pagination
        v-model:current-page="currentPage"
        :total="total"
        layout="prev, pager, next"
        @current-change="fetchOrders"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import OrderStatusTag from '../../components/OrderStatusTag.vue'
import { adminApi } from '../../api/admin'
import type { Order } from '../../api/order'

const orders = ref<(Order & { _loading?: boolean })[]>([])
const loading = ref(false)
const total = ref(0)
const currentPage = ref(1)
const statusFilter = ref('')

onMounted(fetchOrders)

async function fetchOrders() {
  loading.value = true
  try {
    const res = await adminApi.getOrders({
      page: currentPage.value - 1,
      size: 10,
      status: statusFilter.value || undefined
    })
    orders.value = res.records
    total.value = Number(res.total)
  } finally {
    loading.value = false
  }
}

async function handleShip(row: Order & { _loading?: boolean }) {
  row._loading = true
  try {
    await adminApi.shipOrder(row.id)
    ElMessage.success('发货成功')
    await fetchOrders()
  } finally {
    row._loading = false
  }
}
</script>
```

- [ ] **Step 5: 创建 views/admin/RefundListPage.vue**

```vue
<!-- ecommerce-web/src/views/admin/RefundListPage.vue -->
<template>
  <div>
    <h2 style="margin: 0 0 20px">退款审核</h2>

    <el-tabs v-model="activeTab" @tab-change="() => { currentPage = 1; fetchRefunds() }">
      <el-tab-pane label="待审核" name="APPLYING" />
      <el-tab-pane label="已处理" name="PROCESSED" />
    </el-tabs>

    <el-table v-loading="loading" :data="refunds" border>
      <el-table-column label="退款单号" prop="refundNo" width="220" />
      <el-table-column label="订单号" prop="orderNo" width="240" />
      <el-table-column label="金额" width="100">
        <template #default="{ row }">¥{{ row.totalAmount?.toFixed(2) }}</template>
      </el-table-column>
      <el-table-column label="申请原因" prop="reason" show-overflow-tooltip />
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.status === 'APPLYING' ? 'warning' : row.status === 'APPROVED' ? 'success' : 'danger'">
            {{ { APPLYING: '待审核', APPROVED: '已通过', REJECTED: '已拒绝' }[row.status] }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="申请时间" width="180">
        <template #default="{ row }">{{ row.createdAt?.slice(0, 19).replace('T', ' ') }}</template>
      </el-table-column>
      <el-table-column label="操作" width="160">
        <template #default="{ row }">
          <template v-if="row.status === 'APPLYING'">
            <el-button type="success" size="small" :loading="row._loading" @click="handleApprove(row)">通过</el-button>
            <el-button type="danger" size="small" :loading="row._loading" @click="openRejectDialog(row)">拒绝</el-button>
          </template>
        </template>
      </el-table-column>
    </el-table>

    <div style="text-align: center; margin-top: 16px">
      <el-pagination
        v-model:current-page="currentPage"
        :total="total"
        layout="prev, pager, next"
        @current-change="fetchRefunds"
      />
    </div>

    <!-- 拒绝原因弹窗 -->
    <el-dialog v-model="rejectDialogVisible" title="填写拒绝原因" width="400px">
      <el-input v-model="rejectReason" type="textarea" :rows="3" placeholder="请输入拒绝原因" />
      <template #footer>
        <el-button @click="rejectDialogVisible = false">取消</el-button>
        <el-button type="danger" :loading="rejectLoading" @click="handleReject">确认拒绝</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { adminApi } from '../../api/admin'
import type { Refund } from '../../api/refund'

const refunds = ref<(Refund & { _loading?: boolean })[]>([])
const loading = ref(false)
const total = ref(0)
const currentPage = ref(1)
const activeTab = ref('APPLYING')

const rejectDialogVisible = ref(false)
const rejectReason = ref('')
const rejectLoading = ref(false)
let currentRejectRow: Refund | null = null

onMounted(fetchRefunds)

async function fetchRefunds() {
  loading.value = true
  try {
    const status = activeTab.value === 'APPLYING' ? 'APPLYING' : undefined
    const res = await adminApi.getRefunds({ page: currentPage.value - 1, size: 10, status })
    refunds.value = res.records
    total.value = Number(res.total)
  } finally {
    loading.value = false
  }
}

async function handleApprove(row: Refund & { _loading?: boolean }) {
  row._loading = true
  try {
    await adminApi.approveRefund(row.id)
    ElMessage.success('已通过退款')
    await fetchRefunds()
  } finally {
    row._loading = false
  }
}

function openRejectDialog(row: Refund) {
  currentRejectRow = row
  rejectReason.value = ''
  rejectDialogVisible.value = true
}

async function handleReject() {
  if (!rejectReason.value.trim()) {
    ElMessage.warning('请填写拒绝原因')
    return
  }
  rejectLoading.value = true
  try {
    await adminApi.rejectRefund(currentRejectRow!.id, rejectReason.value)
    ElMessage.success('已拒绝退款')
    rejectDialogVisible.value = false
    await fetchRefunds()
  } finally {
    rejectLoading.value = false
  }
}
</script>
```

- [ ] **Step 6: 运行全部单元测试，确认仍然通过**

```bash
cd ecommerce-web && npm run test
```

Expected: `10 passed`

- [ ] **Step 7: 启动开发服务器并验证**

```bash
npm run dev
```

验证清单（后端须已启动于 8082）：
1. 访问 http://localhost:5173/login → 显示登录页
2. 用 `13800000000 / Admin1234` 登录 → 跳转 `/admin/dashboard`
3. 点击商品管理 → 显示商品列表
4. 进入用户端（点「进入用户端」）→ `/` 显示商品网格
5. 点击商品 → 商品详情页正常显示

- [ ] **Step 8: Commit**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add ecommerce-web/src/views/admin/
git commit -m "feat(web): add all admin pages (dashboard, products, inventory, orders, refunds)"
```

---

## 自检：Spec 覆盖确认

| Spec 要求 | 实现 Task |
|-----------|----------|
| Vue 3 + Vite + TypeScript | Task 0 |
| Element Plus | Task 0 |
| Pinia auth store（token/userId/role/localStorage） | Task 2 |
| Pinia cart store（count/fetchCount/increment/clear） | Task 2 |
| 路由守卫 requireAuth + requireAdmin | Task 3 |
| UserLayout（导航栏 + 购物车徽标 + 用户菜单） | Task 4 |
| AdminLayout（左侧菜单） | Task 4 |
| ProductCard / OrderStatusTag / AddressForm | Task 4 |
| LoginPage（登录/注册两 Tab） | Task 5 |
| HomePage（分类筛选 + 搜索 + 商品网格 + 分页） | Task 6 |
| ProductDetailPage（库存 + 加入购物车） | Task 6 |
| CartPage（数量调整 + 删除 + 总价） | Task 7 |
| CheckoutPage（地址选择 + 商品确认 + 下单） | Task 7 |
| OrderListPage（状态 Tab 筛选） | Task 8 |
| OrderDetailPage（付款/确认/取消/申请退款） | Task 8 |
| ProfilePage（地址管理 + 修改密码） | Task 8 |
| Admin DashboardPage | Task 9 |
| Admin ProductListPage（新建 + 上下架） | Task 9 |
| Admin InventoryPage（查询 + 初始化 + 补货） | Task 9 |
| Admin OrderListPage（发货） | Task 9 |
| Admin RefundListPage（通过/拒绝） | Task 9 |
| Vite proxy 解决跨域 | Task 0 |
| 401 自动跳转登录 | Task 1 |
| 订单状态 Tag 颜色映射 | Task 4 |
| 全量 TypeScript 类型 | Task 1 |
| Vitest 单元测试（stores） | Task 2 |
