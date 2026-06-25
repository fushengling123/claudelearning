# QA 子项目③-2：阶段4 真实化（代码审查）设计

- 日期：2026-06-12
- 范围：把 `qa-workflow` **阶段4（代码审查）** 从 stub 换成真实——对每个被测仓库的 base→feature diff 做代码审查，产出 `CR_REPORT.md` + `cr_context.json`
- 依赖：② 编排骨架 + 冻结契约；与 ③-1 同构
- 定位：本项目具体集成（参考实现）

---

## 0. 范围

- **做**：阶段4 真实化——读 `repos/<SUT>/` 的 base→feature diff，按代码审查规则（同 `/code-review` 的关注点）分析，产出真实 `CR_REPORT.md`（人读）+ `cr_context.json`（机器读）。
- **不做**：阶段 5/6/7/8 仍 stub；不改契约/状态机；不新增可执行脚本（阶段4 是 LLM 驱动的 diff 分析）。

阶段4 契约（②，不变）：`cr_context.json`（信封 + payload `repos[name/base/head]` / `findings[file/severity/desc]` / `changed_apis[]`）+ `CR_REPORT.md`（存在非空）。失败策略：非阻断。

## 1. 阶段4 真实行为（替换 stub）

1. **前置**：阶段 2 已 done（`repos/<SUT>/` 就绪）；否则 `skipped` 提示先过阶段2。
2. **取 diff**：对 `qa-req.delivery.repos` 每个 SUT，在 `repos/<name>/` 算 base→feature diff：`git -C repos/<name> diff <base_branch>...<feature_branch>`（base 取 repos_registry 的 base_branch，feature 取 delivery 分支）。diff 为空（feature==base 无改动）→ 该仓库无审查内容。
3. **审查**：对 diff 按代码审查关注点（正确性 bug、边界、并发、安全、契约/状态机违例、空指针、资源泄漏等，同 `/code-review` 的关注维度）逐仓库分析，得 findings（file/severity/desc）。同时从 diff 里识别**改动的接口端点**（Controller/Router 增改删）→ changed_apis。
4. **写 `output/cr_context.json`**（信封 `status:"real"`，payload `repos[]`(name/base/head 取 commit SHA)、`findings[]`、`changed_apis[]`）。
5. **写 `output/CR_REPORT.md`**（人读报告：每仓库变更概述 + findings 列表 + 改动接口清单）。
6. **校验** `validate_artifacts --phase 4` → 标 done。
7. **降级**：所有仓库 diff 都为空、或 `repos/` 未就绪 → 阶段4 `skipped`，回退复制 stub（`cr_context.json` 用 `stubs/` 的 stub 版戳记；`CR_REPORT.md` 用 `stubs/CR_REPORT.md`），记降级原因。

> changed_apis 是阶段5（接口分析）的关键上游输入——本阶段把它做实，③-3 才有真实接口变更可分析。

## 2. 改动范围

- **编辑** `qa-workflow/SKILL.md`：把阶段4 从"阶段 4-9 占位"组提出来，新增「阶段 4 代码审查（真实）」段落；占位组改为"阶段 5-9"。
- **改** `e2e_check.py`：从"必须 stub"断言列表删除 `cr_context.json`（阶段4 现在可 real）。
- **改** `README.md`：阶段4 标为已真实化。
- 不新增脚本、不改契约/stub/状态机。

## 3. 验收

1. 插件结构校验 `validate_plugin.py` 仍 `全部校验通过`；SKILL frontmatter 合法；SKILL 含"阶段 4 …（真实）"、占位组为"阶段 5-9"。
2. e2e_check：对 real 阶段4（cr_context status real）不再误报；构造完整 fixture 跑通 `E2E 骨架断言通过`。
3. 真实跑通（交互，最终统一验收）：在有 base→feature 真实 diff 的 SUT 上跑阶段4，断言 `validate_artifacts --phase 4` 通过、`cr_context.json` status real、`CR_REPORT.md` 非空、changed_apis 反映真实改动。

## 4. 交付物

- 改 `qa-workflow/SKILL.md`（阶段4 真实化）
- 改 `scripts/tests/e2e_check.py`、`README.md`
