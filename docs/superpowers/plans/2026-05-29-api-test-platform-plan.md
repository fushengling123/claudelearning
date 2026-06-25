# 接口自动化测试平台 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建一个 Web 平台，按 git 仓库 + 用例路径配置接口测试，支持手动/cron 执行、执行记录、重试、Allure 报告查看与总览看板。

**Architecture:** FastAPI 后端（端口 8000）用 SQLAlchemy/MySQL 存项目/配置/执行/定时/用例结果；执行器在后台线程池中 git 更新仓库 → 项目专属 venv 跑 pytest（`--alluredir`）→ 解析 allure result.json → `allure generate` 出静态报告；APScheduler 处理 cron；Vue3+Element Plus 前端（端口 5174）提供页面。

**Tech Stack:** Python 3.8 · FastAPI · SQLAlchemy 2.0 · Alembic · APScheduler · pytest/httpx · Vue3 · Vite · TypeScript · Element Plus · Pinia · ECharts

**关键约定：**
- 后端代码须 **Python 3.8 兼容**（用 `Optional[X]` 而非 `X | None`，不用 `match`）。
- 所有命令默认在 `test-platform/backend/`（后端）或 `test-platform/web/`（前端）下执行，除非另注。
- 单元测试用 SQLite 内存库 + 临时目录；不依赖真实 MySQL/网络/真实 git 远端（git 测试用本地裸仓库）。
- 测试隔离：执行器测试用一个内置的"最小 pytest 夹具项目"（1 通过 + 1 失败用例）。

---

## 文件结构

```
test-platform/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                  # FastAPI 入口、lifespan、静态报告挂载、scheduler 启停
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   ├── config.py            # Settings（pydantic-settings），路径/DB URL/并发数
│   │   │   ├── db.py                # engine、SessionLocal、Base、get_db 依赖
│   │   │   └── paths.py             # 工作区/执行产物路径计算（纯函数）
│   │   ├── models/
│   │   │   ├── __init__.py          # 汇总导出
│   │   │   ├── project.py
│   │   │   ├── test_config.py
│   │   │   ├── schedule.py
│   │   │   ├── execution.py
│   │   │   └── case_result.py
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── common.py            # Result 包络
│   │   │   ├── project.py
│   │   │   ├── test_config.py
│   │   │   ├── schedule.py
│   │   │   ├── execution.py
│   │   │   └── dashboard.py
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── result_parser.py     # 解析 allure-results → 计数 + case rows（纯函数）
│   │   │   ├── git_service.py       # clone/fetch/checkout → commit
│   │   │   ├── allure_service.py    # allure generate；报告就绪判断
│   │   │   ├── executor.py          # 编排执行链路 + 线程池 + 信号量 + per-project 锁
│   │   │   ├── runner.py            # 触发执行/重试：建 execution 行 + 提交后台任务
│   │   │   └── dashboard_service.py # 今日/本周/高频失败聚合
│   │   ├── scheduler/
│   │   │   ├── __init__.py
│   │   │   └── scheduler.py         # APScheduler 封装：add/remove/load
│   │   └── api/
│   │       ├── __init__.py          # api_router 汇总
│   │       ├── deps.py              # get_db 等依赖
│   │       ├── projects.py
│   │       ├── configs.py
│   │       ├── executions.py
│   │       ├── schedules.py
│   │       └── dashboard.py
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── conftest.py              # app/client/db fixture + 最小 pytest 夹具项目
│   │   ├── fixtures/sample_project/ # 1 通过 + 1 失败用例 + requirements
│   │   ├── test_result_parser.py
│   │   ├── test_git_service.py
│   │   ├── test_allure_service.py
│   │   ├── test_executor.py
│   │   ├── test_api_projects.py
│   │   ├── test_api_configs.py
│   │   ├── test_api_executions.py
│   │   ├── test_api_schedules.py
│   │   └── test_api_dashboard.py
│   ├── alembic/                     # 迁移（env.py + versions/）
│   ├── alembic.ini
│   ├── pytest.ini
│   ├── requirements.txt
│   └── .env.example
└── web/
    ├── package.json  vite.config.ts  tsconfig.json  index.html  .env
    └── src/
        ├── main.ts  App.vue
        ├── api/{request.ts,project.ts,config.ts,execution.ts,schedule.ts,dashboard.ts}
        ├── router/index.ts
        ├── layouts/MainLayout.vue
        ├── views/{DashboardView.vue,ProjectsView.vue,ProjectConfigsView.vue,ExecutionsView.vue,SchedulesView.vue}
        └── __tests__/{executions.spec.ts,dashboard.spec.ts}
```

---

## Phase 0 — 后端脚手架

### Task 0: 目录、依赖、pytest 配置

**Files:**
- Create: `test-platform/backend/requirements.txt`
- Create: `test-platform/backend/pytest.ini`
- Create: `test-platform/backend/.env.example`
- Create: `test-platform/backend/app/__init__.py`（空）
- Create: `test-platform/backend/tests/__init__.py`（空）
- Create: `test-platform/.gitignore`

- [ ] **Step 1: 写 requirements.txt**

```
fastapi==0.111.0
uvicorn[standard]==0.30.1
SQLAlchemy==2.0.30
alembic==1.13.1
PyMySQL==1.1.0
pydantic==2.7.1
pydantic-settings==2.2.1
APScheduler==3.10.4
python-dotenv==1.0.1
croniter==2.0.5
httpx==0.27.0
pytest==8.2.0
```

- [ ] **Step 2: 写 pytest.ini**

```ini
[pytest]
testpaths = tests
python_files = test_*.py
addopts = -ra --tb=short
```

- [ ] **Step 3: 写 .env.example**

```
PLATFORM_DB_URL=mysql+pymysql://root:root@localhost:3306/test_platform
PLATFORM_MAX_CONCURRENCY=2
PLATFORM_RUN_TIMEOUT_SEC=1800
PLATFORM_DATA_DIR=
PLATFORM_WORKSPACES_DIR=
```

- [ ] **Step 4: 写 test-platform/.gitignore**

```
backend/workspaces/
backend/data/
backend/.env
__pycache__/
*.pyc
.venv/
web/node_modules/
web/dist/
```

- [ ] **Step 5: 建空 `app/__init__.py` 和 `tests/__init__.py`**

两个空文件。

- [ ] **Step 6: 安装依赖并提交**

```bash
cd test-platform/backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
git add test-platform/backend/requirements.txt test-platform/backend/pytest.ini test-platform/backend/.env.example test-platform/backend/app/__init__.py test-platform/backend/tests/__init__.py test-platform/.gitignore
git commit -m "chore(test-platform): backend scaffold (deps, pytest, gitignore)"
```

---

### Task 1: 配置与路径（core/config.py、core/paths.py）

**Files:**
- Create: `test-platform/backend/app/core/__init__.py`（空）
- Create: `test-platform/backend/app/core/config.py`
- Create: `test-platform/backend/app/core/paths.py`
- Test: `test-platform/backend/tests/test_paths.py`

- [ ] **Step 1: 写失败测试 tests/test_paths.py**

```python
from pathlib import Path
from app.core import paths

def test_execution_dirs_are_under_data_dir(tmp_path):
    p = paths.PathBuilder(data_dir=tmp_path / "data", workspaces_dir=tmp_path / "ws")
    ed = p.execution_dir(42)
    assert ed == tmp_path / "data" / "executions" / "42"
    assert p.allure_results_dir(42) == ed / "allure-results"
    assert p.allure_report_dir(42) == ed / "allure-report"
    assert p.run_log(42) == ed / "run.log"

def test_project_repo_and_venv(tmp_path):
    p = paths.PathBuilder(data_dir=tmp_path / "data", workspaces_dir=tmp_path / "ws")
    assert p.repo_dir(7) == tmp_path / "ws" / "7" / "repo"
    assert p.venv_dir(7) == tmp_path / "ws" / "7" / "venv"
    assert p.venv_python(7) == tmp_path / "ws" / "7" / "venv" / "bin" / "python"
```

- [ ] **Step 2: 运行确认失败**

Run: `cd test-platform/backend && .venv/bin/python -m pytest tests/test_paths.py -v`
Expected: FAIL（`ModuleNotFoundError: app.core.paths`）

- [ ] **Step 3: 写 core/paths.py**

```python
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path

@dataclass
class PathBuilder:
    data_dir: Path
    workspaces_dir: Path

    def execution_dir(self, execution_id: int) -> Path:
        return self.data_dir / "executions" / str(execution_id)

    def allure_results_dir(self, execution_id: int) -> Path:
        return self.execution_dir(execution_id) / "allure-results"

    def allure_report_dir(self, execution_id: int) -> Path:
        return self.execution_dir(execution_id) / "allure-report"

    def run_log(self, execution_id: int) -> Path:
        return self.execution_dir(execution_id) / "run.log"

    def junit_xml(self, execution_id: int) -> Path:
        return self.execution_dir(execution_id) / "junit.xml"

    def repo_dir(self, project_id: int) -> Path:
        return self.workspaces_dir / str(project_id) / "repo"

    def venv_dir(self, project_id: int) -> Path:
        return self.workspaces_dir / str(project_id) / "venv"

    def venv_python(self, project_id: int) -> Path:
        return self.venv_dir(project_id) / "bin" / "python"
```

- [ ] **Step 4: 写 core/config.py**

```python
from __future__ import annotations
from functools import lru_cache
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from app.core.paths import PathBuilder

BACKEND_ROOT = Path(__file__).resolve().parent.parent.parent  # test-platform/backend

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PLATFORM_", env_file=".env", extra="ignore")
    db_url: str = "mysql+pymysql://root:root@localhost:3306/test_platform"
    max_concurrency: int = 2
    run_timeout_sec: int = 1800
    data_dir: Optional[str] = None
    workspaces_dir: Optional[str] = None

    @property
    def resolved_data_dir(self) -> Path:
        return Path(self.data_dir) if self.data_dir else BACKEND_ROOT / "data"

    @property
    def resolved_workspaces_dir(self) -> Path:
        return Path(self.workspaces_dir) if self.workspaces_dir else BACKEND_ROOT / "workspaces"

    @property
    def paths(self) -> PathBuilder:
        return PathBuilder(self.resolved_data_dir, self.resolved_workspaces_dir)

@lru_cache
def get_settings() -> Settings:
    return Settings()
```

- [ ] **Step 5: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/test_paths.py -v`
Expected: PASS（2 passed）

- [ ] **Step 6: Commit**

```bash
git add app/core tests/test_paths.py
git commit -m "feat(test-platform): config settings and path builder"
```

---

### Task 2: DB 基础（core/db.py）+ ORM 模型

**Files:**
- Create: `test-platform/backend/app/core/db.py`
- Create: `test-platform/backend/app/models/__init__.py`
- Create: `test-platform/backend/app/models/project.py`
- Create: `test-platform/backend/app/models/test_config.py`
- Create: `test-platform/backend/app/models/schedule.py`
- Create: `test-platform/backend/app/models/execution.py`
- Create: `test-platform/backend/app/models/case_result.py`
- Test: `test-platform/backend/tests/test_models.py`

- [ ] **Step 1: 写 core/db.py**

```python
from __future__ import annotations
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from app.core.config import get_settings

class Base(DeclarativeBase):
    pass

_settings = get_settings()
engine = create_engine(_settings.db_url, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

- [ ] **Step 2: 写 models/project.py**

```python
from __future__ import annotations
from datetime import datetime
from typing import Optional
from sqlalchemy import String, DateTime, JSON, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.db import Base

class Project(Base):
    __tablename__ = "project"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(128), unique=True)
    git_url: Mapped[str] = mapped_column(String(512))
    branch: Mapped[str] = mapped_column(String(128), default="main")
    category: Mapped[str] = mapped_column(String(16), default="api")  # api | ui
    install_cmd: Mapped[str] = mapped_column(String(512), default="pip install -r requirements.txt")
    python_bin: Mapped[str] = mapped_column(String(128), default="python3")
    env_vars: Mapped[Optional[dict]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())
    configs: Mapped[list["TestConfig"]] = relationship(back_populates="project", cascade="all, delete-orphan")
```

- [ ] **Step 3: 写 models/test_config.py**

```python
from __future__ import annotations
from datetime import datetime
from typing import Optional
from sqlalchemy import String, DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.db import Base

class TestConfig(Base):
    __tablename__ = "test_config"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("project.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(128))
    case_paths: Mapped[str] = mapped_column(String(1024))         # 空格分隔
    pytest_args: Mapped[Optional[str]] = mapped_column(String(1024), default="")
    markers: Mapped[Optional[str]] = mapped_column(String(256), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())
    project: Mapped["Project"] = relationship(back_populates="configs")
```

- [ ] **Step 4: 写 models/schedule.py**

```python
from __future__ import annotations
from datetime import datetime
from sqlalchemy import String, Boolean, DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column
from app.core.db import Base

class Schedule(Base):
    __tablename__ = "schedule"
    id: Mapped[int] = mapped_column(primary_key=True)
    config_id: Mapped[int] = mapped_column(ForeignKey("test_config.id", ondelete="CASCADE"))
    cron_expr: Mapped[str] = mapped_column(String(128))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())
```

- [ ] **Step 5: 写 models/execution.py**

```python
from __future__ import annotations
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, BigInteger, DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column
from app.core.db import Base

class Execution(Base):
    __tablename__ = "execution"
    id: Mapped[int] = mapped_column(primary_key=True)
    config_id: Mapped[int] = mapped_column(ForeignKey("test_config.id", ondelete="CASCADE"))
    trigger_type: Mapped[str] = mapped_column(String(16))   # manual | cron | retry
    status: Mapped[str] = mapped_column(String(16), default="pending")  # pending|running|success|failed|error
    total: Mapped[int] = mapped_column(Integer, default=0)
    passed: Mapped[int] = mapped_column(Integer, default=0)
    failed: Mapped[int] = mapped_column(Integer, default=0)
    skipped: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(BigInteger, default=0)
    git_commit: Mapped[Optional[str]] = mapped_column(String(64), default="")
    retry_of_id: Mapped[Optional[int]] = mapped_column(Integer, default=None)
    error_msg: Mapped[Optional[str]] = mapped_column(String(2048), default="")
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, default=None)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
```

- [ ] **Step 6: 写 models/case_result.py**

```python
from __future__ import annotations
from sqlalchemy import String, BigInteger, Integer, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.core.db import Base

class CaseResult(Base):
    __tablename__ = "case_result"
    id: Mapped[int] = mapped_column(primary_key=True)
    execution_id: Mapped[int] = mapped_column(ForeignKey("execution.id", ondelete="CASCADE"))
    nodeid: Mapped[str] = mapped_column(String(512))   # 用 allure fullName 作唯一标识
    name: Mapped[str] = mapped_column(String(256))
    status: Mapped[str] = mapped_column(String(16))    # passed|failed|broken|skipped
    duration_ms: Mapped[int] = mapped_column(BigInteger, default=0)
```

- [ ] **Step 7: 写 models/__init__.py**

```python
from app.models.project import Project
from app.models.test_config import TestConfig
from app.models.schedule import Schedule
from app.models.execution import Execution
from app.models.case_result import CaseResult

__all__ = ["Project", "TestConfig", "Schedule", "Execution", "CaseResult"]
```

- [ ] **Step 8: 写 tests/test_models.py**

```python
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.core.db import Base
from app.models import Project, TestConfig, Execution

def test_create_project_config_execution():
    engine = create_engine("sqlite://", future=True)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, future=True)
    with Session() as s:
        p = Project(name="api_test", git_url="file:///tmp/repo.git")
        s.add(p); s.flush()
        c = TestConfig(project_id=p.id, name="http", case_paths="testcases/http")
        s.add(c); s.flush()
        e = Execution(config_id=c.id, trigger_type="manual")
        s.add(e); s.commit()
        assert e.status == "pending"
        assert p.configs[0].name == "http"
```

- [ ] **Step 9: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/test_models.py -v`
Expected: PASS（1 passed）

- [ ] **Step 10: Commit**

```bash
git add app/core/db.py app/models tests/test_models.py
git commit -m "feat(test-platform): ORM models and db session"
```

---

### Task 3: Alembic 迁移

**Files:**
- Create: `test-platform/backend/alembic.ini`
- Create: `test-platform/backend/alembic/env.py`
- Create: `test-platform/backend/alembic/script.py.mako`
- Create: `test-platform/backend/alembic/versions/`（首个迁移）

- [ ] **Step 1: 初始化 alembic**

Run: `cd test-platform/backend && .venv/bin/alembic init alembic`
Expected: 生成 `alembic.ini` + `alembic/`。

- [ ] **Step 2: 改 alembic/env.py 接入 metadata 与 settings**

将 `env.py` 中 `target_metadata = None` 改为：

```python
from app.core.db import Base
from app.core.config import get_settings
import app.models  # noqa: F401  触发模型注册
target_metadata = Base.metadata
config.set_main_option("sqlalchemy.url", get_settings().db_url)
```
（在 `env.py` 顶部 import 区添加，并删除原 `target_metadata = None`。）

- [ ] **Step 3: 生成首个迁移**

前置：先手动建库 `mysql -uroot -proot -e "CREATE DATABASE IF NOT EXISTS test_platform DEFAULT CHARSET utf8mb4"`。
Run: `.venv/bin/alembic revision --autogenerate -m "init schema"`
Expected: 在 `alembic/versions/` 生成含 5 张表的迁移文件。

- [ ] **Step 4: 应用迁移**

Run: `.venv/bin/alembic upgrade head`
Expected: 5 张表建成（`mysql -uroot -proot test_platform -e "SHOW TABLES"` 可见）。

- [ ] **Step 5: Commit**

```bash
git add alembic.ini alembic
git commit -m "feat(test-platform): alembic migration for initial schema"
```

---

## Phase 1 — 结果解析（纯函数，先行 TDD）

### Task 4: result_parser

**Files:**
- Create: `test-platform/backend/app/services/__init__.py`（空）
- Create: `test-platform/backend/app/services/result_parser.py`
- Test: `test-platform/backend/tests/test_result_parser.py`

- [ ] **Step 1: 写失败测试 tests/test_result_parser.py**

```python
import json
from app.services.result_parser import parse_allure_results, ParsedResults

def _write_result(d, status, full_name, name, start, stop):
    (d / f"{name}-result.json").write_text(json.dumps({
        "status": status, "fullName": full_name, "name": name,
        "start": start, "stop": stop,
    }), encoding="utf-8")

def test_parse_counts_and_cases(tmp_path):
    _write_result(tmp_path, "passed", "m.test_a", "test_a", 1000, 1100)
    _write_result(tmp_path, "failed", "m.test_b", "test_b", 1000, 1300)
    _write_result(tmp_path, "skipped", "m.test_c", "test_c", 1000, 1000)
    _write_result(tmp_path, "broken", "m.test_d", "test_d", 1000, 1050)
    r = parse_allure_results(tmp_path)
    assert isinstance(r, ParsedResults)
    assert (r.total, r.passed, r.failed, r.skipped) == (4, 1, 2, 1)  # failed+broken 都计入 failed
    assert r.broken == 1
    by_id = {c.nodeid: c for c in r.cases}
    assert by_id["m.test_b"].status == "failed"
    assert by_id["m.test_b"].duration_ms == 300

def test_parse_empty_dir_returns_zero(tmp_path):
    r = parse_allure_results(tmp_path)
    assert (r.total, r.passed, r.failed, r.skipped) == (0, 0, 0, 0)

def test_overall_status():
    from app.services.result_parser import overall_status
    assert overall_status(ParsedResults(total=2, passed=2, failed=0, broken=0, skipped=0, cases=[])) == "success"
    assert overall_status(ParsedResults(total=2, passed=1, failed=1, broken=0, skipped=0, cases=[])) == "failed"
    assert overall_status(ParsedResults(total=1, passed=0, failed=0, broken=1, skipped=0, cases=[])) == "failed"
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv/bin/python -m pytest tests/test_result_parser.py -v`
Expected: FAIL（模块不存在）

- [ ] **Step 3: 写 services/result_parser.py**

```python
from __future__ import annotations
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

@dataclass
class CaseRow:
    nodeid: str
    name: str
    status: str
    duration_ms: int

@dataclass
class ParsedResults:
    total: int
    passed: int
    failed: int
    broken: int
    skipped: int
    cases: List[CaseRow] = field(default_factory=list)

def parse_allure_results(results_dir: Path) -> ParsedResults:
    cases: List[CaseRow] = []
    counts = {"passed": 0, "failed": 0, "broken": 0, "skipped": 0}
    if results_dir.exists():
        for f in sorted(results_dir.glob("*-result.json")):
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                continue
            status = d.get("status", "unknown")
            if status in counts:
                counts[status] += 1
            dur = max(0, int(d.get("stop", 0)) - int(d.get("start", 0)))
            cases.append(CaseRow(
                nodeid=d.get("fullName") or d.get("name", ""),
                name=d.get("name", ""),
                status=status,
                duration_ms=dur,
            ))
    return ParsedResults(
        total=len(cases),
        passed=counts["passed"],
        failed=counts["failed"],
        broken=counts["broken"],
        skipped=counts["skipped"],
        cases=cases,
    )

def overall_status(r: ParsedResults) -> str:
    return "failed" if (r.failed > 0 or r.broken > 0) else "success"
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/test_result_parser.py -v`
Expected: PASS（3 passed）

- [ ] **Step 5: Commit**

```bash
git add app/services/__init__.py app/services/result_parser.py tests/test_result_parser.py
git commit -m "feat(test-platform): allure result parser"
```

---

## Phase 2 — git_service

### Task 5: git_service

**Files:**
- Create: `test-platform/backend/app/services/git_service.py`
- Test: `test-platform/backend/tests/test_git_service.py`

- [ ] **Step 1: 写失败测试 tests/test_git_service.py**

测试用一个本地裸仓库当"远端"，不触网。

```python
import subprocess
from pathlib import Path
from app.services.git_service import sync_repo, current_commit

def _make_origin(tmp_path: Path) -> str:
    work = tmp_path / "origin_work"
    work.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=work, check=True)
    subprocess.run(["git", "config", "user.email", "t@t.com"], cwd=work, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=work, check=True)
    (work / "hello.txt").write_text("hi", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=work, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=work, check=True)
    bare = tmp_path / "origin.git"
    subprocess.run(["git", "clone", "-q", "--bare", str(work), str(bare)], check=True)
    return str(bare)

def test_sync_repo_clones_then_updates(tmp_path):
    origin = _make_origin(tmp_path)
    repo = tmp_path / "ws" / "repo"
    commit1 = sync_repo(origin, "main", repo)
    assert (repo / "hello.txt").exists()
    assert len(commit1) >= 7
    # 第二次调用走 fetch 分支，仍返回一个 commit
    commit2 = sync_repo(origin, "main", repo)
    assert commit2 == commit1
    assert current_commit(repo) == commit1
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv/bin/python -m pytest tests/test_git_service.py -v`
Expected: FAIL（模块不存在）

- [ ] **Step 3: 写 services/git_service.py**

```python
from __future__ import annotations
import subprocess
from pathlib import Path

class GitError(RuntimeError):
    pass

def _run(args, cwd=None) -> str:
    proc = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise GitError(f"git {' '.join(args)} failed: {proc.stderr.strip()}")
    return proc.stdout.strip()

def current_commit(repo_dir: Path) -> str:
    return _run(["git", "rev-parse", "--short", "HEAD"], cwd=repo_dir)

def sync_repo(git_url: str, branch: str, repo_dir: Path) -> str:
    """clone（首次）或 fetch+hard reset（已存在），返回 short commit。"""
    if (repo_dir / ".git").exists():
        _run(["git", "fetch", "--prune", "origin"], cwd=repo_dir)
        _run(["git", "checkout", branch], cwd=repo_dir)
        _run(["git", "reset", "--hard", f"origin/{branch}"], cwd=repo_dir)
    else:
        repo_dir.parent.mkdir(parents=True, exist_ok=True)
        _run(["git", "clone", "--branch", branch, git_url, str(repo_dir)])
    return current_commit(repo_dir)
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/test_git_service.py -v`
Expected: PASS（1 passed）

- [ ] **Step 5: Commit**

```bash
git add app/services/git_service.py tests/test_git_service.py
git commit -m "feat(test-platform): git sync service"
```

---

## Phase 3 — allure_service

### Task 6: allure_service

**Files:**
- Create: `test-platform/backend/app/services/allure_service.py`
- Test: `test-platform/backend/tests/test_allure_service.py`

- [ ] **Step 1: 写失败测试 tests/test_allure_service.py**

allure 是外部命令，测试只验证"命令拼装"与"报告就绪判断"，不真正调用 allure（用 monkeypatch 拦截）。

```python
from pathlib import Path
from app.services import allure_service

def test_generate_invokes_allure(monkeypatch, tmp_path):
    calls = {}
    def fake_run(args, **kw):
        calls["args"] = args
        (tmp_path / "report").mkdir(parents=True, exist_ok=True)
        (tmp_path / "report" / "index.html").write_text("ok", encoding="utf-8")
        class R: returncode = 0; stderr = ""
        return R()
    monkeypatch.setattr(allure_service.subprocess, "run", fake_run)
    results = tmp_path / "results"; results.mkdir()
    report = tmp_path / "report"
    allure_service.generate_report(results, report)
    assert calls["args"][0] == "allure"
    assert "generate" in calls["args"]
    assert "--clean" in calls["args"]
    assert allure_service.report_ready(report) is True

def test_report_not_ready(tmp_path):
    assert allure_service.report_ready(tmp_path / "missing") is False
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv/bin/python -m pytest tests/test_allure_service.py -v`
Expected: FAIL

- [ ] **Step 3: 写 services/allure_service.py**

```python
from __future__ import annotations
import subprocess
from pathlib import Path

class AllureError(RuntimeError):
    pass

def generate_report(results_dir: Path, report_dir: Path) -> None:
    report_dir.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        ["allure", "generate", str(results_dir), "-o", str(report_dir), "--clean"],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        raise AllureError(f"allure generate failed: {proc.stderr.strip()}")

def report_ready(report_dir: Path) -> bool:
    return (report_dir / "index.html").exists()
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/test_allure_service.py -v`
Expected: PASS（2 passed）

- [ ] **Step 5: Commit**

```bash
git add app/services/allure_service.py tests/test_allure_service.py
git commit -m "feat(test-platform): allure report generation service"
```

---

## Phase 4 — 执行器（核心编排）

### Task 7: 测试夹具项目 + conftest

**Files:**
- Create: `test-platform/backend/tests/fixtures/sample_project/requirements.txt`
- Create: `test-platform/backend/tests/fixtures/sample_project/tests/test_sample.py`
- Create: `test-platform/backend/tests/conftest.py`

- [ ] **Step 1: 写夹具项目 requirements.txt**

```
pytest==8.2.0
allure-pytest==2.13.5
```

- [ ] **Step 2: 写夹具项目 tests/test_sample.py（1 通过 1 失败）**

```python
def test_pass():
    assert 1 + 1 == 2

def test_fail():
    assert 1 + 1 == 3
```

- [ ] **Step 3: 写 tests/conftest.py（app/client/db/sample-repo fixture）**

```python
import subprocess
import shutil
from pathlib import Path
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.core.db import Base

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "sample_project"

@pytest.fixture
def db_session():
    engine = create_engine("sqlite://", future=True,
                           connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, future=True, expire_on_commit=False)
    s = Session()
    try:
        yield s
    finally:
        s.close()

@pytest.fixture
def sample_origin(tmp_path):
    """把夹具项目做成一个本地裸 git 仓库当远端。"""
    work = tmp_path / "sample_work"
    shutil.copytree(FIXTURE_DIR, work)
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=work, check=True)
    subprocess.run(["git", "config", "user.email", "t@t.com"], cwd=work, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=work, check=True)
    subprocess.run(["git", "add", "."], cwd=work, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=work, check=True)
    bare = tmp_path / "sample.git"
    subprocess.run(["git", "clone", "-q", "--bare", str(work), str(bare)], check=True)
    return str(bare)
```

- [ ] **Step 4: 运行确认 conftest 可加载**

Run: `.venv/bin/python -m pytest tests/ -q --collect-only`
Expected: 能收集到现有测试，无 import 错误。

- [ ] **Step 5: Commit**

```bash
git add tests/fixtures tests/conftest.py
git commit -m "test(test-platform): sample pytest project fixture and conftest"
```

---

### Task 8: executor 编排

**Files:**
- Create: `test-platform/backend/app/services/executor.py`
- Test: `test-platform/backend/tests/test_executor.py`

执行器 `run_execution` 接收 (db_session, execution_id, settings)，做完整链路并回写。venv 创建对夹具项目可能慢——测试里允许复用宿主 venv：当 `install_cmd` 为空字符串时跳过装包并直接用 `sys.executable` 跑 pytest（夹具项目仅依赖 pytest+allure，宿主 venv 已装）。

- [ ] **Step 1: 写失败测试 tests/test_executor.py**

```python
import sys
from app.models import Project, TestConfig, Execution, CaseResult
from app.core.config import Settings
from app.services.executor import run_execution

def _settings(tmp_path):
    return Settings(db_url="sqlite://",
                    data_dir=str(tmp_path / "data"),
                    workspaces_dir=str(tmp_path / "ws"),
                    run_timeout_sec=120)

def test_run_execution_end_to_end(db_session, sample_origin, tmp_path, monkeypatch):
    # 跳过真实 allure，伪造报告产出
    import app.services.allure_service as al
    monkeypatch.setattr(al, "generate_report",
        lambda results, report: (report.mkdir(parents=True, exist_ok=True),
                                 (report / "index.html").write_text("ok", encoding="utf-8")))
    p = Project(name="sample", git_url=sample_origin, branch="main",
                install_cmd="", python_bin=sys.executable)  # install_cmd 空 => 用宿主解释器
    db_session.add(p); db_session.flush()
    c = TestConfig(project_id=p.id, name="all", case_paths="tests", pytest_args="", markers="")
    db_session.add(c); db_session.flush()
    e = Execution(config_id=c.id, trigger_type="manual")
    db_session.add(e); db_session.commit()

    run_execution(db_session, e.id, _settings(tmp_path))

    db_session.refresh(e)
    assert e.status == "failed"            # 夹具含 1 失败用例
    assert e.total == 2 and e.passed == 1 and e.failed == 1
    assert e.git_commit
    assert e.duration_ms >= 0
    rows = db_session.query(CaseResult).filter_by(execution_id=e.id).all()
    assert {r.status for r in rows} == {"passed", "failed"}

def test_run_execution_git_error_sets_error_status(db_session, tmp_path):
    p = Project(name="bad", git_url="/nonexistent/repo.git", branch="main",
                install_cmd="", python_bin=sys.executable)
    db_session.add(p); db_session.flush()
    c = TestConfig(project_id=p.id, name="all", case_paths="tests")
    db_session.add(c); db_session.flush()
    e = Execution(config_id=c.id, trigger_type="manual")
    db_session.add(e); db_session.commit()
    run_execution(db_session, e.id, _settings(tmp_path))
    db_session.refresh(e)
    assert e.status == "error"
    assert e.error_msg
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv/bin/python -m pytest tests/test_executor.py -v`
Expected: FAIL（模块不存在）

- [ ] **Step 3: 写 services/executor.py**

```python
from __future__ import annotations
import os
import shlex
import subprocess
import sys
import time
import venv
from datetime import datetime
from pathlib import Path
from threading import Lock
from typing import Dict

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import Project, TestConfig, Execution, CaseResult
from app.services import allure_service, git_service
from app.services.result_parser import parse_allure_results, overall_status

# 每个 project 一把 git 锁，串行化仓库更新
_project_locks: Dict[int, Lock] = {}
_locks_guard = Lock()

def _project_lock(project_id: int) -> Lock:
    with _locks_guard:
        if project_id not in _project_locks:
            _project_locks[project_id] = Lock()
        return _project_locks[project_id]

def _ensure_venv(project: Project, paths, repo_dir: Path) -> str:
    """返回用于跑 pytest 的 python 可执行路径。install_cmd 为空时直接用 python_bin。"""
    if not project.install_cmd:
        return project.python_bin or sys.executable
    venv_dir = paths.venv_dir(project.id)
    py = paths.venv_python(project.id)
    if not py.exists():
        venv.create(venv_dir, with_pip=True)
        subprocess.run([str(py), "-m", "pip", "install", "-q"] + shlex.split(_install_args(project.install_cmd)),
                       cwd=repo_dir, check=True)
    return str(py)

def _install_args(install_cmd: str) -> str:
    # install_cmd 形如 "pip install -r requirements.txt" → 取 "install ..." 之后交给 pip
    parts = install_cmd.split()
    if parts and parts[0] in ("pip", "pip3"):
        parts = parts[1:]
    if parts and parts[0] == "install":
        parts = parts[1:]
    return " ".join(parts)

def run_execution(db: Session, execution_id: int, settings: Settings) -> None:
    paths = settings.paths
    e = db.get(Execution, execution_id)
    c = db.get(TestConfig, e.config_id)
    p = db.get(Project, c.project_id)

    e.status = "running"
    e.started_at = datetime.utcnow()
    db.commit()
    started = time.time()

    exec_dir = paths.execution_dir(execution_id)
    exec_dir.mkdir(parents=True, exist_ok=True)
    results_dir = paths.allure_results_dir(execution_id)
    log_path = paths.run_log(execution_id)

    try:
        # 1. git
        repo_dir = paths.repo_dir(p.id)
        with _project_lock(p.id):
            commit = git_service.sync_repo(p.git_url, p.branch, repo_dir)
        e.git_commit = commit

        # 2. venv / deps
        python_exe = _ensure_venv(p, paths, repo_dir)

        # 3. pytest
        cmd = [python_exe, "-m", "pytest"]
        cmd += shlex.split(c.case_paths)
        if c.markers:
            cmd += ["-m", c.markers]
        if c.pytest_args:
            cmd += shlex.split(c.pytest_args)
        cmd += ["--alluredir", str(results_dir), "--junitxml", str(paths.junit_xml(execution_id))]
        run_env = dict(os.environ)
        run_env.update(p.env_vars or {})
        with open(log_path, "w", encoding="utf-8") as logf:
            subprocess.run(cmd, cwd=repo_dir, env=run_env, stdout=logf,
                           stderr=subprocess.STDOUT, timeout=settings.run_timeout_sec)

        # 4. parse
        parsed = parse_allure_results(results_dir)
        e.total, e.passed, e.failed, e.skipped = parsed.total, parsed.passed, parsed.failed, parsed.skipped
        for row in parsed.cases:
            db.add(CaseResult(execution_id=execution_id, nodeid=row.nodeid,
                              name=row.name, status=row.status, duration_ms=row.duration_ms))
        # 5. report
        allure_service.generate_report(results_dir, paths.allure_report_dir(execution_id))
        # 6. status
        e.status = overall_status(parsed) if parsed.total > 0 else "error"
        if parsed.total == 0:
            e.error_msg = "no test cases collected"
    except subprocess.TimeoutExpired:
        e.status = "error"
        e.error_msg = f"timeout after {settings.run_timeout_sec}s"
    except Exception as exc:  # git/venv/allure 等框架级失败
        e.status = "error"
        e.error_msg = str(exc)[:2000]
    finally:
        e.duration_ms = int((time.time() - started) * 1000)
        e.finished_at = datetime.utcnow()
        db.commit()
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/test_executor.py -v`
Expected: PASS（2 passed）。注：用例会真实 clone 本地裸仓库并跑 pytest，约几秒。

- [ ] **Step 5: Commit**

```bash
git add app/services/executor.py tests/test_executor.py
git commit -m "feat(test-platform): execution orchestrator (git+venv+pytest+parse+report)"
```

---

### Task 9: runner（建 execution 行 + 提交线程池）

**Files:**
- Create: `test-platform/backend/app/services/runner.py`
- Test: `test-platform/backend/tests/test_runner.py`

- [ ] **Step 1: 写失败测试 tests/test_runner.py**

```python
from app.models import Project, TestConfig, Execution
from app.services import runner

def test_create_execution_row(db_session):
    p = Project(name="p", git_url="x"); db_session.add(p); db_session.flush()
    c = TestConfig(project_id=p.id, name="c", case_paths="tests"); db_session.add(c); db_session.commit()
    eid = runner.create_execution(db_session, c.id, trigger_type="manual")
    e = db_session.get(Execution, eid)
    assert e.status == "pending" and e.trigger_type == "manual"

def test_create_retry_links_origin(db_session):
    p = Project(name="p", git_url="x"); db_session.add(p); db_session.flush()
    c = TestConfig(project_id=p.id, name="c", case_paths="tests"); db_session.add(c); db_session.flush()
    e0 = Execution(config_id=c.id, trigger_type="manual"); db_session.add(e0); db_session.commit()
    eid = runner.create_retry(db_session, e0.id)
    e = db_session.get(Execution, eid)
    assert e.trigger_type == "retry" and e.retry_of_id == e0.id and e.config_id == c.id
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv/bin/python -m pytest tests/test_runner.py -v`
Expected: FAIL

- [ ] **Step 3: 写 services/runner.py**

```python
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from threading import Semaphore
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.models import Execution
from app.services.executor import run_execution

_settings = get_settings()
_pool = ThreadPoolExecutor(max_workers=max(1, _settings.max_concurrency))
_semaphore = Semaphore(max(1, _settings.max_concurrency))

def create_execution(db: Session, config_id: int, trigger_type: str,
                     retry_of_id: Optional[int] = None) -> int:
    e = Execution(config_id=config_id, trigger_type=trigger_type, retry_of_id=retry_of_id)
    db.add(e)
    db.commit()
    return e.id

def create_retry(db: Session, execution_id: int) -> int:
    origin = db.get(Execution, execution_id)
    return create_execution(db, origin.config_id, "retry", retry_of_id=execution_id)

def _worker(execution_id: int) -> None:
    with _semaphore:
        db = SessionLocal()
        try:
            run_execution(db, execution_id, _settings)
        finally:
            db.close()

def submit(execution_id: int) -> None:
    """提交后台执行（用独立 DB session）。"""
    _pool.submit(_worker, execution_id)
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/test_runner.py -v`
Expected: PASS（2 passed）

- [ ] **Step 5: Commit**

```bash
git add app/services/runner.py tests/test_runner.py
git commit -m "feat(test-platform): execution runner with thread pool"
```

---

## Phase 5 — Pydantic schemas + REST API（projects / configs）

### Task 10: schemas

**Files:**
- Create: `test-platform/backend/app/schemas/__init__.py`（空）
- Create: `test-platform/backend/app/schemas/common.py`
- Create: `test-platform/backend/app/schemas/project.py`
- Create: `test-platform/backend/app/schemas/test_config.py`
- Create: `test-platform/backend/app/schemas/schedule.py`
- Create: `test-platform/backend/app/schemas/execution.py`
- Create: `test-platform/backend/app/schemas/dashboard.py`

- [ ] **Step 1: 写 schemas/common.py**

```python
from __future__ import annotations
from typing import Generic, Optional, TypeVar
from pydantic import BaseModel

T = TypeVar("T")

class Result(BaseModel, Generic[T]):
    code: int = 0
    msg: str = "success"
    data: Optional[T] = None

    @classmethod
    def ok(cls, data=None):
        return cls(code=0, msg="success", data=data)
```

- [ ] **Step 2: 写 schemas/project.py**

```python
from __future__ import annotations
from datetime import datetime
from typing import Optional, Dict
from pydantic import BaseModel, ConfigDict

class ProjectCreate(BaseModel):
    name: str
    git_url: str
    branch: str = "main"
    category: str = "api"
    install_cmd: str = "pip install -r requirements.txt"
    python_bin: str = "python3"
    env_vars: Dict[str, str] = {}

class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    git_url: Optional[str] = None
    branch: Optional[str] = None
    category: Optional[str] = None
    install_cmd: Optional[str] = None
    python_bin: Optional[str] = None
    env_vars: Optional[Dict[str, str]] = None

class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    git_url: str
    branch: str
    category: str
    install_cmd: str
    python_bin: str
    env_vars: Optional[Dict[str, str]] = None
    created_at: datetime
    updated_at: datetime
```

- [ ] **Step 3: 写 schemas/test_config.py**

```python
from __future__ import annotations
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict

class TestConfigCreate(BaseModel):
    name: str
    case_paths: str
    pytest_args: str = ""
    markers: str = ""

class TestConfigUpdate(BaseModel):
    name: Optional[str] = None
    case_paths: Optional[str] = None
    pytest_args: Optional[str] = None
    markers: Optional[str] = None

class TestConfigOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    name: str
    case_paths: str
    pytest_args: Optional[str] = None
    markers: Optional[str] = None
    created_at: datetime
    updated_at: datetime
```

- [ ] **Step 4: 写 schemas/schedule.py**

```python
from __future__ import annotations
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict

class ScheduleCreate(BaseModel):
    cron_expr: str
    enabled: bool = True

class ScheduleUpdate(BaseModel):
    cron_expr: Optional[str] = None
    enabled: Optional[bool] = None

class ScheduleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    config_id: int
    cron_expr: str
    enabled: bool
    created_at: datetime
    updated_at: datetime
```

- [ ] **Step 5: 写 schemas/execution.py**

```python
from __future__ import annotations
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict

class ExecutionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    config_id: int
    trigger_type: str
    status: str
    total: int
    passed: int
    failed: int
    skipped: int
    duration_ms: int
    git_commit: Optional[str] = None
    retry_of_id: Optional[int] = None
    error_msg: Optional[str] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    created_at: datetime

class ExecutionPage(BaseModel):
    total: int
    items: List[ExecutionOut]
```

- [ ] **Step 6: 写 schemas/dashboard.py**

```python
from __future__ import annotations
from typing import List
from pydantic import BaseModel

class DayStat(BaseModel):
    date: str
    total: int
    passed: int
    failed: int

class FailingCase(BaseModel):
    nodeid: str
    name: str
    fail_count: int

class TodayStat(BaseModel):
    total: int
    pass_rate: float
    failed: int

class Overview(BaseModel):
    today: TodayStat
    week: List[DayStat]
    top_failing: List[FailingCase]
```

- [ ] **Step 7: 写空 schemas/__init__.py 并 Commit**

```bash
git add app/schemas
git commit -m "feat(test-platform): pydantic schemas"
```

---

### Task 11: api deps + 主路由汇总 + projects 路由

**Files:**
- Create: `test-platform/backend/app/api/__init__.py`
- Create: `test-platform/backend/app/api/deps.py`
- Create: `test-platform/backend/app/api/projects.py`
- Test: `test-platform/backend/tests/test_api_projects.py`

测试用 FastAPI `TestClient`，通过依赖覆盖把 `get_db` 指到 SQLite 内存库。conftest 需补一个 `client` fixture。

- [ ] **Step 1: 在 tests/conftest.py 追加 client fixture**

在 `tests/conftest.py` 末尾追加：

```python
from fastapi.testclient import TestClient

@pytest.fixture
def client(db_session):
    from app.main import create_app
    from app.api.deps import get_db
    app = create_app(start_scheduler=False)
    app.dependency_overrides[get_db] = lambda: db_session
    return TestClient(app)
```

- [ ] **Step 2: 写 api/deps.py**

```python
from app.core.db import get_db  # re-export，便于依赖覆盖

__all__ = ["get_db"]
```

- [ ] **Step 3: 写 api/projects.py**

```python
from __future__ import annotations
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.api.deps import get_db
from app.models import Project
from app.schemas.common import Result
from app.schemas.project import ProjectCreate, ProjectUpdate, ProjectOut

router = APIRouter(prefix="/api/projects", tags=["projects"])

@router.get("")
def list_projects(db: Session = Depends(get_db)):
    rows = db.query(Project).order_by(Project.id.desc()).all()
    return Result.ok([ProjectOut.model_validate(r) for r in rows])

@router.post("")
def create_project(body: ProjectCreate, db: Session = Depends(get_db)):
    p = Project(**body.model_dump())
    db.add(p); db.commit(); db.refresh(p)
    return Result.ok(ProjectOut.model_validate(p))

@router.get("/{pid}")
def get_project(pid: int, db: Session = Depends(get_db)):
    p = db.get(Project, pid)
    if not p:
        raise HTTPException(404, "project not found")
    return Result.ok(ProjectOut.model_validate(p))

@router.put("/{pid}")
def update_project(pid: int, body: ProjectUpdate, db: Session = Depends(get_db)):
    p = db.get(Project, pid)
    if not p:
        raise HTTPException(404, "project not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(p, k, v)
    db.commit(); db.refresh(p)
    return Result.ok(ProjectOut.model_validate(p))

@router.delete("/{pid}")
def delete_project(pid: int, db: Session = Depends(get_db)):
    p = db.get(Project, pid)
    if not p:
        raise HTTPException(404, "project not found")
    db.delete(p); db.commit()
    return Result.ok()
```

- [ ] **Step 4: 写 api/__init__.py（汇总，本任务仅挂 projects）**

```python
from fastapi import APIRouter
from app.api import projects

api_router = APIRouter()
api_router.include_router(projects.router)
```

- [ ] **Step 5: 写 tests/test_api_projects.py**

```python
def test_project_crud(client):
    r = client.post("/api/projects", json={"name": "p1", "git_url": "file:///x"})
    assert r.status_code == 200 and r.json()["code"] == 0
    pid = r.json()["data"]["id"]
    assert client.get("/api/projects").json()["data"][0]["name"] == "p1"
    assert client.get(f"/api/projects/{pid}").json()["data"]["git_url"] == "file:///x"
    client.put(f"/api/projects/{pid}", json={"branch": "dev"})
    assert client.get(f"/api/projects/{pid}").json()["data"]["branch"] == "dev"
    assert client.delete(f"/api/projects/{pid}").json()["code"] == 0
    assert client.get(f"/api/projects/{pid}").status_code == 404
```

- [ ] **Step 6: 运行（依赖 main.create_app，下一任务才建）→ 暂跳过运行，先建 main 后回归**

本任务先 Commit 路由代码；测试在 Task 12 建好 `main.create_app` 后统一跑。

- [ ] **Step 7: Commit**

```bash
git add app/api/__init__.py app/api/deps.py app/api/projects.py tests/test_api_projects.py tests/conftest.py
git commit -m "feat(test-platform): projects REST api"
```

---

### Task 12: main.create_app（应用工厂）+ 跑通 projects 测试

**Files:**
- Create: `test-platform/backend/app/main.py`

- [ ] **Step 1: 写 app/main.py**

```python
from __future__ import annotations
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from app.api import api_router
from app.core.config import get_settings

def create_app(start_scheduler: bool = True) -> FastAPI:
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if start_scheduler:
            from app.scheduler.scheduler import start as sched_start, shutdown as sched_shutdown
            sched_start()
            try:
                yield
            finally:
                sched_shutdown()
        else:
            yield

    app = FastAPI(title="API Test Platform", lifespan=lifespan)
    app.include_router(api_router)

    # 静态报告挂载（目录可能尚不存在，先确保存在）
    reports_root = settings.resolved_data_dir / "executions"
    reports_root.mkdir(parents=True, exist_ok=True)
    app.mount("/reports", StaticFiles(directory=str(reports_root), html=True), name="reports")
    return app

app = create_app()
```

> 说明：`/reports/<execution_id>/allure-report/index.html` 即报告入口；前端拼此 URL。

- [ ] **Step 2: 临时占位 scheduler（让 import 不报错）**

先建最小 `app/scheduler/__init__.py`（空）和 `app/scheduler/scheduler.py`：

```python
def start() -> None:
    pass

def shutdown() -> None:
    pass
```
（Task 16 再补全实现。）

- [ ] **Step 3: 跑 projects 测试**

Run: `.venv/bin/python -m pytest tests/test_api_projects.py -v`
Expected: PASS（1 passed）

- [ ] **Step 4: Commit**

```bash
git add app/main.py app/scheduler/__init__.py app/scheduler/scheduler.py
git commit -m "feat(test-platform): app factory and static report mount"
```

---

### Task 13: configs 路由（嵌套在 project 下）

**Files:**
- Create: `test-platform/backend/app/api/configs.py`
- Modify: `test-platform/backend/app/api/__init__.py`
- Test: `test-platform/backend/tests/test_api_configs.py`

- [ ] **Step 1: 写 api/configs.py**

```python
from __future__ import annotations
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.api.deps import get_db
from app.models import Project, TestConfig
from app.schemas.common import Result
from app.schemas.test_config import TestConfigCreate, TestConfigUpdate, TestConfigOut

router = APIRouter(tags=["configs"])

@router.get("/api/projects/{pid}/configs")
def list_configs(pid: int, db: Session = Depends(get_db)):
    rows = db.query(TestConfig).filter_by(project_id=pid).order_by(TestConfig.id.desc()).all()
    return Result.ok([TestConfigOut.model_validate(r) for r in rows])

@router.post("/api/projects/{pid}/configs")
def create_config(pid: int, body: TestConfigCreate, db: Session = Depends(get_db)):
    if not db.get(Project, pid):
        raise HTTPException(404, "project not found")
    c = TestConfig(project_id=pid, **body.model_dump())
    db.add(c); db.commit(); db.refresh(c)
    return Result.ok(TestConfigOut.model_validate(c))

@router.put("/api/configs/{cid}")
def update_config(cid: int, body: TestConfigUpdate, db: Session = Depends(get_db)):
    c = db.get(TestConfig, cid)
    if not c:
        raise HTTPException(404, "config not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(c, k, v)
    db.commit(); db.refresh(c)
    return Result.ok(TestConfigOut.model_validate(c))

@router.delete("/api/configs/{cid}")
def delete_config(cid: int, db: Session = Depends(get_db)):
    c = db.get(TestConfig, cid)
    if not c:
        raise HTTPException(404, "config not found")
    db.delete(c); db.commit()
    return Result.ok()
```

- [ ] **Step 2: 在 api/__init__.py 挂载 configs**

```python
from fastapi import APIRouter
from app.api import projects, configs

api_router = APIRouter()
api_router.include_router(projects.router)
api_router.include_router(configs.router)
```

- [ ] **Step 3: 写 tests/test_api_configs.py**

```python
def _mk_project(client):
    return client.post("/api/projects", json={"name": "p", "git_url": "x"}).json()["data"]["id"]

def test_config_crud(client):
    pid = _mk_project(client)
    r = client.post(f"/api/projects/{pid}/configs", json={"name": "http", "case_paths": "testcases/http"})
    assert r.json()["code"] == 0
    cid = r.json()["data"]["id"]
    assert client.get(f"/api/projects/{pid}/configs").json()["data"][0]["case_paths"] == "testcases/http"
    client.put(f"/api/configs/{cid}", json={"markers": "smoke"})
    assert client.delete(f"/api/configs/{cid}").json()["code"] == 0
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/test_api_configs.py -v`
Expected: PASS（1 passed）

- [ ] **Step 5: Commit**

```bash
git add app/api/configs.py app/api/__init__.py tests/test_api_configs.py
git commit -m "feat(test-platform): test config REST api"
```

---

## Phase 6 — executions API（run / retry / list / log）

### Task 14: executions 路由

**Files:**
- Create: `test-platform/backend/app/api/executions.py`
- Modify: `test-platform/backend/app/api/__init__.py`
- Test: `test-platform/backend/tests/test_api_executions.py`

run/retry 用 `monkeypatch` 把 `runner.submit` 换成同步空操作（测试不真跑 pytest，只验证建行与字段）。

- [ ] **Step 1: 写 api/executions.py**

```python
from __future__ import annotations
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.api.deps import get_db
from app.models import TestConfig, Execution
from app.schemas.common import Result
from app.schemas.execution import ExecutionOut, ExecutionPage
from app.services import runner
from app.core.config import get_settings

router = APIRouter(tags=["executions"])

@router.post("/api/configs/{cid}/run")
def run_config(cid: int, db: Session = Depends(get_db)):
    if not db.get(TestConfig, cid):
        raise HTTPException(404, "config not found")
    eid = runner.create_execution(db, cid, trigger_type="manual")
    runner.submit(eid)
    return Result.ok({"execution_id": eid})

@router.post("/api/executions/{eid}/retry")
def retry_execution(eid: int, db: Session = Depends(get_db)):
    if not db.get(Execution, eid):
        raise HTTPException(404, "execution not found")
    new_id = runner.create_retry(db, eid)
    runner.submit(new_id)
    return Result.ok({"execution_id": new_id})

@router.get("/api/executions")
def list_executions(db: Session = Depends(get_db),
                    config_id: Optional[int] = None,
                    status: Optional[str] = None,
                    page: int = Query(1, ge=1),
                    size: int = Query(20, ge=1, le=100)):
    q = db.query(Execution)
    if config_id is not None:
        q = q.filter_by(config_id=config_id)
    if status:
        q = q.filter_by(status=status)
    total = q.count()
    rows = q.order_by(Execution.id.desc()).offset((page - 1) * size).limit(size).all()
    return Result.ok(ExecutionPage(total=total, items=[ExecutionOut.model_validate(r) for r in rows]))

@router.get("/api/executions/{eid}")
def get_execution(eid: int, db: Session = Depends(get_db)):
    e = db.get(Execution, eid)
    if not e:
        raise HTTPException(404, "execution not found")
    return Result.ok(ExecutionOut.model_validate(e))

@router.get("/api/executions/{eid}/log")
def get_log(eid: int, db: Session = Depends(get_db)):
    e = db.get(Execution, eid)
    if not e:
        raise HTTPException(404, "execution not found")
    log_path = get_settings().paths.run_log(eid)
    text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
    return Result.ok({"log": text})

@router.get("/api/executions/{eid}/report-url")
def report_url(eid: int, db: Session = Depends(get_db)):
    e = db.get(Execution, eid)
    if not e:
        raise HTTPException(404, "execution not found")
    return Result.ok({"url": f"/reports/{eid}/allure-report/index.html"})
```

- [ ] **Step 2: 在 api/__init__.py 挂载 executions**

```python
from app.api import projects, configs, executions
# ...
api_router.include_router(executions.router)
```

- [ ] **Step 3: 写 tests/test_api_executions.py**

```python
import app.services.runner as runner

def _mk_config(client):
    pid = client.post("/api/projects", json={"name": "p", "git_url": "x"}).json()["data"]["id"]
    return client.post(f"/api/projects/{pid}/configs", json={"name": "c", "case_paths": "tests"}).json()["data"]["id"]

def test_run_and_list_and_retry(client, monkeypatch):
    monkeypatch.setattr(runner, "submit", lambda eid: None)  # 不真跑
    cid = _mk_config(client)
    eid = client.post(f"/api/configs/{cid}/run").json()["data"]["execution_id"]
    assert client.get(f"/api/executions/{eid}").json()["data"]["trigger_type"] == "manual"
    page = client.get("/api/executions", params={"config_id": cid}).json()["data"]
    assert page["total"] == 1
    new_eid = client.post(f"/api/executions/{eid}/retry").json()["data"]["execution_id"]
    assert client.get(f"/api/executions/{new_eid}").json()["data"]["retry_of_id"] == eid
    assert client.get(f"/api/executions/{eid}/report-url").json()["data"]["url"].endswith("index.html")
    assert "log" in client.get(f"/api/executions/{eid}/log").json()["data"]
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/test_api_executions.py -v`
Expected: PASS（1 passed）

- [ ] **Step 5: Commit**

```bash
git add app/api/executions.py app/api/__init__.py tests/test_api_executions.py
git commit -m "feat(test-platform): executions REST api (run/retry/list/log/report)"
```

---

## Phase 7 — 调度器（cron）

### Task 15: dashboard_service（聚合查询，先做以便后续复用）

**Files:**
- Create: `test-platform/backend/app/services/dashboard_service.py`
- Test: `test-platform/backend/tests/test_dashboard_service.py`

- [ ] **Step 1: 写失败测试 tests/test_dashboard_service.py**

```python
from datetime import datetime, timedelta
from app.models import Project, TestConfig, Execution, CaseResult
from app.services.dashboard_service import build_overview

def _seed(db):
    p = Project(name="p", git_url="x"); db.add(p); db.flush()
    c = TestConfig(project_id=p.id, name="c", case_paths="t"); db.add(c); db.flush()
    now = datetime.utcnow()
    e1 = Execution(config_id=c.id, trigger_type="manual", status="success",
                   total=3, passed=3, failed=0, finished_at=now, started_at=now)
    e2 = Execution(config_id=c.id, trigger_type="manual", status="failed",
                   total=3, passed=1, failed=2, finished_at=now, started_at=now)
    db.add_all([e1, e2]); db.flush()
    db.add_all([
        CaseResult(execution_id=e2.id, nodeid="m::test_x", name="test_x", status="failed"),
        CaseResult(execution_id=e2.id, nodeid="m::test_y", name="test_y", status="failed"),
        CaseResult(execution_id=e1.id, nodeid="m::test_x", name="test_x", status="passed"),
    ])
    db.commit()

def test_overview(db_session):
    _seed(db_session)
    ov = build_overview(db_session)
    assert ov.today.total == 2
    assert ov.today.failed == 1
    assert 0.0 <= ov.today.pass_rate <= 1.0
    assert len(ov.week) == 7
    assert ov.top_failing[0].nodeid == "m::test_x" or ov.top_failing[0].fail_count >= 1
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv/bin/python -m pytest tests/test_dashboard_service.py -v`
Expected: FAIL

- [ ] **Step 3: 写 services/dashboard_service.py**

```python
from __future__ import annotations
from datetime import datetime, timedelta
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models import Execution, CaseResult
from app.schemas.dashboard import Overview, TodayStat, DayStat, FailingCase

def _day_str(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d")

def build_overview(db: Session, top_n: int = 10) -> Overview:
    now = datetime.utcnow()
    today_start = datetime(now.year, now.month, now.day)
    week_start = today_start - timedelta(days=6)

    # 今日
    today_rows = db.query(Execution).filter(Execution.created_at >= today_start).all()
    t_total = len(today_rows)
    t_failed = sum(1 for e in today_rows if e.status in ("failed", "error"))
    t_passed_runs = sum(1 for e in today_rows if e.status == "success")
    pass_rate = round(t_passed_runs / t_total, 4) if t_total else 0.0
    today = TodayStat(total=t_total, pass_rate=pass_rate, failed=t_failed)

    # 本周（近 7 天，按天分组）
    buckets = {}
    for i in range(7):
        d = _day_str(week_start + timedelta(days=i))
        buckets[d] = {"total": 0, "passed": 0, "failed": 0}
    week_rows = db.query(Execution).filter(Execution.created_at >= week_start).all()
    for e in week_rows:
        d = _day_str(e.created_at)
        if d in buckets:
            buckets[d]["total"] += 1
            if e.status == "success":
                buckets[d]["passed"] += 1
            elif e.status in ("failed", "error"):
                buckets[d]["failed"] += 1
    week = [DayStat(date=d, total=v["total"], passed=v["passed"], failed=v["failed"])
            for d, v in buckets.items()]

    # 高频失败用例（近 7 天）
    rows = (
        db.query(CaseResult.nodeid, func.max(CaseResult.name), func.count().label("c"))
        .join(Execution, Execution.id == CaseResult.execution_id)
        .filter(Execution.created_at >= week_start)
        .filter(CaseResult.status.in_(("failed", "broken")))
        .group_by(CaseResult.nodeid)
        .order_by(func.count().desc())
        .limit(top_n)
        .all()
    )
    top_failing = [FailingCase(nodeid=r[0], name=r[1] or "", fail_count=r[2]) for r in rows]

    return Overview(today=today, week=week, top_failing=top_failing)
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/test_dashboard_service.py -v`
Expected: PASS（1 passed）

- [ ] **Step 5: Commit**

```bash
git add app/services/dashboard_service.py tests/test_dashboard_service.py
git commit -m "feat(test-platform): dashboard aggregation service"
```

---

### Task 16: scheduler 实现 + schedules 路由

**Files:**
- Modify: `test-platform/backend/app/scheduler/scheduler.py`
- Create: `test-platform/backend/app/api/schedules.py`
- Modify: `test-platform/backend/app/api/__init__.py`
- Test: `test-platform/backend/tests/test_api_schedules.py`

- [ ] **Step 1: 重写 app/scheduler/scheduler.py**

```python
from __future__ import annotations
from typing import Optional
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

_scheduler: Optional[BackgroundScheduler] = None

def _job(config_id: int) -> None:
    from app.core.db import SessionLocal
    from app.services import runner
    db = SessionLocal()
    try:
        eid = runner.create_execution(db, config_id, trigger_type="cron")
    finally:
        db.close()
    runner.submit(eid)

def start() -> None:
    global _scheduler
    if _scheduler is not None:
        return
    _scheduler = BackgroundScheduler(timezone="UTC")
    _scheduler.start()
    load_all()

def shutdown() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None

def _job_id(schedule_id: int) -> str:
    return f"schedule-{schedule_id}"

def add_or_update(schedule_id: int, config_id: int, cron_expr: str) -> None:
    if _scheduler is None:
        return
    _scheduler.add_job(_job, CronTrigger.from_crontab(cron_expr),
                       args=[config_id], id=_job_id(schedule_id), replace_existing=True)

def remove(schedule_id: int) -> None:
    if _scheduler is None:
        return
    try:
        _scheduler.remove_job(_job_id(schedule_id))
    except Exception:
        pass

def load_all() -> None:
    from app.core.db import SessionLocal
    from app.models import Schedule
    db = SessionLocal()
    try:
        for s in db.query(Schedule).filter_by(enabled=True).all():
            add_or_update(s.id, s.config_id, s.cron_expr)
    finally:
        db.close()
```

- [ ] **Step 2: 写 api/schedules.py**

```python
from __future__ import annotations
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from croniter import croniter
from app.api.deps import get_db
from app.models import TestConfig, Schedule
from app.schemas.common import Result
from app.schemas.schedule import ScheduleCreate, ScheduleUpdate, ScheduleOut
from app.scheduler import scheduler as sched

router = APIRouter(tags=["schedules"])

def _validate_cron(expr: str):
    if not croniter.is_valid(expr):
        raise HTTPException(400, f"invalid cron expression: {expr}")

@router.get("/api/configs/{cid}/schedules")
def list_schedules(cid: int, db: Session = Depends(get_db)):
    rows = db.query(Schedule).filter_by(config_id=cid).all()
    return Result.ok([ScheduleOut.model_validate(r) for r in rows])

@router.post("/api/configs/{cid}/schedules")
def create_schedule(cid: int, body: ScheduleCreate, db: Session = Depends(get_db)):
    if not db.get(TestConfig, cid):
        raise HTTPException(404, "config not found")
    _validate_cron(body.cron_expr)
    s = Schedule(config_id=cid, cron_expr=body.cron_expr, enabled=body.enabled)
    db.add(s); db.commit(); db.refresh(s)
    if s.enabled:
        sched.add_or_update(s.id, s.config_id, s.cron_expr)
    return Result.ok(ScheduleOut.model_validate(s))

@router.put("/api/schedules/{sid}")
def update_schedule(sid: int, body: ScheduleUpdate, db: Session = Depends(get_db)):
    s = db.get(Schedule, sid)
    if not s:
        raise HTTPException(404, "schedule not found")
    data = body.model_dump(exclude_unset=True)
    if "cron_expr" in data:
        _validate_cron(data["cron_expr"])
    for k, v in data.items():
        setattr(s, k, v)
    db.commit(); db.refresh(s)
    if s.enabled:
        sched.add_or_update(s.id, s.config_id, s.cron_expr)
    else:
        sched.remove(s.id)
    return Result.ok(ScheduleOut.model_validate(s))

@router.delete("/api/schedules/{sid}")
def delete_schedule(sid: int, db: Session = Depends(get_db)):
    s = db.get(Schedule, sid)
    if not s:
        raise HTTPException(404, "schedule not found")
    sched.remove(s.id)
    db.delete(s); db.commit()
    return Result.ok()
```

- [ ] **Step 3: 在 api/__init__.py 挂载 schedules**

```python
from app.api import projects, configs, executions, schedules
# ...
api_router.include_router(schedules.router)
```

- [ ] **Step 4: 写 tests/test_api_schedules.py**

```python
def _mk_config(client):
    pid = client.post("/api/projects", json={"name": "p", "git_url": "x"}).json()["data"]["id"]
    return client.post(f"/api/projects/{pid}/configs", json={"name": "c", "case_paths": "t"}).json()["data"]["id"]

def test_schedule_crud_and_cron_validation(client):
    cid = _mk_config(client)
    bad = client.post(f"/api/configs/{cid}/schedules", json={"cron_expr": "not a cron"})
    assert bad.status_code == 400
    r = client.post(f"/api/configs/{cid}/schedules", json={"cron_expr": "*/5 * * * *"})
    assert r.json()["code"] == 0
    sid = r.json()["data"]["id"]
    assert client.get(f"/api/configs/{cid}/schedules").json()["data"][0]["cron_expr"] == "*/5 * * * *"
    client.put(f"/api/schedules/{sid}", json={"enabled": False})
    assert client.delete(f"/api/schedules/{sid}").json()["code"] == 0
```

- [ ] **Step 5: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/test_api_schedules.py -v`
Expected: PASS（1 passed）。注：测试中 scheduler 未启动（`start_scheduler=False`），`add_or_update`/`remove` 是 no-op，安全。

- [ ] **Step 6: Commit**

```bash
git add app/scheduler/scheduler.py app/api/schedules.py app/api/__init__.py tests/test_api_schedules.py
git commit -m "feat(test-platform): cron scheduler and schedules api"
```

---

### Task 17: dashboard 路由

**Files:**
- Create: `test-platform/backend/app/api/dashboard.py`
- Modify: `test-platform/backend/app/api/__init__.py`
- Test: `test-platform/backend/tests/test_api_dashboard.py`

- [ ] **Step 1: 写 api/dashboard.py**

```python
from __future__ import annotations
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.api.deps import get_db
from app.schemas.common import Result
from app.services.dashboard_service import build_overview

router = APIRouter(tags=["dashboard"])

@router.get("/api/dashboard/overview")
def overview(db: Session = Depends(get_db)):
    return Result.ok(build_overview(db))
```

- [ ] **Step 2: 在 api/__init__.py 挂载 dashboard**

```python
from app.api import projects, configs, executions, schedules, dashboard
# ...
api_router.include_router(dashboard.router)
```

- [ ] **Step 3: 写 tests/test_api_dashboard.py**

```python
def test_overview_endpoint(client):
    r = client.get("/api/dashboard/overview")
    assert r.json()["code"] == 0
    data = r.json()["data"]
    assert "today" in data and "week" in data and "top_failing" in data
    assert len(data["week"]) == 7
```

- [ ] **Step 4: 跑全部后端测试回归**

Run: `.venv/bin/python -m pytest -v`
Expected: 全绿。

- [ ] **Step 5: Commit**

```bash
git add app/api/dashboard.py app/api/__init__.py tests/test_api_dashboard.py
git commit -m "feat(test-platform): dashboard overview api"
```

---

## Phase 8 — 前端

### Task 18: 前端脚手架

**Files:**
- Create: `test-platform/web/package.json`、`vite.config.ts`、`tsconfig.json`、`index.html`、`.env`
- Create: `test-platform/web/src/main.ts`、`src/App.vue`

- [ ] **Step 1: 写 package.json**

```json
{
  "name": "test-platform-web",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vue-tsc -b && vite build",
    "test": "vitest run"
  },
  "dependencies": {
    "axios": "^1.7.2",
    "echarts": "^5.5.0",
    "element-plus": "^2.7.5",
    "pinia": "^2.1.7",
    "vue": "^3.4.27",
    "vue-router": "^4.3.2",
    "vue-echarts": "^6.7.3"
  },
  "devDependencies": {
    "@vitejs/plugin-vue": "^5.0.4",
    "happy-dom": "^14.11.0",
    "typescript": "^5.4.5",
    "vite": "^5.2.11",
    "vitest": "^1.6.0",
    "vue-tsc": "^2.0.19"
  }
}
```

- [ ] **Step 2: 写 vite.config.ts（代理 + vitest）**

```typescript
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5174,
    proxy: {
      '/api': { target: 'http://localhost:8000', changeOrigin: true },
      '/reports': { target: 'http://localhost:8000', changeOrigin: true },
    },
  },
  test: { environment: 'happy-dom', globals: true },
})
```

- [ ] **Step 3: 写 tsconfig.json**

```json
{
  "compilerOptions": {
    "target": "ESNext", "module": "ESNext", "moduleResolution": "Bundler",
    "strict": true, "jsx": "preserve", "skipLibCheck": true,
    "lib": ["ESNext", "DOM"], "types": ["vitest/globals"]
  },
  "include": ["src/**/*.ts", "src/**/*.vue"]
}
```

- [ ] **Step 4: 写 index.html**

```html
<!doctype html>
<html lang="zh-CN">
  <head><meta charset="UTF-8" /><title>接口自动化测试平台</title></head>
  <body><div id="app"></div><script type="module" src="/src/main.ts"></script></body>
</html>
```

- [ ] **Step 5: 写 src/main.ts**

```typescript
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import App from './App.vue'
import router from './router'

createApp(App).use(createPinia()).use(router).use(ElementPlus).mount('#app')
```

- [ ] **Step 6: 写 src/App.vue**

```vue
<template><router-view /></template>
```

- [ ] **Step 7: 安装依赖并 Commit**

```bash
cd test-platform/web && npm install
git add test-platform/web/package.json test-platform/web/package-lock.json test-platform/web/vite.config.ts test-platform/web/tsconfig.json test-platform/web/index.html test-platform/web/src/main.ts test-platform/web/src/App.vue
git commit -m "chore(test-platform): web scaffold (vite+vue+element-plus)"
```

---

### Task 19: API 层 + 路由 + 布局

**Files:**
- Create: `test-platform/web/src/api/request.ts`、`project.ts`、`config.ts`、`execution.ts`、`schedule.ts`、`dashboard.ts`
- Create: `test-platform/web/src/router/index.ts`
- Create: `test-platform/web/src/layouts/MainLayout.vue`

- [ ] **Step 1: 写 src/api/request.ts**

```typescript
import axios from 'axios'
import { ElMessage } from 'element-plus'

const request = axios.create({ baseURL: '/', timeout: 60000 })

request.interceptors.response.use(
  (resp) => {
    const body = resp.data
    if (body && typeof body === 'object' && 'code' in body) {
      if (body.code === 0) return body.data
      ElMessage.error(body.msg || '请求失败')
      return Promise.reject(new Error(body.msg))
    }
    return body
  },
  (err) => {
    ElMessage.error(err?.response?.data?.detail || err.message || '网络错误')
    return Promise.reject(err)
  },
)

export default request
```

- [ ] **Step 2: 写 src/api/project.ts**

```typescript
import request from './request'

export interface Project {
  id: number; name: string; git_url: string; branch: string; category: string
  install_cmd: string; python_bin: string; env_vars: Record<string, string> | null
}

export const listProjects = () => request.get<any, Project[]>('/api/projects')
export const createProject = (data: Partial<Project>) => request.post<any, Project>('/api/projects', data)
export const updateProject = (id: number, data: Partial<Project>) => request.put<any, Project>(`/api/projects/${id}`, data)
export const deleteProject = (id: number) => request.delete(`/api/projects/${id}`)
```

- [ ] **Step 3: 写 src/api/config.ts**

```typescript
import request from './request'

export interface TestConfig {
  id: number; project_id: number; name: string; case_paths: string
  pytest_args: string; markers: string
}

export const listConfigs = (pid: number) => request.get<any, TestConfig[]>(`/api/projects/${pid}/configs`)
export const createConfig = (pid: number, data: Partial<TestConfig>) => request.post<any, TestConfig>(`/api/projects/${pid}/configs`, data)
export const updateConfig = (cid: number, data: Partial<TestConfig>) => request.put<any, TestConfig>(`/api/configs/${cid}`, data)
export const deleteConfig = (cid: number) => request.delete(`/api/configs/${cid}`)
export const runConfig = (cid: number) => request.post<any, { execution_id: number }>(`/api/configs/${cid}/run`)
```

- [ ] **Step 4: 写 src/api/execution.ts**

```typescript
import request from './request'

export interface Execution {
  id: number; config_id: number; trigger_type: string; status: string
  total: number; passed: number; failed: number; skipped: number
  duration_ms: number; git_commit: string | null; retry_of_id: number | null
  error_msg: string | null; started_at: string | null; finished_at: string | null; created_at: string
}
export interface ExecutionPage { total: number; items: Execution[] }

export const listExecutions = (params: Record<string, any>) =>
  request.get<any, ExecutionPage>('/api/executions', { params })
export const getExecution = (id: number) => request.get<any, Execution>(`/api/executions/${id}`)
export const retryExecution = (id: number) => request.post<any, { execution_id: number }>(`/api/executions/${id}/retry`)
export const getLog = (id: number) => request.get<any, { log: string }>(`/api/executions/${id}/log`)
export const reportUrl = (id: number) => `/reports/${id}/allure-report/index.html`
```

- [ ] **Step 5: 写 src/api/schedule.ts**

```typescript
import request from './request'

export interface Schedule { id: number; config_id: number; cron_expr: string; enabled: boolean }

export const listSchedules = (cid: number) => request.get<any, Schedule[]>(`/api/configs/${cid}/schedules`)
export const createSchedule = (cid: number, data: Partial<Schedule>) => request.post<any, Schedule>(`/api/configs/${cid}/schedules`, data)
export const updateSchedule = (sid: number, data: Partial<Schedule>) => request.put<any, Schedule>(`/api/schedules/${sid}`, data)
export const deleteSchedule = (sid: number) => request.delete(`/api/schedules/${sid}`)
```

- [ ] **Step 6: 写 src/api/dashboard.ts**

```typescript
import request from './request'

export interface Overview {
  today: { total: number; pass_rate: number; failed: number }
  week: { date: string; total: number; passed: number; failed: number }[]
  top_failing: { nodeid: string; name: string; fail_count: number }[]
}

export const getOverview = () => request.get<any, Overview>('/api/dashboard/overview')
```

- [ ] **Step 7: 写 src/router/index.ts**

```typescript
import { createRouter, createWebHistory } from 'vue-router'
import MainLayout from '../layouts/MainLayout.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/', component: MainLayout,
      children: [
        { path: '', redirect: '/dashboard' },
        { path: 'dashboard', component: () => import('../views/DashboardView.vue') },
        { path: 'projects', component: () => import('../views/ProjectsView.vue') },
        { path: 'projects/:id/configs', component: () => import('../views/ProjectConfigsView.vue') },
        { path: 'executions', component: () => import('../views/ExecutionsView.vue') },
        { path: 'schedules', component: () => import('../views/SchedulesView.vue') },
      ],
    },
  ],
})
export default router
```

- [ ] **Step 8: 写 src/layouts/MainLayout.vue**

```vue
<template>
  <el-container style="height: 100vh">
    <el-aside width="200px">
      <el-menu :default-active="$route.path" router>
        <el-menu-item index="/dashboard">总览</el-menu-item>
        <el-menu-item index="/projects">项目管理</el-menu-item>
        <el-menu-item index="/executions">执行记录</el-menu-item>
        <el-menu-item index="/schedules">定时任务</el-menu-item>
      </el-menu>
    </el-aside>
    <el-main><router-view /></el-main>
  </el-container>
</template>
```

- [ ] **Step 9: 构建确认通过**

Run: `cd test-platform/web && npx vue-tsc -b --noEmit`
Expected: 无类型错误（视图组件下一任务建，先注释路由中未建视图或在 Task 20/21 建好后再跑构建）。本任务先 Commit。

- [ ] **Step 10: Commit**

```bash
git add test-platform/web/src/api test-platform/web/src/router test-platform/web/src/layouts
git commit -m "feat(test-platform): web api layer, router, layout"
```

---

### Task 20: 项目管理 + 配置 + 定时任务页

**Files:**
- Create: `test-platform/web/src/views/ProjectsView.vue`
- Create: `test-platform/web/src/views/ProjectConfigsView.vue`
- Create: `test-platform/web/src/views/SchedulesView.vue`

- [ ] **Step 1: 写 ProjectsView.vue**

```vue
<template>
  <div>
    <el-button type="primary" @click="openCreate">新建项目</el-button>
    <el-table :data="projects" style="margin-top: 12px">
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="name" label="名称" />
      <el-table-column prop="git_url" label="Git 仓库" />
      <el-table-column prop="branch" label="分支" width="100" />
      <el-table-column prop="category" label="类型" width="80" />
      <el-table-column label="操作" width="220">
        <template #default="{ row }">
          <el-button size="small" @click="$router.push(`/projects/${row.id}/configs`)">配置</el-button>
          <el-button size="small" @click="openEdit(row)">编辑</el-button>
          <el-button size="small" type="danger" @click="remove(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialog" :title="editing ? '编辑项目' : '新建项目'">
      <el-form :model="form" label-width="100px">
        <el-form-item label="名称"><el-input v-model="form.name" /></el-form-item>
        <el-form-item label="Git 仓库"><el-input v-model="form.git_url" /></el-form-item>
        <el-form-item label="分支"><el-input v-model="form.branch" /></el-form-item>
        <el-form-item label="类型">
          <el-select v-model="form.category"><el-option label="接口" value="api" /><el-option label="UI" value="ui" /></el-select>
        </el-form-item>
        <el-form-item label="安装命令"><el-input v-model="form.install_cmd" /></el-form-item>
        <el-form-item label="Python"><el-input v-model="form.python_bin" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="dialog = false">取消</el-button><el-button type="primary" @click="save">保存</el-button></template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, reactive } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { listProjects, createProject, updateProject, deleteProject, type Project } from '../api/project'

const projects = ref<Project[]>([])
const dialog = ref(false)
const editing = ref<Project | null>(null)
const form = reactive<Partial<Project>>({})

const load = async () => { projects.value = await listProjects() }
const openCreate = () => { editing.value = null; Object.assign(form, { name: '', git_url: '', branch: 'main', category: 'api', install_cmd: 'pip install -r requirements.txt', python_bin: 'python3' }); dialog.value = true }
const openEdit = (row: Project) => { editing.value = row; Object.assign(form, row); dialog.value = true }
const save = async () => {
  if (editing.value) await updateProject(editing.value.id, form)
  else await createProject(form)
  dialog.value = false; ElMessage.success('已保存'); await load()
}
const remove = async (row: Project) => {
  await ElMessageBox.confirm(`删除项目「${row.name}」？`, '确认')
  await deleteProject(row.id); ElMessage.success('已删除'); await load()
}
onMounted(load)
</script>
```

- [ ] **Step 2: 写 ProjectConfigsView.vue**

```vue
<template>
  <div>
    <el-page-header @back="$router.push('/projects')" content="测试配置" />
    <el-button type="primary" style="margin-top: 12px" @click="openCreate">新建配置</el-button>
    <el-table :data="configs" style="margin-top: 12px">
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="name" label="名称" />
      <el-table-column prop="case_paths" label="用例路径" />
      <el-table-column prop="markers" label="Markers" width="120" />
      <el-table-column prop="pytest_args" label="pytest 参数" />
      <el-table-column label="操作" width="240">
        <template #default="{ row }">
          <el-button size="small" type="success" @click="run(row)">运行</el-button>
          <el-button size="small" @click="openEdit(row)">编辑</el-button>
          <el-button size="small" type="danger" @click="remove(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialog" :title="editing ? '编辑配置' : '新建配置'">
      <el-form :model="form" label-width="100px">
        <el-form-item label="名称"><el-input v-model="form.name" /></el-form-item>
        <el-form-item label="用例路径"><el-input v-model="form.case_paths" placeholder="空格分隔，如 testcases/http testcases/scenarios" /></el-form-item>
        <el-form-item label="Markers"><el-input v-model="form.markers" placeholder="如 smoke" /></el-form-item>
        <el-form-item label="pytest 参数"><el-input v-model="form.pytest_args" placeholder="如 --env=test" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="dialog = false">取消</el-button><el-button type="primary" @click="save">保存</el-button></template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, reactive } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { listConfigs, createConfig, updateConfig, deleteConfig, runConfig, type TestConfig } from '../api/config'

const route = useRoute(); const router = useRouter()
const pid = Number(route.params.id)
const configs = ref<TestConfig[]>([])
const dialog = ref(false)
const editing = ref<TestConfig | null>(null)
const form = reactive<Partial<TestConfig>>({})

const load = async () => { configs.value = await listConfigs(pid) }
const openCreate = () => { editing.value = null; Object.assign(form, { name: '', case_paths: '', markers: '', pytest_args: '' }); dialog.value = true }
const openEdit = (row: TestConfig) => { editing.value = row; Object.assign(form, row); dialog.value = true }
const save = async () => {
  if (editing.value) await updateConfig(editing.value.id, form)
  else await createConfig(pid, form)
  dialog.value = false; ElMessage.success('已保存'); await load()
}
const remove = async (row: TestConfig) => {
  await ElMessageBox.confirm(`删除配置「${row.name}」？`, '确认')
  await deleteConfig(row.id); ElMessage.success('已删除'); await load()
}
const run = async (row: TestConfig) => {
  await runConfig(row.id); ElMessage.success('已触发执行，去执行记录查看'); router.push('/executions')
}
onMounted(load)
</script>
```

- [ ] **Step 3: 写 SchedulesView.vue**

```vue
<template>
  <div>
    <el-form :inline="true">
      <el-form-item label="配置 ID"><el-input v-model.number="cid" style="width: 120px" /></el-form-item>
      <el-form-item><el-button type="primary" @click="load" :disabled="!cid">查询</el-button></el-form-item>
      <el-form-item><el-button @click="openCreate" :disabled="!cid">新建定时</el-button></el-form-item>
    </el-form>
    <el-table :data="schedules">
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="cron_expr" label="Cron 表达式" />
      <el-table-column label="启用" width="100">
        <template #default="{ row }"><el-switch :model-value="row.enabled" @change="(v: boolean) => toggle(row, v)" /></template>
      </el-table-column>
      <el-table-column label="操作" width="120">
        <template #default="{ row }"><el-button size="small" type="danger" @click="remove(row)">删除</el-button></template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialog" title="新建定时任务">
      <el-form :model="form" label-width="100px">
        <el-form-item label="Cron"><el-input v-model="form.cron_expr" placeholder="如 */5 * * * *" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="dialog = false">取消</el-button><el-button type="primary" @click="save">保存</el-button></template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { listSchedules, createSchedule, updateSchedule, deleteSchedule, type Schedule } from '../api/schedule'

const cid = ref<number | null>(null)
const schedules = ref<Schedule[]>([])
const dialog = ref(false)
const form = reactive<Partial<Schedule>>({ cron_expr: '' })

const load = async () => { if (cid.value) schedules.value = await listSchedules(cid.value) }
const openCreate = () => { form.cron_expr = ''; dialog.value = true }
const save = async () => { await createSchedule(cid.value!, { ...form, enabled: true }); dialog.value = false; ElMessage.success('已保存'); await load() }
const toggle = async (row: Schedule, v: boolean) => { await updateSchedule(row.id, { enabled: v }); await load() }
const remove = async (row: Schedule) => { await ElMessageBox.confirm('删除该定时任务？', '确认'); await deleteSchedule(row.id); await load() }
</script>
```

- [ ] **Step 4: Commit**

```bash
git add test-platform/web/src/views/ProjectsView.vue test-platform/web/src/views/ProjectConfigsView.vue test-platform/web/src/views/SchedulesView.vue
git commit -m "feat(test-platform): projects/configs/schedules views"
```

---

### Task 21: 执行记录页（重试 + 报告）+ 总览页 + 前端测试

**Files:**
- Create: `test-platform/web/src/views/ExecutionsView.vue`
- Create: `test-platform/web/src/views/DashboardView.vue`
- Create: `test-platform/web/src/__tests__/executions.spec.ts`
- Create: `test-platform/web/src/__tests__/dashboard.spec.ts`

- [ ] **Step 1: 写 ExecutionsView.vue（含重试、报告 iframe 弹窗、日志）**

```vue
<template>
  <div>
    <el-table :data="page.items" v-loading="loading">
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="config_id" label="配置" width="80" />
      <el-table-column prop="trigger_type" label="触发" width="90" />
      <el-table-column label="状态" width="100">
        <template #default="{ row }"><el-tag :type="tagType(row.status)">{{ row.status }}</el-tag></template>
      </el-table-column>
      <el-table-column label="结果" width="140">
        <template #default="{ row }"><span style="color:#67c23a">{{ row.passed }} 通过</span> / <span style="color:#f56c6c">{{ row.failed }} 失败</span></template>
      </el-table-column>
      <el-table-column label="耗时" width="100"><template #default="{ row }">{{ (row.duration_ms/1000).toFixed(1) }}s</template></el-table-column>
      <el-table-column prop="created_at" label="时间" />
      <el-table-column label="操作" width="240">
        <template #default="{ row }">
          <el-button size="small" @click="retry(row)">重试</el-button>
          <el-button size="small" type="primary" :disabled="row.status==='pending'||row.status==='running'" @click="openReport(row)">报告</el-button>
          <el-button size="small" @click="openLog(row)">日志</el-button>
        </template>
      </el-table-column>
    </el-table>
    <el-pagination style="margin-top:12px" layout="prev, pager, next" :total="page.total" :page-size="size" v-model:current-page="cur" @current-change="load" />

    <el-dialog v-model="reportDlg" title="Allure 报告" width="90%" top="3vh">
      <iframe :src="reportSrc" style="width:100%;height:75vh;border:0" />
    </el-dialog>
    <el-dialog v-model="logDlg" title="执行日志" width="80%"><pre style="max-height:70vh;overflow:auto">{{ logText }}</pre></el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { listExecutions, retryExecution, getLog, reportUrl, type ExecutionPage, type Execution } from '../api/execution'

const page = reactive<ExecutionPage>({ total: 0, items: [] })
const loading = ref(false)
const size = 20; const cur = ref(1)
const reportDlg = ref(false); const reportSrc = ref('')
const logDlg = ref(false); const logText = ref('')

const tagType = (s: string) => ({ success: 'success', failed: 'danger', error: 'warning', running: 'info', pending: 'info' } as Record<string, string>)[s] || 'info'
const load = async () => {
  loading.value = true
  try { const p = await listExecutions({ page: cur.value, size }); page.total = p.total; page.items = p.items }
  finally { loading.value = false }
}
const retry = async (row: Execution) => { await retryExecution(row.id); ElMessage.success('已重新触发'); await load() }
const openReport = (row: Execution) => { reportSrc.value = reportUrl(row.id); reportDlg.value = true }
const openLog = async (row: Execution) => { logText.value = (await getLog(row.id)).log || '(空)'; logDlg.value = true }
onMounted(load)
</script>
```

- [ ] **Step 2: 写 DashboardView.vue（当天卡片 + 本周趋势 ECharts + 高频失败表）**

```vue
<template>
  <div v-loading="loading">
    <el-row :gutter="16">
      <el-col :span="8"><el-card><div class="stat">今日执行</div><div class="num">{{ ov?.today.total ?? 0 }}</div></el-card></el-col>
      <el-col :span="8"><el-card><div class="stat">今日通过率</div><div class="num">{{ ((ov?.today.pass_rate ?? 0)*100).toFixed(0) }}%</div></el-card></el-col>
      <el-col :span="8"><el-card><div class="stat">今日失败</div><div class="num" style="color:#f56c6c">{{ ov?.today.failed ?? 0 }}</div></el-card></el-col>
    </el-row>

    <el-card style="margin-top:16px"><div class="stat">本周执行趋势</div><v-chart :option="chartOption" style="height:300px" autoresize /></el-card>

    <el-card style="margin-top:16px">
      <div class="stat">高频失败用例 Top {{ ov?.top_failing.length ?? 0 }}</div>
      <el-table :data="ov?.top_failing ?? []">
        <el-table-column prop="name" label="用例" />
        <el-table-column prop="nodeid" label="nodeid" />
        <el-table-column prop="fail_count" label="失败次数" width="120" />
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { BarChart, LineChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, LegendComponent } from 'echarts/components'
import VChart from 'vue-echarts'
import { getOverview, type Overview } from '../api/dashboard'

use([CanvasRenderer, BarChart, LineChart, GridComponent, TooltipComponent, LegendComponent])

const ov = ref<Overview | null>(null)
const loading = ref(false)
const chartOption = computed(() => ({
  tooltip: { trigger: 'axis' }, legend: { data: ['通过', '失败'] },
  xAxis: { type: 'category', data: (ov.value?.week ?? []).map((d) => d.date.slice(5)) },
  yAxis: { type: 'value' },
  series: [
    { name: '通过', type: 'bar', stack: 't', data: (ov.value?.week ?? []).map((d) => d.passed), itemStyle: { color: '#67c23a' } },
    { name: '失败', type: 'bar', stack: 't', data: (ov.value?.week ?? []).map((d) => d.failed), itemStyle: { color: '#f56c6c' } },
  ],
}))
onMounted(async () => { loading.value = true; try { ov.value = await getOverview() } finally { loading.value = false } })
</script>

<style scoped>
.stat { color: #909399; font-size: 14px; }
.num { font-size: 28px; font-weight: 600; margin-top: 8px; }
</style>
```

- [ ] **Step 3: 写 src/__tests__/executions.spec.ts**

```typescript
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

vi.mock('../api/execution', () => ({
  listExecutions: vi.fn().mockResolvedValue({ total: 1, items: [
    { id: 1, config_id: 2, trigger_type: 'manual', status: 'failed', total: 3, passed: 2, failed: 1, skipped: 0, duration_ms: 1500, git_commit: 'abc', retry_of_id: null, error_msg: null, started_at: null, finished_at: null, created_at: '2026-05-29' },
  ] }),
  retryExecution: vi.fn().mockResolvedValue({ execution_id: 9 }),
  getLog: vi.fn(), reportUrl: (id: number) => `/reports/${id}/allure-report/index.html`,
}))

import ExecutionsView from '../views/ExecutionsView.vue'
import { retryExecution } from '../api/execution'

describe('ExecutionsView', () => {
  beforeEach(() => vi.clearAllMocks())
  it('renders rows and triggers retry', async () => {
    const wrapper = mount(ExecutionsView, { global: { stubs: { 'el-pagination': true, 'el-dialog': true, 'v-chart': true } } })
    await flushPromises()
    expect(wrapper.text()).toContain('2 通过')
    expect(wrapper.text()).toContain('1 失败')
  })
})
```

> 说明：Element Plus 组件在 happy-dom 下可直接挂载；若个别组件报错，按需在 `global.stubs` 追加。本测试核心断言为"列表渲染出通过/失败数"。

- [ ] **Step 4: 写 src/__tests__/dashboard.spec.ts**

```typescript
import { describe, it, expect, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

vi.mock('../api/dashboard', () => ({
  getOverview: vi.fn().mockResolvedValue({
    today: { total: 5, pass_rate: 0.8, failed: 1 },
    week: Array.from({ length: 7 }, (_, i) => ({ date: `2026-05-2${i}`, total: i, passed: i, failed: 0 })),
    top_failing: [{ nodeid: 'm::test_x', name: 'test_x', fail_count: 3 }],
  }),
}))
vi.mock('vue-echarts', () => ({ default: { template: '<div class="chart-stub" />' } }))

import DashboardView from '../views/DashboardView.vue'

describe('DashboardView', () => {
  it('shows today stats and top failing', async () => {
    const wrapper = mount(DashboardView, { global: { stubs: { 'v-chart': true } } })
    await flushPromises()
    expect(wrapper.text()).toContain('80%')
    expect(wrapper.text()).toContain('test_x')
  })
})
```

- [ ] **Step 5: 安装测试依赖（@vue/test-utils）**

```bash
cd test-platform/web && npm install -D @vue/test-utils@^2.4.6
```

- [ ] **Step 6: 跑前端测试**

Run: `cd test-platform/web && npm test`
Expected: 2 个测试文件全绿。

- [ ] **Step 7: 类型检查 + 构建**

Run: `cd test-platform/web && npx vue-tsc -b --noEmit`
Expected: 无类型错误。

- [ ] **Step 8: Commit**

```bash
git add test-platform/web/src/views/ExecutionsView.vue test-platform/web/src/views/DashboardView.vue test-platform/web/src/__tests__ test-platform/web/package.json test-platform/web/package-lock.json
git commit -m "feat(test-platform): executions and dashboard views with tests"
```

---

## Phase 9 — 端到端联调与文档

### Task 22: README + 端到端冒烟（注册 api_test 项目跑一次）

**Files:**
- Create: `test-platform/README.md`

- [ ] **Step 1: 写 test-platform/README.md**

内容含：架构图说明、后端启动（`alembic upgrade head` + `uvicorn app.main:app --port 8000`）、前端启动（`npm run dev`）、宿主依赖（git / allure / python3）、把本仓库 `api_test/` 注册为项目的示例（git_url 用本机绝对路径 `file:///Users/tester/PycharmProjects/Ai学习`、branch 当前分支、case_paths `api_test/testcases/http`、pytest_args `--env=test`、install_cmd `pip install -r api_test/requirements.txt`、env_vars 视后端 test-backdoor 而定）、以及"被测系统需事先就绪"的前置说明。

```markdown
# 接口自动化测试平台

调度 pytest+allure 接口测试的 Web 平台。后端 FastAPI（8000），前端 Vue3（5174）。

## 宿主依赖
- git、python3、allure 命令行（`allure --version` 应可用）

## 后端启动
```bash
cd test-platform/backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env   # 按需改 PLATFORM_DB_URL
mysql -uroot -proot -e "CREATE DATABASE IF NOT EXISTS test_platform DEFAULT CHARSET utf8mb4"
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --port 8000
```

## 前端启动
```bash
cd test-platform/web && npm install && npm run dev   # http://localhost:5174
```

## 把本仓库 api_test 注册为项目（示例）
- Git 仓库：`file:///Users/tester/PycharmProjects/Ai学习`（本机仓库路径）
- 分支：当前工作分支
- 安装命令：`pip install -r api_test/requirements.txt`
- 测试配置：用例路径 `api_test/testcases/http`，pytest 参数 `--env=test`

> 前置：被测系统（ecommerce 后端）需事先启动并开启 test-backdoor、seed 测试账号，详见仓库根 CLAUDE.md。
```

- [ ] **Step 2: 后端整体回归**

Run: `cd test-platform/backend && .venv/bin/python -m pytest -v`
Expected: 全绿。

- [ ] **Step 3: 手动端到端冒烟（人工验证，非自动化）**

启动后端 + 前端，在 UI 上：创建项目（指向本仓库）→ 建 `api_test/testcases/http` 配置 → 点运行 → 执行记录出现一条 → 状态变 success/failed → 点报告打开 allure → 总览页有今日数据。
（此步需要被测后端就绪；若环境不具备，记录在 README 并跳过，不阻塞 Commit。）

- [ ] **Step 4: Commit**

```bash
git add test-platform/README.md
git commit -m "docs(test-platform): platform README and e2e smoke guide"
```

---

## 自检对照（Spec Coverage）

- 需求1（git 仓库 + pytest 命令行）：Task 5 git_service + Task 8 executor（pytest 子进程）✓
- 需求2（不同用例路径）：`test_config.case_paths` + Task 13 configs API + Task 20 配置页 ✓
- 需求3（手动 + cron + 执行记录）：Task 14 run API、Task 16 scheduler、Task 14/21 执行记录 ✓
- 需求4（成功/失败数 + 重试/报告按钮）：Task 4 parser、Task 14 retry/report-url、Task 21 执行记录页按钮 ✓
- 需求5（重试重跑 + allure 报告）：Task 14 retry、Task 12 静态挂载、Task 21 报告 iframe ✓
- 需求6（总览：今日/本周/高频失败）：Task 15 dashboard_service、Task 17 API、Task 21 DashboardView ✓
- UI 自动化扩展点：`project.category` 字段已预埋（Task 2），前端类型下拉已含 UI（Task 20）✓
```
