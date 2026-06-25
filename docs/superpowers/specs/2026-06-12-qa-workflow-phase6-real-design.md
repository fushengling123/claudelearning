# QA 子项目③-4：阶段6 真实化（后端测试执行）设计

- 日期：2026-06-12
- 范围：把 `qa-workflow` **阶段6** 从 stub 换成真实——跑自动化框架（api_test pytest）解析结果 + 生成前端 E2E 剧本
- 依赖：② 契约；消费阶段5（test_plan）
- 定位：本项目具体集成（参考实现）

## 0. 范围

- **做**：阶段6 两产物真实化：`backend_test_result.json`（跑 api_test pytest 解析真实结果）、`frontend_e2e_playbook.json`（从用例/计划生成 E2E 场景剧本）。
- **不做**：阶段 7/8 仍 stub；不改契约/状态机。
- **注意**：前端 E2E **执行**框架（原 ui_test）已删除，故 `frontend_e2e_playbook` 仅作"剧本/手动指引"，不在本阶段执行 E2E。

阶段6 契约（②，不变）：`backend_test_result.json`(total/passed/failed/cases[id/status/duration_ms/error?])、`frontend_e2e_playbook.json`(scenarios[name/steps])。失败策略：非阻断。

## 1. 阶段6 真实行为（替换 stub）

1. **前置**：阶段 5（test_plan）已产出；自动化仓库 `repos/<autotest>/` 已就绪（阶段1）。
2. **跑后端测试**：进入 `repos/<autotest>/`，用项目约定的 pytest 运行（venv python `-m pytest <test_path 或 test_plan 对应用例路径> -v`；后端需按 test profile + 后门启动，取自阶段0 deploy_info / config）。采集结果：优先用 `pytest --json-report`（无则解析 junit xml 或 stdout 汇总）得 total/passed/failed 及每条 cases(id/status/duration_ms/error)。
3. **写 `output/backend_test_result.json`**（信封 `real`，payload total/passed/failed/cases）。**区分**："phase 执行失败"（pytest 根本没跑起来→降级）与"用例失败"（pytest 跑了、有 failed→仍是 real 结果、阶段 done）。
4. **生成前端 E2E 剧本**：从 `test_cases`/`test_plan` 的端到端场景，结构化为 `output/frontend_e2e_playbook.json`（信封 `real`，payload `scenarios[name/steps]`，steps 为可人工照做的操作序列）。
5. **校验** `validate_artifacts --phase 6`，2 产物合规 → 标 `done`。
6. **降级**：后端不可达 / pytest 无法运行 / 自动化仓库无用例 → `backend_test_result` 回退 stub；阶段 `skipped`（非阻断），记原因。

## 2. 改动范围

- 编辑 `qa-workflow/SKILL.md`：阶段6 从占位组提出做实；占位组改为"阶段 7-9"；frontmatter 阶段范围更新。
- 改 `e2e_check.py`：从"必须 stub"列表删除 `backend_test_result.json` / `frontend_e2e_playbook.json`。
- 改 `README.md`：阶段6 标为已真实化，并注明前端 E2E 执行因 ui_test 移除仅剩剧本。

## 3. 验收

1. `validate_plugin.py` 全绿；SKILL frontmatter 合法、含"阶段 6 …（真实）"、占位组"阶段 7-9"。
2. e2e_check：阶段6 产物 real 时不误报；完整 fixture 跑通。
3. 真实跑通（交互，最终统一验收）：后端起 + api_test 就绪时跑阶段6，断言 backend_test_result 为 real、total/passed/failed 来自真实 pytest、playbook 有场景。

## 4. 交付物

- 改 `qa-workflow/SKILL.md`、`scripts/tests/e2e_check.py`、`README.md`
