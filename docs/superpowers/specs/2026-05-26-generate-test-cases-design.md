# 测试用例生成 Skill 设计文档

**日期**：2026-05-26  
**作者**：资深软件测试工程师  
**状态**：已确认，待实施

---

## 1. 概述

设计一个通用的 Claude Code Skill（`/generate-test-cases`），能够读取任意项目的 PRD / TRD 需求文档（以代码作为辅助参考），自动生成结构化测试用例，并输出可直接用 XMind 软件打开的 `.xmind` 文件。

适用于个人工作和团队共用。

---

## 2. 触发方式

```bash
# 不指定模块：列出所有可用模块，让用户选择
/generate-test-cases

# 指定模块名：直接处理对应文档
/generate-test-cases 用户模块
```

---

## 3. 执行流程

```
Step 1：探索文档
  └── 扫描 docs/prd/ 和 docs/trd/ 目录
  └── 若指定了模块名 → 只读取对应文件
  └── 若未指定     → 列出所有可用模块，等待用户选择后继续

Step 2：读取代码（辅助，非正确性依据）
  └── 查找对应 Controller 文件
  └── 提取 @RequestMapping 路径、参数、返回值
  └── 代码仅用于补全接口路径，不以代码逻辑判断正确性

Step 3：规划测试用例（内部思考，不输出到终端）
  └── 功能测试：识别每个功能点 → 正常 / 异常 / 边界场景
  └── 接口测试：每个 HTTP 端点 → 正常 / 异常，附状态码和错误码

Step 4：生成 Python 脚本并执行
  └── 按 XMind XML 模板动态生成 content.xml
  └── 使用 zipfile 标准库打包为 .xmind
  └── 输出至 docs/test-cases/<模块名>-test-cases.xmind

Step 5：打印摘要
  └── 文件路径
  └── 功能测试用例数量 / 接口测试用例数量
```

---

## 4. 思维导图结构

### 4.1 整体层级

```
【模块名称】（根节点）
├── 🧪 功能测试
│   └── 功能点（如：手机号登录）
│       ├── 正常场景
│       │   └── TC-F-001 · <用例标题> [P0]
│       │       ├── 前置条件：...
│       │       ├── 操作步骤：...
│       │       └── 预期结果：...
│       ├── 异常场景
│       │   └── TC-F-002 · <用例标题> [P1]
│       └── 边界场景
│           └── TC-F-003 · <用例标题> [P1/P2]
└── 🔌 接口测试
    └── POST /api/xxx
        ├── 正常场景
        │   └── TC-A-001 · <用例标题> [P0]
        │       ├── 前置条件：...
        │       ├── 请求参数：{ key: value }
        │       └── 预期结果：HTTP 200，code:0，...
        └── 异常场景
            └── TC-A-002 · <用例标题> [P1]
                └── 预期结果：HTTP 4xx，错误码 xxxxx
```

### 4.2 用例编号规则

| 类型 | 格式 | 示例 |
|---|---|---|
| 功能测试 | `TC-F-NNN` | TC-F-001, TC-F-002 |
| 接口测试 | `TC-A-NNN` | TC-A-001, TC-A-002 |

编号在单次执行中全局唯一，从 001 开始递增。

### 4.3 优先级判断规则

| 优先级 | 适用场景 |
|---|---|
| **P0** | 核心正常流；功能缺失即为阻塞 bug |
| **P1** | 主要异常流、权限校验、业务规则边界 |
| **P2** | 次要边界值、非核心路径、格式校验 |

---

## 5. XMind 文件技术规范

### 5.1 文件格式

`.xmind` 文件为 ZIP 包，包含：

```
content.xml              ← 思维导图主体（动态生成）
META-INF/container.xml   ← 格式标识（固定内容）
```

### 5.2 content.xml 骨架

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xmap-content version="2.0">
  <sheet id="sheet-1">
    <topic id="root">
      <title>【模块名称】</title>
      <children>
        <topics type="attached">

          <!-- 功能测试分支 -->
          <topic id="func-branch">
            <title>🧪 功能测试</title>
            <children>
              <topics type="attached">
                <!-- 功能点节点 -->
                <topic id="func-feature-1">
                  <title>功能点名称</title>
                  <children>
                    <topics type="attached">
                      <!-- 场景类型节点 -->
                      <topic id="func-normal-1">
                        <title>正常场景</title>
                        <children>
                          <topics type="attached">
                            <!-- 用例节点 -->
                            <topic id="tc-f-001">
                              <title>TC-F-001 · 用例标题</title>
                              <labels><label>P0</label></labels>
                              <children>
                                <topics type="attached">
                                  <topic><title>前置条件：...</title></topic>
                                  <topic><title>操作步骤：...</title></topic>
                                  <topic><title>预期结果：...</title></topic>
                                </topics>
                              </children>
                            </topic>
                          </topics>
                        </children>
                      </topic>
                    </topics>
                  </children>
                </topic>
              </topics>
            </children>
          </topic>

          <!-- 接口测试分支 -->
          <topic id="api-branch">
            <title>🔌 接口测试</title>
            <children>
              <topics type="attached">
                <!-- 端点节点 -->
                <topic id="api-endpoint-1">
                  <title>POST /api/xxx</title>
                  <children>
                    <topics type="attached">
                      <topic id="api-normal-1">
                        <title>正常场景</title>
                        <children>
                          <topics type="attached">
                            <topic id="tc-a-001">
                              <title>TC-A-001 · 用例标题</title>
                              <labels><label>P0</label></labels>
                              <children>
                                <topics type="attached">
                                  <topic><title>前置条件：...</title></topic>
                                  <topic><title>请求参数：{ ... }</title></topic>
                                  <topic><title>预期结果：HTTP 200，code:0，...</title></topic>
                                </topics>
                              </children>
                            </topic>
                          </topics>
                        </children>
                      </topic>
                    </topics>
                  </children>
                </topic>
              </topics>
            </children>
          </topic>

        </topics>
      </children>
    </topic>
  </sheet>
</xmap-content>
```

### 5.3 META-INF/container.xml（固定内容）

```xml
<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0">
  <rootfiles>
    <rootfile full-path="content.xml"/>
  </rootfiles>
</container>
```

### 5.4 Python 脚本生成策略

Claude 在 Step 4 中动态生成并执行如下结构的 Python 脚本：

```python
import xml.etree.ElementTree as ET
import zipfile, os, uuid

def make_id():
    return str(uuid.uuid4())[:8]

# 构建 XML 树
root_el = ET.Element("xmap-content", version="2.0")
sheet = ET.SubElement(root_el, "sheet", id="sheet-1")
# ... 按用例数据递归构建节点 ...

# 写入文件
os.makedirs("docs/test-cases", exist_ok=True)
xml_str = ET.tostring(root_el, encoding="unicode", xml_declaration=False)
xml_bytes = ('<?xml version="1.0" encoding="UTF-8"?>\n' + xml_str).encode("utf-8")

container_xml = b'''<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0">
  <rootfiles>
    <rootfile full-path="content.xml"/>
  </rootfiles>
</container>'''

with zipfile.ZipFile("docs/test-cases/<模块名>-test-cases.xmind", "w") as zf:
    zf.writestr("content.xml", xml_bytes)
    zf.writestr("META-INF/container.xml", container_xml)

print("✅ 生成完成：docs/test-cases/<模块名>-test-cases.xmind")
```

---

## 6. 输出产物

```
docs/test-cases/
└── <模块名>-test-cases.xmind   ← 可直接用 XMind 打开

终端摘要示例：
✅ 文件已生成：docs/test-cases/用户模块-test-cases.xmind
📊 功能测试用例：12 条（P0: 4 / P1: 6 / P2: 2）
📊 接口测试用例：8 条（P0: 3 / P1: 5）
```

---

## 7. Skill 文件位置

```
~/.claude/plugins/custom/skills/generate-test-cases.md
```

---

## 8. 通用性保障

Skill 不硬编码任何模块名或接口路径，每次执行时：
- 自动扫描当前项目的文档目录
- 自动识别 PRD/TRD 文件结构
- 适用于任意技术栈（Spring Boot / FastAPI / Node.js 等均可）

---

## 9. 不在本期范围内

- 自动同步测试用例到 Jira / 飞书多维表格
- 测试用例执行结果回填
- 多模块批量生成（后续迭代可加）
