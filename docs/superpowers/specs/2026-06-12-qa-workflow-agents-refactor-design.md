# QA 子项目⑤：qa-workflow 重构为「瘦编排器 + 专职 agent」设计

- 日期：2026-06-12
- 范围：把 qa-workflow 阶段 3-7 的内联 SKILL 逻辑抽成独立 plugin agent；编排器瘦成状态机+派发+校验
- 依赖：已实现并真实跑通的 qa-flow 插件（②③④）；契约（12 schema）与状态机**不变**
- 定位：本项目具体集成（参考实现）

## 0. 范围与边界

- **做**：新增 5 个 plugin agent（阶段3/4/5/6/7），qa-workflow SKILL 对应阶段段落瘦身为"派 agent + 校契约"。
- **不做**：不改契约 schema、不改 `.workflow_state.json` 结构、不改 validate_artifacts、不改 gen_xmind、不改阶段 0/1/2/9 的内联实现、不改 ① 脚手架。
- 阶段 8（qa-reviewer）**已是 agent**，本次仅统一其派发写法。

## 1. 架构

qa-workflow skill = **纯协调者**：Step A/B（定位+状态机）→ 逐阶段：派对应 agent（或内联） → `validate_artifacts --phase N` → 据返回标 done/skipped/failed + 写状态 → 进度块。

| 阶段 | 执行体 | 产物（契约不变） | 失败策略 |
|------|--------|-----------------|---------|
| 0 初始化 | **内联** | deployment_info / retrieved_knowledge | 阻断 |
| 1 克隆自动化 / 2 备被测 | **内联**（git） | 仓库就绪 | 阻断 |
| 3 用例设计 | agent `qa-testcase-designer` | requirement_analysis / test_cases / TEST_CASES.xmind | 非阻断 |
| 4 代码审查 | agent `qa-code-reviewer` | cr_context / CR_REPORT.md | 非阻断 |
| 5 接口用例生成 | agent `qa-api-test-author` | api_changes / test_data_from_db / test_plan（+生成 pytest 进 autotest 仓） | 阻断（能产 stub 即不致命） |
| 6 跑 api 用例 | agent `qa-api-test-runner` | backend_test_result / frontend_e2e_playbook | 非阻断 |
| 7 前端 E2E | agent `qa-e2e-author` | coverage_matrix（+ 生成 .spec 无头跑 + frontend_e2e_result.md） | 非阻断 |
| 8 结果审查 | agent `qa-reviewer`（已有） | QA_SUMMARY.md | 阻断 |
| 9 汇总 | **内联**（assemble） | WORKFLOW_REPORT.md / .qa-knowledge | 阻断 |

## 2. 派发协议（编排器 ↔ agent）

- 编排器用 `Task` 工具：`subagent_type: qa-flow:<agent>`（不存在则回退裸名），prompt 传 **`output/` 绝对路径 + 需求上下文**（业务/需求名、qa-req 关键字段、repos/ 路径、config 关键项如 databases/coverage_platform/autotest test_path）。
- **agent 契约**：只写自己阶段的契约产物到 `output/`（信封 `status:"real"`，失败则按"降级回退 stub"自处理或在摘要里报降级），**回一句话结构化摘要**（关键数字 + 是否降级）。不读/不改其它阶段产物之外的东西。
- 编排器**不信任摘要**：每阶段跑 `validate_artifacts --phase N` 校验真实产物，决定 done/skipped/failed。

## 3. 并行

- 阶段 3（用例设计）与 4（代码审查）**互相独立**（都只依赖阶段2 产物，都是阶段5 上游）→ **并行派发两个 agent**，都完成且校验后再进阶段5。其余阶段保持顺序。

## 4. 各 agent 要点（系统提示核心）

- **qa-testcase-designer**：**严格 PRD/TRD 驱动**（功能点+BR 逐条→用例；代码仅确认路径；PRD/TRD 与实现不符→记缺陷线索不迁就）；飞书 PRD 用 lark-doc 抓；调内置 gen_xmind 出 xmind。
- **qa-code-reviewer**：对 `repos/<SUT>` base→feature diff 审查（正确性/安全/状态机/边界）→ findings + changed_apis。
- **qa-api-test-author**：从 changed_apis+代码定 api_changes；查 MySQL（config.databases）造 test_data；合并阶段3用例出 test_plan；按 config.autotest.test_path 生成 pytest 用例文件进 autotest 仓。
- **qa-api-test-runner**：进 autotest 仓跑 pytest（venv），解析→backend_test_result；**须核对运行后端是否受测 feature 分支**，否则注明"非受测分支"降级；区分 phase 执行失败 vs 用例失败。
- **qa-e2e-author**：**只用 Playwright .spec + `npx playwright test` 无头 CLI，严禁 Playwright MCP**；用例严格按 PRD 前端场景；产 coverage_matrix（结合 test_plan×执行结果，diff_coverage 取 test-platform 或 null）。

## 5. 铁律

1. agent 只回契约产物 + 摘要，不污染编排器上下文；
2. e2e **禁 MCP 实时操浏览器**（会冻会话）→ 只 .spec + 无头 CLI；
3. 契约 schema / 状态机 / validate_artifacts / gen_xmind / 阶段0/1/2/9 一律不动；
4. 每个 agent 给最小工具白名单（见 §1 表对应）。

## 6. 改动范围

- 新增 `qa-flow/agents/`：`qa-testcase-designer.md`、`qa-code-reviewer.md`、`qa-api-test-author.md`、`qa-api-test-runner.md`、`qa-e2e-author.md`。
- 编辑 `qa-workflow/SKILL.md` 阶段 3-7 段落：从内联步骤改为"派对应 agent + 校契约 + 降级"；阶段8 统一派发写法。
- 更新 `qa-flow/README.md`：列出 agent。
- 不新增/不改脚本与 schema。

## 7. 验收

1. `validate_plugin.py` 全绿；5 个新 agent frontmatter（name/description/tools）合法。
2. SKILL.md 阶段 3-7 已为 agent 派发；契约/状态机未动（diff 仅限 SKILL 阶段段落 + agents/ + README）。
3. e2e_check / 各阶段 fixture 校验仍通过。
4. 端到端（交互，最终统一验收）：重装插件后 `/qa-workflow <需求>` 跑通，阶段 3-8 由 agent 产出真实契约产物，阶段3‖4 并行。

## 8. 落地拆分

一个 spec；实现按 agent 逐个交付（每个 agent + 其 SKILL 阶段瘦身 = 一个独立任务，契约不变故各自可单独上线、不破坏整条流程）。建议顺序：先 testcase-designer、code-reviewer（可并行验证），再 api-test-author、api-test-runner，最后 e2e-author。
