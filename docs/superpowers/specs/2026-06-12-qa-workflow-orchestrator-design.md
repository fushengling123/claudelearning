# QA 全流程 · 子项目② qa-workflow 编排骨架 + 产物契约设计

- 日期：2026-06-12
- 范围：QA 全流程系统**第二个子项目**——`qa-workflow` 编排器骨架、10 阶段状态机、产物契约（JSON Schema）
- 依赖：子项目①脚手架（`config.yaml` / `qa-req.yaml` / 工作区），同属 `qa-flow` 插件
- 来源：飞书文档《AI 全流程测试》10 阶段设计

---

## 0. 范围界定

### ②/③ 边界（已与用户确认）

- **② 做**：编排 skill + 10 阶段状态机 + 恢复机制 + 产物契约 + validator；阶段 **0/1/2 真实实现**（初始化/克隆自动化仓库/准备被测代码）。
- **② 不做（留给③）**：阶段 **3-9 只产出契约合规的占位产物**（`status:"stub"`），不真实调用 `generate-test-cases` / `code-review` / `incremental-coverage` / `backend-test-runner` / `qa-reviewer` 等。
- ③ 后续逐阶段把 stub 换成 real，**契约与状态机不变**——这是②留给③的稳定接口。

整套系统单 spec 装不下，已拆分：①脚手架 → **②编排骨架（本文档）** → ③各阶段真实接入 → ④qa-reviewer 汇总。

显式不在范围内：真实测试执行、真实代码审查、真实覆盖率拉取、Bug 自动提交、qa-reviewer/backend-test-runner agent 的实现。

---

## 1. 架构与编排骨架

### 1.1 插件新增结构（加入①的 `qa-flow` 插件）

```
qa-flow/skills/qa-workflow/
├── SKILL.md                      # 编排器指令：状态机、阶段顺序、恢复、进度、各阶段行为
├── contracts/                    # 产物契约：每个 JSON 产物一个 schema
│   ├── workflow_state.schema.json
│   ├── deployment_info.schema.json
│   ├── retrieved_knowledge.schema.json
│   ├── requirement_analysis.schema.json
│   ├── test_cases.schema.json
│   ├── cr_context.schema.json
│   ├── api_changes.schema.json
│   ├── test_data_from_db.schema.json
│   ├── test_plan.schema.json
│   ├── backend_test_result.schema.json
│   ├── frontend_e2e_playbook.schema.json
│   └── coverage_matrix.schema.json
└── scripts/
    └── validate_artifacts.py     # 按 schema 校验 output/ 下产物
```

> Markdown/二进制产物（`CR_REPORT.md`、`QA_SUMMARY.md`、`WORKFLOW_REPORT.md`、`TEST_CASES.xmind`）不走 JSON Schema，只做"存在且非空"检查。

### 1.2 运行时工作区（在①基础上，②创建 `repos/` 与 `output/`）

```
<业务>/<需求>/
├── qa-req.yaml            # ① 产出
├── docs/                  # ① 产出
├── repos/                 # ② 阶段1/2 克隆 SUT + 自动化仓库到 <name>/
│   ├── ecommerce/         # SUT（阶段2 checkout feature 分支）
│   └── api_test/          # 自动化仓库（阶段1 拉新分支 <git_user>-<需求>）
├── output/                # ② 创建，所有产物落这
│   ├── .workflow_state.json
│   ├── deployment_info.json … coverage_matrix.json
│   ├── CR_REPORT.md / QA_SUMMARY.md / WORKFLOW_REPORT.md
└── .qa-knowledge/         # 阶段9 知识沉淀（阶段0 回读）
```

### 1.3 编排状态机与恢复

- `qa-workflow` skill（触发 `/qa-workflow [可选需求名]`）启动时：定位当前需求目录（读 `.last_qa_context.yaml` 的 `last_req`，或让用户选）→ 读/建 `output/.workflow_state.json`。
- **状态文件** `.workflow_state.json` 记录每阶段 `status`（`pending/running/done/failed/skipped`）、产物列表、时间戳、`current_phase`。
- **恢复逻辑**：从第一个非 `done` 阶段继续；已 `done` 的跳过。天然支持飞书文档的"分 4 轮"——用户反复调用 `/qa-workflow` 即逐步推进，每轮跑几个阶段后可停。
- 每阶段完成后：先跑 `validate_artifacts.py` 校验本阶段产物 → 通过才标 `done` 并写状态文件。

---

## 2. 产物契约

### 2.1 统一信封

每个 JSON 产物带标准头，便于状态机/报告/qa-reviewer 统一处理，并让 validator 统一校验：

```json
{
  "phase": 5,
  "generated_at": "2026-06-12T09:00:00+08:00",
  "status": "real",
  "req": "demo-req",
  "payload": { }
}
```

- `status`：`real | stub`。② 里 3-9 阶段产出 `stub`；占位产物明确标记自己是假的，下游报告/qa-reviewer 据此提示"该阶段尚未真实实现"。③ 把 stub 换 real 时只改 `payload` + `status`。
- `validate_artifacts.py` 校验信封（4 个头字段类型）+ 各产物 payload。

### 2.2 各产物 payload 必填字段（全 12 个）

| 产物 | 阶段 | payload 必填字段 |
|------|------|------|
| `workflow_state.json`（无信封，独立结构） | — | `req`、`business`、`current_phase`、`phases[]`(id/name/status/artifacts/finished_at) |
| `deployment_info.json` | 0 | `env`、`checks[]`(name/target/result: pass\|fail\|skip)、`repos_resolved[]`(name/url/branch/base_branch) |
| `retrieved_knowledge.json` | 0 | `items[]`(source/summary)（可空数组） |
| `requirement_analysis.json` | 3 | `summary`、`features[]`(name/description) |
| `test_cases.json` | 3 | `func_cases[]`、`api_cases[]`（每条 id/title/priority）、`xmind_path` |
| `cr_context.json` | 4 | `repos[]`(name/base/head)、`findings[]`(file/severity/desc)、`changed_apis[]` |
| `api_changes.json` | 5 | `apis[]`(method/path/change_type: added\|modified\|removed) |
| `test_data_from_db.json` | 5 | `datasets[]`(name/db/refs) |
| `test_plan.json` | 5 | `cases[]`(id/api/method/priority)、`data_refs[]`、`coverage_target` |
| `backend_test_result.json` | 6 | `total`、`passed`、`failed`、`cases[]`(id/status/duration_ms/error?) |
| `frontend_e2e_playbook.json` | 6 | `scenarios[]`(name/steps[]) |
| `coverage_matrix.json` | 7 | `diff_coverage`、`rows[]`(api/case/covered) |

> Markdown 产物（`CR_REPORT.md` 阶段4、`QA_SUMMARY.md` 阶段8、`WORKFLOW_REPORT.md` 阶段9、`TEST_CASES.xmind` 阶段3）只查存在且非空。

### 2.3 跨阶段消费图（契约的核心价值）

```
0 deployment_info ──────→ 8,9
0 retrieved_knowledge ──→ 3,8
3 requirement_analysis ─→ 5,8
3 test_cases ──────────→ 5,7,8
4 cr_context ──────────→ 5,8
5 api_changes ─────────→ 6,8
5 test_data_from_db ───→ 6
5 test_plan ───────────→ 6,7,8
6 backend_test_result ─→ 7,8,9
6 frontend_e2e_playbook → 7
7 coverage_matrix ─────→ 8,9
8 QA_SUMMARY.md ───────→ 9
9 WORKFLOW_REPORT.md ── 最终
```

### 2.4 validator 行为

`validate_artifacts.py`：
- 输入：`output/` 目录 +（可选）阶段号；
- 对每个**存在**的 JSON 产物，按 `contracts/<name>.schema.json` 校验信封 + payload；Markdown 产物只查存在且非空；
- 实现：**优先用 Python `jsonschema` 库**（标准 JSON Schema 校验）；环境无该库时**降级**为内置"必填键 + 类型"轻校验（与①`validate_plugin.py` 同风格），不阻断；
- 任一不合规 → 退出码 1 + 打印 `产物:缺失字段`；编排器据此阻止该阶段标 `done`。

---

## 3. 阶段行为、进度、失败策略

### 3.1 真实阶段（0/1/2）

- **阶段 0 初始化**：读 `qa-req.yaml` + 父 `config.yaml` 合并为有效上下文 → 结构校验 → **部署验证**（对选定 env 每个 URL 短超时探测、DB 可连性探测，逐项 pass/fail/skip 记入 `deployment_info.json`，**非阻断**告警）→ 读 `.qa-knowledge/` 生成 `retrieved_knowledge.json`（无则空）→ 解析待操作仓库清单写入 `deployment_info.repos_resolved`。
- **阶段 1 克隆自动化仓库**：`git_user` 取自 `git config user.name`（空则回退 `"qa"`）；对 `config.autotest` 每个仓库 clone 到 `repos/<name>/`、fetch、**从 base 强制新建分支 `<git_user>-<需求>`**（已存在则重建，不复用旧分支）。真实 git。
- **阶段 2 准备被测代码**：对 `qa-req.delivery.repos` 每个 SUT clone 到 `repos/<name>/`、fetch、checkout 提测 feature 分支；`type:proto` 的优先处理。真实 git。

### 3.2 占位阶段（3-9）

每阶段写出**契约合规、`status:"stub"`** 的产物（payload 必填字段填最小合法值），使流水线端到端跑通、报告可拼装。示例：阶段 6 写 `backend_test_result.json`（`total:0,passed:0,failed:0,cases:[]`，stub）。阶段 8/9 即便上游是 stub，也照样拼出 `QA_SUMMARY.md`（7 章骨架，来源见飞书文档 qa-reviewer 7 章格式）与 `WORKFLOW_REPORT.md`（从状态文件 + 各产物拼装）。阶段 9 另在 `.qa-knowledge/` 写一条知识条目。

### 3.3 进度展示

工作流启动与每阶段结束后，按状态文件打印 10 行进度块：

```
QA 流程 — <需求名>
[0] ✅ 初始化              [5] ⬜ 接口分析+测试生成
[1] ✅ 克隆自动化仓库       [6] ⬜ 后端测试执行
[2] ⏳ 准备被测代码…        [7] ⬜ 前端E2E+覆盖率
[3] ⬜ 需求分析+用例设计     [8] ⬜ 结果审查
[4] ⬜ 代码审查            [9] ⬜ 汇总报告
```

状态图标：`✅ done` / `⏳ running` / `⬜ pending` / `⚠️ skipped(降级)` / `❌ failed`。

### 3.4 每阶段失败策略

| 阶段 | 策略 | 理由 |
|------|------|------|
| 0 初始化 | **阻断**（部署验证子步非阻断告警） | 配置非法无法继续；env 没起只告警 |
| 1 克隆自动化 / 2 备被测 | **阻断** | 仓库没就绪后面没法做 |
| 3 需求分析 / 4 代码审查 | **非阻断** | 文档明确"失败不阻断"，缺产物降级继续 |
| 5 接口分析+测试生成 | **阻断** | `test_plan` 是下游核心输入 |
| 6 后端执行 / 7 前端+覆盖率 | **非阻断** | 测试"失败"是结果不是流程错；区分"阶段执行失败"与"用例失败" |
| 8 结果审查 / 9 汇总 | **强制（阻断）** | 文档标"强制"，必须产出 SUMMARY/REPORT |

> 非阻断阶段失败 → 标 `skipped` 并在产物里记降级原因，继续；阻断阶段失败 → 停止，打印原因，状态文件保留以便修复后续跑。

---

## 4. 错误处理与验收

### 4.1 错误与边界

| 情形 | 处理 |
|------|------|
| 定位不到需求（无 `last_req` 缓存） | 列已有需求目录让选；一个都没有 → 提示先 `/new-req`，停止 |
| `.workflow_state.json` 损坏 | 备份为 `.bak` 并从阶段 0 重建，告知用户 |
| 某阶段 validator 不合规 | 标 `failed`；阻断阶段→停止并打印缺失字段；非阻断阶段→标 `skipped` 降级继续 |
| 阶段 1/2 git clone/checkout 失败 | 阻断，打印 git 错误并停止 |
| `git config user.name` 为空 | 回退 `git_user="qa"`，告警 |
| 重跑 | 已 `done` 阶段跳过，从首个非 done 续跑（幂等） |

### 4.2 验收方式

1. **Schema 合法（自动）**：所有 `contracts/*.schema.json` 是合法 JSON（有 `jsonschema` 时再校 meta-schema）。
2. **validator 自测（自动）**：给 `validate_artifacts.py` 喂 fixture——一份合规产物（通过）+ 一份缺字段/错类型产物（失败并指出字段），断言行为正确。
3. **端到端骨架跑通（自动+走查）**：临时工作区用**本地 git 仓库做 SUT/autotest fixture**（`git init` 小仓 + `file://` clone，免网络），跑 `/qa-workflow` 走完 10 阶段；断言：状态文件全 `done`/`skipped`、`output/` 下所有产物存在且契约合规、`WORKFLOW_REPORT.md` 生成、3-9 产物 `status:"stub"`。
4. **恢复自测（自动）**：把状态文件停在阶段 N，重跑，断言从 N+1 续跑、不重做已 done 阶段。

### 4.3 与①、③的衔接

② 不改①的任何产物（只新增 `qa-workflow` skill + contracts + validator）；③ 后续逐阶段把 stub 换 real，契约与状态机不变。

---

## 5. 交付物清单（子项目②）

- `qa-flow/skills/qa-workflow/SKILL.md`
- `qa-flow/skills/qa-workflow/contracts/`：12 个 `*.schema.json`
- `qa-flow/skills/qa-workflow/scripts/validate_artifacts.py`
- 更新 `qa-flow/README.md`：加入 qa-workflow 用法与 10 阶段说明

（路径相对 `.claude/plugins/`。）
