# Java 代码覆盖率模块 设计文档（spec）

- **状态**：Approved（pending implementation plan）
- **作者**：小小小帅哥
- **创建时间**：2026-06-02
- **归属**：`test-platform/`（接口自动化测试平台）新增独立模块"代码覆盖率"

---

## 1. 目标与范围

在 test-platform 中新增一个**代码覆盖率模块**：展示某个 Java 仓库**被测分支对比 master** 的覆盖率情况——能看到被测分支、**全量行覆盖率**、**增量行覆盖率**；点进去能看到具体源码，**未覆盖行红色**、覆盖行绿色、本次增量改动行有标注。新开一个菜单"代码覆盖率"。

### 1.1 v1 范围
- 行覆盖率（line coverage）：全量 + 增量（diff vs master）
- 基于 **JaCoCo**（被测仓库 pom 配 jacoco agent，跑测试产出 `jacoco.xml`）
- 平台 clone 仓库、跑构建命令生成覆盖率，解析 `jacoco.xml`
- 被测分支**运行时选择**（远端分支下拉），基准固定 `master`
- 自建源码查看器（逐行红/绿/无色 + 增量改动行标注）

### 1.2 明确不做（YAGNI）
- 分支覆盖率 / 方法覆盖率 / 类覆盖率（只做行）
- 多模块 Maven 聚合的特殊处理（v1 用单个 `jacoco.xml`，可指向聚合报告路径）
- 覆盖率趋势历史图、阈值红线门禁
- 停止按钮（有超时保护即可）
- 登录鉴权（与平台一致，单用户）

---

## 2. 整体架构

复用平台技术栈：FastAPI + SQLAlchemy + Alembic、`git_service`（含 BatchMode/超时修复）、后台线程执行器模式、Vue3 + Element Plus。新增后端 `app/api/coverage.py`、`app/services/coverage_*`、新模型，与前端 `CoverageView`/`CoverageDetailView`/源码查看器。

核心流程：注册 Java 仓库 → 运行时选分支 → 后台任务：clone 到该分支 → `git diff origin/master...HEAD` 得改动行 → 跑 `build_cmd` 产出 `jacoco.xml` → 解析逐行覆盖 → 算全量/增量行覆盖率 → 每个源文件快照"源码+逐行状态"到磁盘 → 回写记录。

---

## 3. 数据模型（MySQL 新表，Alembic 迁移）

### 3.1 `coverage_project`
| 字段 | 类型 | 说明 |
|---|---|---|
| id | BIGINT PK | |
| name | VARCHAR(128) unique | |
| git_url | VARCHAR(512) | Java 仓库地址（支持 file:// 本地路径） |
| base_branch | VARCHAR(128) default `master` | 增量对比基准 |
| build_cmd | VARCHAR(512) default `mvn -q test` | 产出 jacoco 的构建命令 |
| jacoco_xml_path | VARCHAR(512) default `target/site/jacoco/jacoco.xml` | 构建后 jacoco.xml 相对路径 |
| source_roots | VARCHAR(1024) default `src/main/java` | 源码根（空格分隔，定位源文件） |
| env_vars | JSON | 注入构建的环境变量（如 JAVA_HOME/PATH/MAVEN_OPTS） |
| created_at / updated_at | DATETIME | |

> 不含固定 branch 字段——被测分支运行时选择。

### 3.2 `coverage_run`
| 字段 | 类型 | 说明 |
|---|---|---|
| id | BIGINT PK | |
| project_id | BIGINT FK→coverage_project ON DELETE CASCADE | |
| branch | VARCHAR(256) | **被测分支**（本次运行选择） |
| status | VARCHAR(16) | pending / running / success / error |
| commit | VARCHAR(64) | 被测分支 short commit |
| base_commit | VARCHAR(64) | base_branch short commit |
| total_lines / covered_lines | INT | 全量可执行行 / 已覆盖行 |
| line_coverage | FLOAT | 全量行覆盖率（0~1） |
| diff_total_lines / diff_covered_lines | INT | 增量可执行改动行 / 其中已覆盖 |
| diff_coverage | FLOAT | 增量行覆盖率（0~1；无改动行时为 None） |
| duration_ms | BIGINT | |
| error_msg | VARCHAR(2048) | |
| started_at / finished_at | DATETIME | |
| created_at | DATETIME default Python utcnow | 与平台时区策略一致 |

### 3.3 `coverage_file`
| 字段 | 类型 | 说明 |
|---|---|---|
| id | BIGINT PK | |
| run_id | BIGINT FK→coverage_run ON DELETE CASCADE | |
| path | VARCHAR(512) | 源文件相对路径（如 `com/ecommerce/order/service/impl/OrderServiceImpl.java`） |
| total_lines / covered_lines | INT | 该文件全量 |
| line_coverage | FLOAT | |
| diff_total_lines / diff_covered_lines | INT | 该文件增量 |
| diff_coverage | FLOAT NULL | |
| snapshot | VARCHAR(512) | 该文件源码+逐行状态 JSON 的磁盘相对路径 |

### 3.4 磁盘产物
`PathBuilder` 扩展覆盖率路径：`data/coverage/<run_id>/`：
- `build.log` — 构建输出
- `jacoco.xml` — 拷贝留存（可选）
- `files/<序号>.json` — 每个源文件快照：`{path, total, covered, diff_total, diff_covered, lines:[{n, status, changed}], }`，`status ∈ covered|missed|none`，`changed`=是否本次增量改动行。

> 快照独立于工作区：后续运行会 `git reset --hard` 工作区，旧 run 的源码靠快照保证可重现。

---

## 4. 覆盖率计算（服务层）

模块拆分（每个单一职责、可独立测试）：

- `app/services/coverage/git_diff.py` — `changed_lines(repo_dir, base_branch, log) -> Dict[path, Set[int]]`
  - `git merge-base origin/<base> HEAD` 求分叉点；`git diff --unified=0 <merge-base> HEAD` 解析 hunk，取**新版本侧新增/修改行号**（`@@ -a,b +c,d @@` 的 c..c+d-1，结合 `+` 行），按文件聚合。路径相对仓库根。
- `app/services/coverage/jacoco_parser.py` — `parse(jacoco_xml_path) -> Dict[sourcefile_rel_path, Dict[lineno, "covered"|"missed"]]`
  - 遍历 `<package name>/<sourcefile name>/<line nr ci mi>`：`ci>0`→covered，`ci==0 and mi>0`→missed，其余行不可执行（不入表）。`sourcefile_rel_path = package_name + "/" + sourcefile_name`。
- `app/services/coverage/aggregator.py` — 纯函数，输入 jacoco 行表 + 改动行集合，输出：
  - 全量：`covered=Σ covered 行`，`total=Σ (covered+missed) 行`，`rate=covered/total`
  - 增量：对每个文件，改动行 ∩ 可执行行 = diff_total，其中 covered = diff_covered；汇总求 `diff_coverage`（diff_total=0 → None）
  - 每文件汇总 + 合成 `lines` 数组（合并 jacoco 状态与 changed 标记，行号取源码全部行，jacoco 没有的行 status=none）
- `app/services/coverage/runner.py` — 编排：建 run 行 → 后台执行 → 调用上面三者 → 读源码写快照 → 回写。clone/构建复用 git_service + 可超时子进程（沿用 executor 的 `_run_proc` 思路：进程组 + 超时 + 实时日志）。
- `app/services/coverage/branches.py` — `list_remote_branches(git_url) -> List[str]`：`git ls-remote --heads <url>` 解析 `refs/heads/<name>`。

---

## 5. REST API（`app/api/coverage.py`）

| 方法 & 路径 | 说明 |
|---|---|
| `GET/POST /api/coverage/projects`、`PUT/DELETE /api/coverage/projects/{id}` | 覆盖率项目 CRUD |
| `GET /api/coverage/projects/{id}/branches` | 远端分支列表（下拉用） |
| `POST /api/coverage/projects/{id}/run` body `{branch}` | 触发运行 → 返回 run_id |
| `GET /api/coverage/runs?project_id=` | 运行记录分页/筛选 |
| `GET /api/coverage/runs/{id}` | 运行详情：汇总 + 文件列表（coverage_file） |
| `GET /api/coverage/runs/{id}/files/{file_id}` | 单文件源码 + 逐行状态（读磁盘快照） |
| `GET /api/coverage/runs/{id}/log` | 构建日志 |

统一 `Result` 包络（沿用平台约定）。

---

## 6. 前端（新菜单"代码覆盖率"）

1. **覆盖率页 `CoverageView`**（菜单）：
   - 上方"覆盖率项目"区（可折叠展开，类似项目页）：注册/编辑/删除；每项有【运行】（弹窗选分支，分支下拉来自 branches 接口）
   - 下方"运行记录"列表：列 **项目、分支、全量行覆盖率、增量行覆盖率、状态、时间**，操作【详情】【重新运行】【日志】；覆盖率用百分比 +（可选）进度条/颜色
2. **详情页 `CoverageDetailView`**（路由 `/coverage/runs/:id`）：
   - 顶部三卡片：**当前分支**、**全量行覆盖率%**、**增量行覆盖率%**（+ base commit / 被测 commit）
   - 文件列表表格：路径、全量%、增量%、未覆盖行数；点行 → 源码查看器
3. **源码查看器**（弹窗或子区）：渲染整文件源码，行号 + 内容；**未覆盖行红底、覆盖行绿底、不可执行行无色**；左侧竖条标注**增量改动行**；顶部图例。等宽字体、可滚动。

复用 `utils/format`（时间）、`request`（Result 解包）、axios 约定。

---

## 7. 与现有系统的集成 / 复用

- `git_service`：直接复用（已含 GIT_TERMINAL_PROMPT=0 + BatchMode + 超时）
- 子进程执行：参考 `executor._run_proc`（进程组 + 超时 + 实时日志），可抽到公共 helper 或在 coverage runner 内置同款实现
- `PathBuilder`：新增 `coverage_dir(run_id)` / `coverage_files_dir(run_id)` / `coverage_log(run_id)`
- 保留清理：扩展 `cleanup_service`，一并删除 `retention_days` 前的 coverage_run（含 case 级 coverage_file + 磁盘 `data/coverage/<id>`）
- 后台线程池/信号量：复用 `runner` 模式（覆盖率运行也走线程池）

---

## 8. demo 启用前置（写进实现计划）

- 给 `ecommerce/pom.xml` 加 `jacoco-maven-plugin`（`prepare-agent` + `report` 绑定 `test` 阶段），确保 `mvn test` 产出 `target/site/jacoco/jacoco.xml`
- `ecommerce` 是本地 git 仓库：覆盖率项目 git_url 用 `file:///Users/tester/PycharmProjects/Ai学习/ecommerce`，base_branch=master，env_vars 配 `JAVA_HOME`(JDK17) 与 `PATH`(含 maven)
- 造一个相对 master 有少量改动的分支（如 `feature/cov-demo`）用于演示增量覆盖率
- 注：jacoco 配置需提交到被 clone 的仓库分支里才生效

---

## 9. 测试策略

- **后端单测**（SQLite + 临时目录，不依赖真实 mvn/JDK）：
  - `jacoco_parser`：喂一个最小 jacoco.xml 片段，断言行状态表
  - `git_diff`：本地裸仓库造 master + 改动分支，断言改动行集合
  - `aggregator`：纯函数喂 jacoco 行表 + 改动行，断言全量/增量数值与每文件 lines 合成
  - `branches`：本地裸仓库断言 ls-remote 解析
  - API：TestClient + 依赖覆盖 sqlite，CRUD / branches / run(monkeypatch 后台) / runs / file-detail / log
- 真实 mvn 构建端到端不进单测（环境重）；靠 demo 手动验收

---

## 10. 验收清单
- [ ] 注册 ecommerce 覆盖率项目，运行时选 `feature/cov-demo` 分支
- [ ] 运行记录显示：分支、全量行覆盖率%、增量行覆盖率%、状态、时间
- [ ] 详情页三卡片 + 文件列表（含未覆盖行数）
- [ ] 点文件进源码查看器：未覆盖行红、覆盖行绿、增量改动行有标注
- [ ] 构建日志可查看；后端单测全绿
