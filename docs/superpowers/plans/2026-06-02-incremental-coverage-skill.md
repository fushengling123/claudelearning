# 增量覆盖率 skill（incremental-coverage）Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 新增一个 Claude Code skill `/incremental-coverage [分支名]`，消费 test-platform 的覆盖率 HTTP API，生成某分支的增量覆盖率 Markdown 报告，并对未覆盖的增量代码给出手工覆盖建议。

**Architecture:** 产物是一个纯 Markdown 指令文件 `.claude/skills/incremental-coverage/SKILL.md`。它指挥 Claude 按固定流程：用 `curl` 拉平台的 runs / run 详情 / 文件行级快照接口 → 用 `python3` 解析 JSON 提取增量数据与未覆盖行 → 读 `ecommerce` 源码生成手工覆盖建议 → 写出报告到 `docs/coverage/`。不在本地跑/解析 JaCoCo，不自动写测试代码。

**Tech Stack:** Markdown SKILL 文件、`curl`、`python3`（系统自带，仅做 JSON 解析）、git。

**测试方式说明：** 产物是 Markdown 指令而非可单测代码，因此用「对接真实平台 API 的契约验证 + 端到端 dry-run 产出真实样例报告并人工核对」代替 TDD 红绿循环。平台当前在线，含一条真实可用的 run：分支 `feature/dev`，run id=4，`diff_total=6 / diff_covered=2`，未覆盖增量行在 `ProductServiceImpl.java` 的 146/189/190/192 行。

**参考：** 同项目已有 skill 写法见 `.claude/skills/generate-test-cases/SKILL.md`；设计依据见 `docs/superpowers/specs/2026-06-02-incremental-coverage-skill-design.md`。

---

## File Structure

- Create: `.claude/skills/incremental-coverage/SKILL.md` —— 唯一交付物，承载全部流程指令。
- Create（运行时产物，非本计划手写）：`docs/coverage/<分支安全名>-run<rid>.md` —— skill 执行时生成的报告。Task 3 会真实产出一份用于验收。

---

## Task 1：契约验证（确认 4 个平台接口的真实返回形状）

写 SKILL.md 前，先用真实平台确认接口契约，避免把错的字段路径写进 skill。

**Files:** 无（只读验证）

- [ ] **Step 1：确认 runs 列表结构**

Run:
```bash
curl -s -m 5 'http://localhost:5174/api/coverage/runs?page=1&size=50' -H 'Accept: application/json' \
  | python3 -c "import sys,json;d=json.load(sys.stdin)['data'];print('total',d['total']);[print(i['id'],i['branch'],i['status'],'diff',i['diff_covered_lines'],'/',i['diff_total_lines'],i.get('diff_coverage')) for i in d['items']]"
```
Expected: 至少打印出一行 `4 feature/dev success diff 2 / 6 0.3333`。确认包裹为 `{code,msg,data}`，列表在 `data.items`，按 `id` 降序。

- [ ] **Step 2：确认 run 详情结构**

Run:
```bash
curl -s -m 5 'http://localhost:5174/api/coverage/runs/4' -H 'Accept: application/json' \
  | python3 -c "import sys,json;d=json.load(sys.stdin)['data'];print('run keys:',sorted(d['run'].keys()));print('files:',len(d['files']));[print(f['id'],f['path'],f['diff_covered_lines'],'/',f['diff_total_lines']) for f in d['files'] if f['diff_total_lines']>0]"
```
Expected: `data.run` 含 `line_coverage/diff_coverage/diff_total_lines/diff_covered_lines/commit/base_commit` 等字段；打印出 `1116 com/ecommerce/product/service/impl/ProductServiceImpl.java 2 / 6`。

- [ ] **Step 3：确认文件行级快照结构**

Run:
```bash
curl -s -m 5 'http://localhost:5174/api/coverage/runs/4/files/1116' -H 'Accept: application/json' \
  | python3 -c "import sys,json;d=json.load(sys.stdin)['data'];print('data keys:',sorted(d.keys()));[print(r['n'],r['status'],'|',r['text']) for r in d['lines'] if r['changed']]"
```
Expected: `data keys` 含 `lines`；行级数组在 `data.lines`；打印出 144(covered)/145(covered)/146(missed)/189(missed)/190(missed)/192(missed) 等改动行。**确认未覆盖增量行判定 = `changed==true and status=="missed"`。**

- [ ] **Step 4：确认日志接口（失败 run 用）**

Run:
```bash
curl -s -m 5 'http://localhost:5174/api/coverage/runs/4/log' -H 'Accept: application/json' \
  | python3 -c "import sys,json;print('log key present:', 'log' in json.load(sys.stdin)['data'])"
```
Expected: `log key present: True`。

---

## Task 2：编写 SKILL.md

**Files:**
- Create: `.claude/skills/incremental-coverage/SKILL.md`

> 说明：产物是单一指令文档，逻辑上不可拆成独立可验证的小代码单元，因此本任务一次写出完整文件（内容已在下方给全，无占位符），由 Task 3 的端到端 dry-run 验证其正确性。

- [ ] **Step 1：创建目录并写入完整 SKILL.md**

写入 `.claude/skills/incremental-coverage/SKILL.md`，内容完全如下：

````markdown
---
name: incremental-coverage
description: 从 test-platform 覆盖率平台拉取某分支的运行记录，生成该分支的增量覆盖率 Markdown 报告，并对未覆盖的增量代码给出手工覆盖建议。触发关键词：增量覆盖率、覆盖率报告、incremental coverage、增量覆盖。使用方式：/incremental-coverage [分支名]
---

# 增量覆盖率报告（incremental-coverage）

## 触发

用户输入 `/incremental-coverage [可选分支名]` 时执行本 Skill。

## 配置

- 平台地址 `BASE`：默认 `http://localhost:5174`。若覆盖率平台跑在别的地址/端口，把下面所有命令里的 `http://localhost:5174` 替换掉。
- 所有接口返回统一包裹 `{"code":0,"msg":"success","data":...}`，下文只描述 `data` 部分。

---

## Step 1：确定目标分支

- 若用户在 `/incremental-coverage` 后带了参数，用该参数作为目标分支名。
- 若没带参数，取当前 git 分支：

```bash
git -C ecommerce rev-parse --abbrev-ref HEAD
```

记目标分支为 `BRANCH`。

---

## Step 2：找到该分支最新的一条运行记录（run）

```bash
curl -s -m 5 'http://localhost:5174/api/coverage/runs?page=1&size=50' -H 'Accept: application/json'
```

- **若 curl 失败 / 无响应**：告诉用户「覆盖率平台（test-platform）未启动或地址不对，请先启动平台再重试」，**停止**。
- 在返回的 `data.items` 里筛 `branch == BRANCH` 的记录。列表已按 `id` 降序，取**第一条**即该分支最新的 run，记其 `id` 为 `RID`、`status` 为 `STATUS`。
- **若筛不到任何记录**：告诉用户「分支 `BRANCH` 在覆盖率平台没有运行记录，请先到平台对该分支点『运行』后再用本命令」，**停止**。

用如下命令一步取出 RID 与 STATUS（把 `feature/dev` 换成 BRANCH）：

```bash
curl -s -m 5 'http://localhost:5174/api/coverage/runs?page=1&size=50' -H 'Accept: application/json' \
  | python3 -c "import sys,json;b='feature/dev';xs=[i for i in json.load(sys.stdin)['data']['items'] if i['branch']==b];print('NOTFOUND' if not xs else str(xs[0]['id'])+' '+xs[0]['status'])"
```

---

## Step 3：根据状态决定下一步

判断 `STATUS`：

- `success` → 进入 Step 4。
- `failed` → 取日志，输出错误后停止：

  ```bash
  curl -s -m 5 'http://localhost:5174/api/coverage/runs/RID/log' -H 'Accept: application/json' \
    | python3 -c "import sys,json;print(json.load(sys.stdin)['data']['log'][-2000:])"
  ```

  把 run 的 `error_msg` 和日志尾部摘要告诉用户，**停止**。
- **其它（运行中 / 排队等非终态）** → **每 10 秒重新执行 Step 2 刷新该 run 的状态**，直到变成 `success` 或 `failed`。最多刷新 30 次（约 5 分钟）；仍未终结则告诉用户「运行尚未完成，请稍后重试」，**停止**。

  每次轮询前等待：

  ```bash
  sleep 10
  ```

---

## Step 4：拉取增量明细

```bash
curl -s -m 5 'http://localhost:5174/api/coverage/runs/RID' -H 'Accept: application/json'
```

从 `data.run` 取概览字段：`branch, commit, base_commit, total_lines, covered_lines, line_coverage, diff_total_lines, diff_covered_lines, diff_coverage, duration_ms, started_at, finished_at`。

从 `data.files` 取每个文件的：`id, path, total_lines, covered_lines, line_coverage, diff_total_lines, diff_covered_lines, diff_coverage`。

**只保留 `diff_total_lines > 0` 的文件**（有增量改动行的文件）。

---

## Step 5：取出未覆盖的增量行

对「有未覆盖增量行」的文件（即 `diff_total_lines > diff_covered_lines`），逐个拉行级快照（把 `FID` 换成该文件的 `id`）：

```bash
curl -s -m 5 'http://localhost:5174/api/coverage/runs/RID/files/FID' -H 'Accept: application/json' \
  | python3 -c "import sys,json;[print(r['n'],'|',r['text']) for r in json.load(sys.stdin)['data']['lines'] if r['changed'] and r['status']=='missed']"
```

返回的 `data.lines` 是行数组，每行 `{n, status, changed, text}`。

**未覆盖增量行 = `changed == true 且 status == "missed"`。** 收集这些行的行号与源码。

---

## Step 6：生成手工覆盖建议

对每个未覆盖增量行（或相邻的一段未覆盖代码块），打开 `ecommerce` 里对应源码文件（`data.files[].path` 形如 `com/ecommerce/.../Xxx.java`，实际路径是 `ecommerce/src/main/java/<path>`）读取上下文，判断这行属于：

- 哪个方法 / 接口；
- 进入它需要满足什么条件分支、什么入参、什么前置状态（如订单状态、库存值、是否管理员等，参考 CLAUDE.md 的业务规则与错误码）；
- 是异常路径、空集合分支，还是从未被调用的方法。

然后给出**具体怎么手工覆盖**的步骤，例如：「调用 `GET /api/products/{id}` 且传一个不存在的 id，使其走进 `PRODUCT_NOT_FOUND` 分支」。**不要自动写或修改测试代码**——只产出可操作的手工步骤建议。

---

## Step 7：生成报告文件

把分支名里的 `/` 等不适合做文件名的字符替换为 `-`，得到 `BRANCH_SAFE`。写报告到：

```
docs/coverage/<BRANCH_SAFE>-run<RID>.md
```

报告内容按下面结构（用真实数值填充）：

```markdown
# 增量覆盖率报告：<BRANCH>（run #<RID>）

## 概览

- 分支：<BRANCH>
- commit：<commit> （base：<base_commit>）
- 全量行覆盖率：<line_coverage 百分比>（<covered_lines>/<total_lines>）
- **增量行覆盖率：<diff_coverage 百分比>（<diff_covered_lines>/<diff_total_lines>）**
- 增量未覆盖行数：<diff_total_lines - diff_covered_lines>
- 运行耗时：<duration_ms> ms ｜ 完成时间：<finished_at>

## 按文件增量明细

| 文件 | 增量总行 | 增量已覆盖 | 增量覆盖率 |
|------|---------|-----------|-----------|
| ...（仅列 diff_total_lines>0 的文件，按增量覆盖率升序，差的在前） |

## 未覆盖的增量行与手工覆盖建议

### <文件 path>

- 行 <n>：`<源码>`
  - 手工覆盖建议：<具体步骤>
- ...
```

写完后在对话里告诉用户报告文件路径。

---

## 错误处理速查

| 情形 | 处理 |
|------|------|
| 平台连接失败 | 提示先启动 test-platform，停止 |
| 分支无 run | 提示先在平台对该分支点「运行」，停止 |
| run 失败 | 输出 error_msg + 日志尾部，停止 |
| 轮询超时（>5 分钟） | 提示稍后重试，停止 |
| 增量行数为 0 | 仍生成报告，写明「本分支无改动行或改动行均不可执行」 |
````

- [ ] **Step 2：确认文件已写入且 frontmatter 合法**

Run:
```bash
head -5 .claude/skills/incremental-coverage/SKILL.md
```
Expected: 前两行之间是 `---`，含 `name: incremental-coverage` 与 `description:` 行。

- [ ] **Step 3：提交**

```bash
git add .claude/skills/incremental-coverage/SKILL.md
git commit -m "feat(coverage): incremental-coverage skill —— 增量覆盖率报告 + 手工覆盖建议"
```

---

## Task 3：端到端 dry-run 验收（用真实 run #4 走一遍流程）

按 SKILL.md 的步骤对 `feature/dev` 实跑一遍，产出真实报告并核对数字，证明 skill 流程正确。

**Files:**
- Create: `docs/coverage/feature-dev-run4.md`（验收产物）

- [ ] **Step 1：按 Step 2 定位 run**

Run:
```bash
curl -s -m 5 'http://localhost:5174/api/coverage/runs?page=1&size=50' -H 'Accept: application/json' \
  | python3 -c "import sys,json;b='feature/dev';xs=[i for i in json.load(sys.stdin)['data']['items'] if i['branch']==b];print(xs[0]['id'],xs[0]['status'])"
```
Expected: `4 success`。

- [ ] **Step 2：按 Step 4 取增量概览与文件明细**

Run:
```bash
curl -s -m 5 'http://localhost:5174/api/coverage/runs/4' -H 'Accept: application/json' \
  | python3 -c "import sys,json;d=json.load(sys.stdin)['data'];r=d['run'];print('diff', r['diff_covered_lines'],'/',r['diff_total_lines'], r['diff_coverage']);[print(f['id'],f['path']) for f in d['files'] if f['diff_total_lines']>0]"
```
Expected: `diff 2 / 6 0.3333` 且列出 `1116 com/ecommerce/product/service/impl/ProductServiceImpl.java`。

- [ ] **Step 3：按 Step 5 取未覆盖增量行**

Run:
```bash
curl -s -m 5 'http://localhost:5174/api/coverage/runs/4/files/1116' -H 'Accept: application/json' \
  | python3 -c "import sys,json;[print(r['n'],'|',r['text']) for r in json.load(sys.stdin)['data']['lines'] if r['changed'] and r['status']=='missed']"
```
Expected: 输出 4 行，行号 146、189、190、192。

- [ ] **Step 4：读源码生成手工覆盖建议**

Run:
```bash
sed -n '140,195p' ecommerce/src/main/java/com/ecommerce/product/service/impl/ProductServiceImpl.java
```
Expected: 看到 146 行的 `throw new BusinessException(ErrorCode.PRODUCT_NOT_FOUND)`（恒为 false 的死分支）与 188 行起的 `unusedDemoTag`（无人调用的方法）。据此为每条未覆盖行写出手工覆盖建议（例：146 行因 `viewer.isEmpty()` 恒为 false 实际不可达，需说明；`unusedDemoTag` 整段因无调用方而未覆盖，需说明覆盖它要先有调用点）。

- [ ] **Step 5：按 Step 7 生成报告文件**

把上面取到的真实数字与建议，写成 `docs/coverage/feature-dev-run4.md`，结构遵循 SKILL.md 的报告模板。

- [ ] **Step 6：核对报告**

Run:
```bash
cat docs/coverage/feature-dev-run4.md
```
Expected: 概览显示「增量行覆盖率 33.33%（2/6）」「增量未覆盖行数 4」；文件明细表含 ProductServiceImpl 一行；未覆盖行清单含 146/189/190/192 且每行有手工覆盖建议。

- [ ] **Step 7：提交验收产物**

```bash
git add docs/coverage/feature-dev-run4.md
git commit -m "test(coverage): incremental-coverage skill 端到端 dry-run 样例报告(feature/dev run#4)"
```

---

## Self-Review 结果

- **Spec 覆盖**：Step1 定分支→spec§5.1；Step2 找 run + 连接/无 run 错误→spec§5.2/§7；Step3 状态轮询/失败→spec§5.3/§7；Step4 增量明细→spec§5.4；Step5 未覆盖行判定→spec§4/§5.5；Step6 手工建议→spec§5.6；Step7 报告落盘+结构→spec§5.7/§6；错误处理速查→spec§7；不做项→spec§8。无遗漏。
- **占位符**：SKILL.md 全文给全，命令均为可执行真实命令，无 TBD/TODO。
- **类型/字段一致**：runs 列表用 `data.items`，run 详情用 `data.run`/`data.files`，文件快照用 `data.lines`（已据真实接口更正，spec 同步修正）；未覆盖判定统一为 `changed && status=="missed"`，前后一致。
