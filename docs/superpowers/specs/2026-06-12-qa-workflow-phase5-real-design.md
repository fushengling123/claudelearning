# QA 子项目③-3：阶段5 真实化（接口分析+测试生成）设计

- 日期：2026-06-12
- 范围：把 `qa-workflow` **阶段5** 从 stub 换成真实——接口分析 + 智能造数（MySQL）+ 测试计划
- 依赖：② 契约；消费阶段3（test_cases）、阶段4（cr_context.changed_apis）
- 定位：本项目具体集成（参考实现）

## 0. 范围

- **做**：阶段5 三产物真实化：`api_changes.json`（接口变更）、`test_data_from_db.json`（查 MySQL 造真实样本数据）、`test_plan.json`（用例执行计划）。
- **不做**：阶段 6/7/8 仍 stub；不改契约/状态机。代码生成（pytest 文件落地）仅 best-effort、非契约产物。

阶段5 契约（②，不变）：`api_changes.json`(apis[method/path/change_type])、`test_data_from_db.json`(datasets[name/db/refs])、`test_plan.json`(cases[id/api/method/priority]/data_refs/coverage_target)。失败策略：阻断（但能产 stub 即不致命）。

## 1. 阶段5 真实行为（替换 stub）

1. **接口分析**：以 `cr_context.changed_apis`（阶段4）为线索 + `repos/<SUT>` 代码，确定受测接口及变更类型 → `output/api_changes.json`（信封 real，payload `apis[method/path/change_type: added|modified|removed]`）。
2. **智能造数**：对 `config.databases` 各库用 MySQL（连接用 config 提供的信息，缺省用项目默认 `root/root@localhost:3306`；可用 `mysql` CLI 或 `mcp__mysql`）查询受测接口涉及表的真实样本（已存在的 `userId`/`productId`/`orderId` 等）→ `output/test_data_from_db.json`（信封 real，payload `datasets[name/db/refs]`，refs 填真实主键/样本标识）。DB 连不上 → 该产物降级 stub，记原因。
3. **测试计划**：合并 `test_cases.api_cases`（阶段3）+ `api_changes`（受测接口）→ `output/test_plan.json`（信封 real，payload `cases[id/api/method/priority]`、`data_refs`(引用 test_data_from_db 的 dataset 名)、`coverage_target` 数值如 0.8）。
4. **（best-effort）代码生成**：按 `config.autotest.test_path` 把 test_plan 用例生成 pytest 骨架到 `repos/<autotest>/<test_path>`，失败仅告警、不阻断、非契约产物。
5. **校验** `validate_artifacts --phase 5`，3 产物合规 → done。
6. **降级**：上游缺失或 DB 不可达使某产物无法 real → 该产物回退 stub；`test_plan` 至少可写（cases 可空）。仅硬写失败才按阻断停止。

## 2. 改动范围

- 编辑 `qa-workflow/SKILL.md`：阶段5 从占位组提出来做实；占位组改为"阶段 6-9"；frontmatter 阶段范围更新。
- 改 `e2e_check.py`：从"必须 stub"列表删除 `api_changes.json` / `test_data_from_db.json` / `test_plan.json`。
- 改 `README.md`：阶段5 标为已真实化。

## 3. 验收

1. `validate_plugin.py` 全绿；SKILL frontmatter 合法、含"阶段 5 …（真实）"、占位组"阶段 6-9"。
2. e2e_check：阶段5 产物为 real 时不误报；完整 fixture 跑通。
3. 真实跑通（交互，最终统一验收）：有真实 diff + 本地 MySQL 时跑阶段5，断言 3 产物 real、test_data refs 来自真实库、test_plan 覆盖受测接口。

## 4. 交付物

- 改 `qa-workflow/SKILL.md`、`scripts/tests/e2e_check.py`、`README.md`
