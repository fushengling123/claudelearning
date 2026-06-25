# QA 全流程 · 子项目① 脚手架设计（qa-flow 插件）

- 日期：2026-06-12
- 范围：QA 全流程测试系统的**第一个子项目**——配置模板 + `new-business` + `new-req` 两个脚手架 skill
- 来源：飞书文档《AI 全流程测试》(`wiki/UYMtwqkrBiuM6lkM01ncMMCznef`)
- 分发形态：独立 skill 代码仓库，打包成 Claude Code **plugin**，经 marketplace 供其他团队安装

---

## 0. 背景与范围界定

飞书文档描述的是一整套 **QA 全流程编排系统**，由多个部件组成：

| 部件 | 类型 | 职责 | 所属子项目 |
|------|------|------|-----------|
| `config.yaml` / `qa-req.yaml` 模板 | 配置 | 业务级 / 需求级配置 | ① 本文档 |
| `new-business` | skill | 创建业务目录、向导填业务级配置 | ① 本文档 |
| `new-req` | skill | 创建需求目录、向导填需求级配置 | ① 本文档 |
| `qa-workflow` | skill（编排器） | 10 阶段编排（初始化→克隆→分析→CR→测试生成→执行→覆盖率→审查→汇总） | ② 后续 |
| `qa-reviewer` | agent | 只读交叉比对所有产物 → `QA_SUMMARY.md` | ④ 后续 |

整套系统**单个 spec 装不下**，已与用户确认**按子项目拆分**，每个子项目各自走 spec→plan→实现。

**本 spec 只覆盖子项目①（脚手架）。** 显式不在范围内：
- qa-workflow 编排器及其 10 个阶段；
- qa-reviewer agent 及产物交叉比对；
- `repos/`、`output/` 目录的实际填充（由 qa-workflow 负责，①只规划其位置）；
- 任何被测代码的 clone / 测试执行 / 覆盖率拉取。

### 拆分与后续顺序

① 脚手架（本文档）→ ② qa-workflow 编排骨架 + 产物契约 → ③ 各阶段接入已有 skill/框架（generate-test-cases / code-review / incremental-coverage / api_test / ui_test / test-platform）→ ④ qa-reviewer 汇总。①是地基，后面所有部件都依赖它产出的配置与目录约定。

---

## 1. 插件结构与工作区目录模型

### 1.1 关键技术约束：模板解析

文档原设想"skill 从 `${CLAUDE_PLUGIN_ROOT}/templates/config.yaml` 复制模板"。经 claude-code-guide 核实：

> `${CLAUDE_PLUGIN_ROOT}` 在 **skill 正文执行 bash 时不可靠**（已知 bug，GitHub Issue #9354）；只在 hooks / MCP 的 JSON 配置中可用。

**采用方案 A（base-dir 相对读取）**：skill 被调用时运行时会注入其 **Base directory**（实测：调用 lark-doc 时返回 `Base directory for this skill: /Users/.../lark-doc`）。因此把模板作为 skill 的 supporting files 放在 skill 自己目录下，skill 用注入的 base directory 定位并读取/复制模板——可靠且模板是真实可编辑的 YAML 文件，完全避开 `${CLAUDE_PLUGIN_ROOT}` bug。

> 已排除：方案 B（模板内联进 SKILL.md，模板大了臃肿、示例难维护）、方案 C（`${CLAUDE_PLUGIN_ROOT}`，当前有 bug）。

### 1.2 插件代码仓库结构

开发期根目录：`.claude/plugins/qa-flow/`（之后可整体抽成独立 repo）。

```
qa-flow/                              # 插件代码仓库
├── .claude-plugin/
│   ├── plugin.json                   # name/description/version（必需，置于 .claude-plugin/ 内）
│   └── marketplace.json              # 使本仓库自身可作为 marketplace 被 add
├── skills/
│   ├── new-business/
│   │   ├── SKILL.md
│   │   └── templates/
│   │       ├── config.blank.yaml          # 空白业务配置模板（带详细注释）
│   │       └── config.ecommerce.yaml      # 内置 ecommerce 现成示例
│   └── new-req/
│       ├── SKILL.md
│       └── templates/
│           └── qa-req.blank.yaml          # 空白需求配置模板
├── README.md                         # 安装/使用说明
# 后续子项目②③④再加：skills/qa-workflow/、agents/qa-reviewer.md
```

> 注意官方约束：除 `plugin.json` 外，`skills/`、`agents/` 等目录均放在插件根目录，**不得**置于 `.claude-plugin/` 内。

**`plugin.json` 必填**：`name`（kebab-case，作 skill 命名空间前缀）、`description`；`version` 可选。

**`marketplace.json`（`.claude-plugin/marketplace.json`）** 必填 `name`、`owner.name`、`plugins[]`；本仓库自带插件时 `source` 用相对路径 `"./"`。

**其他团队安装流程**：
```
/plugin marketplace add <你们的 git 仓库>
/plugin install qa-flow@<marketplace 名>
```

### 1.3 运行时工作区目录模型

用户在某个 QA 工作根（CWD）下运行 skill 时生成：

```
<用户 CWD>/                            # QA 工作根（用户自选）
├── .last_qa_context.yaml             # new-business 写 last_business；new-req 追加 last_req
└── <业务名>/                          # new-business 创建
    ├── config.yaml                   # 业务级配置（长期复用，多需求共享）
    └── <需求名>/                      # new-req 创建
        ├── qa-req.yaml               # 需求级配置（PRD/TRD/代码仓库/分支）
        ├── docs/                     # 放 PRD/TRD 文档（new-req 建空目录）
        ├── repos/                    # 【子项目②③】qa-workflow 克隆 SUT+自动化仓库
        └── output/                   # 【子项目②③】各阶段产物
```

**子项目①只创建上半部分**：业务目录 + `config.yaml`、需求目录 + `qa-req.yaml` + 空 `docs/`、`.last_qa_context.yaml`。`repos/` 与 `output/` 留给 qa-workflow。

---

## 2. 配置文件 Schema

### 2.1 业务级 `config.yaml`（new-business 生成，长期复用）

```yaml
# ═══════════════════════════════════════════
# QA 业务级配置（每个业务填一次，多需求共享）
# ═══════════════════════════════════════════
business:
  name: ""                 # 业务名（必填）
  department: ""           # 部门（可选）

autotest:                  # 自动化测试代码所在仓库（接口/E2E 框架）
  - name: "api_test"
    type: "backend"        # backend | front
    url: "git@..."
    branch: "develop"
    test_path: "testcases/<需求名>/"   # 用例落盘路径模式

environments:              # 测试环境（可多套）
  - env: "test-1"
    description: "测试环境"
    urls:
      - { name: "c_end", url: "http://localhost:5173/", description: "C端" }
      - { name: "admin", url: "http://localhost:5173/admin/dashboard", description: "后台" }

repos_registry:            # 被测代码仓库注册表（SUT）
  - name: "ecommerce"
    type: "backend"        # backend | front | proto
    url: "git@..."
    base_branch: "master"

databases:                 # 数据库映射（造数/校验用）
  - { db: "ecommerce_demo", description: "商品、订单" }

services:                  # 可选：长期存在的平台地址
  coverage_platform: "http://localhost:5174"   # test-platform，供增量覆盖率用

default_env: "test-1"
```

- 相对文档原版，新增**可选 `services` 块**，固化 test-platform 覆盖率平台等业务级、长期不变的地址，供后续 incremental-coverage（子项目③阶段7.5）直接读取，免去每次手填端口。`services` 全部字段可选，不填不报错。

### 2.2 需求级 `qa-req.yaml`（new-req 生成，每个提测需求一份）

```yaml
# ═══════════════════════════════════════════
# QA 需求级配置（每个提测需求填一次）
# ═══════════════════════════════════════════
req:
  name: ""                 # 需求名（必填，= 目录名）
  business: ""             # 所属业务（new-req 自动带入）
  description: ""          # 需求简述

delivery:                  # 提测内容
  prd: ""                  # PRD 路径或飞书链接
  trd: ""                  # TRD 路径或飞书链接
  repos:                   # 本需求涉及的被测仓库 + 提测分支
    - name: "ecommerce"    # 必须存在于 config.yaml 的 repos_registry
      branch: ""           # feature 分支
  env: ""                  # 用哪个环境（留空=取 business.default_env）
```

**关键联动**：`delivery.repos[].name` 必须能在父级 `config.yaml` 的 `repos_registry` 找到。这是 new-req 向导的一条校验，也是后续 qa-workflow 知道"克隆哪些仓库、用哪个分支"的依据。

---

## 3. 两个向导 skill 的行为流程

两者均为**逐项问答式向导**（已与用户确认的交互风格）。

### 3.1 `new-business`（触发 `/new-business` 或自然语言"创建新业务"）

1. **检查 CWD**：若已存在同名业务目录 → 询问覆盖还是改名，不静默覆盖。
2. **示例起步选择**：询问"基于内置 ecommerce 示例预填，还是空白起步？"
   - 选示例 → 从 base-dir 读 `templates/config.ecommerce.yaml` 作为每项默认值，逐项让用户确认/修改。
   - 选空白 → 从 `templates/config.blank.yaml` 起逐项问答。
3. **逐项问答**：`business.name`(必填) → `department` → `autotest` 仓库(可多个) → `environments`(至少 1 套及其 urls) → `repos_registry`(至少 1 个被测仓库) → `databases`(可选) → `services.coverage_platform`(可选) → `default_env`(从已填 env 中选)。
4. **生成**：把答案填进模板（**保留注释**），写到 `<CWD>/<business.name>/config.yaml`。
5. **缓存**：写 `.last_qa_context.yaml`（`last_business`）。
6. **引导**：提示下一步 `/new-req`。

### 3.2 `new-req`（触发 `/new-req` 或自然语言"创建需求"）

1. **定位业务**：读 `.last_qa_context.yaml` 的 `last_business`；无缓存或用户想换 → 列 CWD 下已有业务目录让选。
2. **读父配置**：解析该业务 `config.yaml`，取 `repos_registry / environments / default_env` 供后续选择。
3. **逐项问答**：`req.name`(必填) → `description` → `delivery.prd` → `delivery.trd` → `delivery.repos`(**从 repos_registry 多选**涉及仓库，逐个填 feature 分支) → `delivery.env`(从 environments 选，默认 default_env)。
4. **生成**：填 `templates/qa-req.blank.yaml`，写到 `<业务>/<req.name>/qa-req.yaml`，并建空 `docs/`。
5. **缓存 + 引导**：更新 `.last_qa_context.yaml`（`last_req`），提示下一步跑 qa-workflow（子项目②）。

### 3.3 校验深度

向导填配置时**只做格式/结构校验，不碰网络**（已与用户确认）：

- 非空校验（必填项）；
- 目录名合法性（业务名 / 需求名可作目录名）；
- `default_env` 必须在 `environments` 列表内；
- `delivery.repos[].name` 必须在父 `config.yaml` 的 `repos_registry` 内；
- URL / git 地址的**形态**校验（不做可达性探测）。

git 仓库可达、环境 URL 起没起、DB 能否连接等**可达性校验，留给 qa-workflow 阶段 0 的"部署验证"**。这样脚手架快、零外部依赖。

---

## 4. 错误处理与验收

### 4.1 错误与边界处理

| 情形 | 处理 |
|------|------|
| CWD 不可写 / 无权限 | 报错并停止 |
| 业务/需求目录已存在 | 询问"覆盖 or 改名"，不静默覆盖 |
| `.last_qa_context.yaml` 缺失或损坏 | 降级为"列出 CWD 下业务目录让用户选" |
| new-req 时父 `config.yaml` 不存在/解析失败 | 提示"先跑 `/new-business`"，停止 |
| `delivery.repos` 引用了 `repos_registry` 没有的仓库 | 校验拦截，打印可选仓库列表让重选 |
| 模板文件读不到（base-dir 解析失败） | 报错并提示"插件可能未正确安装"，停止 |

### 4.2 验收方式

skill 本质是给 LLM 的指令，没有传统单测，验收以下列三项为准：

1. **配置文件合法性（自动）**：`plugin.json` / `marketplace.json` 是合法 JSON；三份模板都是合法 YAML（`python -c "import yaml; yaml.safe_load(open(...))"`）。
2. **插件结构自检（自动）**：`.claude-plugin/plugin.json` 位置正确；`skills/*/SKILL.md` frontmatter 必填字段（`description`）齐全。
3. **端到端冒烟（手动走查）**：在临时 CWD 跑 `/new-business`（选 ecommerce 示例）→ `/new-req`，核对生成的目录树、`config.yaml`、`qa-req.yaml` 内容符合预期。ecommerce 示例正好充当此步 fixture。

### 4.3 ecommerce 示例 config 的真实取值

`templates/config.ecommerce.yaml` 用当前项目真实值填：

- `business.name`：电商演示系统（部门按实际填）。
- `autotest`：**仅含 `api_test`（type: backend）**。`ui_test`（前端 E2E）**不纳入内置示例**（已与用户确认）；schema 仍保留 `type: front` 供其他团队使用。
- `repos_registry`：`ecommerce`(backend, base_branch `master`)、`ecommerce-web`(front, base_branch `master`)，url 用 gitee 地址（如 `git@gitee.com:xiaoxiaoshuai/ecommerce.git`）。
- `environments`：`test-1`，urls 含 `c_end http://localhost:5173/`、`admin http://localhost:5173/admin/dashboard`。
- `databases`：`ecommerce_demo`、`test_platform`。
- `services.coverage_platform`：`http://localhost:5174`。
- `default_env`：`test-1`。

---

## 5. 交付物清单（子项目①）

- `.claude/plugins/qa-flow/.claude-plugin/plugin.json`
- `.claude/plugins/qa-flow/.claude-plugin/marketplace.json`
- `.claude/plugins/qa-flow/skills/new-business/SKILL.md`
- `.claude/plugins/qa-flow/skills/new-business/templates/config.blank.yaml`
- `.claude/plugins/qa-flow/skills/new-business/templates/config.ecommerce.yaml`
- `.claude/plugins/qa-flow/skills/new-req/SKILL.md`
- `.claude/plugins/qa-flow/skills/new-req/templates/qa-req.blank.yaml`
- `.claude/plugins/qa-flow/README.md`
