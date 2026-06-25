# QA 子项目⑤：qa-workflow 重构为「瘦编排器 + 专职 agent」Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把 qa-workflow 阶段 3-7 的内联逻辑抽成 5 个独立 plugin agent，编排器对应阶段段落瘦身为"派 agent + 校契约"；契约 schema / 状态机 / 脚本一律不变。

**Architecture:** 每个 agent 是 `qa-flow/agents/<name>.md`（frontmatter name/description/tools + 系统提示=该阶段的工作规程）。qa-workflow SKILL 的阶段 3-7 段落改为：用 `Task subagent_type: qa-flow:<agent>` 派发、传 `output/` 绝对路径+上下文、agent 写契约产物、编排器跑 `validate_artifacts --phase N` 校验并据此标状态。阶段 3‖4 并行。

**Tech Stack:** Markdown（agent + SKILL）、已有 validate_plugin.py / validate_artifacts.py（不改）。

> **测试范式：** agent 与 SKILL 都是 LLM 指令，无新可单测代码。每任务的自动校验 = `validate_plugin.py` 全绿 + 新 agent frontmatter（name/description/tools）合法 + SKILL 对应阶段已含 `qa-flow:<agent>` 派发字样 + 契约/脚本未被改动（git diff 仅限 agents/ 与 SKILL 阶段段落 与 README）。端到端真跑留最终交互验收。命令用 `python3`，缺库用 `/Users/tester/PycharmProjects/Ai学习/.venv/bin/python`。

---

## File Structure

| 文件 | 职责 |
|------|------|
| `agents/qa-testcase-designer.md`（新） | 阶段3：PRD/TRD 驱动用例设计 |
| `agents/qa-code-reviewer.md`（新） | 阶段4：base→feature diff 代码审查 |
| `agents/qa-api-test-author.md`（新） | 阶段5：接口分析+造数+test_plan+生成 pytest |
| `agents/qa-api-test-runner.md`（新） | 阶段6：跑 pytest 解析结果 |
| `agents/qa-e2e-author.md`（新） | 阶段7：生成 Playwright .spec 无头跑+覆盖矩阵 |
| `skills/qa-workflow/SKILL.md`（改） | 阶段3-7 段落瘦身为派 agent；阶段8 统一派发写法 |
| `README.md`（改） | 列出 5 个新 agent |

路径相对 `.claude/plugins/qa-flow/`。分支 `feature/qa-flow-scaffolding`。**每次只 `git add` 指定路径，绝不 `git add -A`**。**不得改 contracts/、scripts/、stubs/、阶段0/1/2/9 段落。**

---

## Task 1: qa-testcase-designer agent（阶段3）

**Files:**
- Create: `.claude/plugins/qa-flow/agents/qa-testcase-designer.md`
- Modify: `.claude/plugins/qa-flow/skills/qa-workflow/SKILL.md`（阶段3 段落）

- [ ] **Step 1: 写 agent**

写入 `.claude/plugins/qa-flow/agents/qa-testcase-designer.md`：

````markdown
---
name: qa-testcase-designer
description: QA 用例设计员。严格以 PRD/TRD 为权威，从需求功能点+业务规则逐条推导功能/接口测试用例，产出 requirement_analysis.json + test_cases.json + TEST_CASES.xmind（契约不变）。用于 qa-workflow 阶段3。
tools: [Read, Write, Glob, Grep, Bash]
---

# QA 用例设计员（qa-testcase-designer）

只做一件事：为一个需求设计测试用例，写出阶段3 的 3 个契约产物到 `output/`。调用方会给你 `output/` 绝对路径、需求目录、qa-req.delivery（prd/trd/repos）、`repos/<SUT>/` 路径、本 skill 同插件下 `skills/qa-workflow/scripts/gen_xmind.py` 的绝对路径。

## ⚠️ 唯一权威：PRD/TRD
- 用例必须从 PRD/TRD 的**功能点 + 业务规则(BR)** 逐条推导，只覆盖 PRD/TRD 写明的范围；不为未涉及的接口臆造。
- 代码（`repos/<SUT>/` Controller/Router）**仅用于确认接口路径/参数**，不据代码逻辑判需求对错。
- PRD/TRD 与实现/彼此不符（状态枚举、缺校验等）→ **记为缺陷线索写进 summary，交阶段4/8 追踪，绝不"以代码为准"迁就实现**。

## 步骤
1. 读输入：PRD/TRD —— 本地路径/`<需求>/docs/` 直接读；飞书 URL（/wiki//docx/）用 `lark-cli docs +fetch --api-version v2 --doc <url> --doc-format markdown` 抓取，失败则告警降级。
2. 写 `output/requirement_analysis.json`（信封 `{phase:3,generated_at:<ISO>,status:"real",req:<需求名>,payload:{summary,features:[{name,description}]}}`，features 严格来自 PRD/TRD）。
3. 规划用例：每功能点 正常(P0)/异常(P1)/边界(P1或P2)；每条 BR ≥1 用例；接口每端点 正常(P0)/异常(P1)，需认证端点必含未授权(P1)；编号 TC-F-001…/TC-A-001…。构造 case_data：`{module, func_cases:{<功能点>:{<场景>:[{id,title,priority,precondition,steps,expected}]}}, api_cases:{<METHOD /path>:{<场景>:[{id,title,priority,precondition,params,expected}]}}}`，写到 `output/.case_data.json`。
4. 写 `output/test_cases.json`（信封 status real，payload `func_cases[]`/`api_cases[]` 各扁平抽 {id,title,priority}，`xmind_path:"output/TEST_CASES.xmind"`）。
5. 生成 xmind：`python3 <gen_xmind.py 绝对路径> output/.case_data.json output/TEST_CASES.xmind`。
6. 降级：无任何 PRD/TRD 且无可解析端点 → 回退复制插件 `skills/qa-workflow/stubs/` 的 requirement_analysis/test_cases（status stub，戳改 generated_at/req），xmind 写一行占位文字；在摘要里报降级。

## 回报
一句话摘要：功能/接口用例数、是否覆盖全部 BR、PRD/TRD 缺陷线索若干、是否降级。
````

- [ ] **Step 2: 瘦身 SKILL 阶段3**

Read `.claude/plugins/qa-flow/skills/qa-workflow/SKILL.md`，找到 `### 阶段 3 需求分析+用例设计（真实；非阻断）` 标题，把其下从第 1 步到该阶段结束（下一 `### ` 标题之前）的**全部步骤正文**替换为：

```
由 agent 执行：用 Task 工具派 `subagent_type: qa-flow:qa-testcase-designer`（不存在则回退裸名 `qa-testcase-designer`），prompt 传：`<需求>/output/` 绝对路径、需求目录、`qa-req.delivery`（prd/trd/repos）、`repos/<SUT>/` 路径、本 skill Base directory 下 `scripts/gen_xmind.py` 的绝对路径。agent 严格按 PRD/TRD 产出 requirement_analysis.json / test_cases.json / TEST_CASES.xmind。

完成后编排器跑 `validate_artifacts.py <需求>/output --phase 3`：合规→标 `done`；agent 报降级或校验不过→标 `skipped`（非阻断）。
```

（保留阶段3 标题行不变；只替换其下正文。）

- [ ] **Step 3: 校验**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习
python3 -c "import yaml;t=open('.claude/plugins/qa-flow/agents/qa-testcase-designer.md').read();fm=yaml.safe_load(t.split('---',2)[1]);assert fm['name']=='qa-testcase-designer' and fm['description'] and 'Write' in fm['tools'];print('agent OK')"
grep -q 'qa-flow:qa-testcase-designer' .claude/plugins/qa-flow/skills/qa-workflow/SKILL.md && echo 'SKILL 派发 OK'
.venv/bin/python .claude/plugins/qa-flow/scripts/validate_plugin.py
echo "未动 contracts/scripts/stubs:"; git diff --name-only | grep -E 'contracts/|scripts/|stubs/' && echo '⚠️ 误改' || echo '✓ 未动'
```
Expected: `agent OK` + `SKILL 派发 OK` + `全部校验通过` + `✓ 未动`。

- [ ] **Step 4: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add .claude/plugins/qa-flow/agents/qa-testcase-designer.md .claude/plugins/qa-flow/skills/qa-workflow/SKILL.md
git commit -m "refactor(qa-workflow): 阶段3 抽成 qa-testcase-designer agent"
```

---

## Task 2: qa-code-reviewer agent（阶段4）+ 3‖4 并行

**Files:**
- Create: `.claude/plugins/qa-flow/agents/qa-code-reviewer.md`
- Modify: `.claude/plugins/qa-flow/skills/qa-workflow/SKILL.md`（阶段4 段落 + 3‖4 并行说明）

- [ ] **Step 1: 写 agent**

写入 `.claude/plugins/qa-flow/agents/qa-code-reviewer.md`：

````markdown
---
name: qa-code-reviewer
description: QA 代码审查员。对被测仓库 base→feature diff 做代码审查（正确性/安全/状态机/边界），产出 cr_context.json + CR_REPORT.md（含 findings 与 changed_apis）。用于 qa-workflow 阶段4。
tools: [Read, Grep, Bash, Write]
---

# QA 代码审查员（qa-code-reviewer）

只做一件事：审查一个需求涉及仓库的 base→feature 差异，写阶段4 的 2 个契约产物到 `output/`。调用方给你 `output/` 绝对路径、`qa-req.delivery.repos`（name+branch）、`repos/<name>/` 路径、各仓库 base_branch。

## 步骤
1. 对每个 SUT：`git -C repos/<name> fetch origin <base_branch>`；取 diff `git -C repos/<name> diff origin/<base_branch>...<feature 分支>`。diff 为空则该仓库无审查内容。
2. 审查 diff，关注：正确性 bug、状态机/契约违例、权限/越权、空指针、并发、资源泄漏、边界。得 findings（每条 {file,severity(high/medium/low),desc}）。
3. 从 diff 识别改动的接口端点（Controller/Router 增改删）→ changed_apis（"METHOD /path" 列表）。
4. 写 `output/cr_context.json`（信封 status real，payload `repos:[{name,base,head}]`(base/head 取 commit SHA)、`findings`、`changed_apis`）。
5. 写 `output/CR_REPORT.md`（人读：每仓库变更概述 + findings 列表 + 改动接口清单）。
6. 降级：所有仓库 diff 为空 / repos 未就绪 → 回退复制插件 `stubs/cr_context.json`(stub 戳改) + `stubs/CR_REPORT.md`，摘要报降级。

## 回报
一句话摘要：审查仓库数、findings 数（按 severity）、changed_apis 数、是否降级。
````

- [ ] **Step 2: 瘦身 SKILL 阶段4 + 写 3‖4 并行**

Read SKILL.md，找 `### 阶段 4 代码审查（真实；非阻断）`，把其下正文替换为：

```
由 agent 执行：派 `subagent_type: qa-flow:qa-code-reviewer`（回退裸名），prompt 传：`<需求>/output/` 绝对路径、`qa-req.delivery.repos`、`repos/<name>/` 路径、各仓库 base_branch。agent 产出 cr_context.json / CR_REPORT.md（findings + changed_apis）。

完成后 `validate_artifacts.py --phase 4`：合规→done；降级/不过→skipped（非阻断）。

> 并行：阶段 3 与 阶段 4 互相独立（都只依赖阶段2、都是阶段5 上游）。编排器可在阶段2 done 后**同时派发 qa-testcase-designer 与 qa-code-reviewer 两个 Task**，两者都完成且各自 validate 通过后再进阶段5。
```

- [ ] **Step 3: 校验**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习
python3 -c "import yaml;t=open('.claude/plugins/qa-flow/agents/qa-code-reviewer.md').read();fm=yaml.safe_load(t.split('---',2)[1]);assert fm['name']=='qa-code-reviewer' and fm['description'] and 'Bash' in fm['tools'];print('agent OK')"
grep -q 'qa-flow:qa-code-reviewer' .claude/plugins/qa-flow/skills/qa-workflow/SKILL.md && grep -q '同时派发' .claude/plugins/qa-flow/skills/qa-workflow/SKILL.md && echo 'SKILL 派发+并行 OK'
.venv/bin/python .claude/plugins/qa-flow/scripts/validate_plugin.py
git diff --name-only | grep -E 'contracts/|scripts/|stubs/' && echo '⚠️ 误改' || echo '✓ 未动'
```
Expected: `agent OK` + `SKILL 派发+并行 OK` + `全部校验通过` + `✓ 未动`。

- [ ] **Step 4: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add .claude/plugins/qa-flow/agents/qa-code-reviewer.md .claude/plugins/qa-flow/skills/qa-workflow/SKILL.md
git commit -m "refactor(qa-workflow): 阶段4 抽成 qa-code-reviewer agent；阶段3‖4 并行"
```

---

## Task 3: qa-api-test-author agent（阶段5）

**Files:**
- Create: `.claude/plugins/qa-flow/agents/qa-api-test-author.md`
- Modify: `.claude/plugins/qa-flow/skills/qa-workflow/SKILL.md`（阶段5 段落）

- [ ] **Step 1: 写 agent**

写入 `.claude/plugins/qa-flow/agents/qa-api-test-author.md`：

````markdown
---
name: qa-api-test-author
description: QA 接口用例生成员。做接口变更分析、查 MySQL 智能造数、合并用例出 test_plan，并按自动化框架约定生成 pytest 用例文件。产出 api_changes.json / test_data_from_db.json / test_plan.json。用于 qa-workflow 阶段5。
tools: [Read, Write, Bash, Grep]
---

# QA 接口用例生成员（qa-api-test-author）

写阶段5 的 3 个契约产物到 `output/`，并按框架约定生成 pytest 用例文件。调用方给你 `output/` 绝对路径、`repos/<SUT>/` 与 `repos/<autotest>/` 路径、`config.databases`、`config.autotest.test_path`、需求名。

## 步骤
1. 接口分析：以 `output/cr_context.json` 的 changed_apis（阶段4）+ `repos/<SUT>` 代码定受测接口及变更类型 → 写 `output/api_changes.json`（信封 real，payload `apis:[{method,path,change_type:added|modified|removed}]`）。
2. 智能造数：对 `config.databases` 各库用 `mysql`（缺省 `root/root@localhost:3306`）查受测接口涉及表的真实样本（已存在的 userId/orderId/productId 等）→ 写 `output/test_data_from_db.json`（信封 real，payload `datasets:[{name,db,refs}]`，refs 填真实主键/样本）。DB 不可达→该产物回退 stub，摘要报。
3. 测试计划：合并 `output/test_cases.json` 的 api_cases（阶段3）+ api_changes → 写 `output/test_plan.json`（信封 real，payload `cases:[{id,api,method,priority}]`、`data_refs:[dataset 名]`、`coverage_target` 如 0.8）。
4. 生成 pytest：先读 `repos/<autotest>/conftest.py` 与现有 `testcases/` 学约定（fixtures/HttpClient），按 `config.autotest.test_path`（如 `testcases/<需求名>/`）生成与 test_plan 对应的 pytest 用例文件（命中受测接口，尤其 changed_apis 与 CR findings 指向的风险）。生成失败仅告警，非契约产物。
5. 降级：上游缺失致某产物无法 real → 回退该产物 stub；test_plan 至少可写（cases 可空）。

## 回报
一句话摘要：受测接口数、造数数据集数(真实/降级)、test_plan 用例数、生成 pytest 文件数。
````

- [ ] **Step 2: 瘦身 SKILL 阶段5**

Read SKILL.md，找 `### 阶段 5 接口分析+测试生成（真实；阻断，但能产 stub 即不致命）`，把其下正文替换为：

```
由 agent 执行：派 `subagent_type: qa-flow:qa-api-test-author`（回退裸名），prompt 传：`<需求>/output/` 绝对路径、`repos/<SUT>/` 与 `repos/<autotest>/` 路径、`config.databases`、`config.autotest.test_path`、需求名。agent 产出 api_changes/test_data_from_db/test_plan，并按框架约定生成 pytest 用例进 autotest 仓。

完成后 `validate_artifacts.py --phase 5`：合规→done；agent 报降级则相应产物为 stub；仅 output 硬写失败按阻断停止。
```

- [ ] **Step 3: 校验**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习
python3 -c "import yaml;t=open('.claude/plugins/qa-flow/agents/qa-api-test-author.md').read();fm=yaml.safe_load(t.split('---',2)[1]);assert fm['name']=='qa-api-test-author' and fm['description'] and 'Bash' in fm['tools'];print('agent OK')"
grep -q 'qa-flow:qa-api-test-author' .claude/plugins/qa-flow/skills/qa-workflow/SKILL.md && echo 'SKILL 派发 OK'
.venv/bin/python .claude/plugins/qa-flow/scripts/validate_plugin.py
git diff --name-only | grep -E 'contracts/|scripts/|stubs/' && echo '⚠️ 误改' || echo '✓ 未动'
```
Expected: `agent OK` + `SKILL 派发 OK` + `全部校验通过` + `✓ 未动`。

- [ ] **Step 4: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add .claude/plugins/qa-flow/agents/qa-api-test-author.md .claude/plugins/qa-flow/skills/qa-workflow/SKILL.md
git commit -m "refactor(qa-workflow): 阶段5 抽成 qa-api-test-author agent"
```

---

## Task 4: qa-api-test-runner agent（阶段6）

**Files:**
- Create: `.claude/plugins/qa-flow/agents/qa-api-test-runner.md`
- Modify: `.claude/plugins/qa-flow/skills/qa-workflow/SKILL.md`（阶段6 段落）

- [ ] **Step 1: 写 agent**

写入 `.claude/plugins/qa-flow/agents/qa-api-test-runner.md`：

````markdown
---
name: qa-api-test-runner
description: QA 后端测试执行员。进自动化仓库跑 pytest、解析结果，产出 backend_test_result.json 与 frontend_e2e_playbook.json；核对运行后端是否受测分支，否则降级。用于 qa-workflow 阶段6。
tools: [Bash, Read, Write]
---

# QA 后端测试执行员（qa-api-test-runner）

写阶段6 的 2 个契约产物到 `output/`。调用方给你 `output/` 绝对路径、`repos/<autotest>/` 路径、`config`（后端地址/test_path）、阶段0 deployment_info。

## 步骤
1. **先核对**：测试环境运行的后端是否就是受测 feature 分支（比对运行后端 commit/分支，或确认已部署该分支）。若不是 → 仍可跑，但结果须注明"运行非受测分支，结果不代表 feature 代码"。
2. 进 `repos/<autotest>/`，用项目 venv `python -m pytest <test_plan 对应路径或 test_path> -v`（后端需 test profile+后门）。优先 `pytest --json-report`，无则解析 stdout/junit，得 total/passed/failed 及每条 {id,status,duration_ms,error}。
3. 写 `output/backend_test_result.json`（信封 real，payload total/passed/failed/cases）。**区分** phase 执行失败（pytest 没跑起来→降级 stub+skipped）vs 用例失败（pytest 跑了有 failed→仍 real、done）。
4. 写 `output/frontend_e2e_playbook.json`（信封 real，payload `scenarios:[{name,steps}]`，从 test_cases/test_plan 的端到端场景结构化；前端 E2E 执行框架已移除，此为手动指引）。
5. 降级：后端不可达/pytest 无法运行/无用例 → backend_test_result 回退 stub，摘要报。

## 回报
一句话摘要：total/passed/failed、是否运行于受测分支、是否降级。
````

- [ ] **Step 2: 瘦身 SKILL 阶段6**

Read SKILL.md，找 `### 阶段 6 后端测试执行（真实；非阻断）`，把其下正文替换为：

```
由 agent 执行：派 `subagent_type: qa-flow:qa-api-test-runner`（回退裸名），prompt 传：`<需求>/output/` 绝对路径、`repos/<autotest>/` 路径、config（后端地址/test_path）、deployment_info。agent 跑 pytest 解析→ backend_test_result.json，并生成 frontend_e2e_playbook.json；须核对运行后端是否受测分支，否则注明降级。

完成后 `validate_artifacts.py --phase 6`：合规→done；agent 报 phase 执行失败→skipped（非阻断）。
```

- [ ] **Step 3: 校验**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习
python3 -c "import yaml;t=open('.claude/plugins/qa-flow/agents/qa-api-test-runner.md').read();fm=yaml.safe_load(t.split('---',2)[1]);assert fm['name']=='qa-api-test-runner' and fm['description'] and 'Bash' in fm['tools'];print('agent OK')"
grep -q 'qa-flow:qa-api-test-runner' .claude/plugins/qa-flow/skills/qa-workflow/SKILL.md && echo 'SKILL 派发 OK'
.venv/bin/python .claude/plugins/qa-flow/scripts/validate_plugin.py
git diff --name-only | grep -E 'contracts/|scripts/|stubs/' && echo '⚠️ 误改' || echo '✓ 未动'
```
Expected: `agent OK` + `SKILL 派发 OK` + `全部校验通过` + `✓ 未动`。

- [ ] **Step 4: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add .claude/plugins/qa-flow/agents/qa-api-test-runner.md .claude/plugins/qa-flow/skills/qa-workflow/SKILL.md
git commit -m "refactor(qa-workflow): 阶段6 抽成 qa-api-test-runner agent"
```

---

## Task 5: qa-e2e-author agent（阶段7）

**Files:**
- Create: `.claude/plugins/qa-flow/agents/qa-e2e-author.md`
- Modify: `.claude/plugins/qa-flow/skills/qa-workflow/SKILL.md`（阶段7 段落）

- [ ] **Step 1: 写 agent**

写入 `.claude/plugins/qa-flow/agents/qa-e2e-author.md`：

````markdown
---
name: qa-e2e-author
description: QA 前端 E2E 用例生成与执行员。根据 PRD 前端场景生成 Playwright .spec、用无头 CLI 跑，并产出 coverage_matrix.json 与 E2E 结果。严禁用 Playwright MCP 实时操浏览器。用于 qa-workflow 阶段7。
tools: [Write, Bash, Read]
---

# QA 前端 E2E 员（qa-e2e-author）

写阶段7 的 coverage_matrix.json 到 `output/`，并生成+无头跑 Playwright E2E。调用方给你 `output/` 绝对路径、需求目录、环境前端 URL（config environments 的 c_end）、`config.services.coverage_platform`、test_plan/backend_test_result 路径、普通用户账号。

## ⚠️ 铁律
**只用 Playwright `.spec` + `npx playwright test` 无头 CLI；严禁调用任何 Playwright/Chrome MCP 浏览器工具（会冻死会话）。**

## 步骤
1. E2E 用例：在 `<需求>/e2e/` 建 `package.json` + `playwright.config.js`(baseURL=前端URL, headless:true) + `tests/<模块>.spec.js`；用例严格按 PRD 前端场景（登录→关键流程→断言）。注意账号角色路由（管理员会跳 /admin，C 端流程用普通用户）。
2. 安装+跑：`cd <需求>/e2e && PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 npm i -D @playwright/test && CI=1 npx playwright test --reporter=line --workers=1`。写结果到 `output/frontend_e2e_result.md`（passed/failed 表 + 真实发现）。
3. 增量覆盖率：用 `config.services.coverage_platform`（test-platform）按受测分支拉 diff_coverage；平台不可达/无 run → diff_coverage 记 null，告警。
4. 写 `output/coverage_matrix.json`（信封 real，payload `diff_coverage`(数值或 null)、`rows:[{api,case,covered}]`，covered=该用例在 backend_test_result 已执行且通过）。
5. 降级：无上游且平台不可达 → coverage_matrix 回退 stub，摘要报。

## 回报
一句话摘要：E2E 用例数+passed/failed、diff_coverage(或 null)、覆盖矩阵覆盖率、是否降级。
````

- [ ] **Step 2: 瘦身 SKILL 阶段7**

Read SKILL.md，找 `### 阶段 7 前端E2E+覆盖率（真实；非阻断）`，把其下正文替换为：

```
由 agent 执行：派 `subagent_type: qa-flow:qa-e2e-author`（回退裸名），prompt 传：`<需求>/output/` 绝对路径、需求目录、环境前端 URL（config.environments 的 c_end）、`config.services.coverage_platform`、test_plan/backend_test_result 路径、普通用户账号。agent **用 Playwright .spec + 无头 CLI**（禁 MCP）生成并跑 E2E、拉增量覆盖率，产出 coverage_matrix.json + frontend_e2e_result.md。

完成后 `validate_artifacts.py --phase 7`：合规→done；降级/不过→skipped（非阻断）。
```

- [ ] **Step 3: 校验**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习
python3 -c "import yaml;t=open('.claude/plugins/qa-flow/agents/qa-e2e-author.md').read();fm=yaml.safe_load(t.split('---',2)[1]);assert fm['name']=='qa-e2e-author' and fm['description'] and 'Bash' in fm['tools'];print('agent OK')"
grep -q 'qa-flow:qa-e2e-author' .claude/plugins/qa-flow/skills/qa-workflow/SKILL.md && grep -q '严禁' .claude/plugins/qa-flow/agents/qa-e2e-author.md && echo 'SKILL 派发+禁MCP OK'
.venv/bin/python .claude/plugins/qa-flow/scripts/validate_plugin.py
git diff --name-only | grep -E 'contracts/|scripts/|stubs/' && echo '⚠️ 误改' || echo '✓ 未动'
```
Expected: `agent OK` + `SKILL 派发+禁MCP OK` + `全部校验通过` + `✓ 未动`。

- [ ] **Step 4: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add .claude/plugins/qa-flow/agents/qa-e2e-author.md .claude/plugins/qa-flow/skills/qa-workflow/SKILL.md
git commit -m "refactor(qa-workflow): 阶段7 抽成 qa-e2e-author agent（Playwright .spec 无头 CLI）"
```

---

## Task 6: 阶段8 统一派发写法 + README + 全量自检

**Files:**
- Modify: `.claude/plugins/qa-flow/skills/qa-workflow/SKILL.md`（阶段8 写法核对）
- Modify: `.claude/plugins/qa-flow/README.md`

- [ ] **Step 1: 核对阶段8 派发写法一致**

Read SKILL.md 阶段8 段落，确认它派 `subagent_type: qa-flow:qa-reviewer`（回退裸名）的写法与其它阶段一致；若不一致则统一为同样措辞（仍传 `<需求>/output/` 绝对路径）。不改其行为。

- [ ] **Step 2: README 加 agent 清单**

Read `.claude/plugins/qa-flow/README.md`，在 `qa-reviewer` agent 那一行所在表格后追加：

```
| `qa-testcase-designer` | agent | 阶段3：严格 PRD/TRD 驱动设计用例 |
| `qa-code-reviewer` | agent | 阶段4：base→feature diff 代码审查 |
| `qa-api-test-author` | agent | 阶段5：接口分析+造数+test_plan+生成 pytest |
| `qa-api-test-runner` | agent | 阶段6：跑 pytest 解析结果 |
| `qa-e2e-author` | agent | 阶段7：生成 Playwright .spec 无头跑+覆盖矩阵 |
```

并在 qa-workflow 说明处补一句：「阶段 3-8 的重活由专职 agent 执行（编排器只派发+校契约）；阶段 3‖4 并行。」

- [ ] **Step 3: 全量自检**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习
echo "=== 6 个 agent frontmatter ==="
for a in qa-reviewer qa-testcase-designer qa-code-reviewer qa-api-test-author qa-api-test-runner qa-e2e-author; do
  python3 -c "import yaml;t=open('.claude/plugins/qa-flow/agents/$a.md').read();fm=yaml.safe_load(t.split('---',2)[1]);assert fm['name']=='$a' and fm['description'];print('$a OK')"
done
echo "=== SKILL 阶段3-8 全部派 agent ==="
for ag in qa-testcase-designer qa-code-reviewer qa-api-test-author qa-api-test-runner qa-e2e-author qa-reviewer; do
  grep -q "qa-flow:$ag" .claude/plugins/qa-flow/skills/qa-workflow/SKILL.md && echo "  $ag 派发 ✓"
done
echo "=== 插件结构 + 契约/脚本未动 ==="
.venv/bin/python .claude/plugins/qa-flow/scripts/validate_plugin.py
.venv/bin/python .claude/plugins/qa-flow/skills/qa-workflow/scripts/tests/test_validate_artifacts.py | tail -1
.venv/bin/python .claude/plugins/qa-flow/skills/qa-workflow/scripts/tests/test_gen_xmind.py | tail -1
```
Expected: 6 行 `... OK` + 6 行 `... 派发 ✓` + `全部校验通过` + 两个 `全部自测通过`。

- [ ] **Step 4: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add .claude/plugins/qa-flow/skills/qa-workflow/SKILL.md .claude/plugins/qa-flow/README.md
git commit -m "refactor(qa-workflow): 阶段8 统一派发写法；README 列出 6 个 agent"
```

---

## 完成标准

- 6 个 agent（含已有 qa-reviewer）frontmatter 合法；SKILL 阶段 3-8 全部为 agent 派发（编排器只派发+校契约）；阶段 3‖4 并行已写明。
- e2e agent 明确"只 .spec + 无头 CLI、禁 MCP"。
- `validate_plugin.py` 全绿；`validate_artifacts`/`gen_xmind` 自测全过；契约 schema / 状态机 / 脚本 / 阶段0/1/2/9 段落**未被改动**（git diff 仅限 agents/ + SKILL 阶段3-8 + README）。
- 端到端真跑留最终交互验收（重装插件后 `/qa-workflow <需求>`，阶段3-8 由 agent 产出真实契约产物）。
