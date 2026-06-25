# 电商演示系统 设计文档（Spec）

**日期：** 2026-05-23  
**目标：** 构建一个可本地部署的电商演示系统，配套完整的 PRD + TRD 飞书文档，用于模拟企业项目流程，为测试用例设计 Skill 提供真实素材。

---

## 一、项目范围

### 最终产物
1. **6 份 PRD 文档**（本地 Markdown + 飞书文档，按模块拆分）
2. **6 份 TRD 文档**（本地 Markdown + 飞书文档，按模块拆分，含完整 API 定义 + DDL）
3. **Java Spring Boot 电商项目**（按 TRD 实现，可本地一键启动）

### 不在范围内
- 前端页面（纯 REST API 后端）
- 优惠券/折扣模块
- 微服务拆分（单体架构）
- 生产环境部署
- 测试用例设计 Skill（用户自行实现）

---

## 二、业务模块

| 编号 | 模块 | 核心功能 | 测试价值 |
|------|------|---------|---------|
| 01 | 👤 用户体系 | 注册/登录、JWT 认证、收货地址管理 | 认证鉴权边界、token 失效场景 |
| 02 | 📦 商品管理 | 分类管理、商品 CRUD、上下架状态 | 状态校验、非法操作拦截 |
| 03 | 🏪 库存管理 | Redis 预扣 + MySQL 落库、变更流水 | 并发超卖防护、库存回滚 |
| 04 | 🛒 购物车 | Redis Hash 存储、增删改查、清空 | 数据一致性、边界数量 |
| 05 | 📋 订单流程 | 下单/付款/发货/完成、状态机、价格快照 | 状态转换合法性、非法路径 |
| 06 | 💸 退款流程 | 申请/审核/完成、库存回滚 | 逆向流程完整性 |

---

## 三、技术栈

| 技术 | 版本 | 用途 |
|------|------|------|
| Java | 17 | 主语言 |
| Spring Boot | 3.x | 应用框架 |
| MyBatis-Plus | 3.5.x | ORM |
| MySQL | 8.0 | 主数据库 |
| Redis | 7.x | 购物车 + 库存预扣 + JWT 黑名单 |
| Maven | 3.8+ | 构建工具 |
| springdoc-openapi | 2.x | Swagger 3 API 文档 |
| Spring Security | 6.x | 认证框架（JWT 无状态） |

---

## 四、数据库设计概览（20 张表）

### 用户体系（2 张表）
- `user`：用户 ID、用户名、密码 hash、手机号、状态、创建时间
- `user_address`：地址 ID、用户 ID、收货人、手机、省市区、详细地址、是否默认

### 商品管理（3 张表）
- `category`：分类 ID、名称、父分类 ID（支持二级）、排序、状态
- `product`：商品 ID、分类 ID、名称、描述、价格、状态（上架/下架/删除）
- `product_image`：图片 ID、商品 ID、图片 URL、类型（主图/详情图）、排序

### 库存管理（2 张表）
- `inventory`：库存 ID、商品 ID、总库存、可用库存、冻结库存
- `inventory_log`：流水 ID、商品 ID、变更类型、变更数量、关联单据号、操作时间

### 购物车（纯 Redis）
- Redis Hash：`cart:{userId}` → `{productId: quantity}`
- 无 MySQL 表，不持久化

### 订单流程（3 张表）
- `order`：订单 ID、用户 ID、总金额、状态、收货地址快照（JSON）、创建时间
- `order_item`：明细 ID、订单 ID、商品 ID、商品名快照、价格快照、数量
- `order_status_log`：日志 ID、订单 ID、原状态、新状态、操作人、操作时间、备注

### 退款流程（2 张表）
- `refund`：退款单 ID、订单 ID、用户 ID、退款金额、状态、申请原因、处理时间
- `refund_item`：明细 ID、退款单 ID、商品 ID、退款数量

### 订单状态机

```
[待付款] --超时自动取消--> [已取消]
[待付款] --用户付款------> [已付款]
[已付款] --商家发货------> [已发货]
[已发货] --用户确认------> [已完成]
[已付款] --申请退款------> [退款中]
[退款中] --退款完成------> [已退款]
```

---

## 五、Java 项目结构

```
com.demo.ecommerce/
├── common/
│   ├── result/          # Result<T>、统一错误码枚举
│   ├── exception/       # GlobalExceptionHandler、BusinessException
│   └── util/            # JwtUtil、RedisUtil、PageUtil
├── config/              # RedisConfig、MyBatisConfig、SecurityConfig、SwaggerConfig
└── module/
    ├── user/            # controller / service / mapper / entity / dto / vo
    ├── product/
    ├── inventory/
    ├── cart/            # 无 mapper，纯 Redis service
    ├── order/
    └── refund/
```

### 关键技术决策

| 问题 | 决策 | 原因 |
|------|------|------|
| 认证 | JWT 无状态，Redis 存黑名单 | 退出登录可即时失效 |
| 库存扣减 | Redis decrement 预扣 + 同步落库（不引入 MQ，降低本地部署复杂度） | 模拟超卖防护场景 |
| 价格快照 | 下单时将商品价格写入 order_item | 防止商品改价污染历史订单 |
| 统一响应 | `{"code":0,"msg":"success","data":{}}` | 便于接口测试统一断言 |
| API 文档 | Swagger 3（springdoc-openapi） | TRD 可直接引用接口定义 |

### 本地启动

```bash
# 前置条件：MySQL 8.0、Redis 7.x 已启动
mysql -u root -p < init.sql   # 初始化数据库
mvn spring-boot:run            # 启动应用

# 访问地址
http://localhost:8080/swagger-ui.html   # API 文档
```

---

## 六、文档策略（PRD + TRD）

### 文档结构

```
docs/
├── prd/
│   ├── PRD-01-用户体系.md
│   ├── PRD-02-商品管理.md
│   ├── PRD-03-库存管理.md
│   ├── PRD-04-购物车.md
│   ├── PRD-05-订单流程.md
│   └── PRD-06-退款流程.md
└── trd/
    ├── TRD-01-用户体系.md
    ├── TRD-02-商品管理.md
    ├── TRD-03-库存管理.md
    ├── TRD-04-购物车.md
    ├── TRD-05-订单流程.md
    └── TRD-06-退款流程.md
```

### 每份 PRD 文档结构
1. 模块背景与目标
2. 用户角色
3. 功能需求（用例描述）
4. 业务规则（边界条件）
5. 异常场景清单

### 每份 TRD 文档结构
1. 模块技术概述
2. 数据库表设计（完整 DDL）
3. Redis 数据结构（如有）
4. API 接口列表（Method + Path + 请求/响应 JSON）
5. 关键流程说明
6. 错误码清单

### 飞书同步策略
- 本地 Markdown 为主，飞书文档通过 lark-doc skill 同步创建
- 每份本地 MD 文件头部记录对应的飞书文档 URL
- 修改流程：先改本地 MD → 再更新飞书文档

---

## 七、实施顺序

```
阶段 1：按模块逐个撰写 PRD（本地 MD + 飞书）  [6 个文档]
阶段 2：按模块逐个撰写 TRD（本地 MD + 飞书）  [6 个文档]
阶段 3：初始化 Spring Boot 项目骨架 + Maven 配置
阶段 4：按模块实现 Java 代码（严格按 TRD）
阶段 5：编写 init.sql + 本地部署验证
```

---

## 八、验收标准

- [ ] 12 份文档（6 PRD + 6 TRD）均已写入飞书，且有本地 MD 副本
- [ ] `mvn spring-boot:run` 可正常启动，无报错
- [ ] Swagger 页面可访问，所有接口有完整文档
- [ ] 订单状态机 6 个状态均有对应 API
- [ ] 库存扣减在并发场景下不出现负库存
- [ ] 退款完成后库存正确回滚
