# 接口自动化测试平台 设计文档（spec）

- **状态**：Approved（pending implementation plan）
- **作者**：小小小帅哥
- **创建时间**：2026-05-29
- **代号目录**：`test-platform/`
- **基线需求文档**：飞书 wiki [设计一个接口自动化测试平台](https://gqwdmfwk7m2.feishu.cn/wiki/ZRT0wp2MsiCnTPktyaMcaDRfnPb)

---

## 1. 目标与范围

构建一个 **Web 形态的接口自动化测试平台**，用于**编排、调度、记录**基于 pytest + Allure 的接口测试项目（被调度对象之一即本仓库已有的 `api_test/` 框架）。需满足需求文档的 6 点：

1. 支持配置接口自动化测试，配置以 **git 仓库**为单位，通过 **pytest 命令行**运行
2. 支持配置不同的**用例路径**
3. 支持**手动执行**与 **cron 表达式定时执行**，执行完在执行记录展示结果
4. 结果包含用例**成功数/失败数**，每条记录有**重试按钮**和**报告按钮**
5. 点击重试可重新执行，点击报告展示该记录的 **Allure 报告**
6. **总览页**展示当天执行情况、本周执行情况、**高频失败用例**

### 1.1 v1 范围

- 项目（git 仓库）管理：CRUD，含分支、安装命令、环境变量、Python 解释器
- 测试配置管理：同一项目下可建多个配置，各自指定用例路径 + pytest 参数 + markers
- 执行：手动触发 + cron 定时触发（APScheduler）+ 重试，后台异步执行，并发受限
- 执行记录：状态、成功/失败/跳过数、耗时、git commit、触发方式、重试溯源
- Allure 报告：每次执行生成独立静态 HTML，平台内可查看
- 总览看板：当天卡片、本周趋势、高频失败用例 Top N
- 前端：Vue3 + Element Plus，单用户、无登录鉴权

### 1.2 v1 明确不做（Out of Scope）

保留扩展点但 v1 不实现，避免 scope 蔓延：

- 用户体系 / 登录鉴权 / 多团队权限（按"单用户"假设）
- 被测系统（SUT）的启停编排——平台只负责跑 pytest，SUT 需事先就绪
- Docker / Celery 分布式执行（v1 用本机子进程 + 线程池）
- UI 自动化的浏览器/headless 专属配置（仅预埋 `category` 字段，见 §7）
- Allure 历史趋势合并（每次执行独立报告，不做 history 累积）
- 通知（飞书/邮件等）—— 现有 `api_test` 自带飞书通知，平台层 v1 不重复做
- git 私有仓库的复杂凭据管理（v1 支持公开仓库或 URL 内嵌 token / 本机已配置 SSH）

### 1.3 与现有代码的关系

- 平台是**新建独立目录** `test-platform/`，与 `ecommerce/`（被测后端）、`ecommerce-web/`（被测前端）、`api_test/`（被调度的测试框架）**平级、零代码耦合**。
- `api_test/` 作为平台的首个示范"项目"被注册：它的 pytest 调用契约已确认为
  `pytest <用例路径> --env=test --alluredir=<dir>` → 产出 allure-results。

---

## 2. 整体架构

```
test-platform/
├── backend/                       FastAPI 服务（端口 8000）
│   ├── app/
│   │   ├── main.py                应用入口、生命周期、静态报告挂载、scheduler 启动
│   │   ├── core/                  配置、DB session、并发信号量
│   │   ├── models/                SQLAlchemy ORM 实体
│   │   ├── schemas/               Pydantic 请求/响应模型
│   │   ├── api/                   REST 路由：projects / configs / executions / schedules / dashboard
│   │   ├── services/
│   │   │   ├── git_service.py     clone / fetch / checkout，返回 commit
│   │   │   ├── executor.py        编排：git → venv install → pytest → 解析 → allure generate
│   │   │   ├── allure_service.py  生成静态报告 / 报告路径
│   │   │   ├── result_parser.py   解析 allure result.json → 计数 + case_result
│   │   │   └── dashboard_service.py 总览聚合查询
│   │   └── scheduler/             APScheduler 封装；启动时从 schedule 表加载
│   ├── workspaces/                各 project 的 git clone + venv（gitignore）
│   ├── data/executions/<id>/      allure-results / allure-report / run.log（gitignore）
│   ├── alembic/                   数据库迁移
│   └── requirements.txt
└── web/                           Vue3 + Vite + Element Plus（端口 5174，代理 /api → 8000）
    └── src/
        ├── api/                   axios 封装，每模块一个文件
        ├── views/                 dashboard / projects / executions / schedules
        ├── router/  stores/  components/
```

### 2.1 数据流

1. 前端 REST 调用 → 后端创建 `execution` 记录（status=pending）
2. 后端把执行任务提交到后台（`ThreadPoolExecutor` + `Semaphore` 限并发，默认 2）
3. 执行器：git 更新仓库（per-project 锁串行化）→ 必要时 venv 装依赖 → 子进程跑 pytest（`--alluredir` + `--junitxml`）→ 解析结果 → `allure generate` 出静态报告 → 回写 execution
4. cron：APScheduler 到点触发同一条执行链路（trigger_type=cron）
5. 报告：静态目录挂载到 `/reports/<execution_id>/`，前端用 iframe / 新标签页打开

---

## 3. 数据模型（MySQL，独立库 `test_platform`）

ORM 用 SQLAlchemy，迁移用 Alembic。所有时间字段 UTC 存储，前端本地化展示。

### 3.1 `project`（项目 = git 仓库）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | BIGINT PK | |
| name | VARCHAR | 项目名（唯一） |
| git_url | VARCHAR | git 仓库地址（http/ssh） |
| branch | VARCHAR | 默认分支，默认 `main` |
| category | ENUM(`api`,`ui`) | 默认 `api`；为后期 UI 自动化"单独页面"预埋 |
| install_cmd | VARCHAR | 依赖安装命令，默认 `pip install -r requirements.txt` |
| python_bin | VARCHAR | 创建 venv 用的 Python，默认 `python3` |
| env_vars | JSON | 跑 pytest 时注入的环境变量（如 `API_TEST_ENV`） |
| created_at / updated_at | DATETIME | |

### 3.2 `test_config`（测试配置）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | BIGINT PK | |
| project_id | BIGINT FK | |
| name | VARCHAR | 配置名 |
| case_paths | VARCHAR | 用例路径，空格分隔可多个（如 `testcases/http testcases/scenarios`）→ 满足需求 2 |
| pytest_args | VARCHAR | 额外 pytest 参数（如 `--env=test`） |
| markers | VARCHAR | `-m` 标记表达式（如 `smoke`），可空 |
| created_at / updated_at | DATETIME | |

### 3.3 `schedule`（定时任务）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | BIGINT PK | |
| config_id | BIGINT FK | |
| cron_expr | VARCHAR | 5/6 段 cron 表达式 |
| enabled | BOOLEAN | 开关；启动时仅加载 enabled=true |
| created_at / updated_at | DATETIME | |

### 3.4 `execution`（执行记录）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | BIGINT PK | |
| config_id | BIGINT FK | |
| trigger_type | ENUM(`manual`,`cron`,`retry`) | 触发方式 |
| status | ENUM(`pending`,`running`,`success`,`failed`,`error`) | `error`=框架级失败（git/装包/超时）；`failed`=用例有失败 |
| total / passed / failed / skipped | INT | 用例计数 |
| duration_ms | BIGINT | 执行耗时 |
| git_commit | VARCHAR | 本次执行的 commit short hash |
| retry_of_id | BIGINT NULL | 重试时指向原 execution |
| started_at / finished_at | DATETIME | |

### 3.5 `case_result`（单用例结果，用于高频失败聚合）

| 字段 | 类型 | 说明 |
|---|---|---|
| id | BIGINT PK | |
| execution_id | BIGINT FK | |
| nodeid | VARCHAR | pytest nodeid（如 `testcases/http/test_order.py::test_pay`） |
| name | VARCHAR | 用例展示名 |
| status | ENUM(`passed`,`failed`,`broken`,`skipped`) | |
| duration_ms | BIGINT | |

> 高频失败用例 = `SELECT nodeid, COUNT(*) FROM case_result WHERE status IN ('failed','broken') AND execution 在窗口内 GROUP BY nodeid ORDER BY COUNT(*) DESC LIMIT N`。

---

## 4. 执行器（核心）

`executor.run(execution_id)` 在后台线程中执行，全程更新 `execution`：

1. **git 阶段**（持 per-project 锁，串行化）：
   - 仓库目录不存在 → `git clone <git_url> -b <branch> workspaces/<project_id>/repo`
   - 已存在 → `git fetch && git checkout <branch> && git reset --hard origin/<branch>`
   - 记录 `git rev-parse --short HEAD` → `git_commit`
2. **依赖阶段**：项目专属 venv `workspaces/<project_id>/venv`；首次创建或显式"重装"时运行 `install_cmd`，实现依赖隔离
3. **执行阶段**：
   ```
   <venv>/bin/python -m pytest <case_paths> <pytest_args> [-m <markers>] \
     --alluredir=data/executions/<id>/allure-results \
     --junitxml=data/executions/<id>/junit.xml
   ```
   - cwd = 仓库根；env = 宿主环境 + 项目 `env_vars`
   - stdout/stderr 落 `data/executions/<id>/run.log`
   - 设超时上限（默认 30 分钟），超时杀进程并置 `status=error`
4. **解析阶段**：`result_parser` 读 allure-results 下 `*-result.json`，统计 passed/failed/broken/skipped 与逐条 `case_result`；据此定 `status`（有 failed/broken→`failed`，否则 `success`）
5. **报告阶段**：`allure generate <results> -o <report> --clean` 生成静态 HTML
6. **收尾**：回写计数、耗时、finished_at

- **重试**：复制原 execution 的 config，新建 execution（`trigger_type=retry`, `retry_of_id=原id`），走同一 `run()`
- **并发**：全局 `Semaphore`（默认 2）限制同时跑的 execution 数；git 阶段额外 per-project 锁
- **前置依赖**：平台不管 SUT 启停；如 `api_test` 需后端开启 test-backdoor、seed 账号，这些由运行环境事先就绪
- **宿主依赖**：需安装 `allure` 命令行（现有 `api_test` README 已在用）、`git`、`python3`

---

## 5. REST API

| 方法 & 路径 | 说明 |
|---|---|
| `GET/POST /api/projects`、`GET/PUT/DELETE /api/projects/{id}` | 项目 CRUD |
| `GET/POST /api/projects/{id}/configs`、`PUT/DELETE /api/configs/{id}` | 测试配置 CRUD |
| `POST /api/configs/{id}/run` | 手动触发执行 → 返回 execution_id |
| `GET /api/executions`（分页/筛选）、`GET /api/executions/{id}` | 执行记录列表/详情 |
| `POST /api/executions/{id}/retry` | 重试 → 返回新 execution_id |
| `GET /api/executions/{id}/log` | 拉取 run.log |
| `GET/POST /api/configs/{id}/schedules`、`PUT/DELETE /api/schedules/{id}` | 定时任务 CRUD（写操作同步增删 APScheduler job） |
| `GET /api/dashboard/overview` | 总览聚合：今日、本周、高频失败 |
| 静态挂载 `/reports/{execution_id}/` | Allure 静态报告 |

统一响应包络（沿用现有项目习惯）：`{"code":0,"msg":"success","data":...}`，失败 `code` 非 0。

---

## 6. 前端页面（Vue3 + Element Plus）

1. **总览 Dashboard**（首页）：
   - 当天卡片：执行总数 / 通过率 / 失败数
   - 本周每日趋势图（执行数 + 通过/失败，折线或柱状）
   - 高频失败用例 Top N 表格
2. **项目管理**：项目列表 + 表单（git 配置）；进入项目看其测试配置列表，配置可【运行】
3. **执行记录**：分页列表（配置名、触发方式、状态、成功/失败、耗时、时间），每行 **【重试】【报告】**；报告按钮打开 `/reports/{id}/`（iframe 弹窗或新标签）；可展开看 run.log
4. **定时任务**：cron 列表 + 表单（绑定配置）、启用开关

axios 响应拦截器：`code===0` 返回 `data`，否则 `ElMessage.error`（沿用现有 `ecommerce-web` 约定）。

---

## 7. 后期 UI 自动化扩展点

UI 自动化（Playwright / Selenium）同样以 **pytest + Allure** 运行，因此 **Project / Config / Execution / 执行链路整套零改动复用**。落地时只需：

- 创建 `category=ui` 的项目（已预埋字段）
- 前端按 `category` 在导航中拆出"UI 自动化"独立页面（复用同组件，过滤 `category`）
- 如需 headless/有头、浏览器类型等，作为项目 `env_vars` 或 `pytest_args` 传入，无需改模型

---

## 8. 测试策略

- **后端**：pytest + httpx TestClient。`result_parser`、`git_service`、`dashboard_service` 用真实临时目录/SQLite 内存库做单元测试；executor 用一个最小 fixture pytest 项目（含 1 通过 + 1 失败用例）做端到端冒烟（验证计数、报告生成、重试、状态机）。
- **前端**：Vitest + happy-dom，API 模块 `vi.mock`，覆盖各页面渲染与交互（沿用 `ecommerce-web` 约定）。

---

## 9. 验收清单

- [ ] 注册 `api_test` 项目 + 一个 `testcases/http` 配置，手动执行成功，记录显示成功/失败数
- [ ] 配置第二个用例路径（如 `testcases/scenarios`），独立执行
- [ ] 配 cron（如每 5 分钟），到点自动产生 cron 触发的执行记录
- [ ] 点击【重试】产生 retry 记录并溯源原记录
- [ ] 点击【报告】打开该记录的 Allure 报告
- [ ] 总览页显示当天/本周执行情况与高频失败用例 Top N
- [ ] 后端单测与前端单测全绿
