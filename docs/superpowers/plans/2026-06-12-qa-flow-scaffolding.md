# QA 全流程子项目① 脚手架（qa-flow 插件）Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建 `qa-flow` Claude Code 插件的脚手架部分——`new-business` / `new-req` 两个向导 skill + 三份配置模板 + 插件清单，供其他团队经 marketplace 安装。

**Architecture:** 插件源码位于 `.claude/plugins/qa-flow/`，按 Claude Code 插件规范组织（`.claude-plugin/plugin.json` + `skills/`）。模板作为各 skill 的 supporting files 放在 `skills/<name>/templates/`，skill 运行时用注入的 Base directory 定位模板（规避 `${CLAUDE_PLUGIN_ROOT}` 在 skill bash 中失效的 bug #9354）。skill 用逐项问答向导收集配置、只做格式校验、写出 YAML。

**Tech Stack:** Markdown（SKILL.md）、YAML（配置模板）、JSON（plugin.json / marketplace.json）、Python3 + PyYAML（验收校验脚本）。

> **测试范式说明：** 本子项目产物是「给 LLM 的指令 + 配置文件」，无传统单元可测的运行时逻辑。因此用 `scripts/validate_plugin.py` 作为可重复运行的自动化校验（覆盖 spec §4.2 第 1、2 项：JSON/YAML 合法性 + 结构必填字段 + ecommerce 示例约束），每个产物落盘后立即校验；最后一个任务做端到端冒烟手动走查（spec §4.2 第 3 项）。

---

## File Structure

| 文件 | 职责 |
|------|------|
| `.claude/plugins/qa-flow/.claude-plugin/plugin.json` | 插件清单：name/description/version |
| `.claude/plugins/qa-flow/.claude-plugin/marketplace.json` | 使本仓库自身可作为 marketplace 被 add |
| `.claude/plugins/qa-flow/scripts/validate_plugin.py` | 自动化验收：校验清单 JSON、模板 YAML、SKILL frontmatter、ecommerce 示例约束 |
| `.claude/plugins/qa-flow/skills/new-business/SKILL.md` | new-business 向导指令 |
| `.claude/plugins/qa-flow/skills/new-business/templates/config.blank.yaml` | 空白业务配置模板（带注释） |
| `.claude/plugins/qa-flow/skills/new-business/templates/config.ecommerce.yaml` | 内置 ecommerce 示例 |
| `.claude/plugins/qa-flow/skills/new-req/SKILL.md` | new-req 向导指令 |
| `.claude/plugins/qa-flow/skills/new-req/templates/qa-req.blank.yaml` | 空白需求配置模板（带注释） |
| `.claude/plugins/qa-flow/README.md` | 安装/使用说明 |

所有路径相对仓库根 `/Users/tester/PycharmProjects/Ai学习/`。

---

## Task 1: 验收校验脚本（测试先行）

**Files:**
- Create: `.claude/plugins/qa-flow/scripts/validate_plugin.py`

- [ ] **Step 1: 写校验脚本**

把以下内容写入 `.claude/plugins/qa-flow/scripts/validate_plugin.py`：

```python
#!/usr/bin/env python3
"""校验 qa-flow 插件结构、清单、skill frontmatter 与模板。
全部通过 exit 0；否则打印失败项并 exit 1。"""
import json
import os
import sys

try:
    import yaml
except ImportError:
    print("FAIL: 需要 PyYAML（pip install pyyaml）")
    sys.exit(1)

# 插件根 = 本脚本上一级目录
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []


def check(cond, msg):
    if not cond:
        errors.append(msg)


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_yaml(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


# 1) plugin.json
pj_path = os.path.join(ROOT, ".claude-plugin", "plugin.json")
check(os.path.isfile(pj_path), f"缺少 {pj_path}")
if os.path.isfile(pj_path):
    try:
        pj = load_json(pj_path)
        check(bool(pj.get("name")), "plugin.json: 缺少非空 name")
        check(bool(pj.get("description")), "plugin.json: 缺少非空 description")
    except json.JSONDecodeError as e:
        errors.append(f"plugin.json 不是合法 JSON: {e}")

# 2) marketplace.json
mp_path = os.path.join(ROOT, ".claude-plugin", "marketplace.json")
check(os.path.isfile(mp_path), f"缺少 {mp_path}")
if os.path.isfile(mp_path):
    try:
        mp = load_json(mp_path)
        check(bool(mp.get("name")), "marketplace.json: 缺少 name")
        owner = mp.get("owner")
        check(isinstance(owner, dict) and bool(owner.get("name")),
              "marketplace.json: 缺少 owner.name")
        plugins = mp.get("plugins")
        check(isinstance(plugins, list) and len(plugins) >= 1,
              "marketplace.json: plugins 必须是非空列表")
    except json.JSONDecodeError as e:
        errors.append(f"marketplace.json 不是合法 JSON: {e}")

# 3) skill SKILL.md + frontmatter description
EXPECTED_SKILLS = ["new-business", "new-req"]
for skill in EXPECTED_SKILLS:
    sk = os.path.join(ROOT, "skills", skill, "SKILL.md")
    check(os.path.isfile(sk), f"缺少 skills/{skill}/SKILL.md")
    if os.path.isfile(sk):
        text = open(sk, encoding="utf-8").read()
        parts = text.split("---", 2)
        if len(parts) < 3 or parts[0].strip() != "":
            errors.append(f"{skill}/SKILL.md: 缺少起始 frontmatter")
        else:
            try:
                fm = yaml.safe_load(parts[1]) or {}
                check(bool(fm.get("description")),
                      f"{skill}/SKILL.md: frontmatter 缺少 description")
            except yaml.YAMLError as e:
                errors.append(f"{skill}/SKILL.md frontmatter 不是合法 YAML: {e}")

# 4) 模板合法 YAML
TEMPLATES = [
    "skills/new-business/templates/config.blank.yaml",
    "skills/new-business/templates/config.ecommerce.yaml",
    "skills/new-req/templates/qa-req.blank.yaml",
]
for rel in TEMPLATES:
    p = os.path.join(ROOT, rel)
    check(os.path.isfile(p), f"缺少 {rel}")
    if os.path.isfile(p):
        try:
            load_yaml(p)
        except yaml.YAMLError as e:
            errors.append(f"{rel} 不是合法 YAML: {e}")

# 5) ecommerce 示例结构约束
ec = os.path.join(ROOT, "skills/new-business/templates/config.ecommerce.yaml")
if os.path.isfile(ec):
    try:
        data = load_yaml(ec) or {}
        check(bool((data.get("business") or {}).get("name")),
              "ecommerce 示例: business.name 不能为空")
        autos = data.get("autotest") or []
        check(any(a.get("name") == "api_test" for a in autos),
              "ecommerce 示例: autotest 必须包含 api_test")
        check(not any(a.get("name") == "ui_test" for a in autos),
              "ecommerce 示例: autotest 不得包含 ui_test")
        envs = [e.get("env") for e in (data.get("environments") or [])]
        check(data.get("default_env") in envs,
              "ecommerce 示例: default_env 必须在 environments 内")
        reg = [r.get("name") for r in (data.get("repos_registry") or [])]
        check("ecommerce" in reg,
              "ecommerce 示例: repos_registry 必须包含 ecommerce")
    except yaml.YAMLError as e:
        errors.append(f"ecommerce 示例解析失败: {e}")

if errors:
    print("校验失败:")
    for e in errors:
        print("  -", e)
    sys.exit(1)
print("全部校验通过")
sys.exit(0)
```

- [ ] **Step 2: 运行校验，确认它因产物缺失而失败**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习 && python3 .claude/plugins/qa-flow/scripts/validate_plugin.py
```
Expected: FAIL，退出码 1，打印一串「缺少 …」（plugin.json、marketplace.json、两个 SKILL.md、三份模板均缺失）。

> 若提示「需要 PyYAML」：先 `python3 -m pip install pyyaml`（项目 `.venv` 通常已有；也可用 `/Users/tester/PycharmProjects/Ai学习/.venv/bin/python` 代替 `python3` 运行本脚本，后续命令同理）。

- [ ] **Step 3: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add .claude/plugins/qa-flow/scripts/validate_plugin.py
git commit -m "test(qa-flow): 插件验收校验脚本（清单/模板/frontmatter/示例约束）"
```

---

## Task 2: 插件清单（plugin.json + marketplace.json）

**Files:**
- Create: `.claude/plugins/qa-flow/.claude-plugin/plugin.json`
- Create: `.claude/plugins/qa-flow/.claude-plugin/marketplace.json`

- [ ] **Step 1: 写 plugin.json**

写入 `.claude/plugins/qa-flow/.claude-plugin/plugin.json`：

```json
{
  "name": "qa-flow",
  "description": "QA 全流程测试脚手架：new-business / new-req 向导，生成业务级与需求级配置，供后续 qa-workflow 编排器消费。",
  "version": "0.1.0",
  "author": {
    "name": "QA Team"
  }
}
```

- [ ] **Step 2: 写 marketplace.json**

写入 `.claude/plugins/qa-flow/.claude-plugin/marketplace.json`：

```json
{
  "name": "qa-flow-marketplace",
  "owner": {
    "name": "QA Team"
  },
  "plugins": [
    {
      "name": "qa-flow",
      "source": "./",
      "description": "QA 全流程测试脚手架（子项目①：new-business / new-req + 配置模板）"
    }
  ]
}
```

> `source: "./"` 表示插件就在本 marketplace 仓库根。安装方使用 `/plugin marketplace add <指向 .claude/plugins/qa-flow 的路径或仓库>`，该目录下的 `.claude-plugin/plugin.json` 即被识别。

- [ ] **Step 3: 校验两份 JSON 合法**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习
python3 -m json.tool .claude/plugins/qa-flow/.claude-plugin/plugin.json > /dev/null && echo "plugin.json OK"
python3 -m json.tool .claude/plugins/qa-flow/.claude-plugin/marketplace.json > /dev/null && echo "marketplace.json OK"
```
Expected: 打印 `plugin.json OK` 和 `marketplace.json OK`，无 JSON 错误。

- [ ] **Step 4: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add .claude/plugins/qa-flow/.claude-plugin/plugin.json .claude/plugins/qa-flow/.claude-plugin/marketplace.json
git commit -m "feat(qa-flow): 插件清单 plugin.json + marketplace.json"
```

---

## Task 3: new-business 模板（空白 + ecommerce 示例）

**Files:**
- Create: `.claude/plugins/qa-flow/skills/new-business/templates/config.blank.yaml`
- Create: `.claude/plugins/qa-flow/skills/new-business/templates/config.ecommerce.yaml`

- [ ] **Step 1: 写空白业务模板 config.blank.yaml**

写入 `.claude/plugins/qa-flow/skills/new-business/templates/config.blank.yaml`：

```yaml
# ═══════════════════════════════════════════
# QA 业务级配置（每个业务填一次，多需求长期复用）
# 由 new-business 向导生成；可手动编辑
# ═══════════════════════════════════════════

business:
  name: ""                 # 业务名（必填，将作为业务目录名）
  department: ""           # 部门（可选）

# 自动化测试代码所在仓库（接口/E2E 框架本身），可多个
autotest:
  - name: ""               # 框架名，如 api_test
    type: "backend"        # backend | front
    url: ""                # git 地址
    branch: "develop"      # 默认分支
    test_path: "testcases/<需求名>/"   # 用例落盘路径模式

# 测试环境（可多套）
environments:
  - env: "test-1"
    description: ""
    urls:
      - { name: "c_end", url: "", description: "C端用户页面" }
      - { name: "admin", url: "", description: "管理后台" }

# 被测代码仓库注册表（SUT），可多个
repos_registry:
  - name: ""               # 仓库名（需求里按此名引用）
    type: "backend"        # backend | front | proto
    url: ""
    base_branch: "master"

# 数据库映射（造数/校验用，可选）
databases:
  - { db: "", description: "" }

# 长期存在的平台地址（全部可选，不填不报错）
services:
  coverage_platform: ""    # test-platform 覆盖率平台地址，供增量覆盖率用

default_env: "test-1"      # 默认环境（必须是上面 environments 里的某个 env）
```

- [ ] **Step 2: 写 ecommerce 示例 config.ecommerce.yaml**

写入 `.claude/plugins/qa-flow/skills/new-business/templates/config.ecommerce.yaml`：

```yaml
# ═══════════════════════════════════════════
# QA 业务级配置 · ecommerce 现成示例
# new-business 选「基于 ecommerce 示例预填」时作为默认值来源
# ═══════════════════════════════════════════

business:
  name: "电商演示系统"
  department: "QA"

autotest:
  - name: "api_test"
    type: "backend"
    url: "git@gitee.com:xiaoxiaoshuai/api_test.git"
    branch: "develop"
    test_path: "testcases/<需求名>/"

environments:
  - env: "test-1"
    description: "本地测试环境"
    urls:
      - { name: "c_end", url: "http://localhost:5173/", description: "C端用户页面" }
      - { name: "admin", url: "http://localhost:5173/admin/dashboard", description: "管理后台" }

repos_registry:
  - name: "ecommerce"
    type: "backend"
    url: "git@gitee.com:xiaoxiaoshuai/ecommerce.git"
    base_branch: "master"
  - name: "ecommerce-web"
    type: "front"
    url: "git@gitee.com:xiaoxiaoshuai/ecommerce-web.git"
    base_branch: "master"

databases:
  - { db: "ecommerce_demo", description: "电商主库：商品、订单、用户" }
  - { db: "test_platform", description: "测试平台库：覆盖率运行记录" }

services:
  coverage_platform: "http://localhost:5174"

default_env: "test-1"
```

- [ ] **Step 3: 校验两份模板（YAML 合法 + ecommerce 约束）**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习
python3 .claude/plugins/qa-flow/scripts/validate_plugin.py
```
Expected: 仍 FAIL（SKILL.md、qa-req 模板、清单可能尚未全有），**但失败项中不再包含** `config.blank.yaml`、`config.ecommerce.yaml` 相关的「缺少 / 不是合法 YAML」，且不再出现任何以「ecommerce 示例:」开头的失败项。逐条确认这两份模板的相关检查已不在失败列表里。

> 若想单独确认这两份文件：
> ```bash
> python3 -c "import yaml; yaml.safe_load(open('.claude/plugins/qa-flow/skills/new-business/templates/config.blank.yaml')); yaml.safe_load(open('.claude/plugins/qa-flow/skills/new-business/templates/config.ecommerce.yaml')); print('两份模板 YAML 合法')"
> ```

- [ ] **Step 4: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add .claude/plugins/qa-flow/skills/new-business/templates/
git commit -m "feat(qa-flow): new-business 配置模板（空白 + ecommerce 示例）"
```

---

## Task 4: new-business SKILL.md

**Files:**
- Create: `.claude/plugins/qa-flow/skills/new-business/SKILL.md`

- [ ] **Step 1: 写 new-business 向导指令**

写入 `.claude/plugins/qa-flow/skills/new-business/SKILL.md`：

````markdown
---
name: new-business
description: 创建一个 QA 业务工作目录并通过逐项问答向导生成业务级 config.yaml（业务名、自动化仓库、测试环境、被测仓库注册表、数据库、覆盖率平台）。触发关键词：创建新业务、new-business、初始化业务、QA 业务配置。使用方式：/new-business [可选业务名]
---

# 创建 QA 业务（new-business）

在当前工作目录（CWD）下创建一个**业务目录**，用逐项问答向导生成业务级 `config.yaml`，并写入 `.last_qa_context.yaml` 缓存。该配置长期复用，供该业务下所有需求共享。

## 模板定位

本 skill 被调用时，运行时会注入「Base directory for this skill」（即本 SKILL.md 所在目录）。两份模板在该目录下：

- 空白模板：`templates/config.blank.yaml`
- ecommerce 示例：`templates/config.ecommerce.yaml`

用注入的 Base directory 拼出绝对路径来 Read 模板。**不要**依赖 `${CLAUDE_PLUGIN_ROOT}`（在 skill bash 中不可靠）。若两份模板都 Read 不到，报「插件可能未正确安装」并停止。

## 流程

### Step 1：确定 CWD 与业务名

- CWD 即 QA 工作根。先确认 CWD 可写（尝试性思路：后续 Write 失败即报「CWD 不可写」并停止）。
- 业务名：若用户在 `/new-business` 后带了参数，用作业务名；否则在 Step 3 第一问里问。

### Step 2：示例 vs 空白

用 AskUserQuestion 问一次：「基于内置 ecommerce 示例预填，还是空白起步？」
- 选**示例** → Read `templates/config.ecommerce.yaml`，其各项值作为后续每一问的**默认值**（用户可直接回车采用或修改）。
- 选**空白** → Read `templates/config.blank.yaml` 作为结构参考，各项默认值为空。

### Step 3：逐项问答（一次一个问题，用 AskUserQuestion）

按顺序收集，**必填项为空时重问**：

1. `business.name`（必填）：作为业务目录名，校验是合法目录名（不含 `/ \ : * ? " < > |`、非空、非纯空格）。
2. `business.department`（可选）。
3. `autotest`（至少 0 个，可多个）：每个填 `name` / `type`（backend｜front）/ `url`（git 地址，形态校验：含 `git@` 或 `http`）/ `branch` / `test_path`。问完一个后问「是否再加一个自动化仓库？」。
4. `environments`（至少 1 套）：每套填 `env`（如 test-1）/ `description` / 一组 `urls`（每条 name/url/description；url 形态校验：以 `http` 开头）。问完一套后问「是否再加一套环境？」。
5. `repos_registry`（至少 1 个被测仓库）：每个填 `name` / `type`（backend｜front｜proto）/ `url` / `base_branch`。问完一个后问「是否再加一个被测仓库？」。
6. `databases`（可选，可多个）：每个填 `db` / `description`。
7. `services.coverage_platform`（可选）：覆盖率平台地址。
8. `default_env`（必填）：从已填的 `environments[].env` 里选一个，**必须在该列表内**。

> 校验只做格式/结构，**不碰网络**（不探测 git 可达、URL 是否起、DB 是否连）。可达性留给后续 qa-workflow。

### Step 4：生成 config.yaml

- 目标路径：`<CWD>/<business.name>/config.yaml`。
- 若该业务目录已存在：用 AskUserQuestion 问「覆盖 / 改名」，**不要静默覆盖**。
- 以 `templates/config.blank.yaml` 的注释与结构为蓝本，填入收集到的值，**保留各 section 的注释**，可省略用户未填的可选块（如 `databases`、`services` 全空时可写成空列表/省略其内容，但保留键名注释）。
- 创建业务目录并 Write `config.yaml`。

### Step 5：写缓存

在 `<CWD>/.last_qa_context.yaml` 写入/更新：
```yaml
last_business: "<business.name>"
```
若文件已存在，保留其它键，只更新 `last_business`。

### Step 6：引导下一步

打印：
```
✅ 业务「<business.name>」已创建：<CWD>/<business.name>/config.yaml
下一步：运行 /new-req 创建该业务下的提测需求。
```

## 错误处理速查

| 情形 | 处理 |
|------|------|
| 模板 Read 不到（Base directory 解析失败） | 报「插件可能未正确安装」，停止 |
| CWD 不可写 | 报错并停止 |
| 业务目录已存在 | 问「覆盖 / 改名」，不静默覆盖 |
| 必填项为空 / 业务名非法目录名 | 当场重问 |
| default_env 不在 environments 内 | 当场重问 |
````

- [ ] **Step 2: 校验 frontmatter**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习
python3 -c "
import yaml
t=open('.claude/plugins/qa-flow/skills/new-business/SKILL.md',encoding='utf-8').read()
p=t.split('---',2)
fm=yaml.safe_load(p[1])
assert fm.get('name')=='new-business', fm.get('name')
assert fm.get('description'), 'description 为空'
print('new-business frontmatter OK:', fm['name'])
"
```
Expected: 打印 `new-business frontmatter OK: new-business`，无 AssertionError。

- [ ] **Step 3: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add .claude/plugins/qa-flow/skills/new-business/SKILL.md
git commit -m "feat(qa-flow): new-business 向导 skill"
```

---

## Task 5: new-req 模板 qa-req.blank.yaml

**Files:**
- Create: `.claude/plugins/qa-flow/skills/new-req/templates/qa-req.blank.yaml`

- [ ] **Step 1: 写空白需求模板**

写入 `.claude/plugins/qa-flow/skills/new-req/templates/qa-req.blank.yaml`：

```yaml
# ═══════════════════════════════════════════
# QA 需求级配置（每个提测需求填一次）
# 由 new-req 向导生成；可手动编辑
# ═══════════════════════════════════════════

req:
  name: ""                 # 需求名（必填，将作为需求目录名）
  business: ""             # 所属业务（new-req 自动带入）
  description: ""          # 需求简述

delivery:                  # 提测内容
  prd: ""                  # PRD 文档路径或飞书链接
  trd: ""                  # TRD 技术文档路径或飞书链接
  repos:                   # 本需求涉及的被测仓库 + 提测分支
    - name: ""             # 必须存在于业务 config.yaml 的 repos_registry
      branch: ""           # 该仓库的 feature 提测分支
  env: ""                  # 用哪个环境（留空 = 取业务 default_env）
```

- [ ] **Step 2: 校验 YAML 合法**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习
python3 -c "import yaml; d=yaml.safe_load(open('.claude/plugins/qa-flow/skills/new-req/templates/qa-req.blank.yaml')); assert 'req' in d and 'delivery' in d; print('qa-req.blank.yaml OK')"
```
Expected: 打印 `qa-req.blank.yaml OK`。

- [ ] **Step 3: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add .claude/plugins/qa-flow/skills/new-req/templates/qa-req.blank.yaml
git commit -m "feat(qa-flow): new-req 配置模板"
```

---

## Task 6: new-req SKILL.md

**Files:**
- Create: `.claude/plugins/qa-flow/skills/new-req/SKILL.md`

- [ ] **Step 1: 写 new-req 向导指令**

写入 `.claude/plugins/qa-flow/skills/new-req/SKILL.md`：

````markdown
---
name: new-req
description: 在已有 QA 业务目录下创建一个提测需求子目录，通过逐项问答向导生成需求级 qa-req.yaml（PRD/TRD、涉及的被测仓库与 feature 分支、测试环境）。触发关键词：创建需求、new-req、提测需求、QA 需求配置。使用方式：/new-req [可选需求名]
---

# 创建 QA 需求（new-req）

在某个**已存在的业务目录**下创建一个需求子目录，用逐项问答向导生成需求级 `qa-req.yaml` 和空 `docs/` 目录，并更新 `.last_qa_context.yaml` 缓存。

## 模板定位

运行时会注入本 skill 的 Base directory。空白模板在：`templates/qa-req.blank.yaml`（用 Base directory 拼绝对路径 Read）。读不到则报「插件可能未正确安装」并停止。**不要**依赖 `${CLAUDE_PLUGIN_ROOT}`。

## 流程

### Step 1：定位业务

- 读 `<CWD>/.last_qa_context.yaml` 的 `last_business`。
- 若缓存缺失/损坏，或用户想换业务：列出 CWD 下含 `config.yaml` 的子目录（即已有业务）让用户选。
- 若 CWD 下一个业务目录都没有：提示「请先运行 /new-business」并停止。
- 记选中的业务目录为 `<业务>`。

### Step 2：读父配置

- Read `<业务>/config.yaml`。若不存在或 YAML 解析失败：提示「该业务 config.yaml 缺失或损坏，请先 /new-business」并停止。
- 取出供后续选择：`repos_registry`（仓库名列表）、`environments`（env 列表）、`default_env`。

### Step 3：逐项问答（一次一个问题，用 AskUserQuestion）

1. `req.name`（必填）：作需求目录名，校验合法目录名（不含 `/ \ : * ? " < > |`、非空）。若带了 `/new-req` 参数则用它。
2. `req.description`（需求简述）。
3. `delivery.prd`（PRD 路径或飞书链接，可空）。
4. `delivery.trd`（TRD 路径或飞书链接，可空）。
5. `delivery.repos`（至少 1 个）：**从 `repos_registry` 的仓库名里多选**本需求涉及哪些仓库；对选中的每个仓库，逐个问其 `branch`（feature 提测分支）。
   - 校验：每个 `repos[].name` **必须**在 `repos_registry` 内。若用户给了不在注册表里的名字，打印可选仓库列表让重选。
6. `delivery.env`：从 `environments[].env` 选一个；留空则取 `default_env`。

> 同样只做格式/结构校验，不碰网络。

### Step 4：生成 qa-req.yaml

- 目标路径：`<业务>/<req.name>/qa-req.yaml`。
- 若该需求目录已存在：问「覆盖 / 改名」，不静默覆盖。
- 以 `templates/qa-req.blank.yaml` 为蓝本填值，`req.business` 自动填为业务名，保留注释。
- 创建需求目录 + 空 `docs/` 子目录，Write `qa-req.yaml`。

### Step 5：更新缓存 + 引导

- 在 `<CWD>/.last_qa_context.yaml` 更新：
  ```yaml
  last_business: "<业务>"
  last_req: "<req.name>"
  ```
  保留其它键。
- 打印：
  ```
  ✅ 需求「<req.name>」已创建：<业务>/<req.name>/qa-req.yaml
  PRD/TRD 文档可放入 <业务>/<req.name>/docs/
  下一步：运行 qa-workflow 跑全流程（子项目②，尚未实现）。
  ```

## 错误处理速查

| 情形 | 处理 |
|------|------|
| 模板 Read 不到 | 报「插件可能未正确安装」，停止 |
| CWD 下无任何业务 | 提示先 /new-business，停止 |
| 父 config.yaml 缺失/解析失败 | 提示先 /new-business，停止 |
| `.last_qa_context.yaml` 缺失/损坏 | 降级为列目录让用户选业务 |
| 需求目录已存在 | 问「覆盖 / 改名」，不静默覆盖 |
| delivery.repos 引用了注册表没有的仓库 | 打印可选列表，重选 |
| 必填项为空 / 需求名非法 | 当场重问 |
````

- [ ] **Step 2: 校验 frontmatter**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习
python3 -c "
import yaml
t=open('.claude/plugins/qa-flow/skills/new-req/SKILL.md',encoding='utf-8').read()
p=t.split('---',2)
fm=yaml.safe_load(p[1])
assert fm.get('name')=='new-req', fm.get('name')
assert fm.get('description'), 'description 为空'
print('new-req frontmatter OK:', fm['name'])
"
```
Expected: 打印 `new-req frontmatter OK: new-req`。

- [ ] **Step 3: 运行完整校验脚本，确认全绿**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习
python3 .claude/plugins/qa-flow/scripts/validate_plugin.py
```
Expected: 打印 `全部校验通过`，退出码 0。

- [ ] **Step 4: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add .claude/plugins/qa-flow/skills/new-req/SKILL.md
git commit -m "feat(qa-flow): new-req 向导 skill；插件校验全绿"
```

---

## Task 7: README

**Files:**
- Create: `.claude/plugins/qa-flow/README.md`

- [ ] **Step 1: 写 README**

写入 `.claude/plugins/qa-flow/README.md`：

````markdown
# qa-flow 插件

QA 全流程测试脚手架。当前包含**子项目①**：两个向导 skill 生成业务级 / 需求级配置，作为后续 `qa-workflow` 编排器的输入。

## 包含的 skill

| skill | 作用 |
|-------|------|
| `new-business` | 在 CWD 下创建业务目录，向导生成业务级 `config.yaml`（长期复用） |
| `new-req` | 在业务目录下创建需求目录，向导生成需求级 `qa-req.yaml`（每次提测一份） |

## 安装（其他团队）

```
/plugin marketplace add <本插件 git 仓库或本地路径>
/plugin install qa-flow@qa-flow-marketplace
```

安装后重启 Claude Code 以加载 skill。

## 使用

```
/new-business        # 创建业务，向导填配置（可选基于内置 ecommerce 示例预填）
/new-req             # 在业务下创建提测需求
```

生成的工作区结构：

```
<CWD>/
├── .last_qa_context.yaml      # 缓存 last_business / last_req
└── <业务名>/
    ├── config.yaml            # 业务级配置
    └── <需求名>/
        ├── qa-req.yaml        # 需求级配置
        └── docs/              # 放 PRD/TRD
```

> `repos/`、`output/` 目录由后续 `qa-workflow`（子项目②）创建，本脚手架不生成。

## 配置说明

- 业务级 `config.yaml`：`business` / `autotest`（框架仓库）/ `environments` / `repos_registry`（被测仓库）/ `databases` / `services`（可选，如覆盖率平台地址）/ `default_env`。
- 需求级 `qa-req.yaml`：`req` / `delivery`（PRD、TRD、涉及仓库+分支、环境）。`delivery.repos[].name` 必须在业务 `repos_registry` 内。

## 开发者：本地校验

```bash
python3 scripts/validate_plugin.py
```
校验清单 JSON、模板 YAML、SKILL frontmatter 与 ecommerce 示例约束。
````

- [ ] **Step 2: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add .claude/plugins/qa-flow/README.md
git commit -m "docs(qa-flow): README 安装/使用说明"
```

---

## Task 8: 端到端冒烟（手动走查）

> 这是 spec §4.2 第 3 项。skill 行为靠 LLM 执行，无法纯自动化；用真实安装 + 走一遍向导来验收。**逐步打勾，记录实际产物。**

**Files:** 无（仅验证，临时工作目录用完即删）

- [ ] **Step 1: 本地安装插件**

在 Claude Code 会话中执行（注意是 `/plugin` 命令，不是 bash）：
```
/plugin marketplace add /Users/tester/PycharmProjects/Ai学习/.claude/plugins/qa-flow
/plugin install qa-flow@qa-flow-marketplace
```
Expected: 提示安装成功；重启会话后 `/new-business`、`/new-req` 可用。

- [ ] **Step 2: 准备临时工作目录**

Run:
```bash
mkdir -p /tmp/qa-smoke && cd /tmp/qa-smoke && pwd
```
Expected: `/tmp/qa-smoke`。把它作为 CWD。

- [ ] **Step 3: 跑 new-business（选 ecommerce 示例）**

执行 `/new-business`，在向导里选「基于 ecommerce 示例预填」，各项采用默认值。
Expected 产物：
```bash
cat /tmp/qa-smoke/电商演示系统/config.yaml      # 含 business.name=电商演示系统、autotest 仅 api_test、repos_registry 含 ecommerce + ecommerce-web、services.coverage_platform=http://localhost:5174
cat /tmp/qa-smoke/.last_qa_context.yaml          # last_business: 电商演示系统
```
逐项核对：业务目录已建、`config.yaml` 注释保留、`autotest` **不含 ui_test**。

- [ ] **Step 4: 跑 new-req**

执行 `/new-req`，需求名填 `demo-req`，`delivery.repos` 选 `ecommerce`、分支填 `feature/demo`，环境留空（取 default_env）。
Expected 产物：
```bash
cat /tmp/qa-smoke/电商演示系统/demo-req/qa-req.yaml   # req.name=demo-req、req.business=电商演示系统、delivery.repos[0].name=ecommerce branch=feature/demo
ls -d /tmp/qa-smoke/电商演示系统/demo-req/docs/        # 空 docs 目录存在
cat /tmp/qa-smoke/.last_qa_context.yaml               # 追加 last_req: demo-req
```

- [ ] **Step 5: 负向校验（仓库名约束）**

再跑一次 `/new-req`（需求名 `bad-req`），`delivery.repos` 故意填一个注册表里没有的名字（如 `nonexistent`）。
Expected: 向导**拒绝**该名字、打印可选仓库列表（ecommerce / ecommerce-web）让重选——证明 `repos_registry` 校验生效。

- [ ] **Step 6: 清理**

Run:
```bash
rm -rf /tmp/qa-smoke && echo "smoke 工作目录已清理"
```
Expected: `smoke 工作目录已清理`。冒烟过程中发现的任何偏差，回到对应 Task 修复后重跑本任务。

---

## 完成标准

- Task 1–7：`python3 .claude/plugins/qa-flow/scripts/validate_plugin.py` 输出「全部校验通过」。
- Task 8：手动冒烟六步全部符合 Expected，`new-business`（ecommerce 示例）→ `new-req` 生成的目录树与配置内容正确，仓库名约束生效。
- 全部产物已分任务提交。
