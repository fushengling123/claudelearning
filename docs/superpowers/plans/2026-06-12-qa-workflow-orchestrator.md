# QA 全流程子项目② qa-workflow 编排骨架 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 `qa-flow` 插件里构建 `qa-workflow` 编排 skill：10 阶段状态机（0/1/2 真实 git、3-9 契约占位）、12 个产物 JSON Schema、`validate_artifacts.py` 契约校验器、stub 模板，使 QA 全流程端到端可跑且可恢复。

**Architecture:** 单 `qa-workflow` skill 顺序驱动 10 阶段，`output/.workflow_state.json` 记录进度并支持中断续跑。每个 JSON 产物带统一信封（phase/generated_at/status/req/payload）。阶段 3-9 通过**复制 `stubs/` 下契约合规的模板**（`status:"stub"`）产出占位产物——确定性、可被 validator 自动证明合规。`validate_artifacts.py` 优先用 `jsonschema` 库、缺库降级轻校。

**Tech Stack:** Markdown（SKILL.md）、JSON Schema（contracts）、JSON（stubs / 状态文件）、Python3 + jsonschema（校验器，缺库降级）、git（阶段1/2 真实 clone/checkout）、pytest 或纯 python 断言（校验器自测）。

> **测试范式：** 真正可单测的代码是 `validate_artifacts.py`。schema 用「合法 JSON + jsonschema meta-schema」校验；stub 模板用「validate_artifacts.py 跑过」自动证明合规；SKILL.md 编排逻辑靠端到端骨架跑通（本地 git fixture）+ 恢复自测验收。所有命令用 `python3`，缺 `jsonschema`/`PyYAML` 时改用 `/Users/tester/PycharmProjects/Ai学习/.venv/bin/python`。

---

## File Structure

| 文件 | 职责 |
|------|------|
| `.claude/plugins/qa-flow/skills/qa-workflow/contracts/*.schema.json` | 12 个产物契约 schema |
| `.claude/plugins/qa-flow/skills/qa-workflow/scripts/validate_artifacts.py` | 按 schema 校验 output/ 下产物（jsonschema 优先，降级轻校） |
| `.claude/plugins/qa-flow/skills/qa-workflow/scripts/tests/` | 校验器自测 fixture + 测试 |
| `.claude/plugins/qa-flow/skills/qa-workflow/stubs/*` | 阶段 3-9 占位产物模板（契约合规） |
| `.claude/plugins/qa-flow/skills/qa-workflow/SKILL.md` | 编排器指令：状态机/恢复/阶段行为/进度/失败策略 |
| `.claude/plugins/qa-flow/README.md`（改） | 加 qa-workflow 用法与 10 阶段说明 |

工作目录 `/Users/tester/PycharmProjects/Ai学习/`，分支 `feature/qa-flow-scaffolding`。所有命令在仓库根执行。**每次提交只 `git add` 指定路径，绝不 `git add -A`**（仓库有无关的 `ecommerce/` 改动）。

---

## Task 1: 产物契约 schema（第 1 批：状态机 + 阶段 0/5/6/7 核心产物）

**Files:**
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/contracts/workflow_state.schema.json`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/contracts/deployment_info.schema.json`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/contracts/retrieved_knowledge.schema.json`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/contracts/test_plan.schema.json`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/contracts/backend_test_result.schema.json`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/contracts/coverage_matrix.schema.json`

所有「带信封」的 schema 统一为：顶层 `required: [phase, generated_at, status, req, payload]`，`payload` 再带自己的 `required`。`workflow_state` 是唯一无信封的独立结构。

- [ ] **Step 1: 写 workflow_state.schema.json**

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "workflow_state",
  "type": "object",
  "required": ["req", "business", "current_phase", "phases"],
  "properties": {
    "req": { "type": "string" },
    "business": { "type": "string" },
    "current_phase": { "type": "integer" },
    "phases": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["id", "name", "status"],
        "properties": {
          "id": { "type": "integer" },
          "name": { "type": "string" },
          "status": { "type": "string", "enum": ["pending", "running", "done", "failed", "skipped"] },
          "artifacts": { "type": "array", "items": { "type": "string" } },
          "finished_at": { "type": ["string", "null"] }
        }
      }
    }
  }
}
```

- [ ] **Step 2: 写 deployment_info.schema.json**

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "deployment_info",
  "type": "object",
  "required": ["phase", "generated_at", "status", "req", "payload"],
  "properties": {
    "phase": { "type": "integer" },
    "generated_at": { "type": "string" },
    "status": { "type": "string", "enum": ["real", "stub"] },
    "req": { "type": "string" },
    "payload": {
      "type": "object",
      "required": ["env", "checks", "repos_resolved"],
      "properties": {
        "env": { "type": "string" },
        "checks": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["name", "target", "result"],
            "properties": {
              "name": { "type": "string" },
              "target": { "type": "string" },
              "result": { "type": "string", "enum": ["pass", "fail", "skip"] }
            }
          }
        },
        "repos_resolved": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["name", "url", "branch", "base_branch"],
            "properties": {
              "name": { "type": "string" },
              "url": { "type": "string" },
              "branch": { "type": "string" },
              "base_branch": { "type": "string" }
            }
          }
        }
      }
    }
  }
}
```

- [ ] **Step 3: 写 retrieved_knowledge.schema.json**

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "retrieved_knowledge",
  "type": "object",
  "required": ["phase", "generated_at", "status", "req", "payload"],
  "properties": {
    "phase": { "type": "integer" },
    "generated_at": { "type": "string" },
    "status": { "type": "string", "enum": ["real", "stub"] },
    "req": { "type": "string" },
    "payload": {
      "type": "object",
      "required": ["items"],
      "properties": {
        "items": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["source", "summary"],
            "properties": {
              "source": { "type": "string" },
              "summary": { "type": "string" }
            }
          }
        }
      }
    }
  }
}
```

- [ ] **Step 4: 写 test_plan.schema.json**

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "test_plan",
  "type": "object",
  "required": ["phase", "generated_at", "status", "req", "payload"],
  "properties": {
    "phase": { "type": "integer" },
    "generated_at": { "type": "string" },
    "status": { "type": "string", "enum": ["real", "stub"] },
    "req": { "type": "string" },
    "payload": {
      "type": "object",
      "required": ["cases", "data_refs", "coverage_target"],
      "properties": {
        "cases": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["id", "api", "method", "priority"],
            "properties": {
              "id": { "type": "string" },
              "api": { "type": "string" },
              "method": { "type": "string" },
              "priority": { "type": "string" }
            }
          }
        },
        "data_refs": { "type": "array", "items": { "type": "string" } },
        "coverage_target": { "type": "number" }
      }
    }
  }
}
```

- [ ] **Step 5: 写 backend_test_result.schema.json**

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "backend_test_result",
  "type": "object",
  "required": ["phase", "generated_at", "status", "req", "payload"],
  "properties": {
    "phase": { "type": "integer" },
    "generated_at": { "type": "string" },
    "status": { "type": "string", "enum": ["real", "stub"] },
    "req": { "type": "string" },
    "payload": {
      "type": "object",
      "required": ["total", "passed", "failed", "cases"],
      "properties": {
        "total": { "type": "integer" },
        "passed": { "type": "integer" },
        "failed": { "type": "integer" },
        "cases": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["id", "status", "duration_ms"],
            "properties": {
              "id": { "type": "string" },
              "status": { "type": "string", "enum": ["pass", "fail", "skip"] },
              "duration_ms": { "type": "integer" },
              "error": { "type": ["string", "null"] }
            }
          }
        }
      }
    }
  }
}
```

- [ ] **Step 6: 写 coverage_matrix.schema.json**

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "coverage_matrix",
  "type": "object",
  "required": ["phase", "generated_at", "status", "req", "payload"],
  "properties": {
    "phase": { "type": "integer" },
    "generated_at": { "type": "string" },
    "status": { "type": "string", "enum": ["real", "stub"] },
    "req": { "type": "string" },
    "payload": {
      "type": "object",
      "required": ["diff_coverage", "rows"],
      "properties": {
        "diff_coverage": { "type": ["number", "null"] },
        "rows": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["api", "case", "covered"],
            "properties": {
              "api": { "type": "string" },
              "case": { "type": "string" },
              "covered": { "type": "boolean" }
            }
          }
        }
      }
    }
  }
}
```

- [ ] **Step 7: 校验 6 份 schema 都是合法 JSON**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习
for f in workflow_state deployment_info retrieved_knowledge test_plan backend_test_result coverage_matrix; do
  python3 -m json.tool ".claude/plugins/qa-flow/skills/qa-workflow/contracts/$f.schema.json" > /dev/null && echo "$f OK"
done
```
Expected: 6 行 `... OK`，无 JSON 错误。

- [ ] **Step 8: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add .claude/plugins/qa-flow/skills/qa-workflow/contracts/
git commit -m "feat(qa-workflow): 产物契约 schema 第1批（状态机+部署+测试计划+结果+覆盖）"
```

---

## Task 2: 产物契约 schema（第 2 批：阶段 3/4/5/6 其余产物）

**Files:**
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/contracts/requirement_analysis.schema.json`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/contracts/test_cases.schema.json`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/contracts/cr_context.schema.json`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/contracts/api_changes.schema.json`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/contracts/test_data_from_db.schema.json`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/contracts/frontend_e2e_playbook.schema.json`

- [ ] **Step 1: 写 requirement_analysis.schema.json**

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "requirement_analysis",
  "type": "object",
  "required": ["phase", "generated_at", "status", "req", "payload"],
  "properties": {
    "phase": { "type": "integer" },
    "generated_at": { "type": "string" },
    "status": { "type": "string", "enum": ["real", "stub"] },
    "req": { "type": "string" },
    "payload": {
      "type": "object",
      "required": ["summary", "features"],
      "properties": {
        "summary": { "type": "string" },
        "features": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["name", "description"],
            "properties": {
              "name": { "type": "string" },
              "description": { "type": "string" }
            }
          }
        }
      }
    }
  }
}
```

- [ ] **Step 2: 写 test_cases.schema.json**

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "test_cases",
  "type": "object",
  "required": ["phase", "generated_at", "status", "req", "payload"],
  "properties": {
    "phase": { "type": "integer" },
    "generated_at": { "type": "string" },
    "status": { "type": "string", "enum": ["real", "stub"] },
    "req": { "type": "string" },
    "payload": {
      "type": "object",
      "required": ["func_cases", "api_cases", "xmind_path"],
      "properties": {
        "func_cases": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["id", "title", "priority"],
            "properties": {
              "id": { "type": "string" },
              "title": { "type": "string" },
              "priority": { "type": "string" }
            }
          }
        },
        "api_cases": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["id", "title", "priority"],
            "properties": {
              "id": { "type": "string" },
              "title": { "type": "string" },
              "priority": { "type": "string" }
            }
          }
        },
        "xmind_path": { "type": "string" }
      }
    }
  }
}
```

- [ ] **Step 3: 写 cr_context.schema.json**

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "cr_context",
  "type": "object",
  "required": ["phase", "generated_at", "status", "req", "payload"],
  "properties": {
    "phase": { "type": "integer" },
    "generated_at": { "type": "string" },
    "status": { "type": "string", "enum": ["real", "stub"] },
    "req": { "type": "string" },
    "payload": {
      "type": "object",
      "required": ["repos", "findings", "changed_apis"],
      "properties": {
        "repos": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["name", "base", "head"],
            "properties": {
              "name": { "type": "string" },
              "base": { "type": "string" },
              "head": { "type": "string" }
            }
          }
        },
        "findings": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["file", "severity", "desc"],
            "properties": {
              "file": { "type": "string" },
              "severity": { "type": "string" },
              "desc": { "type": "string" }
            }
          }
        },
        "changed_apis": { "type": "array", "items": { "type": "string" } }
      }
    }
  }
}
```

- [ ] **Step 4: 写 api_changes.schema.json**

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "api_changes",
  "type": "object",
  "required": ["phase", "generated_at", "status", "req", "payload"],
  "properties": {
    "phase": { "type": "integer" },
    "generated_at": { "type": "string" },
    "status": { "type": "string", "enum": ["real", "stub"] },
    "req": { "type": "string" },
    "payload": {
      "type": "object",
      "required": ["apis"],
      "properties": {
        "apis": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["method", "path", "change_type"],
            "properties": {
              "method": { "type": "string" },
              "path": { "type": "string" },
              "change_type": { "type": "string", "enum": ["added", "modified", "removed"] }
            }
          }
        }
      }
    }
  }
}
```

- [ ] **Step 5: 写 test_data_from_db.schema.json**

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "test_data_from_db",
  "type": "object",
  "required": ["phase", "generated_at", "status", "req", "payload"],
  "properties": {
    "phase": { "type": "integer" },
    "generated_at": { "type": "string" },
    "status": { "type": "string", "enum": ["real", "stub"] },
    "req": { "type": "string" },
    "payload": {
      "type": "object",
      "required": ["datasets"],
      "properties": {
        "datasets": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["name", "db", "refs"],
            "properties": {
              "name": { "type": "string" },
              "db": { "type": "string" },
              "refs": { "type": "array", "items": { "type": "string" } }
            }
          }
        }
      }
    }
  }
}
```

- [ ] **Step 6: 写 frontend_e2e_playbook.schema.json**

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "frontend_e2e_playbook",
  "type": "object",
  "required": ["phase", "generated_at", "status", "req", "payload"],
  "properties": {
    "phase": { "type": "integer" },
    "generated_at": { "type": "string" },
    "status": { "type": "string", "enum": ["real", "stub"] },
    "req": { "type": "string" },
    "payload": {
      "type": "object",
      "required": ["scenarios"],
      "properties": {
        "scenarios": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["name", "steps"],
            "properties": {
              "name": { "type": "string" },
              "steps": { "type": "array", "items": { "type": "string" } }
            }
          }
        }
      }
    }
  }
}
```

- [ ] **Step 7: 校验 6 份 schema 合法 + 全部 12 份齐了**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习
for f in requirement_analysis test_cases cr_context api_changes test_data_from_db frontend_e2e_playbook; do
  python3 -m json.tool ".claude/plugins/qa-flow/skills/qa-workflow/contracts/$f.schema.json" > /dev/null && echo "$f OK"
done
echo "contracts 总数: $(ls .claude/plugins/qa-flow/skills/qa-workflow/contracts/*.schema.json | wc -l | tr -d ' ')（应为 12）"
```
Expected: 6 行 `... OK`，最后 `contracts 总数: 12`。

- [ ] **Step 8: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add .claude/plugins/qa-flow/skills/qa-workflow/contracts/
git commit -m "feat(qa-workflow): 产物契约 schema 第2批（需求/用例/CR/接口/造数/E2E）"
```

---

## Task 3: validate_artifacts.py 契约校验器（TDD）

**Files:**
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/scripts/validate_artifacts.py`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/scripts/tests/test_validate_artifacts.py`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/scripts/tests/fixtures/good/`（运行时生成）

- [ ] **Step 1: 写校验器 validate_artifacts.py**

写入 `.claude/plugins/qa-flow/skills/qa-workflow/scripts/validate_artifacts.py`：

```python
#!/usr/bin/env python3
"""校验 qa-workflow 产物（output/ 目录）是否符合 contracts/ 下的 JSON Schema。

用法:
  validate_artifacts.py <output_dir> [--phase N]

返回 0 表示所有存在的产物都合规；返回 1 并打印不合规项。
优先用 jsonschema 库做标准校验；环境无该库时降级为「必填键 + 顶层类型」轻校验。
"""
import argparse
import json
import os
import sys

# 脚本位于 skills/qa-workflow/scripts/，contracts 在 ../contracts
SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTRACTS_DIR = os.path.join(SKILL_ROOT, "contracts")

# 带信封的 JSON 产物 -> (schema 名, 阶段)
ENVELOPE_ARTIFACTS = {
    "deployment_info.json": ("deployment_info", 0),
    "retrieved_knowledge.json": ("retrieved_knowledge", 0),
    "requirement_analysis.json": ("requirement_analysis", 3),
    "test_cases.json": ("test_cases", 3),
    "cr_context.json": ("cr_context", 4),
    "api_changes.json": ("api_changes", 5),
    "test_data_from_db.json": ("test_data_from_db", 5),
    "test_plan.json": ("test_plan", 5),
    "backend_test_result.json": ("backend_test_result", 6),
    "frontend_e2e_playbook.json": ("frontend_e2e_playbook", 6),
    "coverage_matrix.json": ("coverage_matrix", 7),
}
# 无信封的独立结构
STATE_ARTIFACT = ".workflow_state.json"
STATE_SCHEMA = "workflow_state"
# Markdown/二进制产物 -> 阶段：只查存在且非空
MD_ARTIFACTS = {
    "TEST_CASES.xmind": 3,
    "CR_REPORT.md": 4,
    "QA_SUMMARY.md": 8,
    "WORKFLOW_REPORT.md": 9,
}

try:
    import jsonschema
    HAVE_JSONSCHEMA = True
except ImportError:
    HAVE_JSONSCHEMA = False


def load_schema(name):
    with open(os.path.join(CONTRACTS_DIR, name + ".schema.json"), encoding="utf-8") as f:
        return json.load(f)


def shallow_check(data, schema, path, errors):
    """降级轻校：递归检查 required 键存在 + 声明的 type（object/array/string/...）。"""
    typ = schema.get("type")
    if isinstance(typ, str):
        ok = {
            "object": dict, "array": list, "string": str,
            "integer": int, "number": (int, float), "boolean": bool,
        }.get(typ)
        if typ == "boolean" and isinstance(data, bool):
            pass
        elif typ in ("integer",) and isinstance(data, bool):
            errors.append(f"{path}: 期望 integer，得到 bool")
            return
        elif ok and not isinstance(data, ok):
            errors.append(f"{path}: 期望 {typ}，得到 {type(data).__name__}")
            return
    if schema.get("type") == "object":
        for key in schema.get("required", []):
            if not isinstance(data, dict) or key not in data:
                errors.append(f"{path}: 缺少必填键 '{key}'")
        props = schema.get("properties", {})
        if isinstance(data, dict):
            for key, subschema in props.items():
                if key in data:
                    shallow_check(data[key], subschema, f"{path}.{key}", errors)
    if schema.get("type") == "array" and isinstance(data, list):
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for i, item in enumerate(data):
                shallow_check(item, item_schema, f"{path}[{i}]", errors)


def validate_one(file_path, schema_name, errors):
    try:
        with open(file_path, encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        errors.append(f"{os.path.basename(file_path)}: 不是合法 JSON: {e}")
        return
    schema = load_schema(schema_name)
    if HAVE_JSONSCHEMA:
        v = jsonschema.Draft7Validator(schema)
        for err in sorted(v.iter_errors(data), key=lambda e: list(e.path)):
            loc = "/".join(str(p) for p in err.path) or "<root>"
            errors.append(f"{os.path.basename(file_path)}:{loc}: {err.message}")
    else:
        shallow_check(data, schema, os.path.basename(file_path), errors)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("output_dir")
    ap.add_argument("--phase", type=int, default=None)
    args = ap.parse_args()
    out = args.output_dir
    errors = []

    # 状态文件
    sp = os.path.join(out, STATE_ARTIFACT)
    if os.path.isfile(sp) and args.phase is None:
        validate_one(sp, STATE_SCHEMA, errors)

    # 信封 JSON 产物
    for fname, (schema_name, phase) in ENVELOPE_ARTIFACTS.items():
        if args.phase is not None and phase != args.phase:
            continue
        fp = os.path.join(out, fname)
        if os.path.isfile(fp):
            validate_one(fp, schema_name, errors)

    # Markdown 产物：存在且非空
    for fname, phase in MD_ARTIFACTS.items():
        if args.phase is not None and phase != args.phase:
            continue
        fp = os.path.join(out, fname)
        if os.path.isfile(fp):
            if os.path.getsize(fp) == 0:
                errors.append(f"{fname}: 文件为空")

    if errors:
        print("产物校验失败:")
        for e in errors:
            print("  -", e)
        sys.exit(1)
    mode = "jsonschema" if HAVE_JSONSCHEMA else "轻校(降级)"
    print(f"产物校验通过（{mode}）")
    sys.exit(0)


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: 写测试 test_validate_artifacts.py**

写入 `.claude/plugins/qa-flow/skills/qa-workflow/scripts/tests/test_validate_artifacts.py`：

```python
"""validate_artifacts.py 自测：合规产物通过、缺字段/错类型产物失败。"""
import json
import os
import subprocess
import sys
import tempfile

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "validate_artifacts.py")


def run(out_dir, *extra):
    return subprocess.run(
        [sys.executable, SCRIPT, out_dir, *extra],
        capture_output=True, text=True,
    )


def write(out_dir, name, obj):
    with open(os.path.join(out_dir, name), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)


def good_deployment_info():
    return {
        "phase": 0, "generated_at": "2026-06-12T00:00:00+08:00",
        "status": "real", "req": "demo-req",
        "payload": {
            "env": "test-1",
            "checks": [{"name": "c_end", "target": "http://x", "result": "pass"}],
            "repos_resolved": [{"name": "ecommerce", "url": "g", "branch": "f", "base_branch": "master"}],
        },
    }


def good_state():
    return {
        "req": "demo-req", "business": "电商演示系统", "current_phase": 0,
        "phases": [{"id": 0, "name": "初始化", "status": "done", "artifacts": [], "finished_at": None}],
    }


def test_good_passes():
    with tempfile.TemporaryDirectory() as d:
        write(d, "deployment_info.json", good_deployment_info())
        write(d, ".workflow_state.json", good_state())
        r = run(d)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "产物校验通过" in r.stdout


def test_missing_required_field_fails():
    with tempfile.TemporaryDirectory() as d:
        bad = good_deployment_info()
        del bad["payload"]["checks"]  # 删掉必填字段
        write(d, "deployment_info.json", bad)
        r = run(d)
        assert r.returncode == 1
        assert "checks" in r.stdout


def test_wrong_type_fails():
    with tempfile.TemporaryDirectory() as d:
        bad = good_deployment_info()
        bad["payload"]["checks"] = "not-an-array"  # 类型错
        write(d, "deployment_info.json", bad)
        r = run(d)
        assert r.returncode == 1


def test_empty_markdown_fails():
    with tempfile.TemporaryDirectory() as d:
        open(os.path.join(d, "QA_SUMMARY.md"), "w").close()  # 空文件
        r = run(d)
        assert r.returncode == 1
        assert "QA_SUMMARY.md" in r.stdout


if __name__ == "__main__":
    # 无 pytest 时也能直接跑
    for fn in [test_good_passes, test_missing_required_field_fails, test_wrong_type_fails, test_empty_markdown_fails]:
        fn()
        print("PASS", fn.__name__)
    print("全部自测通过")
```

- [ ] **Step 3: 跑测试，确认通过**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习
.venv/bin/python .claude/plugins/qa-flow/skills/qa-workflow/scripts/tests/test_validate_artifacts.py
```
Expected: 4 行 `PASS test_...` + `全部自测通过`。

> 若 `.venv` 没有 jsonschema，校验器会走降级轻校，测试同样应通过（缺字段/错类型仍被 `shallow_check` 抓到）。可选：`.venv/bin/python -m pytest .claude/plugins/qa-flow/skills/qa-workflow/scripts/tests/ -q` 同样应全绿。

- [ ] **Step 4: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add .claude/plugins/qa-flow/skills/qa-workflow/scripts/
git commit -m "feat(qa-workflow): validate_artifacts.py 契约校验器 + 自测（jsonschema 优先降级轻校）"
```

---

## Task 4: 阶段 3-9 占位产物 stub 模板

**Files:**
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/stubs/requirement_analysis.json`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/stubs/test_cases.json`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/stubs/cr_context.json`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/stubs/api_changes.json`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/stubs/test_data_from_db.json`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/stubs/test_plan.json`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/stubs/backend_test_result.json`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/stubs/frontend_e2e_playbook.json`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/stubs/coverage_matrix.json`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/stubs/CR_REPORT.md`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/stubs/QA_SUMMARY.md`

> 每个 JSON stub 的信封字段 `phase`/`generated_at`/`req` 是占位值（`generated_at` 写 `"STUB"`，`req` 写 `""`），skill 复制后再按当前需求戳改 `generated_at` 与 `req`。`status` 固定 `"stub"`。payload 用最小合法值（空数组/0）。

- [ ] **Step 1: 写 9 个 JSON stub**

`stubs/requirement_analysis.json`:
```json
{ "phase": 3, "generated_at": "STUB", "status": "stub", "req": "", "payload": { "summary": "（占位）需求分析尚未真实生成", "features": [] } }
```

`stubs/test_cases.json`:
```json
{ "phase": 3, "generated_at": "STUB", "status": "stub", "req": "", "payload": { "func_cases": [], "api_cases": [], "xmind_path": "" } }
```

`stubs/cr_context.json`:
```json
{ "phase": 4, "generated_at": "STUB", "status": "stub", "req": "", "payload": { "repos": [], "findings": [], "changed_apis": [] } }
```

`stubs/api_changes.json`:
```json
{ "phase": 5, "generated_at": "STUB", "status": "stub", "req": "", "payload": { "apis": [] } }
```

`stubs/test_data_from_db.json`:
```json
{ "phase": 5, "generated_at": "STUB", "status": "stub", "req": "", "payload": { "datasets": [] } }
```

`stubs/test_plan.json`:
```json
{ "phase": 5, "generated_at": "STUB", "status": "stub", "req": "", "payload": { "cases": [], "data_refs": [], "coverage_target": 0 } }
```

`stubs/backend_test_result.json`:
```json
{ "phase": 6, "generated_at": "STUB", "status": "stub", "req": "", "payload": { "total": 0, "passed": 0, "failed": 0, "cases": [] } }
```

`stubs/frontend_e2e_playbook.json`:
```json
{ "phase": 6, "generated_at": "STUB", "status": "stub", "req": "", "payload": { "scenarios": [] } }
```

`stubs/coverage_matrix.json`:
```json
{ "phase": 7, "generated_at": "STUB", "status": "stub", "req": "", "payload": { "diff_coverage": null, "rows": [] } }
```

- [ ] **Step 2: 写 2 个 Markdown stub**

`stubs/CR_REPORT.md`:
```markdown
# 代码审查报告（占位）

> 本报告由 qa-workflow 骨架生成的占位产物（status: stub）。真实代码审查将在子项目③接入 `code-review` 后产出。
```

`stubs/QA_SUMMARY.md`:
```markdown
# QA 测试总结（占位）

> 本总结由 qa-workflow 骨架生成的占位产物（status: stub）。真实交叉比对将在子项目④接入 `qa-reviewer` 后产出。

一、需求变更概述
二、测试覆盖情况
三、测试执行结果
四、专项审查
五、测试注意点
六、已知风险与遗留问题
七、关联需求参考
```

- [ ] **Step 3: 自动证明每个 JSON stub 符合契约**

把 9 个 JSON stub 复制到临时 output/、补上信封戳记，跑校验器：

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习
STUBS=.claude/plugins/qa-flow/skills/qa-workflow/stubs
TMP=$(mktemp -d)
for f in requirement_analysis test_cases cr_context api_changes test_data_from_db test_plan backend_test_result frontend_e2e_playbook coverage_matrix; do
  .venv/bin/python -c "import json,sys; d=json.load(open('$STUBS/$f.json')); d['generated_at']='2026-06-12T00:00:00+08:00'; d['req']='demo'; json.dump(d,open('$TMP/$f.json','w'))"
done
cp "$STUBS/CR_REPORT.md" "$STUBS/QA_SUMMARY.md" "$TMP/"
.venv/bin/python .claude/plugins/qa-flow/skills/qa-workflow/scripts/validate_artifacts.py "$TMP"
echo "exit: $?"
rm -rf "$TMP"
```
Expected: `产物校验通过（...）`，exit 0。这证明所有 stub 模板与 schema 契约一致。

- [ ] **Step 4: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add .claude/plugins/qa-flow/skills/qa-workflow/stubs/
git commit -m "feat(qa-workflow): 阶段3-9 占位产物 stub 模板（契约合规，status:stub）"
```

---

## Task 5: qa-workflow 编排器 SKILL.md

**Files:**
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/SKILL.md`

- [ ] **Step 1: 写编排器指令**

写入 `.claude/plugins/qa-flow/skills/qa-workflow/SKILL.md`：

````markdown
---
name: qa-workflow
description: QA 全流程编排器。按 10 阶段状态机驱动一个提测需求的测试流程（初始化→克隆→需求分析→代码审查→测试生成→执行→覆盖率→结果审查→汇总），用 output/.workflow_state.json 记录进度并支持中断续跑。阶段0/1/2 真实执行（部署验证/克隆自动化仓库/准备被测代码），阶段3-9 当前产出契约占位产物。触发关键词：qa-workflow、跑全流程、QA 流程、测试编排。使用方式：/qa-workflow [可选需求名]
---

# QA 全流程编排器（qa-workflow）

驱动一个提测需求走完 10 阶段流水线。**幂等可恢复**：每阶段完成即写状态文件，重跑从首个未完成阶段继续。

## 资源定位

运行时注入本 skill 的 Base directory。下列资源用 Base directory 拼绝对路径访问：
- 契约：`contracts/<name>.schema.json`
- 校验器：`scripts/validate_artifacts.py`
- 占位模板：`stubs/<name>.json` / `stubs/*.md`

**不要**依赖 `${CLAUDE_PLUGIN_ROOT}`。

## Step A：定位需求与工作区

1. 读 CWD 下 `.last_qa_context.yaml` 的 `last_req` / `last_business`；带了 `/qa-workflow <需求名>` 参数则用参数。
2. 定位需求目录 `<业务>/<需求>/`。定位不到 → 列已有需求目录让用户选；一个都没有 → 提示先 `/new-req`，停止。
3. 确保 `<需求>/output/` 存在（没有则建）。

## Step B：读/建状态文件

- 路径 `<需求>/output/.workflow_state.json`。
- 不存在 → 用下列初始结构创建（10 阶段全 `pending`）：
  ```json
  {
    "req": "<需求名>", "business": "<业务名>", "current_phase": 0,
    "phases": [
      {"id":0,"name":"初始化","status":"pending","artifacts":[],"finished_at":null},
      {"id":1,"name":"克隆自动化仓库","status":"pending","artifacts":[],"finished_at":null},
      {"id":2,"name":"准备被测代码","status":"pending","artifacts":[],"finished_at":null},
      {"id":3,"name":"需求分析+用例设计","status":"pending","artifacts":[],"finished_at":null},
      {"id":4,"name":"代码审查","status":"pending","artifacts":[],"finished_at":null},
      {"id":5,"name":"接口分析+测试生成","status":"pending","artifacts":[],"finished_at":null},
      {"id":6,"name":"后端测试执行","status":"pending","artifacts":[],"finished_at":null},
      {"id":7,"name":"前端E2E+覆盖率","status":"pending","artifacts":[],"finished_at":null},
      {"id":8,"name":"结果审查","status":"pending","artifacts":[],"finished_at":null},
      {"id":9,"name":"汇总报告","status":"pending","artifacts":[],"finished_at":null}
    ]
  }
  ```
- 存在但 JSON 解析失败 → 备份为 `.workflow_state.json.bak`、重建，告知用户。
- 打印进度块（见 Step E），从第一个 `status != "done"` 的阶段开始执行。

## Step C：逐阶段执行

对每个待执行阶段：标 `running` → 执行下方动作 → 跑校验 → 据失败策略标 `done`/`skipped`/`failed` 并写状态文件 → 打印进度块。

### 阶段 0 初始化（阻断；部署验证子步非阻断）
- 读 `<需求>/qa-req.yaml` + 父 `<业务>/config.yaml`，合并为有效上下文。
- 结构校验：`qa-req.delivery.repos[].name` 必须都在 `config.repos_registry`；有效 env = `delivery.env` 或 `config.default_env`，必须在 `environments`。不满足 → 阶段 0 失败（阻断），停止。
- 部署验证（非阻断）：对有效 env 的每个 url 做 `curl -s -m 3 -o /dev/null -w "%{http_code}" <url>`，2xx/3xx=pass 否则 fail；DB 仅在能连时探测、否则 skip。逐项记入 checks。
- 解析仓库清单 repos_resolved：对每个 delivery repo，从 repos_registry 取 url/base_branch，branch=delivery 分支。
- 读 `<需求>/.qa-knowledge/`（若有）汇成 items；无则空数组。
- 写 `output/deployment_info.json`（信封 status `real`，payload: env/checks/repos_resolved）和 `output/retrieved_knowledge.json`（status `real`，payload.items）。

### 阶段 1 克隆自动化仓库（阻断）
- `git_user = git config user.name`；空则 `qa`。清洗为安全分支名片段（空格转 `-`）。
- 对 `config.autotest` 每个仓库：`repos/<name>/` 不存在则 `git clone <url> repos/<name>`；存在则 `git -C repos/<name> fetch`。
- 从 base 强制建分支：`git -C repos/<name> checkout -B <git_user>-<需求> origin/<branch或默认>`（不复用旧分支）。
- 失败（clone/checkout 报错）→ 阶段 1 失败（阻断），停止。

### 阶段 2 准备被测代码（阻断）
- 对 repos_resolved（`type:proto` 优先）每个 SUT：`repos/<name>/` 不存在则 clone；存在则 fetch；`git -C repos/<name> checkout <branch>`。
- 失败 → 阶段 2 失败（阻断），停止。

### 阶段 3-9 占位（失败策略见下表）
- 复制对应 stub 到 output/，并戳改信封：`generated_at` = 当前 ISO 时间，`req` = 需求名。涉及产物：
  - 阶段3：`requirement_analysis.json`、`test_cases.json`，并把 `stubs/`（无 xmind 模板时）写一个占位 `output/TEST_CASES.xmind`（内容写一行文字即可，仅满足"存在非空"）。
  - 阶段4：`cr_context.json` + 复制 `stubs/CR_REPORT.md` → `output/CR_REPORT.md`。
  - 阶段5：`api_changes.json`、`test_data_from_db.json`、`test_plan.json`。
  - 阶段6：`backend_test_result.json`、`frontend_e2e_playbook.json`。
  - 阶段7：`coverage_matrix.json`。
  - 阶段8：复制 `stubs/QA_SUMMARY.md` → `output/QA_SUMMARY.md`。
  - 阶段9：**汇总（assemble，非纯 stub）**——读状态文件，把 10 阶段状态渲染成 markdown 表，连同各产物 status(real/stub) 概览写入 `output/WORKFLOW_REPORT.md`；并在 `<需求>/.qa-knowledge/` 追加一条本次运行记录（如 `run-<日期>.md`，一行摘要即可）。

## Step D：每阶段校验与失败策略

- 阶段执行后跑：`python3 <Base>/scripts/validate_artifacts.py <需求>/output --phase <N>`（缺 jsonschema 时该脚本自动降级）。
- 校验通过 → 标 `done`、写 `finished_at`、记 artifacts。
- 校验失败或动作失败：按下表
  | 阶段 | 策略 | 失败时 |
  |---|---|---|
  | 0,1,2 | 阻断 | 标 `failed`、写状态文件、**停止**并打印原因 |
  | 3,4,6,7 | 非阻断 | 标 `skipped`、记降级原因、继续 |
  | 5,8,9 | 阻断 | 标 `failed`、停止 |
- 每次状态变更都立即写 `.workflow_state.json`（保证中断后可恢复）。

## Step E：进度块

每阶段后打印：
```
QA 流程 — <需求名>
[0] <图标> 初始化              [5] <图标> 接口分析+测试生成
[1] <图标> 克隆自动化仓库       [6] <图标> 后端测试执行
[2] <图标> 准备被测代码         [7] <图标> 前端E2E+覆盖率
[3] <图标> 需求分析+用例设计     [8] <图标> 结果审查
[4] <图标> 代码审查            [9] <图标> 汇总报告
```
图标：`✅ done` / `⏳ running` / `⬜ pending` / `⚠️ skipped` / `❌ failed`。

## Step F：收尾

- 全阶段 `done`/`skipped` → 打印「✅ QA 流程完成」+ `output/WORKFLOW_REPORT.md` 路径 + 提示哪些阶段还是 stub（`status:"stub"`，留待子项目③真实接入）。
- 因阻断停止 → 打印停在哪个阶段、原因、修复后重跑 `/qa-workflow` 会从该阶段续跑。

## 错误处理速查

| 情形 | 处理 |
|------|------|
| 资源（contracts/stubs/校验器）定位失败 | 报「插件可能未正确安装」，停止 |
| 无任何需求目录 | 提示先 `/new-req`，停止 |
| 状态文件损坏 | 备份 `.bak` 后从阶段0重建 |
| 阻断阶段失败 | 停止，保留状态文件以便续跑 |
| git user.name 为空 | 回退 `qa`，告警 |
````

- [ ] **Step 2: 校验 frontmatter**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习
python3 -c "
import yaml
t=open('.claude/plugins/qa-flow/skills/qa-workflow/SKILL.md',encoding='utf-8').read()
p=t.split('---',2)
fm=yaml.safe_load(p[1])
assert fm.get('name')=='qa-workflow', fm.get('name')
assert fm.get('description'), 'description 为空'
print('qa-workflow frontmatter OK')
"
```
Expected: 打印 `qa-workflow frontmatter OK`。

- [ ] **Step 3: 跑①的插件结构校验器，确认 qa-workflow 没破坏整体结构**

Run:
```bash
cd /Users/tester/PycharmProjects/Ai学习
.venv/bin/python .claude/plugins/qa-flow/scripts/validate_plugin.py
```
Expected: `全部校验通过`（①的校验器只认 new-business/new-req，不会因新增 qa-workflow 报错；确认仍 exit 0）。

- [ ] **Step 4: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add .claude/plugins/qa-flow/skills/qa-workflow/SKILL.md
git commit -m "feat(qa-workflow): 编排器 SKILL.md（10 阶段状态机/恢复/进度/失败策略）"
```

---

## Task 6: README 更新 + 端到端骨架验收

**Files:**
- Modify: `.claude/plugins/qa-flow/README.md`
- Create: `.claude/plugins/qa-flow/skills/qa-workflow/scripts/tests/e2e_check.py`

- [ ] **Step 1: 更新 README，加 qa-workflow 段落**

在 `.claude/plugins/qa-flow/README.md` 的「包含的 skill」表格里加一行，并在「使用」段后追加 qa-workflow 说明。把表格行：
```
| `new-req` | 在业务目录下创建需求目录，向导生成需求级 `qa-req.yaml`（每次提测一份） |
```
之后插入：
```
| `qa-workflow` | 按 10 阶段状态机驱动一个需求的测试全流程，产物落 `<需求>/output/`，支持中断续跑 |
```
并在「使用」代码块后追加一段：
```markdown
### qa-workflow（编排全流程）

```
/qa-workflow [需求名]    # 不传则用 .last_qa_context.yaml 的 last_req
```

10 阶段：0 初始化 → 1 克隆自动化仓库 → 2 准备被测代码 → 3 需求分析+用例设计 → 4 代码审查 → 5 接口分析+测试生成 → 6 后端执行 → 7 前端E2E+覆盖率 → 8 结果审查 → 9 汇总报告。

- 阶段 0/1/2 真实执行（部署验证、git 克隆/分支/checkout）。
- 阶段 3-9 当前产出 **契约占位产物**（`status:"stub"`），子项目③逐个替换为真实接入，契约不变。
- 进度记于 `output/.workflow_state.json`，重跑 `/qa-workflow` 从首个未完成阶段续跑。
- 产物契约 schema 在 `skills/qa-workflow/contracts/`，可用 `skills/qa-workflow/scripts/validate_artifacts.py <output_dir>` 校验。
```
```

- [ ] **Step 2: 写端到端断言脚本 e2e_check.py**

写入 `.claude/plugins/qa-flow/skills/qa-workflow/scripts/tests/e2e_check.py`：

```python
"""端到端骨架断言：给定一个跑完的 output/ 目录，断言状态文件全终态、
所有产物存在且契约合规、3-9 产物 status=stub。供 Task 6 手动 E2E 后核对。

用法: e2e_check.py <output_dir>
"""
import json
import os
import subprocess
import sys

OUT = sys.argv[1]
SCRIPTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VALIDATOR = os.path.join(SCRIPTS, "validate_artifacts.py")

errors = []

# 1) 状态文件全 done/skipped
state = json.load(open(os.path.join(OUT, ".workflow_state.json"), encoding="utf-8"))
for ph in state["phases"]:
    if ph["status"] not in ("done", "skipped"):
        errors.append(f"阶段 {ph['id']} {ph['name']} 未完成: {ph['status']}")

# 2) 契约校验全通过
r = subprocess.run([sys.executable, VALIDATOR, OUT], capture_output=True, text=True)
if r.returncode != 0:
    errors.append("validate_artifacts 失败:\n" + r.stdout)

# 3) 关键产物存在
for f in ["deployment_info.json", "test_plan.json", "backend_test_result.json",
          "coverage_matrix.json", "WORKFLOW_REPORT.md", "QA_SUMMARY.md"]:
    if not os.path.isfile(os.path.join(OUT, f)):
        errors.append(f"缺产物: {f}")

# 4) 3-9 的 JSON 产物 status=stub
for f in ["requirement_analysis.json", "test_plan.json", "backend_test_result.json", "coverage_matrix.json"]:
    p = os.path.join(OUT, f)
    if os.path.isfile(p):
        d = json.load(open(p, encoding="utf-8"))
        if d.get("status") != "stub":
            errors.append(f"{f} 应为 status:stub，实为 {d.get('status')}")

if errors:
    print("E2E 断言失败:")
    for e in errors:
        print("  -", e)
    sys.exit(1)
print("E2E 骨架断言通过")
```

- [ ] **Step 3: 手动端到端骨架跑通（本地 git fixture）**

> qa-workflow 是 skill，需在 Claude Code 会话里真实执行。准备免网络的本地 git fixture，然后调用 `/qa-workflow`。

3a. 装插件（若尚未装）：
```
/plugin marketplace add /Users/tester/PycharmProjects/Ai学习/.claude/plugins/qa-flow
/plugin install qa-flow@qa-flow-marketplace
```

3b. 造本地 fixture 仓库 + 工作区（bash）：
```bash
mkdir -p /tmp/qa-e2e && cd /tmp/qa-e2e
# 本地 SUT 与 autotest 裸仓
for r in ecommerce api_test; do
  git init -q --bare /tmp/qa-e2e/remotes/$r.git
  tmp=$(mktemp -d); git -C "$tmp" init -q; echo "$r" > "$tmp/README.md"
  git -C "$tmp" add -A; git -C "$tmp" -c user.email=a@b.c -c user.name=t commit -qm init
  git -C "$tmp" branch -M master; git -C "$tmp" push -q /tmp/qa-e2e/remotes/$r.git master
  git -C "$tmp" checkout -qb feature/demo; echo x>>"$tmp/README.md"; git -C "$tmp" -c user.email=a@b.c -c user.name=t commit -qam f; git -C "$tmp" push -q /tmp/qa-e2e/remotes/$r.git feature/demo
done
# 业务 + 需求工作区（直接手写 config / qa-req 指向本地裸仓）
mkdir -p "/tmp/qa-e2e/ws/biz/demo-req"
cat > /tmp/qa-e2e/ws/biz/config.yaml <<'YAML'
business: { name: "biz", department: "" }
autotest:
  - { name: "api_test", type: "backend", url: "/tmp/qa-e2e/remotes/api_test.git", branch: "master", test_path: "testcases/<需求名>/" }
environments:
  - { env: "test-1", description: "", urls: [ { name: "c_end", url: "http://localhost:5173/", description: "" } ] }
repos_registry:
  - { name: "ecommerce", type: "backend", url: "/tmp/qa-e2e/remotes/ecommerce.git", base_branch: "master" }
databases: []
services: { coverage_platform: "" }
default_env: "test-1"
YAML
cat > "/tmp/qa-e2e/ws/biz/demo-req/qa-req.yaml" <<'YAML'
req: { name: "demo-req", business: "biz", description: "e2e" }
delivery:
  prd: ""
  trd: ""
  repos: [ { name: "ecommerce", branch: "feature/demo" } ]
  env: ""
YAML
printf 'last_business: "biz"\nlast_req: "demo-req"\n' > /tmp/qa-e2e/ws/.last_qa_context.yaml
echo "fixture 就绪：CWD 用 /tmp/qa-e2e/ws"
```

3c. 在 Claude Code 里把 CWD 当作 `/tmp/qa-e2e/ws`，执行 `/qa-workflow demo-req`。预期：10 阶段进度块逐步推进；阶段 0 部署验证对 localhost:5173 多半 fail（非阻断，告警继续）；阶段 1/2 真实从本地裸仓 clone 并建分支/checkout（应成功）；阶段 3-9 产出 stub；最后「✅ QA 流程完成」。

3d. 断言产物（bash）：
```bash
cd /Users/tester/PycharmProjects/Ai学习
.venv/bin/python .claude/plugins/qa-flow/skills/qa-workflow/scripts/tests/e2e_check.py /tmp/qa-e2e/ws/biz/demo-req/output
```
Expected: `E2E 骨架断言通过`。

3e. 恢复自测：把状态文件阶段 5 之后改回 pending，重跑 `/qa-workflow demo-req`，应从阶段 5 续跑、不重做 0-4：
```bash
.venv/bin/python - <<'PY'
import json
p="/tmp/qa-e2e/ws/biz/demo-req/output/.workflow_state.json"
s=json.load(open(p))
for ph in s["phases"]:
    if ph["id"]>=5: ph["status"]="pending"; ph["finished_at"]=None
s["current_phase"]=5
json.dump(s,open(p,"w"),ensure_ascii=False)
print("已把阶段5+ 重置为 pending，回到 Claude 重跑 /qa-workflow demo-req")
PY
```
重跑后再次 `e2e_check.py` 应仍 `E2E 骨架断言通过`。

3f. 清理：
```bash
rm -rf /tmp/qa-e2e && echo "清理完成"
```

- [ ] **Step 4: 提交**

```bash
cd /Users/tester/PycharmProjects/Ai学习
git add .claude/plugins/qa-flow/README.md .claude/plugins/qa-flow/skills/qa-workflow/scripts/tests/e2e_check.py
git commit -m "docs(qa-workflow): README 加 qa-workflow 用法 + 端到端骨架断言脚本"
```

---

## 完成标准

- Task 1–4：12 份 schema 合法、`validate_artifacts.py` 自测 4/4 通过、9 个 JSON stub 全部通过契约校验。
- Task 5：`qa-workflow/SKILL.md` frontmatter 合法；①插件结构校验仍 `全部校验通过`。
- Task 6：本地 git fixture 端到端跑通，`e2e_check.py` 输出「E2E 骨架断言通过」，恢复自测从中断阶段续跑。
- 全部产物分任务提交，未误动 `ecommerce/` 等无关文件。
- 契约与状态机即为子项目③的稳定接口：③ 把阶段 3-9 的 stub 换为真实接入时，schema 与状态文件结构不变。
