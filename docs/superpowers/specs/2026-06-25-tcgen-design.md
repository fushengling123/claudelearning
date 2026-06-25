# TCGen — 测试用例生成器设计文档

**日期：** 2026-06-25
**版本：** 1.0
**作者：** 资深测试工程师团队

---

## 1. 目标

构建一款面向测试工程师的测试用例生成工具，以 **PRD/TRD 需求文档为主要输入**，代码作为辅助校验，输出 **XMind 思维导图格式**的结构化测试用例。

能力分层：
- **Claude Code Skill** — 团队内的 AI 交互入口，理解需求、调用底层库、迭代优化
- **Python 核心库 (tcgen)** — 可复用核心能力，可独立 CLI 使用，不依赖 Claude Code

---

## 2. 架构总览

```
┌─────────────────────────────────────────────┐
│           Claude Code Skill Layer            │
│  /tc-gen  →  理解需求  →  调用 Python 库      │
│  交互式补充细节  →  迭代优化用例               │
└─────────────────┬───────────────────────────┘
                  │ CLI / Python API
┌─────────────────▼───────────────────────────┐
│          Python 核心库 (tcgen)               │
│                                              │
│  📥 parsers/   文档解析层                     │
│    飞书/语雀 → Markdown → 统一中间格式         │
│    Word/PDF →                              │
│                                              │
│  🧠 analyzer/  需求分析层                     │
│    PRD → 功能点提取 → 测试场景识别             │
│    TRD → 接口路径/参数/状态机提取              │
│    代码 → 辅助校验（补充遗漏，标记冲突）         │
│                                              │
│  📊 generator/ 用例生成层                     │
│    场景组装 → 用例设计 → XMind 输出            │
│                 ↓                            │
│          testcases.xmind                     │
└─────────────────────────────────────────────┘
```

### 核心流程

1. 用户提供 PRD/TRD/代码 → Python 解析为统一 Markdown 中间格式
2. PRD Analyzer 提取功能点和业务规则
3. TRD Analyzer 提取 API 路径、参数、状态机
4. Scenario Builder 组合功能和接口，生成测试场景
5. Code Validator 辅助校验（标记差异，不驱动生成）
6. Case Designer 将场景展开为具体用例节点（编号、步骤、预期）
7. XMind Writer 输出 `.xmind` 文件

### 关键设计决策

| 决策 | 说明 |
|------|------|
| 需求优先 | 代码只做"校验器"，标记实现与需求差异，不驱动用例生成 |
| Markdown 中间格式 | 所有文档解析器统一输出 Markdown，上层只处理 Markdown |
| 生成与分析分离 | analyzer 只产出场景描述，generator 负责展开成用例 |
| XMind 独立 | 输出层与业务层解耦，后续可扩展 Excel/JSON/脚本 |

---

## 3. XMind 用例分层模型

```
🎯 [模块名称] 功能测试用例
│
├── 📁 接口测试 (API Tests)
│   ├── 📋 POST /api/users/login
│   │   ├── ✅ 正向：正确手机号+密码 → 200 + token
│   │   ├── ❌ 异常：错误密码 → 401
│   │   ├── 🔲 边界：空字符串密码 → 400
│   │   └── 🏷 状态：已登录后再次登录 → 业务规则
│   └── ...
│
├── 📁 业务场景 (E2E Scenarios)
│   ├── 🛒 完整购物流程
│   │   ├── 1. 用户注册 → 200
│   │   ├── 2. 浏览商品列表 → 200 + 含分类
│   │   ├── 3. 加入购物车 → 库存扣减
│   │   └── ...
│   └── ↩️ 退款流程
│       └── ...
│
└── 📁 异常与边界 (Edge Cases & Errors)
    ├── 💥 并发场景
    │   ├── 同时下单最后一库存
    │   └── 重复申请退款
    ├── 🔐 权限校验
    └── ⏱ 超时与重试
```

### 每个用例节点包含

- **用例编号** — 自动生成，格式 `TC_{模块名}_{序号}`
- **前置条件** — 执行前必须满足的状态
- **测试步骤** — 操作序列
- **预期结果** — 状态码 / 响应体 / 数据库验证 / 副作用
- **优先级** — P0 (核心路径) / P1 (重要) / P2 (一般) / P3 (边缘)

---

## 4. Python 核心库模块设计

```
tcgen/                          # Python 包
├── __init__.py
├── cli.py                      # CLI 入口 (供独立使用)
│
├── parsers/                    # 📥 文档解析 → 统一 Markdown
│   ├── __init__.py
│   ├── base.py                 # BaseParser 抽象类
│   ├── feishu.py               # 飞书文档 (WebFetch → MD)
│   ├── yuque.py                # 语雀文档
│   ├── markdown.py             # 本地 MD 文件
│   ├── docx_parser.py          # Word/PDF (python-docx)
│   └── merger.py               # 多文档合并 + 去重
│
├── analyzer/                   # 🧠 需求分析
│   ├── __init__.py
│   ├── prd_analyzer.py         # PRD → 功能点 + 业务规则
│   ├── trd_analyzer.py         # TRD → API路径/参数/状态机
│   ├── code_validator.py       # 代码辅助校验(只标记差异)
│   └── scenario_builder.py     # 功能点 + 接口 → 测试场景
│
├── generator/                  # 📊 用例生成
│   ├── __init__.py
│   ├── case_designer.py        # 场景 → 用例节点(含编号/步骤)
│   ├── xmind_writer.py         # 用例节点 → .xmind 文件
│   └── templates/              # XMind 模板
│
└── models/                     # 数据模型
    ├── __init__.py
    ├── feature.py              # FeaturePoint / BusinessRule
    ├── api_spec.py             # ApiEndpoint / Parameter
    ├── test_case.py            # TestCase / TestScenario / TestStep
    └── enums.py                # Priority / CaseType / ResultType
```

### 各包职责

| 包 | 输入 | 输出 | 依赖 |
|----|------|------|------|
| `parsers/` | PRD/TRD/代码原始文件 | 统一 Markdown | python-docx, requests |
| `analyzer/` | 统一 Markdown | FeaturePoint[], ApiEndpoint[], Scenario[] | 无外部依赖 |
| `generator/` | Scenario[] | .xmind 文件 | xmind |

### 关键模块说明

**`code_validator.py`** — 唯一读代码的模块：
- 输入：已提取的 FeaturePoint[] + ApiEndpoint[]
- 行为：扫描代码，标记"需求提到但代码未实现"或"代码有但需求未描述"
- 输出：ValidationReport（差异列表，不修改用例，供质检参考）

**`scenario_builder.py`** — 组装测试场景：
- 正向场景：每个 API 至少一条 200 路径
- 异常场景：根据参数约束生成 400/401/403/404 用例
- 边界场景：根据参数类型生成空值/超长/负数/SQL 注入等用例
- 状态机场景：从 TRD 状态图生成状态流转合法/非法路径
- 业务场景：从 PRD 功能点组装端到端流程

---

## 5. Claude Code Skill 接口设计

### 命令

```
/tc-gen <PRD路径> <TRD路径> [--code <代码路径>] [--format xmind|excel|json]
```

### Skill 职责

1. **输入收集** — 接收 PRD/TRD/代码路径，调用 WebFetch 或 Read 获取内容
2. **上下文构建** — 将文档内容传给 Python 库
3. **交互式补充** — 对于需求中模糊的部分，向用户提问
4. **调用核心库** — 执行 `tcgen` 生成用例
5. **结果展示** — 展示用例摘要、统计、差异报告
6. **迭代优化** — 用户反馈后修改用例并重新生成

### 交互示例

```
用户: /tc-gen prd.md trd.md --code src/

AI: 正在解析...
    ✓ PRD: 提取 8 个功能点, 12 条业务规则
    ✓ TRD: 提取 14 个 API, 3 个状态机
    ⚠ 代码校验: 2 处差异 (需求有但代码未实现: DELETE /api/cart/items)
    
    问题: 购物车合并逻辑——用户登录后本地未登录购物车与线上购物车合并，如何处理？
    A) 线上覆盖本地  B) 本地覆盖线上  C) 合并(数量相加)
    
用户: A

AI: 已确认。正在生成 XMind...
    ✓ 接口测试: 42 条
    ✓ 业务场景: 8 条
    ✓ 异常边界: 15 条
    ✓ 总计: 65 条用例
    
    文件已保存: testcases.xmind
```

---

## 6. 技术选型

| 层 | 技术 | 理由 |
|----|------|------|
| Skill 层 | Claude Code Skill (.md + JS) | 原生支持，团队共享 |
| CLI 入口 | Python `click` 或 `argparse` | 标准 CLI 框架 |
| 文档解析 | python-docx, PyPDF2, requests | 成熟稳定 |
| XMind 生成 | xmind (PyPI) | 原生 .xmind 格式 |
| 代码分析 | 正则 + AST (Python/Java/TS) | 轻量校验，非深度分析 |
| 分发 | pip install / git clone | 团队内使用场景 |

---

## 7. 后续扩展

| 优先级 | 扩展方向 | 说明 |
|--------|---------|------|
| P1 | Excel 输出 | 适配 TAPD/Jira 导入 |
| P1 | 自动化脚本生成 | 生成 pytest/Playwright 基础脚本框架 |
| P2 | 脑图在线预览 | 生成 HTML 预览版 |
| P2 | CI 集成 | Git Hook 触发自动生成 |
| P3 | 智研/TestLink 对接 | 直接推送用例到测试管理平台 |

---

## 8. 验证标准

- 输入标准 PRD+TRD → 输出 XMind ≥ 30 条有效用例
- 自动提取的 API ≥ 源码中接口数量的 90%
- 代码校验差异报告准确性 ≥ 95%
- 单次生成耗时 ≤ 3 分钟（标准文档规模）
