# API 测试平台实施计划

> **For agentic workers:** Use superpowers:subagent-driven-development to implement this plan task-by-task.

**Goal:** 构建 Web 测试平台，支持 Git 项目管理、手动/定时执行 pytest、Allure 报告查看、总览大屏统计。

**Architecture:** FastAPI 后端 (8090) + Vue 前端 (8091)，后端 subprocess 调 pytest，SSE 推送实时日志，SQLite 存储。

**Tech Stack:** FastAPI, SQLAlchemy+aiosqlite, APScheduler, Vue 3, Element Plus, Vite, axios

## Global Constraints

- 后端端口 8090，前端端口 8091
- 数据库 SQLite，文件存储在 `backend/data/test_platform.db`
- Git 项目 clone 到 `backend/data/projects/{project_id}/`
- pytest 执行命令必须指定 `--alluredir` 输出到项目目录下
- Allure 报告通过 FastAPI StaticFiles 挂载
- SSE 推送实时日志，前端用 EventSource 接收

---

### Task 1: 后端脚手架 — FastAPI + 数据库模型

**Files:**
- Create: `api_test_platform/backend/requirements.txt`
- Create: `api_test_platform/backend/main.py`
- Create: `api_test_platform/backend/database.py`
- Create: `api_test_platform/backend/models.py`
- Create: `api_test_platform/backend/schemas.py`
- Create: `api_test_platform/backend/routers/__init__.py`
- Create: `api_test_platform/backend/services/__init__.py`

**Interfaces:**
- Produces: FastAPI app 实例, `get_db()` 依赖, SQLAlchemy 模型类, Pydantic schemas
- No external dependencies

- [ ] **Step 1: 创建目录结构**

```bash
mkdir -p api_test_platform/backend/routers api_test_platform/backend/services \
  api_test_platform/backend/data/projects
touch api_test_platform/backend/routers/__init__.py
touch api_test_platform/backend/services/__init__.py
```

- [ ] **Step 2: 创建 requirements.txt**

```
fastapi==0.115.0
uvicorn[standard]==0.30.0
sqlalchemy==2.0.35
aiosqlite==0.20.0
apscheduler==3.10.4
httpx==0.27.0
sse-starlette==2.1.0
```

- [ ] **Step 3: 创建 database.py**

```python
"""SQLite 数据库初始化。"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

DATABASE_URL = "sqlite:///data/test_platform.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

- [ ] **Step 4: 创建 models.py**

```python
"""ORM 模型。"""
import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, ForeignKey
from database import Base


class Project(Base):
    __tablename__ = "projects"
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    git_url = Column(String(500), nullable=False)
    git_branch = Column(String(100), default="master")
    test_path = Column(String(200), default="testcases/")
    env_vars = Column(Text, default="{}")       # JSON string
    created_at = Column(DateTime, default=datetime.datetime.now)


class Execution(Base):
    __tablename__ = "executions"
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    trigger_type = Column(String(20), default="manual")   # manual / cron
    status = Column(String(20), default="pending")         # pending / running / success / failed
    total = Column(Integer, default=0)
    passed = Column(Integer, default=0)
    failed = Column(Integer, default=0)
    error = Column(Integer, default=0)
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)
    duration = Column(Integer, default=0)       # seconds
    log = Column(Text, default="")              # full execution log
    allure_dir = Column(String(300), default="")


class Schedule(Base):
    __tablename__ = "schedules"
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    cron_expression = Column(String(50), nullable=False)   # e.g. "0 8 * * 1-5"
    enabled = Column(Boolean, default=True)
    test_marker = Column(String(50), default="")            # e.g. "smoke"
    last_run_at = Column(DateTime, nullable=True)
```

- [ ] **Step 5: 创建 schemas.py**

```python
"""Pydantic 模型。"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class ProjectCreate(BaseModel):
    name: str
    git_url: str
    git_branch: str = "master"
    test_path: str = "testcases/"
    env_vars: str = "{}"


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    git_url: Optional[str] = None
    git_branch: Optional[str] = None
    test_path: Optional[str] = None
    env_vars: Optional[str] = None


class ProjectOut(BaseModel):
    id: int
    name: str
    git_url: str
    git_branch: str
    test_path: str
    env_vars: str
    created_at: datetime
    model_config = {"from_attributes": True}


class ExecutionOut(BaseModel):
    id: int
    project_id: int
    trigger_type: str
    status: str
    total: int
    passed: int
    failed: int
    error: int
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    duration: int
    log: str = ""
    allure_dir: str = ""
    model_config = {"from_attributes": True}


class ScheduleCreate(BaseModel):
    project_id: int
    cron_expression: str
    enabled: bool = True
    test_marker: str = ""


class ScheduleUpdate(BaseModel):
    cron_expression: Optional[str] = None
    enabled: Optional[bool] = None
    test_marker: Optional[str] = None


class ScheduleOut(BaseModel):
    id: int
    project_id: int
    cron_expression: str
    enabled: bool
    test_marker: str
    last_run_at: Optional[datetime] = None
    model_config = {"from_attributes": True}


class DashboardToday(BaseModel):
    total_runs: int
    passed: int
    failed: int
    pass_rate: float


class DashboardWeekly(BaseModel):
    date: str
    total: int
    passed: int
    failed: int


class TopFailure(BaseModel):
    test_name: str
    fail_count: int
```

- [ ] **Step 6: 创建 main.py**

```python
"""FastAPI 入口。"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from database import engine, Base
from routers import projects, executions, schedules, dashboard, reports

Base.metadata.create_all(bind=engine)

app = FastAPI(title="API Test Platform", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(projects.router, prefix="/api", tags=["projects"])
app.include_router(executions.router, prefix="/api", tags=["executions"])
app.include_router(schedules.router, prefix="/api", tags=["schedules"])
app.include_router(dashboard.router, prefix="/api", tags=["dashboard"])
app.include_router(reports.router, prefix="/api", tags=["reports"])


@app.get("/api/health")
def health():
    return {"status": "ok"}
```

- [ ] **Step 7: 安装依赖并启动验证**

```bash
cd api_test_platform/backend && pip install -r requirements.txt -q
python -c "from main import app; print('Backend scaffold OK')"
```

Expected: `Backend scaffold OK`

---

### Task 2: 项目路由器 + Git 服务

**Files:**
- Create: `api_test_platform/backend/routers/projects.py`
- Create: `api_test_platform/backend/services/git_service.py`

**Interfaces:**
- Consumes: `get_db()`, models/schemas (Task 1)
- Produces: `POST/GET/PUT/DELETE /api/projects`, `POST /api/projects/{id}/git-pull`
- `git_clone(url, branch, target_dir) -> str`, `git_pull(target_dir) -> str`

- [ ] **Step 1: 创建 services/git_service.py**

```python
"""Git 操作服务 — clone, pull。"""
import subprocess
import os


def git_clone(url: str, branch: str, target_dir: str) -> tuple[bool, str]:
    """Clone 仓库，返回 (成功, 输出)。"""
    if os.path.exists(os.path.join(target_dir, ".git")):
        return True, "already cloned"
    result = subprocess.run(
        ["git", "clone", "-b", branch, url, target_dir],
        capture_output=True, text=True, timeout=120,
    )
    return result.returncode == 0, result.stdout + result.stderr


def git_pull(target_dir: str) -> tuple[bool, str]:
    """Pull 最新代码，返回 (成功, 输出)。"""
    result = subprocess.run(
        ["git", "pull", "origin"],
        capture_output=True, text=True, timeout=60, cwd=target_dir,
    )
    return result.returncode == 0, result.stdout + result.stderr
```

- [ ] **Step 2: 创建 routers/projects.py**

```python
"""项目 CRUD + Git 操作。"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from models import Project
from schemas import ProjectCreate, ProjectUpdate, ProjectOut
from services.git_service import git_clone, git_pull
import os

router = APIRouter()
PROJECTS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "projects")


@router.get("/projects", response_model=list[ProjectOut])
def list_projects(db: Session = Depends(get_db)):
    return db.query(Project).all()


@router.post("/projects", response_model=ProjectOut)
def create_project(data: ProjectCreate, db: Session = Depends(get_db)):
    project = Project(**data.model_dump())
    db.add(project)
    db.commit()
    db.refresh(project)
    # Clone 仓库
    target = os.path.join(PROJECTS_DIR, str(project.id))
    os.makedirs(target, exist_ok=True)
    ok, output = git_clone(project.git_url, project.git_branch, target)
    if not ok:
        db.delete(project)
        db.commit()
        raise HTTPException(400, f"Git clone failed: {output}")
    return project


@router.get("/projects/{project_id}", response_model=ProjectOut)
def get_project(project_id: int, db: Session = Depends(get_db)):
    project = db.query(Project).get(project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    return project


@router.put("/projects/{project_id}", response_model=ProjectOut)
def update_project(project_id: int, data: ProjectUpdate, db: Session = Depends(get_db)):
    project = db.query(Project).get(project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(project, key, value)
    db.commit()
    db.refresh(project)
    return project


@router.delete("/projects/{project_id}")
def delete_project(project_id: int, db: Session = Depends(get_db)):
    project = db.query(Project).get(project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    db.delete(project)
    db.commit()
    return {"ok": True}


@router.post("/projects/{project_id}/git-pull")
def pull_project(project_id: int, db: Session = Depends(get_db)):
    project = db.query(Project).get(project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    target = os.path.join(PROJECTS_DIR, str(project.id))
    ok, output = git_pull(target)
    return {"success": ok, "output": output}
```

- [ ] **Step 3: 验证**

```bash
cd api_test_platform/backend && uvicorn main:app --port 8090 &
sleep 2
curl -s http://localhost:8090/api/projects
```

Expected: `[]` (空列表)

---

### Task 3: 执行引擎 — subprocess + SSE 日志流

**Files:**
- Create: `api_test_platform/backend/services/executor.py`
- Create: `api_test_platform/backend/routers/executions.py`

**Interfaces:**
- Consumes: models/schemas (Task 1), Project (Task 2)
- Produces: `run_tests(project, execution_id, db, marker) -> None` (后台线程)
- `GET /api/executions`, `POST /api/executions/{pid}/run`, `POST /api/executions/{id}/retry`, `GET /api/executions/{id}/log/stream`

- [ ] **Step 1: 创建 services/executor.py**

```python
"""测试执行引擎 — subprocess 调 pytest。"""
import subprocess
import threading
import json
import os
import re
from datetime import datetime
import queue

# 全局字典：execution_id -> 日志队列 (用于 SSE)
_log_queues: dict[int, queue.Queue] = {}


def get_log_queue(execution_id: int) -> queue.Queue:
    if execution_id not in _log_queues:
        _log_queues[execution_id] = queue.Queue()
    return _log_queues[execution_id]


def cleanup_log_queue(execution_id: int):
    _log_queues.pop(execution_id, None)


def run_tests(project_id: int, execution_id: int, marker: str = ""):
    """在后台线程中执行 pytest，实时写入日志。"""
    from database import SessionLocal
    from models import Execution

    db = SessionLocal()
    execution = db.query(Execution).get(execution_id)
    if not execution:
        db.close()
        return

    PROJECTS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "projects")
    project_dir = os.path.join(PROJECTS_DIR, str(project_id))

    # 构建 pytest 命令
    test_path = "testcases/"
    env_vars = {}
    project = db.query(Execution).first()  # we need project info
    db.close()
    db2 = SessionLocal()
    from models import Project
    project = db2.query(Project).get(project_id)

    test_path = project.test_path or "testcases/"
    try:
        env_vars = json.loads(project.env_vars or "{}")
    except json.JSONDecodeError:
        env_vars = {}

    allure_dir = os.path.join(project_dir, "allure-results", str(execution_id))
    os.makedirs(allure_dir, exist_ok=True)

    cmd = ["pytest", test_path, "-v", "--tb=short", f"--alluredir={allure_dir}"]
    if marker:
        cmd.extend(["-m", marker])

    log_queue = get_log_queue(execution_id)
    log_lines = []

    def append_log(line: str):
        log_lines.append(line)
        log_queue.put(line)

    append_log(f">>> {' '.join(cmd)}\n")

    # 执行
    execution.status = "running"
    execution.started_at = datetime.now()
    db2.commit()

    try:
        proc = subprocess.Popen(
            cmd, cwd=project_dir,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace",
            env={**os.environ, **env_vars},
        )
        for line in proc.stdout:
            append_log(line)
        proc.wait()

        execution.status = "success" if proc.returncode == 0 else "failed"
        execution.finished_at = datetime.now()
        if execution.started_at:
            execution.duration = int((execution.finished_at - execution.started_at).total_seconds())
    except Exception as e:
        append_log(f"\n!!! Execution error: {e}\n")
        execution.status = "failed"
        execution.finished_at = datetime.now()

    # 解析 pytest 输出
    full_log = "".join(log_lines)
    execution.log = full_log
    execution.allure_dir = allure_dir
    m = re.search(r"(\d+)\s+passed", full_log)
    execution.passed = int(m.group(1)) if m else 0
    m = re.search(r"(\d+)\s+failed", full_log)
    execution.failed = int(m.group(1)) if m else 0
    execution.total = execution.passed + execution.failed

    db2.commit()
    db2.close()
    append_log("<<< END\n")
    cleanup_log_queue(execution_id)
```

- [ ] **Step 2: 创建 routers/executions.py**

```python
"""执行记录 API + SSE 日志流。"""
import json
import os
import asyncio
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sse_starlette.sse import EventSourceResponse
from database import get_db
from models import Project, Execution
from schemas import ExecutionOut
from services.executor import run_tests, get_log_queue, cleanup_log_queue
import threading

router = APIRouter()


@router.get("/executions", response_model=list[ExecutionOut])
def list_executions(project_id: int = None, page: int = 1, db: Session = Depends(get_db)):
    q = db.query(Execution).order_by(Execution.id.desc())
    if project_id:
        q = q.filter(Execution.project_id == project_id)
    return q.offset((page - 1) * 20).limit(20).all()


@router.get("/executions/{execution_id}", response_model=ExecutionOut)
def get_execution(execution_id: int, db: Session = Depends(get_db)):
    e = db.query(Execution).get(execution_id)
    if not e:
        raise HTTPException(404, "Execution not found")
    return e


@router.post("/executions/{project_id}/run", response_model=ExecutionOut)
def run_execution(project_id: int, marker: str = "", db: Session = Depends(get_db)):
    project = db.query(Project).get(project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    execution = Execution(
        project_id=project_id, trigger_type="manual",
        status="pending", log="",
    )
    db.add(execution)
    db.commit()
    db.refresh(execution)
    # 后台线程执行
    t = threading.Thread(target=run_tests, args=(project_id, execution.id, marker))
    t.start()
    return execution


@router.post("/executions/{execution_id}/retry", response_model=ExecutionOut)
def retry_execution(execution_id: int, db: Session = Depends(get_db)):
    old = db.query(Execution).get(execution_id)
    if not old:
        raise HTTPException(404, "Execution not found")
    execution = Execution(
        project_id=old.project_id, trigger_type="manual",
        status="pending", log="",
    )
    db.add(execution)
    db.commit()
    db.refresh(execution)
    t = threading.Thread(target=run_tests, args=(old.project_id, execution.id))
    t.start()
    return execution


@router.get("/executions/{execution_id}/log/stream")
async def stream_log(execution_id: int):
    """SSE 实时日志推送。"""
    queue = get_log_queue(execution_id)

    async def event_generator():
        while True:
            try:
                line = queue.get(timeout=1)
                yield {"event": "log", "data": line}
                if "<<< END" in line:
                    break
            except Exception:
                yield {"event": "ping", "data": ""}

    return EventSourceResponse(event_generator())
```

- [ ] **Step 3: 验证**

```bash
curl -s http://localhost:8090/api/executions
```

Expected: `[]`

---

### Task 4: 定时调度路由器 + 总览大屏 + 报告服务

**Files:**
- Create: `api_test_platform/backend/routers/schedules.py`
- Create: `api_test_platform/backend/routers/dashboard.py`
- Create: `api_test_platform/backend/routers/reports.py`
- Create: `api_test_platform/backend/services/apscheduler_service.py`

- [ ] **Step 1: 创建 services/apscheduler_service.py**

```python
"""APScheduler 定时调度管理。"""
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from datetime import datetime
import threading

scheduler = BackgroundScheduler()
scheduler.start()

_job_map: dict[int, str] = {}   # schedule_id -> job_id


def add_schedule(schedule_id: int, cron_expr: str, project_id: int, marker: str):
    from services.executor import run_tests
    from database import SessionLocal
    from models import Execution, Schedule

    def job_func():
        db = SessionLocal()
        execution = Execution(
            project_id=project_id, trigger_type="cron",
            status="pending", log="",
        )
        db.add(execution)
        db.commit()
        db.refresh(execution)
        db.close()
        run_tests(project_id, execution.id, marker)

    job = scheduler.add_job(job_func, CronTrigger.from_crontab(cron_expr), id=f"sch_{schedule_id}")
    _job_map[schedule_id] = job.id


def remove_schedule(schedule_id: int):
    job_id = _job_map.pop(schedule_id, None)
    if job_id:
        scheduler.remove_job(job_id)


def load_all_schedules():
    """启动时加载所有启用的定时任务。"""
    from database import SessionLocal
    from models import Schedule
    db = SessionLocal()
    for s in db.query(Schedule).filter(Schedule.enabled == True).all():
        add_schedule(s.id, s.cron_expression, s.project_id, s.test_marker)
    db.close()
```

- [ ] **Step 2: 创建 routers/schedules.py**

```python
"""定时调度 CRUD。"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from models import Schedule
from schemas import ScheduleCreate, ScheduleUpdate, ScheduleOut
from services.apscheduler_service import add_schedule, remove_schedule

router = APIRouter()


@router.get("/schedules", response_model=list[ScheduleOut])
def list_schedules(db: Session = Depends(get_db)):
    return db.query(Schedule).all()


@router.post("/schedules", response_model=ScheduleOut)
def create_schedule(data: ScheduleCreate, db: Session = Depends(get_db)):
    s = Schedule(**data.model_dump())
    db.add(s)
    db.commit()
    db.refresh(s)
    if s.enabled:
        add_schedule(s.id, s.cron_expression, s.project_id, s.test_marker)
    return s


@router.put("/schedules/{schedule_id}", response_model=ScheduleOut)
def update_schedule(schedule_id: int, data: ScheduleUpdate, db: Session = Depends(get_db)):
    s = db.query(Schedule).get(schedule_id)
    if not s:
        raise HTTPException(404, "Schedule not found")
    remove_schedule(s.id)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(s, key, value)
    db.commit()
    db.refresh(s)
    if s.enabled:
        add_schedule(s.id, s.cron_expression, s.project_id, s.test_marker)
    return s


@router.delete("/schedules/{schedule_id}")
def delete_schedule(schedule_id: int, db: Session = Depends(get_db)):
    s = db.query(Schedule).get(schedule_id)
    if not s:
        raise HTTPException(404, "Schedule not found")
    remove_schedule(s.id)
    db.delete(s)
    db.commit()
    return {"ok": True}
```

- [ ] **Step 3: 创建 routers/dashboard.py**

```python
"""总览大屏 API。"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import datetime, timedelta
from database import get_db
from models import Execution
from schemas import DashboardToday, DashboardWeekly, TopFailure

router = APIRouter()


@router.get("/dashboard/today")
def today(db: Session = Depends(get_db)):
    today = datetime.now().date()
    tomorrow = today + timedelta(days=1)
    rows = db.query(Execution).filter(
        Execution.started_at >= today, Execution.started_at < tomorrow,
        Execution.status.in_(["success", "failed"])
    ).all()
    total = sum(r.passed + r.failed for r in rows) if rows else 0
    passed = sum(r.passed for r in rows)
    failed = sum(r.failed for r in rows)
    return {
        "total_runs": len(rows),
        "passed": passed,
        "failed": failed,
        "pass_rate": round(passed / total * 100, 1) if total > 0 else 0,
    }


@router.get("/dashboard/weekly")
def weekly(db: Session = Depends(get_db)):
    items = []
    for i in range(6, -1, -1):
        d = datetime.now().date() - timedelta(days=i)
        rows = db.query(Execution).filter(
            Execution.started_at >= d, Execution.started_at < d + timedelta(days=1),
            Execution.status.in_(["success", "failed"])
        ).all()
        items.append({
            "date": d.isoformat(),
            "total": len(rows),
            "passed": sum(r.passed for r in rows),
            "failed": sum(r.failed for r in rows),
        })
    return items


@router.get("/dashboard/top-failures")
def top_failures(db: Session = Depends(get_db)):
    """从最近100条失败执行中提取高频失败用例名。"""
    import re
    rows = db.query(Execution).filter(
        Execution.status == "failed"
    ).order_by(Execution.id.desc()).limit(100).all()

    fail_map = {}
    for r in rows:
        # 从日志中提取 FAILED 的测试名
        for match in re.finditer(r"FAILED\s+(.+?)\s+", r.log or ""):
            name = match.group(1).strip()
            fail_map[name] = fail_map.get(name, 0) + 1

    sorted_items = sorted(fail_map.items(), key=lambda x: x[1], reverse=True)[:10]
    return [{"test_name": k, "fail_count": v} for k, v in sorted_items]
```

- [ ] **Step 4: 创建 routers/reports.py**

```python
"""Allure 报告静态文件服务。"""
from fastapi import APIRouter
from fastapi.staticfiles import StaticFiles
import os

router = APIRouter()

REPORTS_BASE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "projects")


@router.get("/reports/{execution_id}/health")
def report_health(execution_id: int):
    """检查报告目录是否存在。"""
    from database import SessionLocal
    from models import Execution
    db = SessionLocal()
    e = db.query(Execution).get(execution_id)
    db.close()
    if not e or not e.allure_dir:
        return {"ready": False}
    index_file = os.path.join(e.allure_dir, "..", f"allure-report-{execution_id}", "index.html")
    # Allure 报告需先 generate
    import subprocess
    report_dir = os.path.join(os.path.dirname(e.allure_dir), f"allure-report-{execution_id}")
    if not os.path.exists(report_dir):
        subprocess.run(["allure", "generate", e.allure_dir, "-o", report_dir, "--clean"],
                       capture_output=True, text=True)
    return {"ready": os.path.exists(os.path.join(report_dir, "index.html"))}
```

- [ ] **Step 5: 更新 main.py — 添加 startup 事件加载定时任务**

在 `main.py` 末尾追加:

```python
@app.on_event("startup")
def startup():
    from services.apscheduler_service import load_all_schedules
    load_all_schedules()
```

- [ ] **Step 6: 验证后端全量 API**

```bash
curl -s http://localhost:8090/api/health && echo ""
curl -s http://localhost:8090/api/projects && echo ""
curl -s http://localhost:8090/api/dashboard/today && echo ""
```

Expected: 三组正常响应

---

### Task 5: Vue 前端脚手架 + Dashboard 页面

**Files:**
- Create: `api_test_platform/frontend/` (Vue 项目)
- Create: `api_test_platform/frontend/vite.config.ts`
- Create: `api_test_platform/frontend/src/main.ts`
- Create: `api_test_platform/frontend/src/App.vue`
- Create: `api_test_platform/frontend/src/router/index.ts`
- Create: `api_test_platform/frontend/src/api/index.ts`
- Create: `api_test_platform/frontend/src/views/Dashboard.vue`

- [ ] **Step 1: 创建 Vue 项目**

```bash
cd api_test_platform && npm create vite@latest frontend -- --template vue-ts
cd frontend && npm install && npm install element-plus @element-plus/icons-vue axios vue-router@4
```

- [ ] **Step 2: 创建 vite.config.ts** (添加代理)

```ts
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 8091,
    proxy: {
      '/api': 'http://localhost:8090'
    }
  }
})
```

- [ ] **Step 3: 创建 src/api/index.ts**

```ts
import axios from 'axios'

const api = axios.create({ baseURL: '/api' })

export const projectsApi = {
  list: () => api.get('/projects'),
  create: (data: any) => api.post('/projects', data),
  get: (id: number) => api.get(`/projects/${id}`),
  update: (id: number, data: any) => api.put(`/projects/${id}`, data),
  delete: (id: number) => api.delete(`/projects/${id}`),
  gitPull: (id: number) => api.post(`/projects/${id}/git-pull`),
}

export const executionsApi = {
  list: (params?: any) => api.get('/executions', { params }),
  run: (projectId: number, marker?: string) => api.post(`/executions/${projectId}/run?marker=${marker || ''}`),
  retry: (id: number) => api.post(`/executions/${id}/retry`),
  get: (id: number) => api.get(`/executions/${id}`),
  reportUrl: (id: number) => `/api/reports/${id}/health`,
}

export const schedulesApi = {
  list: () => api.get('/schedules'),
  create: (data: any) => api.post('/schedules', data),
  update: (id: number, data: any) => api.put(`/schedules/${id}`, data),
  delete: (id: number) => api.delete(`/schedules/${id}`),
}

export const dashboardApi = {
  today: () => api.get('/dashboard/today'),
  weekly: () => api.get('/dashboard/weekly'),
  topFailures: () => api.get('/dashboard/top-failures'),
}
```

- [ ] **Step 4: 创建 src/router/index.ts**

```ts
import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/dashboard' },
    { path: '/dashboard', component: () => import('../views/Dashboard.vue') },
    { path: '/projects', component: () => import('../views/Projects.vue') },
    { path: '/executions', component: () => import('../views/Executions.vue') },
    { path: '/schedules', component: () => import('../views/Schedule.vue') },
  ]
})

export default router
```

- [ ] **Step 5: 创建 src/App.vue**

```vue
<template>
  <el-container style="min-height:100vh">
    <el-aside width="200px" style="background:#304156">
      <el-menu router background-color="#304156" text-color="#bfcbd9" active-text-color="#409EFF" default-active="/dashboard">
        <el-menu-item index="/dashboard">📊 总览</el-menu-item>
        <el-menu-item index="/projects">📁 项目</el-menu-item>
        <el-menu-item index="/executions">📋 执行记录</el-menu-item>
        <el-menu-item index="/schedules">⏰ 定时任务</el-menu-item>
      </el-menu>
    </el-aside>
    <el-main>
      <router-view />
    </el-main>
  </el-container>
</template>
```

- [ ] **Step 6: 创建 src/views/Dashboard.vue**

```vue
<template>
  <div>
    <h2>📊 总览大屏</h2>
    <el-row :gutter="20" style="margin-bottom:20px">
      <el-col :span="6"><el-card><h3>今日运行</h3><h1>{{ today.total_runs }}</h1></el-card></el-col>
      <el-col :span="6"><el-card><h3>通过</h3><h1 style="color:green">{{ today.passed }}</h1></el-card></el-col>
      <el-col :span="6"><el-card><h3>失败</h3><h1 style="color:red">{{ today.failed }}</h1></el-card></el-col>
      <el-col :span="6"><el-card><h3>通过率</h3><h1>{{ today.pass_rate }}%</h1></el-card></el-col>
    </el-row>

    <el-card style="margin-bottom:20px">
      <h3>本周趋势</h3>
      <div style="display:flex; gap:10px">
        <div v-for="d in weekly" :key="d.date" style="flex:1; text-align:center">
          <div style="font-size:12px">{{ d.date.slice(5) }}</div>
          <div :style="{height: Math.max(d.total*5, 10)+'px', background:d.failed>0?'#f56c6c':'#67c23a'}"></div>
          <div style="font-size:12px">{{ d.total }}次</div>
        </div>
      </div>
    </el-card>

    <el-card>
      <h3>🔴 高频失败用例 Top 10</h3>
      <el-table :data="topFailures" style="width:100%">
        <el-table-column prop="test_name" label="用例名" />
        <el-table-column prop="fail_count" label="失败次数" width="100" />
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { dashboardApi } from '../api'

const today = ref({ total_runs: 0, passed: 0, failed: 0, pass_rate: 0 })
const weekly = ref([])
const topFailures = ref([])

onMounted(async () => {
  const [t, w, f] = await Promise.all([
    dashboardApi.today(), dashboardApi.weekly(), dashboardApi.topFailures()
  ])
  today.value = t.data
  weekly.value = w.data
  topFailures.value = f.data
})
</script>
```

- [ ] **Step 7: 验证**

```bash
cd api_test_platform/frontend && npm run dev &
sleep 5 && curl -s http://localhost:8091 | head -5
```

Expected: HTML 页面返回

---

### Task 6: Projects + Executions + Schedules 页面

Due to the large size, each page will be a self-contained `.vue` file with `<script setup lang="ts">` using Element Plus components and the API layer from Task 5.

- [ ] **Step 1: 创建 Projects.vue** — 表格展示项目列表，对话框新增/编辑，Git 操作按钮

- [ ] **Step 2: 创建 Executions.vue** — 表格展示执行记录，筛选栏，重试/报告按钮，SSE 实时日志面板

- [ ] **Step 3: 创建 Schedule.vue** — 表格展示定时任务，Cron 表达式输入框，启用开关

- [ ] **Step 4: 完整验证**

```bash
cd api_test_platform/frontend && npm run build
```

Expected: 无报错构建成功

---

## Verification Checklist

- [ ] `python backend/main.py` 启动后端 → `http://localhost:8090/api/health` 返回 ok
- [ ] `POST /api/projects` 创建项目 → Git clone 成功
- [ ] `POST /api/executions/{id}/run` → subprocess 调 pytest → 日志正确
- [ ] SSE 日志流可被前端 EventSource 接收
- [ ] `GET /api/dashboard/today` 返回今日统计
- [ ] 前端 `npm run dev` → 4 个页面正常渲染
- [ ] 前端创建项目 → 执行 → 查看报告 完整链路
