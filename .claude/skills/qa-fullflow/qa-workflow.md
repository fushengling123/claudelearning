---
name: qa-workflow
description: QA 全流程执行 — 分4轮9阶段，覆盖初始化→需求分析→用例设计→代码审查→测试生成→执行→覆盖率→审查→报告
argument-hint: 无参数
---

# /qa-workflow — QA 全流程执行

从初始化到报告生成的完整 QA 测试流水线。分 4 轮调用 agent，覆盖 9 个阶段。

## 用法

```
/qa-workflow
```

## 前置条件

已运行 `/new-req`，`qa-business/<business>/<req>/qa.config.yaml` 就绪。

## 整体进度展示

执行过程中始终维护进度条：

```
╔══════════════════════════════════════════════════════════════╗
║   QA 流程 - <req_name>                                      ║
║ [1/4] ✅ 初始化 + 部署验证                                    ║
║ [2/4] ⏳ 代码准备 + 需求分析 + 用例设计...                     ║
║ [3/4] ⬜ 代码审查 + 测试生成 + 执行                            ║
║ [4/4] ⬜ 覆盖矩阵 + 结果汇总                                   ║
╚══════════════════════════════════════════════════════════════╝
```

每轮完成后更新进度条，已完成的标记 ✅，进行中的标记 ⏳，未开始的标记 ⬜。

---

## 前置读取

在开始执行前，读取以下配置：

1. `.last_qa_context.yaml` — 获取 `last_business`、`last_req`
2. `qa-business/<business>/config.yaml` — 业务配置（环境/仓库/数据库）
3. `qa-business/<business>/<req>/qa.config.yaml` — 需求配置（PRD/TRD/分支）

从 `config.yaml` 中提取：
- `repos_registry`：被测仓库列表
- `autotest`：自动化测试仓库信息
- `environments`：测试环境 URL 列表
- `databases`：数据库连接信息
- `default_env`：默认环境

从 `qa.config.yaml` 中提取：
- `req.repos`：本次涉及修改的仓库及分支
- `req.prd`、`req.trd`：文档路径
- `req.has_grpc_changes`：是否涉及 gRPC
- `req.has_state_machine_changes`：是否涉及状态机
- `req.need_e2e`：是否需要前端 E2E
- `req.need_coverage`：是否需要覆盖率

确定 `output_dir = qa-business/<business>/<req>/output/`。

---

## 第 1 轮：初始化（阶段 0~2）

调用 Agent，参数 `subagent_type: "general-purpose"`，prompt 如下：

```
你是 QA 流程的阶段执行器。当前阶段：初始化。

## 上下文
业务：{last_business}
需求：{last_req}
业务配置：{config.yaml 路径}
需求配置：{qa.config.yaml 路径}
输出目录：{output_dir}

## 阶段 0：初始化 + 部署验证

1. **插件定位**：确认 `.claude/skills/qa-fullflow/` 存在，列出所有模板和 skill 文件
2. **多库元数据**：读取 repos_registry，对每个仓库执行 `git ls-remote` 获取最新 commit SHA
3. **配置合并**：将 config.yaml 和 qa.config.yaml 合并为运行时配置
4. **配置校验**：
   - 检查 req.repos 中的仓库是否都在 repos_registry 中注册
   - 检查 PRD/TRD 路径是否可访问
   - 检查 default_env 是否在 environments 列表中
5. **部署验证**：对每个 environment，curl 检查 `{c_end_url}` 和 `{admin_url}` 是否可达（超时 5s）
6. **知识库加载**：扫描 `qa-business/{business}/` 下已有的 `.qa-knowledge/` 和历史 QA_SUMMARY.md，提取可复用的测试注意点和已知风险

产物写入（JSON 格式）：
- `{output_dir}/deployment_info.json`：{"repos": {...}, "env_status": {...}, "config_valid": true/false}
- `{output_dir}/retrieved_knowledge.json`：{"notes": [...], "risks": [...], "reusable_cases": [...]}

## 阶段 1：克隆自动化仓库（条件执行）

检查 qa.config.yaml 中是否有 type=backend 的 repo has_changes=true。
如果有：
  - cd 到合适的工作目录
  - git clone autotest.url 或 git fetch（如果已存在）
  - git checkout -b {git_user}-{req_name} origin/autotest.branch
  - 强制创建新分支，不复用旧分支
如果没有后端变更，跳过此阶段，记录 "无后端变更，跳过"。

## 阶段 2：准备被测代码（条件执行）

遍历 req.repos 中 has_changes=true 的仓库：
  - 克隆到 qa-business/{business}/{req}/repos/{repo_name}/
  - git fetch origin
  - git checkout {branch}
  - git pull origin {branch}（如果有远程分支）

对于 type=proto 的仓库优先处理：
  - 记录 Proto 文件列表
  - 对比 base_branch 和 feature_branch 的 Proto diff

产物：
- `{output_dir}/deployment_info.json` 中补充 repos_status 字段

### 错误处理
- 阶段 0/1/2 任一步骤失败 → **阻断**，报告具体错误，提示用户检查环境
- clone 失败 → 检查网络/权限，提示手动 clone
- 部署验证超时 → 标记 warning，不阻断
```

等待 Agent 完成。更新进度条：`[1/4] ✅`。

---

## 第 2 轮：需求分析 + 用例设计（阶段 3）

调用 Agent，`subagent_type: "general-purpose"`：

```
你是 QA 流程的阶段执行器。当前阶段：需求分析 + 用例设计。

## 上下文
业务：{last_business}
需求：{last_req}
PRD 路径：{req.prd}
TRD 路径：{req.trd}
输出目录：{output_dir}

## 阶段 3：需求分析 + 用例设计

### 3.1 需求分析
1. 读取 PRD 文档（支持 .md / .docx / URL）
   - 提取功能点列表
   - 提取业务规则
   - 标记优先级（P0/P1/P2/P3）
2. 读取 TRD 文档
   - 提取 API 接口定义（METHOD /api/path）
   - 提取状态机（状态→状态：触发条件）
   - 提取数据模型变更
3. 生成 `{output_dir}/requirement_analysis.json`：
   ```json
   {
     "features": [{"name": "...", "priority": "P0", "rules": [...]}],
     "apis": [{"method": "POST", "path": "/api/xxx", "auth": "login", "params": [...]}],
     "state_machines": [...],
     "data_models": [...]
   }
   ```

### 3.2 用例设计
调用 `/tc-gen` skill：
  - 输入：PRD 路径 + TRD 路径
  - 输出：{output_dir}/TEST_CASES.xmind
  - 同时输出 JSON 格式：{output_dir}/test_cases.json

**容错**：如果 tc-gen 执行失败（如文档不完整），记录 warning 到产物中，不阻断后续阶段。在 test_cases.json 中标记 "partial": true。

### 产物清单
- `{output_dir}/requirement_analysis.json`
- `{output_dir}/test_cases.json`
- `{output_dir}/TEST_CASES.xmind`
```

等待 Agent 完成。更新进度条：`[2/4] ✅`。

---

## 第 3 轮：代码审查 + 测试生成 + 执行（阶段 4~7）

分 4 个子阶段顺序执行，每个子阶段由独立 Agent 执行。

### 阶段 4：代码审查

调用 Agent，`subagent_type: "general-purpose"`：

```
你是 QA 流程的阶段执行器。当前阶段：代码审查。

## 上下文
业务：{last_business}，需求：{last_req}
输出目录：{output_dir}
涉及仓库：{从 qa.config.yaml 列出所有 has_changes=true 的仓库}

## 阶段 4：代码审查

对每个 has_changes=true 的仓库：
1. cd 到 repos/{repo_name}/
2. git diff {base_branch}...{feature_branch} --stat 获取变更文件列表
3. 调用 `/code-review` 审查变更（指定 effort: "medium"）
4. 收集审查结果

生成产物：
- `{output_dir}/CR_REPORT.md`：代码审查报告（合并所有仓库）
- `{output_dir}/cr_context.json`：
  ```json
  {
    "changed_files": {"repo_name": ["file1.java", "file2.java"]},
    "changed_apis": ["POST /api/xxx", "GET /api/yyy"],
    "risk_areas": ["并发控制", "状态机变更"],
    "cr_findings": [{"file": "...", "severity": "high", "summary": "..."}]
  }
  ```

**容错**：code-review 失败不阻断，在 CR_REPORT.md 中记录 "审查未完成"。
```

### 阶段 5：接口分析 + 测试生成

调用 Agent，`subagent_type: "general-purpose"`：

```
你是 QA 流程的阶段执行器。当前阶段：接口分析 + 测试生成。

## 上下文
业务：{last_business}，需求：{last_req}
输出目录：{output_dir}
cr_context.json 路径：{output_dir}/cr_context.json
test_cases.json 路径：{output_dir}/test_cases.json

## 阶段 5：接口分析 + 测试生成

按顺序执行以下子阶段：

### 5.0 用例自检
读取 test_cases.json，检查：
- 每个 API 是否至少有：正向用例 + 异常用例 + 边界用例
- 每个状态机是否覆盖：合法流转路径 + 非法流转路径
- 标记缺失项，生成 `{output_dir}/test_plan.json` 初始草稿

### 5.1 接口分析
基于 cr_context.json 的 changed_apis + requirement_analysis.json 的 apis：
- 对每个变更接口提取：请求方法、路径、参数、认证要求
- 对比 base_branch 版本，识别接口签名变更
- 生成 `{output_dir}/api_changes.json`

### 5.2 目录匹配
在 api_test/testcases/ 下匹配已有的测试目录结构：
- 列出 testcases/http/ 下的模块目录
- 确定新用例应该放在哪个模块/目录下
- 生成目录映射

### 5.3 智能造数
从数据库提取测试数据：
- 连接数据库（从 config.yaml databases 获取连接信息）
- 查询相关表的样例数据
- 生成 `{output_dir}/test_data_from_db.json`

### 5.4 测试代码生成
- 基于 test_plan.json + api_changes.json + test_data_from_db.json
- 按照 api_test 框架模式生成 pytest 测试代码
- 代码风格参考 api_test/testcases/http/ 下的现有用例
- 写入 api_test/testcases/http/<模块>/test_<功能>.py

### 5.5 k6 压测脚本（可选）
- 对标注 P0 的接口生成 k6 压测脚本

### 5.6 覆盖度预检
- 将 test_plan.json 与 cr_context.json 比对
- 列出：已覆盖接口、未覆盖接口、部分覆盖接口
- 更新 `{output_dir}/test_plan.json`

### 产物
- `{output_dir}/api_changes.json`
- `{output_dir}/test_data_from_db.json`
- `{output_dir}/test_plan.json`
```

### 阶段 6：后端测试执行

调用 Agent，`subagent_type: "general-purpose"`：

```
你是 QA 流程的阶段执行器。当前阶段：后端测试执行。

## 上下文
业务：{last_business}，需求：{last_req}，输出目录：{output_dir}
测试目录：api_test/testcases/
默认环境：{default_env}

## 阶段 6：后端测试执行

### 6.1 环境确认
1. 确认 ecommerce 后端服务在 {default_env} 环境运行中（curl health check）
2. 确认 MySQL (localhost:3306) 和 Redis (localhost:6379) 可用
3. 如未运行，提示用户启动服务：
   ```bash
   cd ecommerce
   mvn spring-boot:run -Dspring-boot.run.profiles=test \
     -Dspring-boot.run.arguments="--ecommerce.test-backdoor.enabled=true"
   ```

### 6.2 执行冒烟测试
```bash
cd api_test
pytest -m smoke --env={default_env} --alluredir=reports/allure-results -v
```
收集结果，记录通过/失败/跳过数量。

### 6.3 执行本轮新增用例
```bash
cd api_test
pytest testcases/http/<本次新增模块>/ --env={default_env} -v
```

### 6.4 执行回归测试（如有历史用例）
```bash
cd api_test
pytest -m regression --env={default_env} -n 4 -v
```

### 6.5 生成 Allure 报告
```bash
cd api_test
allure generate reports/allure-results -o reports/allure-report --clean
```

### 6.6 生成前端 E2E Playbook
基于 API 测试结果 + 前端页面 URL，生成 E2E 操作步骤清单：
- 列出需要在浏览器中验证的页面路径
- 每步包含：访问 URL → 操作 → 预期结果
- 写入 `{output_dir}/frontend_e2e_playbook.json`

### 产物
- `{output_dir}/backend_test_result.json`：
  ```json
  {
    "smoke": {"passed": 10, "failed": 0, "skipped": 2},
    "new_cases": {"passed": 5, "failed": 1, "errors": [...]},
    "regression": {"passed": 45, "failed": 0, "skipped": 3},
    "allure_report": "api_test/reports/allure-report/index.html"
  }
  ```
- `{output_dir}/frontend_e2e_playbook.json`

### 错误处理
- 环境不可用 → 提示用户启动，标记 warning，不阻断
- 测试失败 → 记录失败详情，不阻断
- 超时（单次运行 > 10min）→ 终止当前运行，记录已执行结果
```

### 阶段 7：前端 E2E + 覆盖率

调用 Agent，`subagent_type: "general-purpose"`：

```
你是 QA 流程的阶段执行器。当前阶段：前端 E2E + 覆盖率。

## 上下文
业务：{last_business}，需求：{last_req}，输出目录：{output_dir}
need_e2e：{从 qa.config.yaml}
need_coverage：{从 qa.config.yaml}

## 阶段 7：前端 E2E + 覆盖率

### 7.0 前端 E2E（条件：need_e2e = true）
1. 确认 ecommerce-web 前端服务可访问
2. 基于 frontend_e2e_playbook.json 指引用户手动验证关键页面：
   - C 端页面：{c_end_url}
   - 管理后台：{admin_url}
3. 记录验证结果

### 7.5 增量覆盖率（条件：need_coverage = true）
后端（Java/JaCoCo）：
1. 检查 ecommerce 是否携带 JaCoCo agent 启动
2. 执行测试后获取 jacoco.exec
3. 生成覆盖率报告（如有 CLI 工具）
4. 对比 base_branch 覆盖率基线

前端（JS/Istanbul）：
1. cd ecommerce-web && npx vitest run --coverage（如有单元测试）

### 7.6 覆盖矩阵展示
生成覆盖矩阵表：
| 接口 | 测试用例 | 覆盖类型 | 状态 |
|------|---------|---------|------|
| POST /api/coupon/create | TC_COUPON_001 | 正向 | ✅ |
| POST /api/coupon/create | TC_COUPON_002 | 异常 | ✅ |
| ... | ... | ... | ⚠️ 未覆盖 |

### 产物
- 覆盖矩阵表（追加到 `{output_dir}/test_plan.json`）
- 覆盖率数据（如有）
```

等待阶段 4~7 全部完成。更新进度条：`[3/4] ✅`。

---

## 第 4 轮：汇总（阶段 8~9）

### 阶段 8：结果审查（强制）

调用 Agent，`subagent_type: "general-purpose"`：

```
你是 QA 流程的阶段执行器。当前阶段：结果审查。

## 上下文
输出目录：{output_dir}

## 阶段 8：结果审查
调用 `/qa-reviewer` skill：
  - 传入 output_dir = {output_dir}
  - qa-reviewer 会读取所有产物 → 交叉比对 → 生成 QA_SUMMARY.md

如果 /qa-reviewer 失败，重新调用一次。仍失败则手动生成简化版摘要。
```

### 阶段 9：汇总报告（强制）

调用 Agent，`subagent_type: "general-purpose"`：

```
你是 QA 流程的阶段执行器。当前阶段：汇总报告。

## 上下文
业务：{last_business}，需求：{last_req}，输出目录：{output_dir}

## 阶段 9：汇总报告

### 9.1 生成 WORKFLOW_REPORT
汇总所有阶段的关键数据，写入 `{output_dir}/WORKFLOW_REPORT.md`：

```markdown
# QA 工作流报告 — {req_name}

## 概览
- 业务：{business}
- 需求：{req_name}
- 执行时间：{start} ~ {end}
- 总阶段：9 个，完成 X 个，跳过 Y 个

## 各阶段摘要
| 阶段 | 状态 | 关键产出 |
|------|------|---------|
| 0 初始化 | ✅ | deployment_info.json |
| 1 克隆仓库 | ✅/⏭️ | api_test 就绪 |
| 2 被测代码 | ✅/⏭️ | repos/ 就绪 |
| 3 用例设计 | ✅ | X 条用例，Y 个场景 |
| 4 代码审查 | ✅ | N 个 findings |
| 5 测试生成 | ✅ | M 个新测试文件 |
| 6 后端执行 | ✅ | 通过率 XX% |
| 7 E2E+覆盖率| ✅ | 覆盖率 XX% |
| 8 结果审查 | ✅ | QA_SUMMARY.md |
| 9 汇总报告 | ✅ | 本文件 |

## 关键指标
- 测试用例总数：X
- 后端通过率：XX%
- 增量覆盖率：XX%
- CR 问题总数：N
- 测试盲区：M 个

## 下一步
- 查看 QA_SUMMARY.md 了解详细审查结果
```

### 9.2 知识沉淀
创建 `{output_dir}/.qa-knowledge/` 目录，沉淀以下内容：
- `lessons_learned.md`：从本轮测试中提取的经验教训
- `useful_queries.sql`：本轮使用的有效 SQL 查询
- `test_data_snapshots/`：测试数据的快照

### 9.3 Bug 提交（询问确认）
如果 CR 或测试发现了缺陷：
1. 列出所有待提交的 bug
2. 询问用户："是否将以上问题提交为 GitHub Issue？"
3. 确认后才执行提交（到对应仓库）

### 产物
- `{output_dir}/WORKFLOW_REPORT.md`
- `{output_dir}/.qa-knowledge/`
```

更新进度条：`[4/4] ✅`。

---

## 执行完成

输出最终摘要：

```
╔══════════════════════════════════════════════════════════════╗
║           QA 全流程完成 — {req_name}                         ║
╠══════════════════════════════════════════════════════════════╣
║  测试用例：X 条（P0: A, P1: B, P2: C）                       ║
║  后端通过率：XX%                                             ║
║  代码审查：N 个问题（H 高风险，M 中风险）                      ║
║  测试盲区：K 个接口未覆盖                                     ║
║                                                              ║
║  📄 QA_SUMMARY.md ← 必读                                     ║
║  📄 WORKFLOW_REPORT.md                                       ║
║  📂 output/                                                  ║
╚══════════════════════════════════════════════════════════════╝
```

---

## 错误处理总表

| 阶段 | 失败策略 | 说明 |
|------|---------|------|
| 阶段 0（部署验证） | **阻断** | 环境不可用则无法继续 |
| 阶段 1~2（代码准备）| **阻断** | 代码拉取失败无法继续 |
| 阶段 3（用例设计）| 不阻断 | tc-gen 失败记录 partial 标记 |
| 阶段 4（代码审查）| 不阻断 | 审查失败记录到报告中 |
| 阶段 5（测试生成）| 不阻断 | 部分生成失败继续执行 |
| 阶段 6~7（测试执行）| 不阻断 | 超时/环境问题记录为风险 |
| 阶段 8（结果审查）| **强制重试** | 失败重试一次，仍失败则手动生成 |
| 阶段 9（汇总报告）| **强制** | 无论前面成败都要执行 |
