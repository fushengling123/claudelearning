# QA 全流程自动化 Skill 设计文档

## 概述

基于 AI 驱动的 QA 全流程测试自动化系统，将需求分析、用例设计、代码审查、测试生成、测试执行、结果审查到知识沉淀的完整测试流程封装为 4 个可复用的 Claude Code Skill。

**适用场景：** 团队协同 QA 测试，支持后端接口测试 + 前端 E2E 测试 + 覆盖率分析。

**参考系统：** ecommerce（Spring Boot 电商后端）+ ecommerce-web（Vue 前端）+ api_test（pytest 自动化框架）

---

## 整体架构

```
.claude/skills/qa-fullflow/
├── new-business.md          # Skill: 创建 QA 业务
├── new-req.md               # Skill: 创建需求
├── qa-workflow.md           # Skill: QA 全流程执行
├── qa-reviewer.md           # Skill: 结果审查
└── templates/
    ├── config.yaml          # 业务级配置模板
    └── qa.config.yaml       # 需求级配置模板
```

### 工作流关系

```
new-business → new-req → qa-workflow → qa-reviewer
 (一次性初始化)  (每次需求)  (9阶段执行)   (强制审查)
```

### 上下文传递

通过 `.last_qa_context.yaml` 缓存当前上下文，skill 之间自动衔接：

```yaml
last_business: ecommerce
last_req: coupon-feature
last_git_branch: fushengling-coupon-feature
```

### 产出物目录结构

```
qa-business/<business>/<req>/
├── config.yaml              # 业务配置（new-business 产出）
├── qa.config.yaml           # 需求配置（new-req 产出）
├── output/                  # qa-workflow + qa-reviewer 产出
│   ├── deployment_info.json
│   ├── retrieved_knowledge.json
│   ├── requirement_analysis.json
│   ├── test_cases.json
│   ├── TEST_CASES.xmind
│   ├── CR_REPORT.md
│   ├── cr_context.json
│   ├── api_changes.json
│   ├── test_data_from_db.json
│   ├── test_plan.json
│   ├── backend_test_result.json
│   ├── frontend_e2e_playbook.json
│   ├── WORKFLOW_REPORT.md
│   ├── QA_SUMMARY.md
│   └── .qa-knowledge/
└── repos/                   # 被测代码克隆目录
```

---

## Skill 1: new-business

**触发方式：** `/new-business`

**描述：** 创建 QA 业务目录，初始化业务级配置（一次性操作，长期复用）。

### 执行流程

| 步骤 | 动作 | 关键点 |
|------|------|--------|
| ① | 询问业务名称 | 如 `ecommerce`，在 CWD 下创建 `qa-business/<name>/` 目录 |
| ② | 复制模板 | 从 `templates/config.yaml` → `qa-business/<name>/config.yaml` |
| ③ | 引导填写 | 部门名称 → 自动化仓库 URL → 被测代码仓库 → 测试环境 URL → 默认环境 → 数据库 |
| ④ | 写入配置 | 将用户回答填入 `config.yaml` 对应字段 |
| ⑤ | 缓存上下文 | 写入 `.last_qa_context.yaml`（`last_business`），提示下一步用 `/new-req` |

### 配置结构（config.yaml）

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

---

## Skill 2: new-req

**触发方式：** `/new-req`

**前置条件：** 已运行 `/new-business`，存在 `.last_qa_context.yaml`

**描述：** 在业务目录下创建需求子目录，引导用户填写提测内容。

### 执行流程

| 步骤 | 动作 | 关键点 |
|------|------|--------|
| ① | 读取上下文 | 从 `.last_qa_context.yaml` 获取 `last_business` |
| ② | 创建目录 | `qa-business/<business>/<req>/` + `output/` |
| ③ | 复制模板 | `templates/qa.config.yaml` → 需求目录 |
| ④ | 引导填写 | PRD 文档（路径/URL）→ TRD 文档 → 涉及仓库及分支 → 数据库变更 |
| ⑤ | 写入配置 | 将提测信息写入 `qa.config.yaml` |
| ⑥ | 更新缓存 | `.last_qa_context.yaml` 增加 `last_req`、`last_git_branch` |

### 需求配置结构（qa.config.yaml）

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

---

## Skill 3: qa-workflow

**触发方式：** `/qa-workflow`

**前置条件：** 已运行 `/new-req`，`qa.config.yaml` 就绪

**描述：** 分 4 轮执行 9 个阶段，覆盖从初始化到报告生成的完整 QA 流程。

### 进度展示

```
│   QA 流程 - <req_name>
│ [1/4] ✅ 初始化 + 部署验证
│ [2/4] ⏳ 代码准备 + 需求分析 + 用例设计...
│ [3/4] ⬜ 代码审查 + 测试生成 + 执行
│ [4/4] ⬜ 覆盖矩阵 + 结果汇总
```

### 第 1 轮：初始化（阶段 0~2）

#### 阶段 0：初始化
- 插件定位 → 多仓库元数据扫描 → 配置合并校验 → 部署验证 → 知识库加载
- **产物：** `deployment_info.json`, `retrieved_knowledge.json`
- **容错：** 部署验证失败时提示用户检查环境

#### 阶段 1：克隆自动化仓库（条件：涉及服务端代码变更）
- 从 master 拉全新分支 `<git_user>-<req_name>`（强制不复用旧分支）
- **产物：** api_test 仓库就绪

#### 阶段 2：准备被测代码（条件：涉及前端代码变更）
- clone/fetch/checkout 到 `repos/<name>/`
- Proto 仓库优先处理，提取 gRPC 变更
- **产物：** 被测代码就绪

### 第 2 轮：需求分析 + 用例设计（阶段 3）

#### 阶段 3：需求分析 + 用例设计
- 调用 `/tc-gen`（PRD/TRD 驱动），失败不阻断
- **产物：** `requirement_analysis.json`, `test_cases.json`, `TEST_CASES.xmind`

### 第 3 轮：代码审查 + 测试生成 + 执行（阶段 4~7）

#### 阶段 4：代码审查
- 调用 `/code-review`，审查所有 repos 的 feature→base diff
- **产物：** `CR_REPORT.md`, `cr_context.json`

#### 阶段 5：接口分析 + 测试生成
- 5.0 用例自检 → 5.1 接口分析 → 5.2 目录匹配 → 5.3 智能造数（从数据库提取） → 5.4 代码生成 → 5.5 k6 压测脚本 → 5.6 覆盖度检查
- **产物：** `api_changes.json`, `test_data_from_db.json`, `test_plan.json`

#### 阶段 6：后端测试执行
- backend-test-runner → 执行真实性验证 → 集成链路验证 → 前端 E2E Playbook 生成
- 使用 pytest + Allure，按 marker 筛选（smoke/regression）
- **产物：** `backend_test_result.json`, `frontend_e2e_playbook.json`

#### 阶段 7：前端 E2E + 覆盖率
- 7.0 E2E 执行 → 7.5 增量覆盖率（JaCoCo/Istanbul） → 覆盖矩阵展示 + 引导
- **产物：** 覆盖矩阵表

### 第 4 轮：汇总（阶段 8~9）

#### 阶段 8：结果审查
- 调用 `/qa-reviewer`（强制），交叉比对所有产物
- **产物：** `QA_SUMMARY.md`

#### 阶段 9：汇总报告
- 生成 WORKFLOW_REPORT + 知识沉淀 + Bug 提交（确认后）
- **产物：** `WORKFLOW_REPORT.md`, `.qa-knowledge/`

---

## Skill 4: qa-reviewer

**触发方式：** `/qa-reviewer`（或由 qa-workflow 阶段 8 自动调用）

**定位：** 只读不执行。阅读所有 Agent 产物 → 交叉比对 → 生成结构化测试总结。

**描述：** 交叉比对 qa-workflow 所有阶段产物，识别测试盲区、质量问题、结果一致性，生成结构化 QA 报告。

### 执行流程（4 阶段）

#### 阶段 1：收集产物
- 读取 `output/` 下所有文件
- 关键文件：`CR_REPORT.md`、`cr_context.json`、`test_cases.json`、`test_plan.json`、`backend_test_result.json`、`frontend_test_result.json`、`WORKFLOW_REPORT.md`

#### 阶段 2：交叉分析
- **覆盖度分析：** cr_context 变更接口 vs test_plan 覆盖接口 → 找出测试盲区
- **质量分析：** CR 风险问题 vs 测试失败用例 → 找出 CR 发现但测试未覆盖的场景
- **结果一致性：** test_cases 预期 vs test_result 实际 → 区分用例问题 or 代码缺陷
- **CR 追踪：** CR 每个问题 → 是否有对应测试覆盖 → 附录 B 表格

#### 阶段 3：生成文档
- 写入 `QA_SUMMARY.md`，强制 7 章 + 附录格式，不得省略

#### 阶段 4：展示摘要
- 输出关键数据：变更范围、覆盖率、通过率、盲区、专项审查结果

### QA_SUMMARY.md 强制格式

```
一、需求变更概述          ← 来自 CR_REPORT + cr_context
二、测试覆盖情况          ← 来自 test_cases + test_plan
三、测试执行结果          ← 来自 backend/frontend_test_result
四、专项审查              ← 状态机 + 多库 + 灰度 + Proto
五、测试注意点            ← 给后续需求最有价值的内容（3~8 条）
六、已知风险与遗留问题    ← 缺陷 / 待确认 / 测试债 / 环境依赖
七、关联需求参考          ← 哪些场景可复用本文档

附录 A：覆盖矩阵（接口 × 用例）
附录 B：CR 问题追踪表（问题 → 测试覆盖 → 状态）
```

---

## 被调用的外部 Skill

qa-workflow 在执行过程中调用以下已有 skill：

| 阶段 | 调用的 Skill | 说明 |
|------|-------------|------|
| 阶段 3 | `/tc-gen` | 从 PRD/TRD 生成测试用例 XMind |
| 阶段 4 | `/code-review` | 审查 feature→base diff |
| 阶段 8 | `/qa-reviewer` | 强制交叉比对审查 |

---

## 错误处理策略

| 阶段 | 失败策略 | 说明 |
|------|---------|------|
| 阶段 0（部署验证） | 阻断 | 环境不可用则无法继续 |
| 阶段 1-2（代码准备）| 阻断 | 代码拉取失败则无法继续 |
| 阶段 3（用例设计）| 不阻断 | tc-gen 失败不影响后续 |
| 阶段 4（代码审查）| 不阻断 | 审查失败记录在报告中 |
| 阶段 5（测试生成）| 不阻断 | 部分生成失败不阻塞 |
| 阶段 6-7（测试执行）| 不阻断 | 超时/环境问题记录为风险 |
| 阶段 8-9（审查报告）| 强制 | 无论前面成败都要执行 |
