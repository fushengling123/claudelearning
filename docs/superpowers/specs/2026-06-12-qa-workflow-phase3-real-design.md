# QA 全流程 · 子项目③-1：阶段3 真实化（接 generate-test-cases）设计

- 日期：2026-06-12
- 范围：把 `qa-workflow` **阶段 3（需求分析+用例设计）** 从 stub 换成真实接入 `generate-test-cases`
- 依赖：子项目②（编排骨架 + 冻结的产物契约），同属 `qa-flow` 插件
- 定位：**本项目具体集成（参考实现）**——其他团队照此改造

---

## 0. 范围界定

### ③ 的拆分（已与用户确认）

③ = 把 qa-workflow 阶段 3、4、5、6、7 的 stub 逐个换成真实接入（阶段 8=qa-reviewer 属④；阶段 9 ②已真实 assemble）。按阶段拆为 ③-1..③-5，每个独立可交付、**契约与状态机不变**，按阶段顺序做。

**本 spec 只覆盖 ③-1（阶段 3）。** 显式不在范围内：阶段 4/5/6/7 的真实化（仍保持②的 stub）、修改 `generate-test-cases` 本身、修改契约或状态机。

### 阶段3 的契约（来自②，不变）

阶段3 产出 3 个产物：
- `requirement_analysis.json`（信封 + payload `summary` / `features[name/description]`）
- `test_cases.json`（信封 + payload `func_cases[]` / `api_cases[]`（每条 id/title/priority）/ `xmind_path`）
- `TEST_CASES.xmind`（存在且非空）

阶段3 失败策略：**非阻断**（②§3.4）。

---

## 1. 改动范围与阶段3 真实行为

### 1.1 改动范围（最小）

- **编辑** `qa-flow/skills/qa-workflow/SKILL.md` 的阶段3 段落：从"复制 stub"改为真实分析 + 产出 3 产物，信封 `status:"real"`。
- **新增** `qa-flow/skills/qa-workflow/scripts/gen_xmind.py`：从项目 `generate-test-cases` 的 xmind 生成脚本移植一份，输入 `test_cases.json` 形状的用例数据，输出 `<需求>/output/TEST_CASES.xmind`。
- **不改** `generate-test-cases`、不改契约/状态机、其余阶段不动。

### 1.2 阶段3 真实行为（替换 stub）

1. **前置**：要求阶段 2 已 `done`（`repos/<SUT>/` 就绪）；否则阶段3 `skipped` 并提示先过阶段2。
2. **定位输入**：
   - PRD/TRD：取 `qa-req.delivery.prd` / `trd`。
     - 本地路径 → 直接读；
     - `<需求>/docs/` 下的文档 → 读；
     - **飞书 URL（含 `/wiki/`、`/docx/`，或飞书/lark 域名）→ 用 `lark-doc` 抓取**（`docs +fetch --api-version v2`），抓取失败则告警并降级用本地 docs/ + 代码。
   - SUT 代码：扫描 `repos/<delivery SUT>/` 的 Controller/Router（Java `@RestController`/类名含 `Controller`；Python `@router`/`@app.route`；Node `router.get/post/...`），提取端点（方法 + 路径 + 参数）。
3. **需求分析** → 写 `output/requirement_analysis.json`（信封 `status:"real"`，payload `summary` + `features[name/description]`，来自 PRD/TRD）。无 PRD/TRD 时 `summary` 写"无需求文档，基于代码推断"，`features` 可空数组。
4. **用例规划**（复用 `generate-test-cases` 规则）：
   - 功能用例：每功能点产出正常（P0）/异常（P1）/边界（P1/P2）场景；
   - 接口用例：每端点产出正常（P0）/异常（P1）；需认证端点必含"未授权"用例（P1）；
   - 用例编号：功能 `TC-F-001…`、接口 `TC-A-001…`。
   - 结果为内存中的 func_cases / api_cases（每条含 id/title/priority + 详情：前置/步骤/预期）。
5. **写 `output/test_cases.json`**（信封 `status:"real"`，payload `func_cases[]`/`api_cases[]`（仅契约要求的 id/title/priority）/ `xmind_path = output/TEST_CASES.xmind`）。
6. **生成 xmind**：调内置 `scripts/gen_xmind.py`，输入步骤4 的完整用例数据（含详情），输出 `<需求>/output/TEST_CASES.xmind`。
7. **校验**：跑 `validate_artifacts.py <output> --phase 3`，3 产物契约合规 → 阶段3 标 `done`、记 artifacts。

### 1.3 数据流

```
qa-req.delivery.prd/trd ─┐
<需求>/docs/ ────────────┼→ 需求分析 → requirement_analysis.json
repos/<SUT> controllers ─┘   └→ 用例规划 → test_cases.json ─→ gen_xmind.py → TEST_CASES.xmind
```

### 1.4 gen_xmind.py

- 移植自 `generate-test-cases` 的 xmind 生成脚本（生成 XMind 2020+ 标准 zip：`content.json` + `content.xml` + `metadata.json` + `manifest.json`）。
- **接口调整**：从「内联 FUNC_CASES/API_CASES 常量」改为「读入用例数据（功能/接口两分支，含 id/title/priority/precondition/steps/expected）+ 输出路径参数」，由阶段3 传入工作区真实数据、输出到 `<需求>/output/TEST_CASES.xmind`。
- 不依赖网络、不依赖项目其它文件，自包含于插件。

---

## 2. 错误处理与验收

### 2.1 错误与降级（保持阶段3 非阻断）

| 情形 | 处理 |
|------|------|
| 飞书 PRD/TRD 抓取失败 | 告警，降级用本地 `docs/` + 代码继续 |
| 无任何输入（无 PRD/TRD 且无可解析代码） | 阶段3 `skipped` + 回退复制②的 stub（`status:"stub"`），保证下游有契约合规产物 |
| 代码里找不到 Controller/端点 | 仅基于文档出功能用例，`api_cases` 可空 |
| `gen_xmind.py` 生成失败 | 记错误；`test_cases.json` 仍写、`xmind_path` 标空；阶段3 `skipped` |
| `repos/<SUT>/` 不存在（阶段2 未就绪） | 阶段3 `skipped`，提示先过阶段2 |

### 2.2 验收方式

1. **gen_xmind.py 单测（自动）**：喂一份 `test_cases.json` 形状的用例数据 → 产出 `.xmind`；断言可被 `zipfile` 打开、含 `content.json`/`manifest.json`、节点结构包含功能/接口两分支与用例叶子。
2. **fixture 端到端（自动+走查）**：在临时工作区造 fixture PRD（一个 md，含 2-3 个功能点）+ fixture controller（含 2-3 个端点）→ 跑阶段3 → 断言：3 产物存在、`validate_artifacts.py --phase 3` 通过、`requirement_analysis.json`/`test_cases.json` 的 `status:"real"`、`TEST_CASES.xmind` 是合法 zip、func/api 用例非空。
3. **降级自测（自动）**：清空输入（无 PRD 无代码）跑阶段3 → 断言阶段3 `skipped` + 产物 `status:"stub"`。

### 2.3 与契约/其它阶段的衔接

阶段3 只把自己的 stub 换成 real；**契约（信封 + payload 字段）、状态机、其它阶段一律不变**。`test_cases.json` 仍是阶段 5/7 的上游输入，字段不变。

---

## 3. 交付物清单（子项目③-1）

- 修改 `qa-flow/skills/qa-workflow/SKILL.md`（阶段3 段落真实化）
- 新增 `qa-flow/skills/qa-workflow/scripts/gen_xmind.py`
- 新增 `qa-flow/skills/qa-workflow/scripts/tests/test_gen_xmind.py`（gen_xmind 单测）
- 更新 `qa-flow/README.md`（阶段3 说明：已真实化，依赖本项目 generate-test-cases 规则 + lark-doc 抓飞书）

（路径相对 `.claude/plugins/`。）
