---
name: new-req
description: 创建 QA 需求目录，引导填写提测内容（PRD/TRD/代码/分支）
argument-hint: 无参数
---

# /new-req — 创建 QA 需求

在业务目录下创建需求子目录，引导用户填写提测内容。核心功能是收集 PRD、TRD、代码仓库和分支信息。

## 用法

```
/new-req
```

## 前置条件

已运行 `/new-business`，存在 `.last_qa_context.yaml`。

## 执行流程

### 第 1 步：读取上下文

从 `.last_qa_context.yaml` 获取当前业务名：

```yaml
last_business: ecommerce
```

如果文件不存在或 `last_business` 为空，提示用户先运行 `/new-business`。

### 第 2 步：询问需求名称

向用户提问：

> 请输入需求名称（英文小写，如 coupon-feature、order-refund）：

用户输入后，创建目录结构：

```
qa-business/<business>/<req>/
└── output/               # 测试产物输出目录
```

### 第 3 步：复制需求配置模板

从 `.claude/skills/qa-fullflow/templates/qa.config.yaml` 复制到 `qa-business/<business>/<req>/qa.config.yaml`。

### 第 4 步：引导填写提测内容（一次一个问题）

按顺序询问，每次只问一个问题：

| 序号 | 问题 | 对应字段 | 说明 |
|------|------|---------|------|
| 1 | PRD 文档路径或 URL？ | `req.prd` | 支持本地文件 (.md/.docx) 或飞书/语雀 URL |
| 2 | TRD 文档路径或 URL？ | `req.trd` | 同上 |
| 3 | 涉及哪些后端代码仓库及分支？（格式：`仓库名:分支名`） | `req.repos` | 从 config.yaml 的 repos_registry 中列出可用仓库供选择 |
| 4 | 涉及哪些前端代码仓库及分支？ | `req.repos` | 同上 |
| 5 | 是否有数据库变更脚本？如有，提供路径。 | `req.db_changes` | 如 `sql/migration/V2.sql` |
| 6 | 是否涉及 gRPC/Proto 变更？ | `req.has_grpc_changes` | 是/否 |
| 7 | 是否涉及状态机变更（新增状态/流转规则）？ | `req.has_state_machine_changes` | 是/否 |
| 8 | 是否需要前端 E2E 测试？ | `req.need_e2e` | 是/否 |
| 9 | 是否需要增量覆盖率检查？ | `req.need_coverage` | 是/否 |

### 第 5 步：更新上下文缓存

更新 `.last_qa_context.yaml`：

```yaml
last_business: ecommerce
last_req: coupon-feature
last_git_branch: <git_user>-coupon-feature
```

其中 `<git_user>` 从 `git config user.name` 获取。

### 第 6 步：输出摘要

```
✅ QA 需求 "<req>" 创建完成

📁 目录：qa-business/<business>/<req>/
📄 配置：qa-business/<business>/<req>/qa.config.yaml
📋 提测仓库：ecommerce (feature/coupon), ecommerce-web (feature/coupon-ui)

下一步：运行 /qa-workflow 启动 QA 全流程
```

## 需求配置示例

以 ecommerce 优惠券功能为例：

```yaml
req:
  name: "coupon-feature"
  prd: "docs/prd/coupon.md"
  trd: "docs/trd/coupon.md"
  repos:
    - name: "ecommerce"
      type: "backend"
      branch: "feature/coupon"
      has_changes: true
    - name: "ecommerce-web"
      type: "front"
      branch: "feature/coupon-ui"
      has_changes: true
  db_changes: "sql/migration/V2_coupon.sql"
  has_grpc_changes: false
  has_state_machine_changes: false
  need_e2e: true
  need_coverage: true
```

### 字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| `req.name` | string | 需求名称，用作目录名 |
| `req.prd` | string | PRD 路径或 URL，支持 .md/.docx/飞书/语雀 |
| `req.trd` | string | TRD 路径或 URL |
| `req.repos[].name` | string | 仓库名，对应 repos_registry 中的 name |
| `req.repos[].branch` | string | 特性分支名，用于 checkout 和 diff |
| `req.repos[].has_changes` | bool | 该仓库本次需求是否有代码变更 |
| `req.db_changes` | string | 数据库变更 SQL 路径，无则留空 |
| `req.has_grpc_changes` | bool | 是否有 Proto 文件变更 |
| `req.has_state_machine_changes` | bool | 是否新增/修改状态机 |
| `req.need_e2e` | bool | 是否需要前端 E2E |
| `req.need_coverage` | bool | 是否需要增量覆盖率 |
