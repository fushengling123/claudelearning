# Generate Test Cases Skill 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 创建 `/generate-test-cases` Claude Code Skill，能够读取任意项目的 PRD/TRD 文档，生成包含功能测试和接口测试两大分支的 `.xmind` 思维导图文件。

**Architecture:** Skill 文件（`~/.claude/skills/generate-test-cases.md`）内嵌完整 Python 脚本模板和执行指令；Claude 每次执行时读取文档、填充用例数据到脚本、运行 Python 生成 `.xmind`（ZIP + XML 格式）。

**Tech Stack:** Claude Code Skill（Markdown） · Python 3 标准库（`xml.etree.ElementTree`、`zipfile`、`uuid`、`os`）

---

## 文件清单

| 操作 | 文件路径 | 职责 |
|------|---------|------|
| 创建 | `~/.claude/skills/generate-test-cases.md` | Skill 主体，包含执行指令和 Python 脚本模板 |
| 创建（测试） | `/tmp/test_xmind_gen.py` | 验证 Python 脚本模板可正确生成 .xmind 文件 |
| 创建（产物） | `docs/test-cases/<模块名>-test-cases.xmind` | 每次运行的输出产物（由 Skill 生成） |

---

## Task 1：验证 Python XMind 生成脚本（RED-GREEN）

**Files:**
- Create: `/tmp/test_xmind_gen.py`
- Output: `/tmp/test-output.xmind`

- [ ] **Step 1：写验证脚本**

将以下内容写入 `/tmp/test_xmind_gen.py`：

```python
"""
验证 XMind 生成脚本：使用固定测试数据生成 .xmind，验证结构正确。
"""
import xml.etree.ElementTree as ET
import zipfile
import os
import uuid


def make_id():
    return str(uuid.uuid4())[:8]


MODULE_NAME = "【用户模块】"

FUNC_CASES = {
    "手机号登录": {
        "正常场景": [
            {
                "id": "TC-F-001",
                "title": "正确手机号和密码登录成功",
                "priority": "P0",
                "precondition": "用户已注册，账号状态正常",
                "steps": "输入正确手机号 13800000001 和密码 Test1234，点击登录",
                "expected": "登录成功，返回 JWT Token，跳转首页",
            }
        ],
        "异常场景": [
            {
                "id": "TC-F-002",
                "title": "密码错误登录失败",
                "priority": "P1",
                "precondition": "用户已注册",
                "steps": "输入正确手机号，输入错误密码，点击登录",
                "expected": "提示"密码错误"，停留在登录页",
            },
            {
                "id": "TC-F-003",
                "title": "手机号未注册",
                "priority": "P1",
                "precondition": "无",
                "steps": "输入未注册的手机号，点击登录",
                "expected": "提示"用户不存在"",
            },
        ],
        "边界场景": [
            {
                "id": "TC-F-004",
                "title": "手机号格式不合法",
                "priority": "P2",
                "precondition": "无",
                "steps": "输入非 11 位数字的手机号，点击登录",
                "expected": "提示"手机号格式不正确"",
            }
        ],
    }
}

API_CASES = {
    "POST /api/users/login": {
        "正常场景": [
            {
                "id": "TC-A-001",
                "title": "正确参数登录返回 Token",
                "priority": "P0",
                "precondition": "用户已注册",
                "params": '{"phone": "13800000001", "password": "Test1234"}',
                "expected": "HTTP 200，code:0，data.token 非空",
            }
        ],
        "异常场景": [
            {
                "id": "TC-A-002",
                "title": "密码错误返回 11003",
                "priority": "P1",
                "precondition": "用户已注册",
                "params": '{"phone": "13800000001", "password": "wrongpwd"}',
                "expected": "HTTP 401，code:11003，msg 包含"密码错误"",
            },
            {
                "id": "TC-A-003",
                "title": "缺少 phone 字段返回 400",
                "priority": "P1",
                "precondition": "无",
                "params": '{"password": "Test1234"}',
                "expected": "HTTP 400，参数校验失败",
            },
        ],
    }
}


def build_xmind():
    xmap = ET.Element("xmap-content", version="2.0")
    sheet = ET.SubElement(xmap, "sheet", id="sheet-1")
    root_topic = ET.SubElement(sheet, "topic", id="root")
    ET.SubElement(root_topic, "title").text = MODULE_NAME

    root_children = ET.SubElement(root_topic, "children")
    root_topics = ET.SubElement(root_children, "topics", type="attached")

    # ── 功能测试分支 ──
    func_branch = ET.SubElement(root_topics, "topic", id=make_id())
    ET.SubElement(func_branch, "title").text = "🧪 功能测试"
    func_children = ET.SubElement(func_branch, "children")
    func_topics = ET.SubElement(func_children, "topics", type="attached")

    func_count = 0
    for feature_name, scenarios in FUNC_CASES.items():
        feat_topic = ET.SubElement(func_topics, "topic", id=make_id())
        ET.SubElement(feat_topic, "title").text = feature_name
        feat_children = ET.SubElement(feat_topic, "children")
        feat_topics_el = ET.SubElement(feat_children, "topics", type="attached")

        for scenario_type, cases in scenarios.items():
            if not cases:
                continue
            scene_topic = ET.SubElement(feat_topics_el, "topic", id=make_id())
            ET.SubElement(scene_topic, "title").text = scenario_type
            scene_children = ET.SubElement(scene_topic, "children")
            scene_topics_el = ET.SubElement(scene_children, "topics", type="attached")

            for case in cases:
                tc_topic = ET.SubElement(scene_topics_el, "topic", id=make_id())
                ET.SubElement(tc_topic, "title").text = f"{case['id']} · {case['title']}"
                labels_el = ET.SubElement(tc_topic, "labels")
                ET.SubElement(labels_el, "label").text = case["priority"]
                tc_children = ET.SubElement(tc_topic, "children")
                tc_topics_el = ET.SubElement(tc_children, "topics", type="attached")
                for attr_text in [
                    f"前置条件：{case.get('precondition', '')}",
                    f"操作步骤：{case.get('steps', '')}",
                    f"预期结果：{case.get('expected', '')}",
                ]:
                    attr = ET.SubElement(tc_topics_el, "topic", id=make_id())
                    ET.SubElement(attr, "title").text = attr_text
                func_count += 1

    # ── 接口测试分支 ──
    api_branch = ET.SubElement(root_topics, "topic", id=make_id())
    ET.SubElement(api_branch, "title").text = "🔌 接口测试"
    api_children = ET.SubElement(api_branch, "children")
    api_topics = ET.SubElement(api_children, "topics", type="attached")

    api_count = 0
    for endpoint, scenarios in API_CASES.items():
        ep_topic = ET.SubElement(api_topics, "topic", id=make_id())
        ET.SubElement(ep_topic, "title").text = endpoint
        ep_children = ET.SubElement(ep_topic, "children")
        ep_topics_el = ET.SubElement(ep_children, "topics", type="attached")

        for scenario_type, cases in scenarios.items():
            if not cases:
                continue
            scene_topic = ET.SubElement(ep_topics_el, "topic", id=make_id())
            ET.SubElement(scene_topic, "title").text = scenario_type
            scene_children = ET.SubElement(scene_topic, "children")
            scene_topics_el = ET.SubElement(scene_children, "topics", type="attached")

            for case in cases:
                tc_topic = ET.SubElement(scene_topics_el, "topic", id=make_id())
                ET.SubElement(tc_topic, "title").text = f"{case['id']} · {case['title']}"
                labels_el = ET.SubElement(tc_topic, "labels")
                ET.SubElement(labels_el, "label").text = case["priority"]
                tc_children = ET.SubElement(tc_topic, "children")
                tc_topics_el = ET.SubElement(tc_children, "topics", type="attached")
                for attr_text in [
                    f"前置条件：{case.get('precondition', '')}",
                    f"请求参数：{case.get('params', '')}",
                    f"预期结果：{case.get('expected', '')}",
                ]:
                    attr = ET.SubElement(tc_topics_el, "topic", id=make_id())
                    ET.SubElement(attr, "title").text = attr_text
                api_count += 1

    return xmap, func_count, api_count


def main():
    xmap, func_count, api_count = build_xmind()

    xml_str = ET.tostring(xmap, encoding="unicode")
    xml_bytes = ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n" + xml_str).encode("utf-8")

    container_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0">
  <rootfiles>
    <rootfile full-path="content.xml"/>
  </rootfiles>
</container>"""

    output_path = "/tmp/test-output.xmind"
    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("content.xml", xml_bytes)
        zf.writestr("META-INF/container.xml", container_xml)

    # 验证：检查 ZIP 结构
    with zipfile.ZipFile(output_path, "r") as zf:
        names = zf.namelist()
        assert "content.xml" in names, "缺少 content.xml"
        assert "META-INF/container.xml" in names, "缺少 container.xml"
        content = zf.read("content.xml").decode("utf-8")
        assert "TC-F-001" in content, "功能用例未写入"
        assert "TC-A-001" in content, "接口用例未写入"
        assert "🧪 功能测试" in content, "功能测试分支缺失"
        assert "🔌 接口测试" in content, "接口测试分支缺失"
        assert "<label>P0</label>" in content, "优先级标签缺失"

    p0_func = sum(1 for feat in FUNC_CASES.values() for cases in feat.values() for c in cases if c["priority"] == "P0")
    p1_func = sum(1 for feat in FUNC_CASES.values() for cases in feat.values() for c in cases if c["priority"] == "P1")
    p2_func = func_count - p0_func - p1_func
    p0_api = sum(1 for ep in API_CASES.values() for cases in ep.values() for c in cases if c["priority"] == "P0")
    p1_api = api_count - p0_api

    print(f"✅ 验证通过：{output_path}")
    print(f"   ZIP 内容：{names}")
    print(f"📊 功能测试用例：{func_count} 条（P0: {p0_func} / P1: {p1_func} / P2: {p2_func}）")
    print(f"📊 接口测试用例：{api_count} 条（P0: {p0_api} / P1: {p1_api}）")
    print("🎉 所有断言通过，脚本模板可正确生成 XMind 文件")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2：运行验证脚本**

```bash
python3 /tmp/test_xmind_gen.py
```

预期输出：
```
✅ 验证通过：/tmp/test-output.xmind
   ZIP 内容：['content.xml', 'META-INF/container.xml']
📊 功能测试用例：4 条（P0: 1 / P1: 2 / P2: 1）
📊 接口测试用例：3 条（P0: 1 / P1: 2）
🎉 所有断言通过，脚本模板可正确生成 XMind 文件
```

若出现 `AssertionError`，检查 XML 结构是否正确写入。

- [ ] **Step 3：验证 ZIP 文件结构**

```bash
python3 -c "
import zipfile
with zipfile.ZipFile('/tmp/test-output.xmind') as zf:
    print('文件列表:', zf.namelist())
    xml = zf.read('content.xml').decode('utf-8')
    print('content.xml 前 300 字符:')
    print(xml[:300])
"
```

预期输出中 `content.xml` 开头应为：
```
<?xml version="1.0" encoding="UTF-8"?>
<xmap-content version="2.0"><sheet id="sheet-1">...
```

---

## Task 2：创建 Skill 文件

**Files:**
- Create: `~/.claude/skills/generate-test-cases.md`

- [ ] **Step 1：创建 skills 目录（若不存在）**

```bash
mkdir -p ~/.claude/skills
```

预期：无报错

- [ ] **Step 2：写入 Skill 文件**

将以下完整内容写入 `~/.claude/skills/generate-test-cases.md`：

````markdown
---
name: generate-test-cases
description: 根据项目 PRD/TRD 需求文档生成测试用例，输出可直接用 XMind 打开的 .xmind 文件。包含功能测试用例（手工）和接口测试用例（HTTP）两大分支。触发关键词：生成测试用例、测试用例、xmind、test cases。使用方式：/generate-test-cases [模块名]
---

# 生成测试用例（XMind 格式）

## 触发

用户输入 `/generate-test-cases [可选模块名]` 时执行本 Skill。

---

## Step 1：探索项目需求文档

按以下顺序扫描目录：`docs/prd/`、`docs/trd/`、`docs/`、根目录 `*.md`。

**若 ARGUMENTS 包含模块名：**
- 只读取文件名或内容中包含该关键词的 PRD 和 TRD 文档。
- PRD 和 TRD 若都存在，全部读取。

**若 ARGUMENTS 为空：**
- 列出所有找到的文档，格式如下，然后等待用户选择：

```
找到以下模块的需求文档，请输入序号选择要生成测试用例的模块：
1. 用户体系（docs/prd/PRD-01-用户体系.md）
2. 商品管理（docs/prd/PRD-02-商品管理.md）
...
```

---

## Step 2：读取代码（辅助参考，非正确性依据）

⚠️ **重要：代码仅用于确认接口路径和参数，不以代码逻辑判断需求正确性。**

1. 在项目中查找与该模块相关的 Controller / Router 文件。
   - Java Spring Boot：搜索 `@RestController` 或文件名含 `Controller`
   - Python FastAPI / Flask：搜索 `@router` 或 `@app.route`
   - Node.js：搜索 `router.get/post/put/delete`
2. 提取所有 HTTP 端点：请求方法、完整路径、请求参数/请求体字段。
3. 若找不到代码文件，跳过此步，仅基于文档生成用例。

---

## Step 3：规划测试用例（内部分析，不输出到终端）

基于文档内容，在内部规划以下结构（不要把规划过程打印出来）：

### 功能测试用例（手工测试）

每个功能点产出三类场景：
- **正常场景**：核心操作路径，功能缺失即为阻塞 → **P0**
- **异常场景**：错误输入、状态不符、权限不足等 → **P1**
- **边界场景**：格式校验、长度限制、特殊字符等 → **P1/P2**

每条用例必须包含：
- 前置条件（用户状态、数据准备）
- 操作步骤（具体到输入什么值、点击什么按钮）
- 预期结果（页面变化、提示文字、数据变更）

### 接口测试用例（HTTP 接口）

每个端点产出：
- **正常场景**：合法参数，验证 HTTP 状态码和响应体 → **P0**
- **异常场景**：非法参数、未认证、状态机约束违反等 → **P1**
- 需要认证的接口必须包含"未提供 Token"或"Token 无效"用例 → **P1**

### 优先级规则

| 优先级 | 标准 |
|--------|------|
| P0 | 核心正常流，功能缺失即阻塞 |
| P1 | 主要异常流、权限校验、业务规则边界 |
| P2 | 次要边界值、非核心路径、格式校验 |

### 用例编号规则

- 功能测试：`TC-F-001`、`TC-F-002`…（全局递增）
- 接口测试：`TC-A-001`、`TC-A-002`…（全局递增）

---

## Step 4：生成 Python 脚本并执行

根据 Step 3 的规划，将实际用例数据填入以下脚本模板，写入 `/tmp/gen_xmind.py`，然后执行。

**重要：将 `MODULE_NAME`、`FUNC_CASES`、`API_CASES` 替换为真实分析结果。**

```python
import xml.etree.ElementTree as ET
import zipfile
import os
import uuid


def make_id():
    return str(uuid.uuid4())[:8]


# =====================================================================
# ★ 将以下三个变量替换为实际分析结果 ★
# =====================================================================
MODULE_NAME = "【模块名称】"  # 如：【用户模块】

# 功能测试用例
# { "功能点名称": { "正常场景/异常场景/边界场景": [用例列表] } }
FUNC_CASES = {
    "功能点名称": {
        "正常场景": [
            {
                "id": "TC-F-001",
                "title": "用例标题",
                "priority": "P0",           # P0 / P1 / P2
                "precondition": "前置条件",
                "steps": "操作步骤",
                "expected": "预期结果",
            }
        ],
        "异常场景": [],
        "边界场景": [],
    }
}

# 接口测试用例
# { "METHOD /api/path": { "正常场景/异常场景": [用例列表] } }
API_CASES = {
    "POST /api/example": {
        "正常场景": [
            {
                "id": "TC-A-001",
                "title": "用例标题",
                "priority": "P0",
                "precondition": "前置条件",
                "params": '{"key": "value"}',
                "expected": "HTTP 200，code:0，data 包含...",
            }
        ],
        "异常场景": [],
    }
}
# =====================================================================


def build_xmind():
    xmap = ET.Element("xmap-content", version="2.0")
    sheet = ET.SubElement(xmap, "sheet", id="sheet-1")
    root_topic = ET.SubElement(sheet, "topic", id="root")
    ET.SubElement(root_topic, "title").text = MODULE_NAME

    root_children = ET.SubElement(root_topic, "children")
    root_topics = ET.SubElement(root_children, "topics", type="attached")

    # ── 功能测试分支 ──
    func_branch = ET.SubElement(root_topics, "topic", id=make_id())
    ET.SubElement(func_branch, "title").text = "🧪 功能测试"
    func_children = ET.SubElement(func_branch, "children")
    func_topics = ET.SubElement(func_children, "topics", type="attached")

    func_count = 0
    for feature_name, scenarios in FUNC_CASES.items():
        feat_topic = ET.SubElement(func_topics, "topic", id=make_id())
        ET.SubElement(feat_topic, "title").text = feature_name
        feat_children = ET.SubElement(feat_topic, "children")
        feat_topics_el = ET.SubElement(feat_children, "topics", type="attached")

        for scenario_type, cases in scenarios.items():
            if not cases:
                continue
            scene_topic = ET.SubElement(feat_topics_el, "topic", id=make_id())
            ET.SubElement(scene_topic, "title").text = scenario_type
            scene_children = ET.SubElement(scene_topic, "children")
            scene_topics_el = ET.SubElement(scene_children, "topics", type="attached")

            for case in cases:
                tc_topic = ET.SubElement(scene_topics_el, "topic", id=make_id())
                ET.SubElement(tc_topic, "title").text = f"{case['id']} · {case['title']}"
                labels_el = ET.SubElement(tc_topic, "labels")
                ET.SubElement(labels_el, "label").text = case["priority"]
                tc_children = ET.SubElement(tc_topic, "children")
                tc_topics_el = ET.SubElement(tc_children, "topics", type="attached")
                for attr_text in [
                    f"前置条件：{case.get('precondition', '')}",
                    f"操作步骤：{case.get('steps', '')}",
                    f"预期结果：{case.get('expected', '')}",
                ]:
                    attr = ET.SubElement(tc_topics_el, "topic", id=make_id())
                    ET.SubElement(attr, "title").text = attr_text
                func_count += 1

    # ── 接口测试分支 ──
    api_branch = ET.SubElement(root_topics, "topic", id=make_id())
    ET.SubElement(api_branch, "title").text = "🔌 接口测试"
    api_children = ET.SubElement(api_branch, "children")
    api_topics = ET.SubElement(api_children, "topics", type="attached")

    api_count = 0
    for endpoint, scenarios in API_CASES.items():
        ep_topic = ET.SubElement(api_topics, "topic", id=make_id())
        ET.SubElement(ep_topic, "title").text = endpoint
        ep_children = ET.SubElement(ep_topic, "children")
        ep_topics_el = ET.SubElement(ep_children, "topics", type="attached")

        for scenario_type, cases in scenarios.items():
            if not cases:
                continue
            scene_topic = ET.SubElement(ep_topics_el, "topic", id=make_id())
            ET.SubElement(scene_topic, "title").text = scenario_type
            scene_children = ET.SubElement(scene_topic, "children")
            scene_topics_el = ET.SubElement(scene_children, "topics", type="attached")

            for case in cases:
                tc_topic = ET.SubElement(scene_topics_el, "topic", id=make_id())
                ET.SubElement(tc_topic, "title").text = f"{case['id']} · {case['title']}"
                labels_el = ET.SubElement(tc_topic, "labels")
                ET.SubElement(labels_el, "label").text = case["priority"]
                tc_children = ET.SubElement(tc_topic, "children")
                tc_topics_el = ET.SubElement(tc_children, "topics", type="attached")
                for attr_text in [
                    f"前置条件：{case.get('precondition', '')}",
                    f"请求参数：{case.get('params', '')}",
                    f"预期结果：{case.get('expected', '')}",
                ]:
                    attr = ET.SubElement(tc_topics_el, "topic", id=make_id())
                    ET.SubElement(attr, "title").text = attr_text
                api_count += 1

    return xmap, func_count, api_count


def main():
    xmap, func_count, api_count = build_xmind()

    xml_str = ET.tostring(xmap, encoding="unicode")
    xml_bytes = ('<?xml version="1.0" encoding="UTF-8"?>\n' + xml_str).encode("utf-8")

    container_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0">
  <rootfiles>
    <rootfile full-path="content.xml"/>
  </rootfiles>
</container>"""

    output_dir = "docs/test-cases"
    os.makedirs(output_dir, exist_ok=True)
    safe_name = MODULE_NAME.strip("【】").replace(" ", "-")
    output_path = os.path.join(output_dir, f"{safe_name}-test-cases.xmind")

    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("content.xml", xml_bytes)
        zf.writestr("META-INF/container.xml", container_xml)

    p0_func = sum(1 for feat in FUNC_CASES.values() for cases in feat.values() for c in cases if c["priority"] == "P0")
    p1_func = sum(1 for feat in FUNC_CASES.values() for cases in feat.values() for c in cases if c["priority"] == "P1")
    p2_func = func_count - p0_func - p1_func
    p0_api = sum(1 for ep in API_CASES.values() for cases in ep.values() for c in cases if c["priority"] == "P0")
    p1_api = api_count - p0_api

    print(f"✅ 文件已生成：{output_path}")
    print(f"📊 功能测试用例：{func_count} 条（P0: {p0_func} / P1: {p1_func} / P2: {p2_func}）")
    print(f"📊 接口测试用例：{api_count} 条（P0: {p0_api} / P1: {p1_api}）")
    print()
    print("💡 用 XMind 打开：双击文件，或在 XMind 中选择 文件 → 打开")


if __name__ == "__main__":
    main()
```

**执行方式（在 Step 4 末尾，Claude 执行）：**

```bash
python3 /tmp/gen_xmind.py
```

---

## Step 5：输出摘要

脚本输出统计信息后，Claude 额外提示：

```
💡 文件已保存至 docs/test-cases/<模块名>-test-cases.xmind
   可直接双击用 XMind 打开，或通过 文件 → 打开 导入。
```
````

- [ ] **Step 3：确认文件已写入**

```bash
ls -la ~/.claude/skills/generate-test-cases.md
head -5 ~/.claude/skills/generate-test-cases.md
```

预期输出：
```
-rw-r--r--  1 tester  staff  ... ~/.claude/skills/generate-test-cases.md
---
name: generate-test-cases
description: 根据项目 PRD/TRD 需求文档生成测试用例...
```

---

## Task 3：端到端测试——生成用户模块测试用例

**Files:**
- Read: `docs/prd/PRD-01-用户体系.md`
- Read: `docs/trd/TRD-01-用户体系.md`
- Create: `docs/test-cases/用户模块-test-cases.xmind`

> 本 Task 模拟 Skill 执行流程，使用当前项目的用户模块文档进行完整测试。

- [ ] **Step 1：读取用户模块 PRD**

```bash
cat docs/prd/PRD-01-用户体系.md
```

仔细阅读，提取所有功能点。

- [ ] **Step 2：读取用户模块 TRD**

```bash
cat docs/trd/TRD-01-用户体系.md
```

提取所有 HTTP 接口（路径、方法、参数、错误码）。

- [ ] **Step 3：读取 Controller 代码（辅助）**

```bash
find . -name "*User*Controller*" -o -name "*user*controller*" 2>/dev/null | head -5
```

读取找到的 Controller 文件，确认接口路径和参数名称。

- [ ] **Step 4：生成包含真实用例的 Python 脚本**

基于 Step 1-3 读取的内容，将真实用例数据填入 `/tmp/gen_xmind.py`（使用 Task 2 中的脚本模板），要求：
- `MODULE_NAME` = `"【用户模块】"`
- `FUNC_CASES` 中至少包含：注册、登录、修改密码、退出登录 4 个功能点，每个功能点含正常+至少一个异常场景
- `API_CASES` 中包含所有从 PRD/TRD/代码中识别出的端点

- [ ] **Step 5：创建输出目录并执行脚本**

```bash
mkdir -p docs/test-cases
python3 /tmp/gen_xmind.py
```

预期输出（数量会根据实际用例浮动）：
```
✅ 文件已生成：docs/test-cases/用户模块-test-cases.xmind
📊 功能测试用例：XX 条（P0: X / P1: X / P2: X）
📊 接口测试用例：XX 条（P0: X / P1: X）
```

- [ ] **Step 6：验证生成的 .xmind 文件**

```bash
python3 -c "
import zipfile
with zipfile.ZipFile('docs/test-cases/用户模块-test-cases.xmind') as zf:
    print('✅ ZIP 结构正确，包含文件：', zf.namelist())
    content = zf.read('content.xml').decode('utf-8')
    print('✅ content.xml 大小：', len(content), '字符')
    checks = ['🧪 功能测试', '🔌 接口测试', 'TC-F-001', 'TC-A-001', 'P0', '前置条件']
    for c in checks:
        assert c in content, f'缺少内容：{c}'
        print(f'✅ 包含：{c}')
"
```

预期：全部打印 ✅，无 AssertionError。

- [ ] **Step 7：提交产物**

```bash
git add docs/test-cases/用户模块-test-cases.xmind
git commit -m "test: add 用户模块 XMind test cases via generate-test-cases skill

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```

---

## Task 4：提交 Skill 文件并收尾

**Files:**
- Commit: `~/.claude/skills/generate-test-cases.md`（用户目录，不在项目 git 中）
- Commit: `docs/superpowers/plans/2026-05-26-generate-test-cases.md`

> 注意：`~/.claude/skills/` 不在项目 git 仓库中，无需 git add。只需提交计划文档。

- [ ] **Step 1：提交实施计划**

```bash
git add docs/superpowers/plans/2026-05-26-generate-test-cases.md
git commit -m "docs: add generate-test-cases implementation plan

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```

- [ ] **Step 2：打印使用说明**

实施完成后，向用户输出：

```
🎉 generate-test-cases Skill 已就绪！

使用方式：
  /generate-test-cases           # 列出项目中所有模块，选择后生成
  /generate-test-cases 用户模块  # 直接生成指定模块的测试用例

输出文件：docs/test-cases/<模块名>-test-cases.xmind
团队成员使用：将 ~/.claude/skills/generate-test-cases.md 分发给团队，
             放入各自的 ~/.claude/skills/ 目录即可使用。
```

---

## 自审检查（实施前）

- [x] **规格覆盖**：Step 1（文档探索）、Step 2（代码辅助）、Step 3（用例规划）、Step 4（XMind 生成）、Step 5（摘要）全部对应规格章节
- [x] **占位符扫描**：所有步骤均包含完整代码，无 TBD/TODO
- [x] **类型一致性**：`FUNC_CASES` 结构在 Task 1 验证脚本、Task 2 Skill 模板、Task 3 端到端测试中保持一致
- [x] **通用性**：Skill 不硬编码模块名，Step 1 自动扫描 `docs/prd/` 和 `docs/trd/`
