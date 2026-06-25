# 增量覆盖率 skill 设计（incremental-coverage）

- 日期：2026-06-02
- 状态：已确认设计，待写实现计划

## 1. 目标

在当前项目内新增一个 Claude Code skill，按固定流程完成：

1. 统计某次覆盖率运行的报告信息；
2. 输出**某个分支的增量覆盖率**情况（相对 base 分支改动行的覆盖情况）；
3. 给出**如何手工覆盖未覆盖代码**的建议。

## 2. 核心思路

纯消费 `test-platform` 已有的覆盖率 HTTP API，**不在本地重跑、重解析 JaCoCo**，直接复用平台算好的增量覆盖数据。只有在生成「手工覆盖建议」时，才本地读 `ecommerce` 源码做分析。

## 3. 形态

- 位置：`.claude/skills/incremental-coverage/SKILL.md`
- 触发：`/incremental-coverage [分支名]`
- 平台地址：默认 `http://localhost:5174`，写在 SKILL.md 顶部，可改。
- 参考的同项目 skill 写法：`.claude/skills/generate-test-cases/SKILL.md`。

## 4. 依赖的平台 API（test-platform）

返回统一包裹 `{code, msg, data}`，下面 data 字段已展开说明。

| 用途 | 接口 | 关键返回 |
|------|------|---------|
| 列运行记录 | `GET /api/coverage/runs?page=1&size=50` | `data.items[]`（按 `id` 降序），每条含 `id, project_id, branch, status, commit, base_commit, total_lines, covered_lines, line_coverage, diff_total_lines, diff_covered_lines, diff_coverage, duration_ms, error_msg, started_at, finished_at` |
| 运行详情 | `GET /api/coverage/runs/{rid}` | `data.run`（同上字段）+ `data.files[]`（每文件 `id, path, total_lines, covered_lines, line_coverage, diff_total_lines, diff_covered_lines, diff_coverage`） |
| 文件行级快照 | `GET /api/coverage/runs/{rid}/files/{fid}` | `data` = `{ path, total, covered, diff_total, diff_covered, lines:[...] }`，其中 `data.lines[]` 每行 `{ "n": 行号, "status": "covered"|"missed"|"none", "changed": bool, "text": 源码 }` |
| 运行日志 | `GET /api/coverage/runs/{rid}/log` | `data.log`（字符串） |

行状态语义：`covered`=增量/全量已覆盖；`missed`=可执行但未覆盖；`none`=非可执行行（空行/注释/声明）。

**增量未覆盖行的判定**：`changed == true && status == "missed"`。

## 5. 执行流程

1. **定目标分支**：取 `ARGUMENTS`；为空则用当前 git 分支
   `git -C ecommerce rev-parse --abbrev-ref HEAD`。
2. **找 run**：`GET /api/coverage/runs?page=1&size=50`，从 `data.items` 中筛 `branch == 目标分支`，取**第一条**（列表按 `id` 降序，第一条即该分支最新）。
   - 请求连接失败 → 提示「test-platform 未启动，请先启动平台」，停止。
   - 该分支无任何 run → 提示「该分支在覆盖率平台没有运行记录，请先去平台对该分支点『运行』」，停止。
3. **判状态**（`run.status`，平台枚举为 `pending`/`running`/`success`/`error`）：
   - `success` → 进入第 4 步。
   - 非终态（`pending`/`running` 等，非 `success`/`error`）→ **每 10 秒直接按已知 `rid` 查该 run 状态**（不重跑列表筛选，避免期间被同分支新 run 顶替），直到终态；上限 30 次（约 5 分钟），超时则输出当前状态并停止。
   - `error` → 取 `run.error_msg` + 调运行日志接口输出日志尾部摘要后停止。
4. **取增量明细**：`GET /api/coverage/runs/{rid}` → 得到 `run` 概览 + `files` 逐文件增量数据。
5. **取未覆盖行**：对满足 `diff_total_lines > diff_covered_lines` 的文件，逐个调文件行级快照接口，筛出 `changed==true && status=="missed"` 的行（含行号与源码）。
6. **生成手工覆盖建议**：对每个未覆盖增量行/相邻代码块，读 `ecommerce` 对应源码，判断它属于哪条分支 / 条件 / 异常路径，给出**具体怎么手工覆盖**的步骤——调哪个接口、传什么参数、造什么数据、走到什么订单/库存/退款状态等。**不自动写测试代码。**
7. **落盘**：生成 Markdown 报告写到 `docs/coverage/<分支名安全化>-run<rid>.md`（分支名中的 `/` 等替换为 `-`）。生成后在对话中告知文件路径。

## 6. 报告结构（Markdown 文件）

- **概览**：分支 / commit / base commit / 全量行覆盖率（`line_coverage`）/ **增量行覆盖率（`diff_coverage`）** / 增量总行 / 增量未覆盖行数 / 运行耗时 / 运行时间。注意 `line_coverage`/`diff_coverage` 为小数（如 `0.3333`），写报告时乘 100 保留两位小数（`33.33%`）；`null` 写 `N/A`。
- **按文件明细表**：文件路径 · 增量总行 · 增量已覆盖 · 增量覆盖率；按增量覆盖率升序（差的排前），无增量改动的文件不列。
- **未覆盖增量行 + 手工覆盖建议**：逐文件分组，列 `行号 + 源码`，每段配一条「如何手工覆盖」说明，并按「可达性 + 业务重要性」标优先级 🔴高（可达·主路径）/ 🟡中（可达·异常或边界分支）/ ⚪低-建议豁免（不可达死代码/无调用方法）；同一文件内按 🔴→🟡→⚪ 排序。

## 7. 错误处理

| 情形 | 处理 |
|------|------|
| 平台连接失败 | 提示先启动 test-platform，停止 |
| 目标分支无 run | 提示先在平台对该分支点「运行」，停止 |
| run 失败（status == `error`） | 输出 `error_msg` + 日志尾部摘要，停止 |
| 轮询超时（>5 分钟仍非终态） | 输出当前状态，提示稍后重试，停止 |
| 增量行数为 0 | 报告仍生成，说明「本分支无改动行或改动行均不可执行」 |

均显式提示，不静默失败。

## 8. 明确不做（YAGNI）

- 不在本地跑/解析 JaCoCo（完全依赖平台）。
- 不自动生成或写入测试代码（仅给手工覆盖建议）。
- 不触发平台运行（假设用户已在平台对该分支发起过运行）。
- 不做多分支对比、不做历史趋势。
