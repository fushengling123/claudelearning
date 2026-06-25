# QA 子项目④：阶段8 结果审查（qa-reviewer agent）设计

- 日期：2026-06-12
- 范围：把 `qa-workflow` **阶段8（结果审查）** 从 stub 换成真实——新建 `qa-reviewer` plugin agent，交叉比对 output/ 所有产物，生成真实 `QA_SUMMARY.md`
- 依赖：② 契约 + ③ 各阶段真实产物
- 定位：本项目具体集成（参考实现）。完成后 qa-workflow 全部 10 阶段皆真实。

## 0. 范围

- **做**：新建 `agents/qa-reviewer.md`（plugin subagent）；阶段8 改为调用该 agent 产出真实 `QA_SUMMARY.md`（7 章 + 附录）。
- **不做**：不改契约/状态机/其它阶段。

阶段8 契约（②）：`QA_SUMMARY.md`（存在非空，markdown）。失败策略：强制（阻断），必须产出。

## 1. qa-reviewer agent

- 文件：`qa-flow/agents/qa-reviewer.md`，frontmatter：`name: qa-reviewer`、`description`、`tools: [Read, Write, Glob, Grep, Bash]`（只读分析 + 写 QA_SUMMARY.md，不执行测试）。
- 系统提示（来自飞书文档 qa-reviewer 规格）：
  - **定位**：只读不执行。读 output/ 所有产物 → 交叉比对 → 生成结构化测试总结 QA_SUMMARY.md。
  - **执行流程 4 阶段**：1 收集产物（读 output/ 下全部）→ 2 交叉分析 → 3 生成文档 → 4 展示摘要。
  - **交叉分析逻辑**：
    - 覆盖度：`cr_context.changed_apis`（变更接口）vs `test_plan.cases`（覆盖接口）→ 找测试盲区；
    - 质量：CR `findings`（风险）vs `backend_test_result` 失败用例 → CR 发现但测试未覆盖的场景；
    - 结果一致性：`test_cases` 预期 vs `backend_test_result` 实际 → 区分用例问题 or 代码缺陷；
    - CR 追踪：每个 CR finding → 是否有对应测试覆盖 → 附录表。
  - **QA_SUMMARY.md 强制 7 章 + 附录**：一、需求变更概述；二、测试覆盖情况；三、测试执行结果；四、专项审查（状态机/多库/灰度/Proto）；五、测试注意点（3~8 条）；六、已知风险与遗留问题；七、关联需求参考；附录 B：CR 问题 × 测试覆盖追踪表。
  - 输入：被告知 output/ 目录路径；产物可能是 real 或 stub（stub 则在总结里标注"该阶段尚未真实执行"）。

## 2. 阶段8 真实行为（替换 stub）

1. 调用 `qa-reviewer` agent（Task 工具 `subagent_type: qa-reviewer`，传入 `<需求>/output/` 路径），由它读全部产物、交叉比对、写 `output/QA_SUMMARY.md`。
2. 若 agent 不可用 → 按 qa-reviewer 的交叉分析逻辑**内联**完成并写 QA_SUMMARY.md（保证强制产出）。
3. 校验 `validate_artifacts --phase 8`（QA_SUMMARY.md 存在非空）→ 标 `done`。
4. 仅当 QA_SUMMARY.md 完全无法产出才按阻断失败停止。

## 3. 改动范围

- 新增 `qa-flow/agents/qa-reviewer.md`。
- 编辑 `qa-workflow/SKILL.md`：阶段8 改为调 qa-reviewer；frontmatter 标"阶段0~9 全部真实"。
- 改 `README.md`：阶段8 标真实化，列出 qa-reviewer agent。

## 4. 验收

1. `validate_plugin.py` 全绿；`agents/qa-reviewer.md` frontmatter 含 name=qa-reviewer + description；SKILL frontmatter 合法、含"阶段 8 …（真实）"。
2. e2e_check：QA_SUMMARY.md 存在非空即过（已覆盖）。
3. 真实跑通（交互，最终统一验收）：跑完阶段0~7 后跑阶段8，断言 QA_SUMMARY.md 含 7 章、交叉分析引用了真实产物数据。

## 5. 交付物

- 新增 `qa-flow/agents/qa-reviewer.md`
- 改 `qa-workflow/SKILL.md`、`README.md`
