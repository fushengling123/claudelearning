---
name: new-business
description: 创建 QA 业务目录，初始化业务级配置（一次性操作，长期复用）
argument-hint: 无参数
---

# /new-business — 创建 QA 业务

初始化 QA 业务目录和配置，为单个业务线建立测试基础设施。每个业务只需执行一次。

## 用法

```
/new-business
```

## 前置条件

无。这是整个 QA 流程的起点。

## 执行流程

### 第 1 步：询问业务名称

向用户提问：

> 请输入业务名称（英文小写，如 ecommerce、payment）：

用户输入后，创建目录 `qa-business/<name>/`。

### 第 2 步：复制配置模板

从 `.claude/skills/qa-fullflow/templates/config.yaml` 复制到 `qa-business/<name>/config.yaml`。

### 第 3 步：引导填写配置（一次一个问题）

按顺序询问以下信息，每次只问一个问题，给出当前配置中的默认值供参考：

| 序号 | 问题 | 对应字段 |
|------|------|---------|
| 1 | 部门名称？ | `business.department` |
| 2 | 自动化测试代码仓库 URL？（默认：`https://github.com/fushengling123/claudelearning/tree/master/api_test`） | `autotest[0].url` |
| 3 | 自动化测试分支？（默认：`develop`） | `autotest[0].branch` |
| 4 | 后端被测仓库 URL？（默认：`https://github.com/fushengling123/ecommerce.git`） | `repos_registry[0].url` |
| 5 | 前端被测仓库 URL？（默认：`https://github.com/fushengling123/ecommerce-web.git`） | `repos_registry[1].url` |
| 6 | C 端页面 URL？（默认：`http://localhost:5173/`） | `environments[0].urls[0].url` |
| 7 | 管理后台 URL？（默认：`http://localhost:5173/admin/dashboard`） | `environments[0].urls[1].url` |
| 8 | 默认测试环境？（默认：`test-1`） | `default_env` |
| 9 | 数据库名？（默认：`ecommerce_demo`） | `databases[0].db` |

每个回答写入 `config.yaml` 对应位置。

### 第 4 步：写入上下文缓存

在 CWD 下创建/更新 `.last_qa_context.yaml`：

```yaml
last_business: <name>
last_req: null
last_git_branch: null
```

### 第 5 步：输出摘要

```
✅ QA 业务 "<name>" 创建完成

📁 目录：qa-business/<name>/
📄 配置：qa-business/<name>/config.yaml

下一步：运行 /new-req 创建需求
```

## 配置参考：电商系统

以本项目 ecommerce 为例，config.yaml 的结构：

```yaml
business:
  name: "ecommerce"
  department: "平台技术部"

autotest:
  - name: "api_test"
    type: "backend"
    url: "https://github.com/fushengling123/claudelearning/tree/master/api_test"
    branch: "develop"
    test_path: "api_test/testcases/<需求名>/"

environments:
  - env: "test-1"
    urls:
      - name: "c_end"
        url: "http://localhost:5173/"
        description: "C端用户页面"
      - name: "admin"
        url: "http://localhost:5173/admin/dashboard"
        description: "管理后台"
    description: "测试环境"

repos_registry:
  - name: "ecommerce"
    type: "backend"
    url: "https://github.com/fushengling123/ecommerce.git"
    base_branch: "master"
  - name: "ecommerce-web"
    type: "front"
    url: "https://github.com/fushengling123/ecommerce-web.git"
    base_branch: "master"

databases:
  - db: "ecommerce_demo"
    description: "商品、订单、用户"

default_env: "test-1"
```

### repos_registry 说明

`repos_registry` 是被测代码仓库注册表，每个服务一条：
- `name`：仓库简称，用于克隆时的本地目录名
- `type`：`backend`（后端/Spring Boot）、`front`（前端/Vue）、`proto`（Proto 定义）
- `url`：Git 仓库地址（支持 HTTPS/SSH）
- `base_branch`：基准分支，用于 feature→base diff 和代码审查
