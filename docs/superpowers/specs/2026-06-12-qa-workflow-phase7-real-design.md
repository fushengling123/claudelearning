# QA 子项目③-5：阶段7 真实化（前端E2E+覆盖率）设计

- 日期：2026-06-12
- 范围：把 `qa-workflow` **阶段7** 从 stub 换成真实——增量覆盖率（test-platform）+ 覆盖矩阵
- 依赖：② 契约；消费阶段5（test_plan）、阶段6（backend_test_result）
- 定位：本项目具体集成（参考实现）

## 0. 范围

- **做**：阶段7 真实化产出 `coverage_matrix.json`（diff_coverage + 覆盖矩阵 rows）。
- **不做**：阶段 8 仍 stub（待 ④ qa-reviewer）；不改契约/状态机。
- **注意**：前端 E2E **执行**框架（原 ui_test）已删除，本阶段**不执行 E2E**，仅做覆盖率 + 用阶段6 的 playbook 作手动指引。

阶段7 契约（②，不变）：`coverage_matrix.json`(diff_coverage, rows[api/case/covered])。失败策略：非阻断。

## 1. 阶段7 真实行为（替换 stub）

1. **增量覆盖率**：用 `config.services.coverage_platform`（test-platform 地址）按受测分支拉增量覆盖率（同 `incremental-coverage` skill：取该分支最新成功 run 的 `diff_coverage` 与文件级明细）。平台不可达 / 无 run → `diff_coverage` 记 null，告警。
2. **覆盖矩阵 rows**：对 `test_plan.cases` 每条，`covered` = 该用例在 `backend_test_result` 中已执行且通过（pass）。
3. 写 `output/coverage_matrix.json`（信封 `real`，payload `diff_coverage`(数值或 null)、`rows[api/case/covered]`）。
4. 前端 E2E：执行框架已移除——不执行，仅以阶段6 `frontend_e2e_playbook` 作手动指引。
5. 校验 `validate_artifacts --phase 7` → 标 `done`。
6. 降级：无上游且平台不可达 → `coverage_matrix` 回退 stub，阶段 `skipped`（非阻断），记原因。

## 2. 改动范围

- 编辑 `qa-workflow/SKILL.md`：阶段7 从占位组提出做实；占位组改为"阶段 8 占位 / 阶段 9 汇总"；frontmatter 阶段范围更新（阶段0~7 真实，阶段8 占位待 qa-reviewer，阶段9 汇总）。
- 改 `e2e_check.py`：从"必须 stub"列表删除 `coverage_matrix.json`（列表清空——阶段3-7 全部真实化；阶段8 QA_SUMMARY 为 markdown，仅查存在）。
- 改 `README.md`：阶段7 标为已真实化。

## 3. 验收

1. `validate_plugin.py` 全绿；SKILL frontmatter 合法、含"阶段 7 …（真实）"。
2. e2e_check：阶段7 产物 real 时不误报；完整 fixture（阶段3-7 全 real）跑通。
3. 真实跑通（交互，最终统一验收）：test-platform 起 + 有 run 时跑阶段7，断言 coverage_matrix real、diff_coverage 来自平台、rows 反映用例执行。

## 4. 交付物

- 改 `qa-workflow/SKILL.md`、`scripts/tests/e2e_check.py`、`README.md`
