# QA 子项目③-1：阶段3 真实化（接 generate-test-cases）Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把 `qa-workflow` 阶段3（需求分析+用例设计）从 stub 换成真实接入——读 PRD/TRD（本地/`docs/`/飞书）+ SUT 代码，按 `generate-test-cases` 规则规划用例，产出契约合规的 `requirement_analysis.json` + `test_cases.json` + `TEST_CASES.xmind`。

**Architecture:** 新增自包含的 `gen_xmind.py`（从项目 `generate-test-cases` 的 xmind 脚本移植，改为 CLI：输入用例数据 JSON + 输出路径）。编辑 `qa-workflow/SKILL.md` 把阶段3 从"复制 stub"段落提出来，改成真实分析步骤，调 `gen_xmind.py` 出 xmind；同步更新 `e2e_check.py`（阶段3 产物不再强制 stub）。契约、状态机、其它阶段不变；无输入时降级回退 stub。

**Tech Stack:** Python3（gen_xmind.py，仅标准库 json/zipfile/uuid）、Markdown（SKILL.md 指令）、lark-doc（抓飞书 PRD/TRD）、② 的 validate_artifacts.py（契约校验）。

> **测试范式：** 唯一可单测的真代码是 `gen_xmind.py`（TDD，断言产出合法 xmind）。阶段3 的分析是 LLM 驱动（SKILL.md），靠 fixture 引导跑通 + `validate_artifacts.py --phase 3` 验收。命令用 `python3`，缺库时用 `/Users/tester/PycharmProjects/Ai学习/.venv/bin/python`。

---

## File Structure

| 文件 | 职责 |
|------|------|
| `.claude/plugins/qa-flow/skills/qa-workflow/scripts/gen_xmind.py`（新增） | 用例数据 JSON → XMind 2020+ 文件 |
| `.claude/plugins/qa-flow/skills/qa-workflow/scripts/tests/test_gen_xmind.py`（新增） | gen_xmind 单测 |
| `.claude/plugins/qa-flow/skills/qa-workflow/SKILL.md`（改） | 阶段3 段落真实化 |
| `.claude/plugins/qa-flow/skills/qa-workflow/scripts/tests/e2e_check.py`（改） | 阶段3 产物不再强制 stub |
| `.claude/plugins/qa-flow/README.md`（改） | 阶段3 说明更新为"已真实化" |

工作目录 `/Users/tester/PycharmProjects/Ai学习/`，分支 `feature/qa-flow-scaffolding`。**每次提交只 `git add` 指定路径，绝不 `git add -A`**（仓库有无关 `ecommerce/` 改动）。

---

## Task 1: gen_xmind.py（用例数据 → XMind）+ 单测（TDD）

**Files:**
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/scripts/gen_xmind.py`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/scripts/tests/test_gen_xmind.py`

- [ ] **Step 1: 写单测 test_gen_xmind.py**

写入 `.claude/plugins/qa-flow/skills/qa-workflow/scripts/tests/test_gen_xmind.py`：

```python
"""gen_xmind.py 单测：用例数据 JSON 生成合法 XMind；缺参数报用法。"""
import json
import os
import subprocess
import sys
import tempfile
import zipfile

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "gen_xmind.py")

SAMPLE = {
    "module": "用户模块",
    "func_cases": {
        "登录": {
            "正常场景": [{"id": "TC-F-001", "title": "正常登录", "priority": "P0",
                          "precondition": "已注册", "steps": "输入正确账号密码", "expected": "登录成功"}],
            "异常场景": [{"id": "TC-F-002", "title": "密码错误", "priority": "P1",
                          "precondition": "已注册", "steps": "输入错误密码", "expected": "提示密码错误"}],
        }
    },
    "api_cases": {
        "POST /api/login": {
            "正常场景": [{"id": "TC-A-001", "title": "登录接口正常", "priority": "P0",
                          "precondition": "账号存在", "params": "{\"phone\":\"1\",\"pwd\":\"x\"}", "expected": "200 code:0"}],
        }
    },
}


def test_generates_valid_xmind():
    with tempfile.TemporaryDirectory() as d:
        cd = os.path.join(d, "case_data.json")
        out = os.path.join(d, "TEST_CASES.xmind")
        with open(cd, "w", encoding="utf-8") as f:
            json.dump(SAMPLE, f, ensure_ascii=False)
        r = subprocess.run([sys.executable, SCRIPT, cd, out], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        assert zipfile.is_zipfile(out)
        with zipfile.ZipFile(out) as zf:
            names = zf.namelist()
            assert "content.json" in names and "manifest.json" in names
            content = json.loads(zf.read("content.json"))
        root = content[0]["rootTopic"]
        assert root["title"] == "用户模块"
        branches = [c["title"] for c in root["children"]["attached"]]
        assert any("功能" in b for b in branches), branches
        assert any("接口" in b for b in branches), branches


def test_missing_args_exits():
    r = subprocess.run([sys.executable, SCRIPT], capture_output=True, text=True)
    assert r.returncode != 0
    assert "用法" in (r.stdout + r.stderr)


if __name__ == "__main__":
    test_generates_valid_xmind()
    print("PASS test_generates_valid_xmind")
    test_missing_args_exits()
    print("PASS test_missing_args_exits")
    print("全部自测通过")
```

- [ ] **Step 2: 运行测试确认失败（gen_xmind.py 还不存在）**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习
.venv/bin/python .claude/plugins/qa-flow/skills/qa-workflow/scripts/tests/test_gen_xmind.py
```
Expected: 报错（FileNotFoundError 或 returncode!=0），因为 `gen_xmind.py` 尚未创建。

- [ ] **Step 3: 写 gen_xmind.py**

写入 `.claude/plugins/qa-flow/skills/qa-workflow/scripts/gen_xmind.py`：

```python
#!/usr/bin/env python3
"""从用例数据 JSON 生成 XMind 2020+ 文件（移植自项目 generate-test-cases 的 xmind 脚本，改为 CLI）。

用法: gen_xmind.py <case_data.json> <output.xmind>

case_data.json 结构:
{
  "module": "模块名",
  "func_cases": { "<功能点>": { "<场景类型>": [ {id,title,priority,precondition,steps,expected} ] } },
  "api_cases":  { "<METHOD /path>": { "<场景类型>": [ {id,title,priority,precondition,params,expected} ] } }
}
"""
import json
import os
import sys
import uuid
import zipfile


def uid():
    return uuid.uuid4().hex[:26]


def make_topic(title, children=None, labels=None):
    node = {"id": uid(), "class": "topic", "title": title}
    if labels:
        node["labels"] = labels
    if children:
        node["children"] = {"attached": children}
    return node


def make_leaf(title, priority, precondition, step_text, expected):
    return make_topic(
        title=title,
        labels=[priority] if priority else None,
        children=[
            make_topic(f"前置条件：{precondition}"),
            make_topic(step_text),
            make_topic(f"预期结果：{expected}"),
        ],
    )


def build_branch(branch_title, cases_dict, is_api=False):
    group_nodes = []
    for group_name, scenarios in cases_dict.items():
        scene_nodes = []
        for scenario_type, cases in scenarios.items():
            if not cases:
                continue
            case_nodes = []
            for case in cases:
                step_label = "请求参数" if is_api else "操作步骤"
                step_val = case.get("params", case.get("steps", ""))
                case_nodes.append(make_leaf(
                    title=f"{case.get('id', '')} · {case.get('title', '')}",
                    priority=case.get("priority", ""),
                    precondition=case.get("precondition", ""),
                    step_text=f"{step_label}：{step_val}",
                    expected=case.get("expected", ""),
                ))
            scene_nodes.append(make_topic(scenario_type, children=case_nodes))
        group_nodes.append(make_topic(group_name, children=scene_nodes))
    return make_topic(branch_title, children=group_nodes)


COMPAT_CONTENT_XML = b"""<?xml version="1.0" encoding="UTF-8" standalone="no"?><xmap-content xmlns="urn:xmind:xmap:xmlns:content:2.0" version="2.0"><sheet id="compat-stub"><topic id="compat-root"><title>This file requires XMind 2020 or later to open.</title></topic></sheet></xmap-content>"""


def build_xmind(case_data, output_path):
    module = case_data.get("module", "测试用例")
    func_branch = build_branch("🧪 功能测试", case_data.get("func_cases", {}), is_api=False)
    api_branch = build_branch("🔌 接口测试", case_data.get("api_cases", {}), is_api=True)
    root = make_topic(module, children=[func_branch, api_branch])
    root["structureClass"] = "org.xmind.ui.logic.right"
    sheet = {"id": uid(), "class": "sheet", "title": "Sheet 1", "rootTopic": root}
    content_bytes = json.dumps([sheet], ensure_ascii=False, indent=2).encode("utf-8")
    metadata_bytes = json.dumps(
        {"creator": {"name": "qa-workflow-gen_xmind", "version": "1.0.0"}}, ensure_ascii=False
    ).encode("utf-8")
    manifest_bytes = json.dumps(
        {"file-entries": {"content.json": {}, "content.xml": {}, "metadata.json": {}}}, ensure_ascii=False
    ).encode("utf-8")
    out_dir = os.path.dirname(os.path.abspath(output_path))
    os.makedirs(out_dir, exist_ok=True)
    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("content.json", content_bytes)
        zf.writestr("content.xml", COMPAT_CONTENT_XML)
        zf.writestr("metadata.json", metadata_bytes)
        zf.writestr("manifest.json", manifest_bytes)


def main():
    if len(sys.argv) < 3:
        sys.exit("用法: gen_xmind.py <case_data.json> <output.xmind>")
    with open(sys.argv[1], encoding="utf-8") as f:
        case_data = json.load(f)
    build_xmind(case_data, sys.argv[2])
    print(f"✅ 已生成 {sys.argv[2]}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: 运行测试确认通过**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习
.venv/bin/python .claude/plugins/qa-flow/skills/qa-workflow/scripts/tests/test_gen_xmind.py
```
Expected: `PASS test_generates_valid_xmind` + `PASS test_missing_args_exits` + `全部自测通过`。

- [ ] **Step 5: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add .claude/plugins/qa-flow/skills/qa-workflow/scripts/gen_xmind.py .claude/plugins/qa-flow/skills/qa-workflow/scripts/tests/test_gen_xmind.py
git commit -m "feat(qa-workflow): gen_xmind.py（用例数据→XMind）+ 单测，移植自 generate-test-cases"
```

---

## Task 2: SKILL.md 阶段3 真实化 + e2e_check 同步

**Files:**
- Modify: `.claude/plugins/qa-flow/skills/qa-workflow/SKILL.md`
- Modify: `.claude/plugins/qa-flow/skills/qa-workflow/scripts/tests/e2e_check.py`

- [ ] **Step 1: 改 SKILL.md——把阶段3 从 stub 组提出来，新增真实段落**

先 Read `.claude/plugins/qa-flow/skills/qa-workflow/SKILL.md`，定位 `### 阶段 3-9 占位（失败策略见下表）` 这一节。做两处修改：

(a) 把该节标题行 `### 阶段 3-9 占位（失败策略见下表）` 改为 `### 阶段 4-9 占位（失败策略见下表）`，并**删除**其中描述阶段3 的那条子项（以 `- 阶段3：` 开头、讲"复制 requirement_analysis.json / test_cases.json / 占位 TEST_CASES.xmind"的那一行）。

(b) 在该节**之前**插入下面这个新章节（一字不差）：

```markdown
### 阶段 3 需求分析+用例设计（真实；非阻断）

前置：阶段 2 须已 done（`repos/<SUT>/` 就绪），否则本阶段 `skipped` 并提示先过阶段 2。

1. 定位输入：
   - PRD/TRD：取 `qa-req.delivery.prd` / `delivery.trd`。本地路径→读；指向 `<需求>/docs/` 下文档→读；飞书 URL（含 `/wiki/` 或 `/docx/`，或飞书/lark 域名）→ 用 lark-doc 抓取（`docs +fetch --api-version v2 --doc <url> --doc-format markdown`）。抓取失败→告警，降级用本地 `docs/` + 代码。
   - SUT 代码：扫描 `repos/<delivery SUT>/` 的 Controller/Router（Java `@RestController`/类名含 Controller；Python `@router`/`@app.route`；Node `router.get/post/...`），提取端点（方法/路径/参数）。
2. 需求分析 → 写 `output/requirement_analysis.json`（信封 `status:"real"`，payload `summary` + `features[name/description]`，来自 PRD/TRD；无文档则 `summary` 写"无需求文档，基于代码推断"、`features` 为 `[]`）。
3. 用例规划（复用 generate-test-cases 规则）：功能用例每功能点出 正常(P0)/异常(P1)/边界(P1或P2)；接口用例每端点出 正常(P0)/异常(P1)，需认证端点必含"未授权"用例(P1)；编号 功能 `TC-F-001…`、接口 `TC-A-001…`。在内存构造 case_data：
   ```json
   {
     "module": "<需求名或模块名>",
     "func_cases": { "<功能点>": { "正常场景": [{"id":"","title":"","priority":"","precondition":"","steps":"","expected":""}], "异常场景": [], "边界场景": [] } },
     "api_cases":  { "<METHOD /path>": { "正常场景": [{"id":"","title":"","priority":"","precondition":"","params":"","expected":""}], "异常场景": [] } }
   }
   ```
4. 写 `output/test_cases.json`（信封 `status:"real"`，payload：`func_cases[]` = 从 case_data 扁平抽取所有场景的 `{id,title,priority}`；`api_cases[]` 同理；`xmind_path` = `"output/TEST_CASES.xmind"`）。
5. 生成 xmind：把 case_data 写到 `output/.case_data.json`，运行 `python3 <Base>/scripts/gen_xmind.py <需求>/output/.case_data.json <需求>/output/TEST_CASES.xmind`。
6. 校验 `validate_artifacts.py <需求>/output --phase 3`，3 产物合规 → 阶段 3 标 `done`。
7. 降级：无任何输入（无 PRD/TRD 且无可解析端点）或 gen_xmind 失败 → 本阶段 `skipped`，回退复制 stub（`requirement_analysis.json` / `test_cases.json` 用 `stubs/` 的 `status:"stub"` 版本并戳改 generated_at/req；`TEST_CASES.xmind` 写一行占位文字），记降级原因。
```

- [ ] **Step 2: 改 e2e_check.py——阶段3 产物不再强制 stub**

Read `.claude/plugins/qa-flow/skills/qa-workflow/scripts/tests/e2e_check.py`，找到"3-9 JSON 产物 status=stub"那段的文件名列表（Task 2/② review 后含 9 个）。**从该 stub-断言列表里删除** `requirement_analysis.json` 和 `test_cases.json`（阶段3 现在可产 real，这两个不应再被强制 stub）。保留其余 7 个（cr_context / api_changes / test_data_from_db / test_plan / backend_test_result / frontend_e2e_playbook / coverage_matrix）。

- [ ] **Step 3: 校验 SKILL frontmatter 与插件结构未坏**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习
python3 -c "
import yaml
t=open('.claude/plugins/qa-flow/skills/qa-workflow/SKILL.md',encoding='utf-8').read()
fm=yaml.safe_load(t.split('---',2)[1])
assert fm['name']=='qa-workflow' and fm['description']
assert '阶段 3 需求分析+用例设计（真实' in t, '缺真实化阶段3段落'
assert '阶段 4-9 占位' in t, '占位组标题没改成 4-9'
print('SKILL.md 阶段3 真实化 OK')
"
.venv/bin/python .claude/plugins/qa-flow/scripts/validate_plugin.py
```
Expected: `SKILL.md 阶段3 真实化 OK` + `全部校验通过`。

- [ ] **Step 4: 确认 e2e_check 改后仍能跑（用一个全 real 阶段3 + stub 其余的临时 output 自测）**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习
STUBS=.claude/plugins/qa-flow/skills/qa-workflow/stubs
PY=.venv/bin/python
TMP=$(mktemp -d)
# 阶段3 两产物造成 real
$PY -c "import json;json.dump({'phase':3,'generated_at':'t','status':'real','req':'d','payload':{'summary':'s','features':[]}},open('$TMP/requirement_analysis.json','w'))"
$PY -c "import json;json.dump({'phase':3,'generated_at':'t','status':'real','req':'d','payload':{'func_cases':[{'id':'TC-F-001','title':'x','priority':'P0'}],'api_cases':[],'xmind_path':'output/TEST_CASES.xmind'}},open('$TMP/test_cases.json','w'))"
# 其余阶段产物用 stub 戳记
for f in cr_context api_changes test_data_from_db test_plan backend_test_result frontend_e2e_playbook coverage_matrix; do
  $PY -c "import json;d=json.load(open('$STUBS/$f.json'));d['generated_at']='t';d['req']='d';json.dump(d,open('$TMP/$f.json','w'))"
done
cp "$STUBS/CR_REPORT.md" "$STUBS/QA_SUMMARY.md" "$TMP/"
echo "x" > "$TMP/TEST_CASES.xmind"; echo "x" > "$TMP/WORKFLOW_REPORT.md"
# 全终态状态文件
$PY -c "import json;json.dump({'req':'d','business':'b','current_phase':9,'phases':[{'id':i,'name':str(i),'status':'done','artifacts':[],'finished_at':'t'} for i in range(10)]},open('$TMP/.workflow_state.json','w'))"
$PY .claude/plugins/qa-flow/skills/qa-workflow/scripts/tests/e2e_check.py "$TMP"; echo "exit: $?"
rm -rf "$TMP"
```
Expected: `E2E 骨架断言通过`，exit 0（证明阶段3 为 real 时 e2e_check 不再误报）。

- [ ] **Step 5: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add .claude/plugins/qa-flow/skills/qa-workflow/SKILL.md .claude/plugins/qa-flow/skills/qa-workflow/scripts/tests/e2e_check.py
git commit -m "feat(qa-workflow): 阶段3 真实化（接 generate-test-cases 规则+gen_xmind）；e2e_check 同步"
```

---

## Task 3: README 更新 + 阶段3 fixture 验收

**Files:**
- Modify: `.claude/plugins/qa-flow/README.md`

- [ ] **Step 1: 更新 README 的阶段3 说明**

Read `.claude/plugins/qa-flow/README.md`，找到 qa-workflow 段落里"阶段 3-9 当前产出契约占位产物"那句，改为：

```
- 阶段 3（需求分析+用例设计）已真实化：读 PRD/TRD（本地/`docs/`/飞书链接经 lark-doc 抓）+ `repos/<SUT>` 代码，按 generate-test-cases 规则规划用例，产出真实 `requirement_analysis.json` / `test_cases.json` / `TEST_CASES.xmind`（无输入时降级回退 stub）。
- 阶段 4-9 当前产出 **契约占位产物**（`status:"stub"`），后续子项目逐个替换，契约不变。
```

- [ ] **Step 2: 阶段3 fixture 端到端验收（手动走查）**

> 阶段3 分析是 LLM 驱动，需在 Claude Code 会话里真实执行。沿用②的本地 git fixture，再加一份 PRD + 一个含端点的 controller。

2a. 准备 fixture（bash，在②的 fixture 基础上补 PRD + controller）：
```bash
cd /Users/tester/PycharmProjects/Ai学习
# 复用②的 fixture 造法（见 ② plan Task 6 Step 3b）建好 /tmp/qa-e2e/ws 后，补：
mkdir -p /tmp/qa-e2e/ws/biz/demo-req/docs
cat > /tmp/qa-e2e/ws/biz/demo-req/docs/PRD.md <<'MD'
# 登录需求
- 用户用手机号+密码登录
- 密码错误提示"密码错误"
- 连续错误5次锁定
MD
# 在 fixture SUT 工作副本里加一个 controller，并 push 到 feature/demo（示意；实际可在 clone 后的 repos/ecommerce 里加）
echo "fixture PRD 就绪：/tmp/qa-e2e/ws/biz/demo-req/docs/PRD.md"
```
并把 `qa-req.yaml` 的 `delivery.prd` 设为 `docs/PRD.md`（编辑 `/tmp/qa-e2e/ws/biz/demo-req/qa-req.yaml`）。

2b. 在 Claude Code 里（CWD=`/tmp/qa-e2e/ws`）执行 `/qa-workflow demo-req`，让它跑到阶段3 之后。

2c. 断言阶段3 真实产物（bash）：
```bash
cd /Users/tester/PycharmProjects/Ai学习
OUT=/tmp/qa-e2e/ws/biz/demo-req/output
.venv/bin/python .claude/plugins/qa-flow/skills/qa-workflow/scripts/validate_artifacts.py "$OUT" --phase 3 && echo "契约 OK"
.venv/bin/python -c "import json;d=json.load(open('$OUT/test_cases.json'));assert d['status']=='real';assert d['payload']['func_cases'] or d['payload']['api_cases'];print('test_cases real 且非空')"
.venv/bin/python -c "import zipfile;assert zipfile.is_zipfile('$OUT/TEST_CASES.xmind');print('xmind 合法 zip')"
```
Expected: `契约 OK` + `test_cases real 且非空` + `xmind 合法 zip`。

2d. 降级自测：把 `delivery.prd` 清空且让 `repos/ecommerce` 无可解析 controller，重跑阶段3，断言 `test_cases.json` 的 `status` 回退为 `stub`、阶段 3 在状态文件里为 `skipped`。

2e. 清理：`rm -rf /tmp/qa-e2e`。

- [ ] **Step 3: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add .claude/plugins/qa-flow/README.md
git commit -m "docs(qa-workflow): README 阶段3 标记为已真实化"
```

---

## 完成标准

- Task 1：`test_gen_xmind.py` 2/2 通过，`gen_xmind.py` 产出合法 XMind（zip 含 content.json/manifest.json，功能/接口两分支）。
- Task 2：SKILL.md 含"阶段 3 …（真实）"段落、占位组改为"阶段 4-9"；`validate_plugin.py` 仍全绿；e2e_check 对 real 阶段3 不误报。
- Task 3：fixture 端到端跑通——阶段3 产 real 3 产物、契约校验通过、xmind 合法；降级路径回退 stub + skipped。
- 契约（信封/字段）、状态机、阶段 4-9 的 stub 均不变；未误动 `ecommerce/` 等无关文件。
