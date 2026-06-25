# Java 代码覆盖率模块 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 test-platform 新增"代码覆盖率"模块：注册 Java 仓库，运行时选分支，跑构建产出 JaCoCo，展示被测分支对比 master 的全量/增量行覆盖率，并能逐文件查看源码（未覆盖红、覆盖绿、增量改动行标注）。

**Architecture:** 复用平台后端（FastAPI + SQLAlchemy + Alembic + git_service + 线程池 runner）与前端（Vue3 + Element Plus）。纯函数服务（jacoco 解析 / git diff / 聚合 / 远端分支）先行 TDD，再编排 runner、REST API、前端页面。

**Tech Stack:** Python 3.8 · FastAPI · SQLAlchemy 2.0 · Alembic · JaCoCo(被测仓库) · git · Vue3 · TypeScript · Element Plus

**关键约定：**
- 后端 Python 3.8 兼容（`Optional`/`List`/`Dict`/`Set` from typing，无 `match`）。
- 命令默认在 `test-platform/backend/`（venv：`.venv/bin/python`）或 `test-platform/web/`。
- 单测用 SQLite 内存库 + 临时目录 + 本地裸 git 仓库；**不依赖真实 mvn/JDK**。
- git 2.21：初始化测试仓库用 `git init -q` + 首提交后 `git branch -m main/master`，不用 `git init -b`。
- 当前工作分支 `feature/java-coverage`（勿切换）。

---

## 文件结构

```
test-platform/backend/app/
├── core/paths.py                        # 追加 coverage_* 路径方法
├── models/
│   ├── coverage_project.py  coverage_run.py  coverage_file.py   # 新增
│   └── __init__.py                      # 导出新模型
├── schemas/coverage.py                  # 新增 pydantic
├── services/coverage/
│   ├── __init__.py
│   ├── jacoco_parser.py                 # 解析 jacoco.xml → 行状态表
│   ├── git_diff.py                      # 改动行集合
│   ├── branches.py                      # 远端分支列表
│   ├── aggregator.py                    # 全量/增量聚合 + 行合成（纯函数）
│   └── runner.py                        # 编排 + 线程池 + create_run/submit
└── api/
    ├── coverage.py                      # REST 路由
    └── __init__.py                      # 注册 coverage 路由
test-platform/backend/tests/
├── test_cov_paths.py  test_cov_models.py
├── test_cov_jacoco_parser.py  test_cov_git_diff.py  test_cov_branches.py  test_cov_aggregator.py
├── test_cov_runner.py  test_api_coverage.py
test-platform/web/src/
├── api/coverage.ts
├── views/CoverageView.vue  CoverageDetailView.vue
├── components/CoverageSource.vue        # 源码查看器
├── router/index.ts  layouts/MainLayout.vue   # 加路由+菜单
└── __tests__/coverage.spec.ts
ecommerce/pom.xml                        # demo：加 jacoco 插件
```

---

## Phase 0 — 路径、模型、迁移

### Task 1: PathBuilder 覆盖率路径

**Files:**
- Modify: `test-platform/backend/app/core/paths.py`
- Test: `test-platform/backend/tests/test_cov_paths.py`

- [ ] **Step 1: 写失败测试 tests/test_cov_paths.py**

```python
from app.core.paths import PathBuilder
from pathlib import Path

def test_coverage_paths(tmp_path):
    p = PathBuilder(data_dir=tmp_path / "data", workspaces_dir=tmp_path / "ws")
    assert p.coverage_repo_dir(5) == tmp_path / "ws" / "coverage" / "5" / "repo"
    assert p.coverage_dir(9) == tmp_path / "data" / "coverage" / "9"
    assert p.coverage_files_dir(9) == tmp_path / "data" / "coverage" / "9" / "files"
    assert p.coverage_log(9) == tmp_path / "data" / "coverage" / "9" / "build.log"
    assert p.coverage_jacoco(9) == tmp_path / "data" / "coverage" / "9" / "jacoco.xml"
```

- [ ] **Step 2: 运行确认失败**

Run: `cd test-platform/backend && .venv/bin/python -m pytest tests/test_cov_paths.py -v`
Expected: FAIL（AttributeError: coverage_repo_dir）

- [ ] **Step 3: 在 app/core/paths.py 的 PathBuilder 类末尾追加方法**

```python
    def coverage_repo_dir(self, project_id: int) -> Path:
        return self.workspaces_dir / "coverage" / str(project_id) / "repo"

    def coverage_dir(self, run_id: int) -> Path:
        return self.data_dir / "coverage" / str(run_id)

    def coverage_files_dir(self, run_id: int) -> Path:
        return self.coverage_dir(run_id) / "files"

    def coverage_log(self, run_id: int) -> Path:
        return self.coverage_dir(run_id) / "build.log"

    def coverage_jacoco(self, run_id: int) -> Path:
        return self.coverage_dir(run_id) / "jacoco.xml"
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/test_cov_paths.py -v`
Expected: PASS（1 passed）

- [ ] **Step 5: Commit**

```bash
git add test-platform/backend/app/core/paths.py test-platform/backend/tests/test_cov_paths.py
git commit -m "feat(coverage): PathBuilder coverage paths"
```

---

### Task 2: ORM 模型

**Files:**
- Create: `test-platform/backend/app/models/coverage_project.py`、`coverage_run.py`、`coverage_file.py`
- Modify: `test-platform/backend/app/models/__init__.py`
- Test: `test-platform/backend/tests/test_cov_models.py`

- [ ] **Step 1: 写 app/models/coverage_project.py**

```python
from __future__ import annotations
from datetime import datetime
from typing import Optional
from sqlalchemy import String, DateTime, JSON, func
from sqlalchemy.orm import Mapped, mapped_column
from app.core.db import Base

class CoverageProject(Base):
    __tablename__ = "coverage_project"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(128), unique=True)
    git_url: Mapped[str] = mapped_column(String(512))
    base_branch: Mapped[str] = mapped_column(String(128), default="master")
    build_cmd: Mapped[str] = mapped_column(String(512), default="mvn -q test")
    jacoco_xml_path: Mapped[str] = mapped_column(String(512), default="target/site/jacoco/jacoco.xml")
    source_roots: Mapped[str] = mapped_column(String(1024), default="src/main/java")
    env_vars: Mapped[Optional[dict]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, server_default=func.now(), onupdate=func.now())
```

- [ ] **Step 2: 写 app/models/coverage_run.py**

```python
from __future__ import annotations
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, BigInteger, Float, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.core.db import Base

class CoverageRun(Base):
    __tablename__ = "coverage_run"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("coverage_project.id", ondelete="CASCADE"))
    branch: Mapped[str] = mapped_column(String(256))
    status: Mapped[str] = mapped_column(String(16), default="pending")  # pending|running|success|error
    commit: Mapped[Optional[str]] = mapped_column(String(64), default="")
    base_commit: Mapped[Optional[str]] = mapped_column(String(64), default="")
    total_lines: Mapped[int] = mapped_column(Integer, default=0)
    covered_lines: Mapped[int] = mapped_column(Integer, default=0)
    line_coverage: Mapped[float] = mapped_column(Float, default=0.0)
    diff_total_lines: Mapped[int] = mapped_column(Integer, default=0)
    diff_covered_lines: Mapped[int] = mapped_column(Integer, default=0)
    diff_coverage: Mapped[Optional[float]] = mapped_column(Float, default=None)
    duration_ms: Mapped[int] = mapped_column(BigInteger, default=0)
    error_msg: Mapped[Optional[str]] = mapped_column(String(2048), default="")
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, default=None)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
```

- [ ] **Step 3: 写 app/models/coverage_file.py**

```python
from __future__ import annotations
from typing import Optional
from sqlalchemy import String, Integer, Float, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.core.db import Base

class CoverageFile(Base):
    __tablename__ = "coverage_file"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("coverage_run.id", ondelete="CASCADE"))
    path: Mapped[str] = mapped_column(String(512))
    total_lines: Mapped[int] = mapped_column(Integer, default=0)
    covered_lines: Mapped[int] = mapped_column(Integer, default=0)
    line_coverage: Mapped[float] = mapped_column(Float, default=0.0)
    diff_total_lines: Mapped[int] = mapped_column(Integer, default=0)
    diff_covered_lines: Mapped[int] = mapped_column(Integer, default=0)
    diff_coverage: Mapped[Optional[float]] = mapped_column(Float, default=None)
    snapshot: Mapped[str] = mapped_column(String(512), default="")
```

- [ ] **Step 4: 更新 app/models/__init__.py**

```python
from app.models.project import Project
from app.models.test_config import TestConfig
from app.models.schedule import Schedule
from app.models.execution import Execution
from app.models.case_result import CaseResult
from app.models.coverage_project import CoverageProject
from app.models.coverage_run import CoverageRun
from app.models.coverage_file import CoverageFile

__all__ = ["Project", "TestConfig", "Schedule", "Execution", "CaseResult",
           "CoverageProject", "CoverageRun", "CoverageFile"]
```

- [ ] **Step 5: 写 tests/test_cov_models.py**

```python
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.core.db import Base
from app.models import CoverageProject, CoverageRun, CoverageFile

def test_create_coverage_entities():
    engine = create_engine("sqlite://", future=True)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, future=True)
    with Session() as s:
        p = CoverageProject(name="ecom", git_url="file:///x")
        s.add(p); s.flush()
        r = CoverageRun(project_id=p.id, branch="feature/x")
        s.add(r); s.flush()
        f = CoverageFile(run_id=r.id, path="com/x/A.java", total_lines=10, covered_lines=8, line_coverage=0.8)
        s.add(f); s.commit()
        assert p.base_branch == "master" and p.build_cmd == "mvn -q test"
        assert r.status == "pending" and r.diff_coverage is None
        assert f.line_coverage == 0.8
```

- [ ] **Step 6: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/test_cov_models.py -v`
Expected: PASS（1 passed）

- [ ] **Step 7: Commit**

```bash
git add test-platform/backend/app/models tests/test_cov_models.py
git commit -m "feat(coverage): ORM models (project/run/file)"
```

---

### Task 3: Alembic 迁移

**Files:**
- Create: `test-platform/backend/alembic/versions/<new>.py`

- [ ] **Step 1: 生成迁移**

前置：MySQL 库 `test_platform` 已存在（之前已建）。
Run: `cd test-platform/backend && .venv/bin/alembic revision --autogenerate -m "coverage tables"`
Expected: 生成含 `coverage_project` / `coverage_run` / `coverage_file` 三表的迁移文件。

- [ ] **Step 2: 检查迁移内容**

打开生成的迁移文件，确认创建三张表，FK `coverage_run.project_id→coverage_project.id` 与 `coverage_file.run_id→coverage_run.id` 均 `ondelete=CASCADE`，`coverage_project.env_vars` 为 JSON。若 autogenerate 产生了与已有表无关的多余变更，删除那些行只保留三张新表。

- [ ] **Step 3: 应用迁移**

Run: `.venv/bin/alembic upgrade head`
Verify: `mysql -uroot -proot test_platform -e "SHOW TABLES LIKE 'coverage%'"` 列出三张表。

- [ ] **Step 4: Commit**

```bash
git add test-platform/backend/alembic/versions
git commit -m "feat(coverage): alembic migration for coverage tables"
```

---

## Phase 1 — 纯函数服务（TDD）

### Task 4: jacoco_parser

**Files:**
- Create: `test-platform/backend/app/services/coverage/__init__.py`（空）、`app/services/coverage/jacoco_parser.py`
- Test: `test-platform/backend/tests/test_cov_jacoco_parser.py`

- [ ] **Step 1: 写失败测试 tests/test_cov_jacoco_parser.py**

```python
from app.services.coverage.jacoco_parser import parse

JACOCO = """<?xml version="1.0"?>
<report name="x">
  <package name="com/ecommerce/order">
    <sourcefile name="OrderService.java">
      <line nr="10" mi="0" ci="3"/>
      <line nr="11" mi="2" ci="0"/>
      <line nr="12" mi="0" ci="0"/>
    </sourcefile>
  </package>
</report>"""

def test_parse_line_status(tmp_path):
    f = tmp_path / "jacoco.xml"; f.write_text(JACOCO, encoding="utf-8")
    res = parse(f)
    lines = res["com/ecommerce/order/OrderService.java"]
    assert lines[10] == "covered"   # ci>0
    assert lines[11] == "missed"    # ci==0, mi>0
    assert 12 not in lines          # ci==0 and mi==0 → 不可执行，不入表

def test_parse_missing_file(tmp_path):
    assert parse(tmp_path / "nope.xml") == {}
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv/bin/python -m pytest tests/test_cov_jacoco_parser.py -v`
Expected: FAIL

- [ ] **Step 3: 写 app/services/coverage/jacoco_parser.py**

```python
from __future__ import annotations
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict

def parse(jacoco_xml_path: Path) -> Dict[str, Dict[int, str]]:
    """解析 jacoco.xml → {package/sourcefile: {lineno: 'covered'|'missed'}}。文件缺失返回 {}。"""
    if not Path(jacoco_xml_path).exists():
        return {}
    try:
        root = ET.parse(str(jacoco_xml_path)).getroot()
    except ET.ParseError:
        return {}
    result: Dict[str, Dict[int, str]] = {}
    for pkg in root.iter("package"):
        pkg_name = pkg.get("name", "")
        for sf in pkg.findall("sourcefile"):
            rel = f"{pkg_name}/{sf.get('name', '')}"
            lines: Dict[int, str] = {}
            for ln in sf.findall("line"):
                nr = int(ln.get("nr", "0"))
                ci = int(ln.get("ci", "0"))
                mi = int(ln.get("mi", "0"))
                if ci > 0:
                    lines[nr] = "covered"
                elif mi > 0:
                    lines[nr] = "missed"
                # ci==0 and mi==0 → 不可执行，跳过
            if lines:
                result[rel] = lines
    return result
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/test_cov_jacoco_parser.py -v`
Expected: PASS（2 passed）

- [ ] **Step 5: Commit**

```bash
git add test-platform/backend/app/services/coverage/__init__.py test-platform/backend/app/services/coverage/jacoco_parser.py tests/test_cov_jacoco_parser.py
git commit -m "feat(coverage): jacoco xml parser"
```

---

### Task 5: git_diff（改动行）

**Files:**
- Create: `test-platform/backend/app/services/coverage/git_diff.py`
- Test: `test-platform/backend/tests/test_cov_git_diff.py`

- [ ] **Step 1: 写失败测试 tests/test_cov_git_diff.py**

```python
import subprocess
from pathlib import Path
from app.services.coverage.git_diff import changed_lines

def _git(args, cwd):
    subprocess.run(["git"] + args, cwd=cwd, check=True, capture_output=True, text=True)

def _make_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"; repo.mkdir()
    _git(["init", "-q"], repo)
    _git(["config", "user.email", "t@t.com"], repo)
    _git(["config", "user.name", "t"], repo)
    f = repo / "A.txt"
    f.write_text("l1\nl2\nl3\n", encoding="utf-8")
    _git(["add", "."], repo); _git(["commit", "-q", "-m", "base"], repo)
    _git(["branch", "-m", "master"], repo)
    # 模拟 origin/master：加一个指向本地 master 的 remote-tracking ref
    _git(["update-ref", "refs/remotes/origin/master", "master"], repo)
    _git(["checkout", "-q", "-b", "feature"], repo)
    f.write_text("l1\nl2-changed\nl3\nl4-new\n", encoding="utf-8")
    _git(["add", "."], repo); _git(["commit", "-q", "-m", "change"], repo)
    return repo

def test_changed_lines(tmp_path):
    repo = _make_repo(tmp_path)
    changed = changed_lines(repo, "master")
    assert changed["A.txt"] == {2, 4}   # 第2行改、第4行新增
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv/bin/python -m pytest tests/test_cov_git_diff.py -v`
Expected: FAIL

- [ ] **Step 3: 写 app/services/coverage/git_diff.py**

```python
from __future__ import annotations
import re
import subprocess
from pathlib import Path
from typing import Dict, Set, Optional

_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")

def _run(args, cwd, log=None) -> str:
    proc = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True)
    if log is not None:
        log.write(f"$ git {' '.join(args)}\n")
        if proc.stderr:
            log.write(proc.stderr)
        log.flush()
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr.strip()}")
    return proc.stdout

def changed_lines(repo_dir: Path, base_branch: str, log=None) -> Dict[str, Set[int]]:
    """返回本分支相对 origin/<base> 的改动（新增/修改）行集合：{repo相对路径: {行号}}。"""
    base_ref = f"origin/{base_branch}"
    merge_base = _run(["merge-base", base_ref, "HEAD"], repo_dir, log).strip()
    diff = _run(["diff", "--unified=0", merge_base, "HEAD"], repo_dir, log)
    result: Dict[str, Set[int]] = {}
    cur: Optional[str] = None
    for line in diff.splitlines():
        if line.startswith("+++ "):
            p = line[4:].strip()
            cur = None if p == "/dev/null" else (p[2:] if p.startswith("b/") else p)
        elif line.startswith("@@") and cur is not None:
            m = _HUNK.match(line)
            if not m:
                continue
            start = int(m.group(1))
            count = int(m.group(2)) if m.group(2) is not None else 1
            if count == 0:
                continue
            result.setdefault(cur, set()).update(range(start, start + count))
    return result
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/test_cov_git_diff.py -v`
Expected: PASS（1 passed）

- [ ] **Step 5: Commit**

```bash
git add test-platform/backend/app/services/coverage/git_diff.py tests/test_cov_git_diff.py
git commit -m "feat(coverage): git diff changed-lines"
```

---

### Task 6: branches（远端分支）

**Files:**
- Create: `test-platform/backend/app/services/coverage/branches.py`
- Test: `test-platform/backend/tests/test_cov_branches.py`

- [ ] **Step 1: 写失败测试 tests/test_cov_branches.py**

```python
import subprocess
from pathlib import Path
from app.services.coverage.branches import list_remote_branches

def _git(args, cwd):
    subprocess.run(["git"] + args, cwd=cwd, check=True, capture_output=True, text=True)

def test_list_remote_branches(tmp_path):
    origin = tmp_path / "origin"; origin.mkdir()
    _git(["init", "-q"], origin)
    _git(["config", "user.email", "t@t.com"], origin)
    _git(["config", "user.name", "t"], origin)
    (origin / "f.txt").write_text("x", encoding="utf-8")
    _git(["add", "."], origin); _git(["commit", "-q", "-m", "i"], origin)
    _git(["branch", "-m", "master"], origin)
    _git(["branch", "feature/a"], origin)
    names = list_remote_branches(str(origin))
    assert "master" in names and "feature/a" in names
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv/bin/python -m pytest tests/test_cov_branches.py -v`
Expected: FAIL

- [ ] **Step 3: 写 app/services/coverage/branches.py**

```python
from __future__ import annotations
import os
import subprocess
from typing import List

def _git_env() -> dict:
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    if not env.get("GIT_SSH_COMMAND"):
        env["GIT_SSH_COMMAND"] = "ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new -o ConnectTimeout=15"
    return env

def list_remote_branches(git_url: str, timeout: float = 30) -> List[str]:
    """git ls-remote --heads <url> → 分支名列表（去掉 refs/heads/ 前缀）。"""
    proc = subprocess.run(["git", "ls-remote", "--heads", git_url],
                          capture_output=True, text=True, env=_git_env(), timeout=timeout)
    if proc.returncode != 0:
        raise RuntimeError(f"git ls-remote failed: {proc.stderr.strip()}")
    names: List[str] = []
    for line in proc.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) == 2 and parts[1].startswith("refs/heads/"):
            names.append(parts[1][len("refs/heads/"):])
    return names
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/test_cov_branches.py -v`
Expected: PASS（1 passed）

- [ ] **Step 5: Commit**

```bash
git add test-platform/backend/app/services/coverage/branches.py tests/test_cov_branches.py
git commit -m "feat(coverage): list remote branches"
```

---

### Task 7: aggregator（聚合 + 行合成）

**Files:**
- Create: `test-platform/backend/app/services/coverage/aggregator.py`
- Test: `test-platform/backend/tests/test_cov_aggregator.py`

- [ ] **Step 1: 写失败测试 tests/test_cov_aggregator.py**

```python
from app.services.coverage.aggregator import aggregate, build_file_lines

def test_aggregate_full_and_diff():
    jacoco = {
        "com/x/A.java": {10: "covered", 11: "missed", 12: "covered"},
        "com/x/B.java": {5: "missed", 6: "covered"},
    }
    changed = {"com/x/A.java": {11, 12, 99}}  # 99 不可执行，忽略
    summ = aggregate(jacoco, changed)
    # 全量：covered=3(10,12,6) total=5
    assert summ.covered == 3 and summ.total == 5
    assert round(summ.line_coverage, 2) == 0.6
    # 增量：改动可执行行 = 11,12 → diff_total=2，covered=12 → diff_covered=1
    assert summ.diff_total == 2 and summ.diff_covered == 1
    assert summ.diff_coverage == 0.5
    by = {f.path: f for f in summ.files}
    assert by["com/x/A.java"].covered == 2 and by["com/x/A.java"].diff_total == 2
    assert by["com/x/B.java"].diff_total == 0 and by["com/x/B.java"].diff_coverage is None

def test_aggregate_no_diff_lines():
    summ = aggregate({"a": {1: "covered"}}, {})
    assert summ.diff_total == 0 and summ.diff_coverage is None

def test_build_file_lines():
    src = "line1\nline2\nline3\n"
    linemap = {1: "covered", 2: "missed"}
    rows = build_file_lines(src, linemap, {2, 3})
    assert rows[0] == {"n": 1, "status": "covered", "changed": False}
    assert rows[1] == {"n": 2, "status": "missed", "changed": True}
    assert rows[2] == {"n": 3, "status": "none", "changed": True}
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv/bin/python -m pytest tests/test_cov_aggregator.py -v`
Expected: FAIL

- [ ] **Step 3: 写 app/services/coverage/aggregator.py**

```python
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

@dataclass
class FileSummary:
    path: str
    total: int
    covered: int
    line_coverage: float
    diff_total: int
    diff_covered: int
    diff_coverage: Optional[float]

@dataclass
class CoverageSummary:
    total: int
    covered: int
    line_coverage: float
    diff_total: int
    diff_covered: int
    diff_coverage: Optional[float]
    files: List[FileSummary] = field(default_factory=list)

def _rate(cov: int, tot: int) -> Optional[float]:
    return round(cov / tot, 4) if tot > 0 else None

def aggregate(jacoco_lines: Dict[str, Dict[int, str]],
              changed: Dict[str, Set[int]]) -> CoverageSummary:
    total = covered = diff_total = diff_covered = 0
    files: List[FileSummary] = []
    for path in sorted(jacoco_lines.keys()):
        linemap = jacoco_lines[path]
        f_total = len(linemap)
        f_cov = sum(1 for s in linemap.values() if s == "covered")
        ch = changed.get(path, set())
        f_dtotal = sum(1 for ln in linemap if ln in ch)
        f_dcov = sum(1 for ln, s in linemap.items() if ln in ch and s == "covered")
        total += f_total; covered += f_cov
        diff_total += f_dtotal; diff_covered += f_dcov
        files.append(FileSummary(
            path=path, total=f_total, covered=f_cov,
            line_coverage=_rate(f_cov, f_total) or 0.0,
            diff_total=f_dtotal, diff_covered=f_dcov,
            diff_coverage=_rate(f_dcov, f_dtotal),
        ))
    return CoverageSummary(
        total=total, covered=covered, line_coverage=_rate(covered, total) or 0.0,
        diff_total=diff_total, diff_covered=diff_covered,
        diff_coverage=_rate(diff_covered, diff_total), files=files,
    )

def build_file_lines(source_text: str, linemap: Dict[int, str], changed: Set[int]) -> List[dict]:
    rows: List[dict] = []
    for i, _ in enumerate(source_text.splitlines(), start=1):
        rows.append({"n": i, "status": linemap.get(i, "none"), "changed": i in changed})
    return rows
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/test_cov_aggregator.py -v`
Expected: PASS（3 passed）

- [ ] **Step 5: Commit**

```bash
git add test-platform/backend/app/services/coverage/aggregator.py tests/test_cov_aggregator.py
git commit -m "feat(coverage): aggregator (full/diff + line synthesis)"
```

---

## Phase 2 — 覆盖率 runner（编排）

### Task 8: coverage runner

**Files:**
- Create: `test-platform/backend/app/services/coverage/runner.py`
- Test: `test-platform/backend/tests/test_cov_runner.py`

runner 负责：建 run 行 / 提交线程池 / 编排执行。构建步骤用 subprocess（带超时），测试中 monkeypatch 构建步骤改为写出一个已知 jacoco.xml，从而不依赖真实 mvn。

- [ ] **Step 1: 写 app/services/coverage/runner.py**

```python
from __future__ import annotations
import os
import shlex
import subprocess
import time
from datetime import datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Semaphore
from typing import Dict, Set

from sqlalchemy.orm import Session

from app.core.config import get_settings, Settings
from app.core.db import SessionLocal
from app.models import CoverageProject, CoverageRun, CoverageFile
from app.services import git_service
from app.services.coverage import jacoco_parser, git_diff, aggregator

_settings = get_settings()
_pool = ThreadPoolExecutor(max_workers=max(1, _settings.max_concurrency))
_semaphore = Semaphore(max(1, _settings.max_concurrency))


def create_run(db: Session, project_id: int, branch: str) -> int:
    r = CoverageRun(project_id=project_id, branch=branch, status="pending")
    db.add(r); db.commit()
    return r.id


def _build(cmd: str, cwd: Path, env_vars: dict, logf, timeout: int) -> None:
    env = dict(os.environ)
    env["PYTHONUNBUFFERED"] = "1"
    env.update(env_vars or {})
    logf.write(f"=== [build] {cmd} ===\n"); logf.flush()
    subprocess.run(shlex.split(cmd), cwd=str(cwd), env=env, stdout=logf,
                   stderr=subprocess.STDOUT, timeout=timeout)


def _normalize_changed(changed: Dict[str, Set[int]], source_roots) -> Dict[str, Set[int]]:
    """把 git diff 的仓库相对路径，去掉 source_root 前缀，得到包相对路径（与 jacoco key 对齐）。"""
    out: Dict[str, Set[int]] = {}
    roots = [r.strip().rstrip("/") + "/" for r in source_roots.split() if r.strip()]
    for path, lines in changed.items():
        rel = path
        for root in roots:
            if path.startswith(root):
                rel = path[len(root):]
                break
        out[rel] = lines
    return out


def run_coverage(db: Session, run_id: int, settings: Settings) -> None:
    paths = settings.paths
    r = db.get(CoverageRun, run_id)
    p = db.get(CoverageProject, r.project_id)
    r.status = "running"; r.started_at = datetime.utcnow(); db.commit()
    started = time.time()

    cov_dir = paths.coverage_dir(run_id); cov_dir.mkdir(parents=True, exist_ok=True)
    files_dir = paths.coverage_files_dir(run_id); files_dir.mkdir(parents=True, exist_ok=True)
    logf = open(paths.coverage_log(run_id), "w", encoding="utf-8")
    try:
        repo_dir = paths.coverage_repo_dir(p.id)
        logf.write(f"=== [git] sync {p.git_url} (branch={r.branch}) ===\n"); logf.flush()
        r.commit = git_service.sync_repo(p.git_url, r.branch, repo_dir, log=logf,
                                         timeout=settings.git_timeout_sec)
        # base commit（origin/<base> 的 short commit）
        try:
            bc = subprocess.run(["git", "rev-parse", "--short", f"origin/{p.base_branch}"],
                                cwd=str(repo_dir), capture_output=True, text=True)
            r.base_commit = bc.stdout.strip() if bc.returncode == 0 else ""
        except Exception:
            r.base_commit = ""

        changed_repo = git_diff.changed_lines(repo_dir, p.base_branch, log=logf)
        changed = _normalize_changed(changed_repo, p.source_roots)

        _build(p.build_cmd, repo_dir, p.env_vars or {}, logf, settings.run_timeout_sec)

        jacoco_path = repo_dir / p.jacoco_xml_path
        jacoco_lines = jacoco_parser.parse(jacoco_path)
        if not jacoco_lines:
            raise RuntimeError(f"未找到或无法解析 jacoco.xml: {p.jacoco_xml_path}")

        summ = aggregator.aggregate(jacoco_lines, changed)
        r.total_lines, r.covered_lines, r.line_coverage = summ.total, summ.covered, summ.line_coverage
        r.diff_total_lines, r.diff_covered_lines, r.diff_coverage = summ.diff_total, summ.diff_covered, summ.diff_coverage

        roots = [x.strip() for x in p.source_roots.split() if x.strip()]
        import json
        for idx, fs in enumerate(summ.files):
            # 读源码
            src_text = ""
            for root in roots:
                cand = repo_dir / root / fs.path
                if cand.exists():
                    src_text = cand.read_text(encoding="utf-8", errors="replace"); break
            rows = aggregator.build_file_lines(src_text, jacoco_lines[fs.path], changed.get(fs.path, set()))
            snap_rel = f"files/{idx}.json"
            (files_dir / f"{idx}.json").write_text(json.dumps({
                "path": fs.path, "total": fs.total, "covered": fs.covered,
                "diff_total": fs.diff_total, "diff_covered": fs.diff_covered, "lines": rows,
            }, ensure_ascii=False), encoding="utf-8")
            db.add(CoverageFile(
                run_id=run_id, path=fs.path, total_lines=fs.total, covered_lines=fs.covered,
                line_coverage=fs.line_coverage, diff_total_lines=fs.diff_total,
                diff_covered_lines=fs.diff_covered, diff_coverage=fs.diff_coverage, snapshot=snap_rel,
            ))
        r.status = "success"
    except subprocess.TimeoutExpired:
        r.status = "error"; r.error_msg = f"build timeout after {settings.run_timeout_sec}s"
        logf.write(f"\n=== [error] {r.error_msg} ===\n")
    except Exception as exc:
        r.status = "error"; r.error_msg = str(exc)[:2000]
        try: logf.write(f"\n=== [error] {exc} ===\n")
        except Exception: pass
    finally:
        try: logf.close()
        except Exception: pass
        r.duration_ms = int((time.time() - started) * 1000)
        r.finished_at = datetime.utcnow()
        db.commit()


def _worker(run_id: int) -> None:
    with _semaphore:
        db = SessionLocal()
        try:
            run_coverage(db, run_id, _settings)
        finally:
            db.close()


def submit(run_id: int) -> None:
    _pool.submit(_worker, run_id)
```

- [ ] **Step 2: 写 tests/test_cov_runner.py**

测试用本地裸仓库（含 master + feature 分支，feature 改了一个 Java 文件），monkeypatch `_build` 写出对应 jacoco.xml，断言 run 汇总与文件快照。

```python
import subprocess, json
from pathlib import Path
import app.services.coverage.runner as runner
from app.core.config import Settings
from app.models import CoverageProject, CoverageRun, CoverageFile

def _git(a, cwd): subprocess.run(["git"] + a, cwd=cwd, check=True, capture_output=True, text=True)

def _settings(tmp_path):
    return Settings(db_url="sqlite://", data_dir=str(tmp_path / "data"),
                    workspaces_dir=str(tmp_path / "ws"), run_timeout_sec=60, git_timeout_sec=60)

def _make_origin(tmp_path):
    work = tmp_path / "work"; (work / "src/main/java/com/x").mkdir(parents=True)
    src = work / "src/main/java/com/x/A.java"
    src.write_text("package com.x;\nclass A {\n  int a(){return 1;}\n}\n", encoding="utf-8")
    _git(["init", "-q"], work); _git(["config", "user.email", "t@t.com"], work); _git(["config", "user.name", "t"], work)
    _git(["add", "."], work); _git(["commit", "-q", "-m", "base"], work); _git(["branch", "-m", "master"], work)
    _git(["checkout", "-q", "-b", "feature"], work)
    src.write_text("package com.x;\nclass A {\n  int a(){return 2;}\n  int b(){return 3;}\n}\n", encoding="utf-8")
    _git(["add", "."], work); _git(["commit", "-q", "-m", "change"], work)
    bare = tmp_path / "origin.git"
    _git(["clone", "-q", "--bare", str(work), str(bare)], tmp_path)
    return str(bare)

def test_run_coverage_end_to_end(db_session, tmp_path, monkeypatch):
    settings = _settings(tmp_path)
    origin = _make_origin(tmp_path)
    p = CoverageProject(name="x", git_url=origin, base_branch="master",
                        build_cmd="true", jacoco_xml_path="target/jacoco.xml", source_roots="src/main/java")
    db_session.add(p); db_session.flush()
    r = CoverageRun(project_id=p.id, branch="feature", status="pending")
    db_session.add(r); db_session.commit()

    def fake_build(cmd, cwd, env_vars, logf, timeout):
        out = Path(cwd) / "target"; out.mkdir(parents=True, exist_ok=True)
        (out / "jacoco.xml").write_text(
            '<report><package name="com/x"><sourcefile name="A.java">'
            '<line nr="3" mi="0" ci="2"/><line nr="4" mi="2" ci="0"/>'
            '</sourcefile></package></report>', encoding="utf-8")
    monkeypatch.setattr(runner, "_build", fake_build)

    runner.run_coverage(db_session, r.id, settings)
    db_session.refresh(r)
    assert r.status == "success"
    assert r.total_lines == 2 and r.covered_lines == 1          # 行3 covered, 行4 missed
    assert r.diff_total_lines == 2 and r.diff_covered_lines == 1  # 行3,4 都是 feature 改动行
    files = db_session.query(CoverageFile).filter_by(run_id=r.id).all()
    assert len(files) == 1 and files[0].path == "com/x/A.java"
    snap = json.loads((settings.paths.coverage_files_dir(r.id) / "0.json").read_text(encoding="utf-8"))
    assert any(l["status"] == "missed" and l["changed"] for l in snap["lines"])
```

- [ ] **Step 3: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/test_cov_runner.py -v`
Expected: PASS（1 passed）。注：会真实 clone 本地裸仓库并跑 git diff，几秒。

- [ ] **Step 4: 全量回归**

Run: `.venv/bin/python -m pytest -q`
Expected: 全绿。

- [ ] **Step 5: Commit**

```bash
git add test-platform/backend/app/services/coverage/runner.py tests/test_cov_runner.py
git commit -m "feat(coverage): coverage orchestration runner"
```

---

## Phase 3 — schemas + REST API

### Task 9: pydantic schemas

**Files:**
- Create: `test-platform/backend/app/schemas/coverage.py`

- [ ] **Step 1: 写 app/schemas/coverage.py**

```python
from __future__ import annotations
from datetime import datetime
from typing import Optional, Dict, List
from pydantic import BaseModel, ConfigDict

class CoverageProjectCreate(BaseModel):
    name: str
    git_url: str
    base_branch: str = "master"
    build_cmd: str = "mvn -q test"
    jacoco_xml_path: str = "target/site/jacoco/jacoco.xml"
    source_roots: str = "src/main/java"
    env_vars: Dict[str, str] = {}

class CoverageProjectUpdate(BaseModel):
    name: Optional[str] = None
    git_url: Optional[str] = None
    base_branch: Optional[str] = None
    build_cmd: Optional[str] = None
    jacoco_xml_path: Optional[str] = None
    source_roots: Optional[str] = None
    env_vars: Optional[Dict[str, str]] = None

class CoverageProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    git_url: str
    base_branch: str
    build_cmd: str
    jacoco_xml_path: str
    source_roots: str
    env_vars: Optional[Dict[str, str]] = None
    created_at: datetime
    updated_at: datetime

class CoverageRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    branch: str
    status: str
    commit: Optional[str] = None
    base_commit: Optional[str] = None
    total_lines: int
    covered_lines: int
    line_coverage: float
    diff_total_lines: int
    diff_covered_lines: int
    diff_coverage: Optional[float] = None
    duration_ms: int
    error_msg: Optional[str] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    created_at: datetime

class CoverageFileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    run_id: int
    path: str
    total_lines: int
    covered_lines: int
    line_coverage: float
    diff_total_lines: int
    diff_covered_lines: int
    diff_coverage: Optional[float] = None

class CoverageRunDetail(BaseModel):
    run: CoverageRunOut
    files: List[CoverageFileOut]

class RunRequest(BaseModel):
    branch: str
```

- [ ] **Step 2: 验证导入**

Run: `.venv/bin/python -c "from app.schemas import coverage; print('ok')"`
Expected: `ok`

- [ ] **Step 3: Commit**

```bash
git add test-platform/backend/app/schemas/coverage.py
git commit -m "feat(coverage): pydantic schemas"
```

---

### Task 10: coverage projects CRUD + branches API

**Files:**
- Create: `test-platform/backend/app/api/coverage.py`
- Modify: `test-platform/backend/app/api/__init__.py`
- Test: `test-platform/backend/tests/test_api_coverage.py`

- [ ] **Step 1: 写 app/api/coverage.py（本任务先写 projects CRUD + branches）**

```python
from __future__ import annotations
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.api.deps import get_db
from app.models import CoverageProject, CoverageRun, CoverageFile
from app.schemas.common import Result
from app.schemas.coverage import (CoverageProjectCreate, CoverageProjectUpdate, CoverageProjectOut,
                                   CoverageRunOut, CoverageFileOut, CoverageRunDetail, RunRequest)
from app.services.coverage import branches as cov_branches, runner as cov_runner
from app.core.config import get_settings

router = APIRouter(tags=["coverage"])

@router.get("/api/coverage/projects")
def list_projects(db: Session = Depends(get_db)):
    rows = db.query(CoverageProject).order_by(CoverageProject.id.desc()).all()
    return Result.ok([CoverageProjectOut.model_validate(r) for r in rows])

@router.post("/api/coverage/projects")
def create_project(body: CoverageProjectCreate, db: Session = Depends(get_db)):
    p = CoverageProject(**body.model_dump())
    db.add(p); db.commit(); db.refresh(p)
    return Result.ok(CoverageProjectOut.model_validate(p))

@router.put("/api/coverage/projects/{pid}")
def update_project(pid: int, body: CoverageProjectUpdate, db: Session = Depends(get_db)):
    p = db.get(CoverageProject, pid)
    if not p:
        raise HTTPException(404, "coverage project not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(p, k, v)
    db.commit(); db.refresh(p)
    return Result.ok(CoverageProjectOut.model_validate(p))

@router.delete("/api/coverage/projects/{pid}")
def delete_project(pid: int, db: Session = Depends(get_db)):
    p = db.get(CoverageProject, pid)
    if not p:
        raise HTTPException(404, "coverage project not found")
    db.delete(p); db.commit()
    return Result.ok()

@router.get("/api/coverage/projects/{pid}/branches")
def list_branches(pid: int, db: Session = Depends(get_db)):
    p = db.get(CoverageProject, pid)
    if not p:
        raise HTTPException(404, "coverage project not found")
    try:
        names = cov_branches.list_remote_branches(p.git_url)
    except Exception as exc:
        raise HTTPException(400, f"列分支失败: {exc}")
    return Result.ok(names)
```

- [ ] **Step 2: 在 app/api/__init__.py 注册 coverage 路由**

```python
from fastapi import APIRouter
from app.api import projects, configs, executions, dashboard, coverage

api_router = APIRouter()
api_router.include_router(projects.router)
api_router.include_router(configs.router)
api_router.include_router(executions.router)
api_router.include_router(dashboard.router)
api_router.include_router(coverage.router)
```

- [ ] **Step 3: 写 tests/test_api_coverage.py（projects CRUD + branches，用本地裸仓库）**

```python
import subprocess
from pathlib import Path

def _git(a, cwd): subprocess.run(["git"] + a, cwd=cwd, check=True, capture_output=True, text=True)

def _origin(tmp_path):
    o = tmp_path / "o"; o.mkdir(); _git(["init", "-q"], o)
    _git(["config", "user.email", "t@t.com"], o); _git(["config", "user.name", "t"], o)
    (o / "f").write_text("x", encoding="utf-8"); _git(["add", "."], o); _git(["commit", "-q", "-m", "i"], o)
    _git(["branch", "-m", "master"], o); _git(["branch", "feature/a"], o)
    return str(o)

def test_coverage_project_crud_and_branches(client, tmp_path):
    git_url = _origin(tmp_path)
    r = client.post("/api/coverage/projects", json={"name": "ecom", "git_url": git_url})
    assert r.json()["code"] == 0
    pid = r.json()["data"]["id"]
    assert r.json()["data"]["base_branch"] == "master"
    assert client.get("/api/coverage/projects").json()["data"][0]["name"] == "ecom"
    client.put(f"/api/coverage/projects/{pid}", json={"build_cmd": "mvn test"})
    names = client.get(f"/api/coverage/projects/{pid}/branches").json()["data"]
    assert "master" in names and "feature/a" in names
    assert client.delete(f"/api/coverage/projects/{pid}").json()["code"] == 0
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/test_api_coverage.py -v`
Expected: PASS（1 passed）

- [ ] **Step 5: Commit**

```bash
git add test-platform/backend/app/api/coverage.py test-platform/backend/app/api/__init__.py tests/test_api_coverage.py
git commit -m "feat(coverage): projects CRUD + branches api"
```

---

### Task 11: run / runs / detail / file / log API

**Files:**
- Modify: `test-platform/backend/app/api/coverage.py`
- Test: `test-platform/backend/tests/test_api_coverage.py`（追加）

- [ ] **Step 1: 在 app/api/coverage.py 追加运行与查询接口**

```python
@router.post("/api/coverage/projects/{pid}/run")
def run_coverage(pid: int, body: RunRequest, db: Session = Depends(get_db)):
    if not db.get(CoverageProject, pid):
        raise HTTPException(404, "coverage project not found")
    rid = cov_runner.create_run(db, pid, body.branch)
    cov_runner.submit(rid)
    return Result.ok({"run_id": rid})

@router.get("/api/coverage/runs")
def list_runs(db: Session = Depends(get_db), project_id: Optional[int] = None,
              page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100)):
    q = db.query(CoverageRun)
    if project_id is not None:
        q = q.filter_by(project_id=project_id)
    total = q.count()
    rows = q.order_by(CoverageRun.id.desc()).offset((page - 1) * size).limit(size).all()
    return Result.ok({"total": total, "items": [CoverageRunOut.model_validate(r) for r in rows]})

@router.get("/api/coverage/runs/{rid}")
def run_detail(rid: int, db: Session = Depends(get_db)):
    r = db.get(CoverageRun, rid)
    if not r:
        raise HTTPException(404, "run not found")
    files = db.query(CoverageFile).filter_by(run_id=rid).order_by(CoverageFile.path).all()
    return Result.ok(CoverageRunDetail(
        run=CoverageRunOut.model_validate(r),
        files=[CoverageFileOut.model_validate(f) for f in files],
    ))

@router.get("/api/coverage/runs/{rid}/files/{fid}")
def file_detail(rid: int, fid: int, db: Session = Depends(get_db)):
    f = db.get(CoverageFile, fid)
    if not f or f.run_id != rid:
        raise HTTPException(404, "file not found")
    snap_path = get_settings().paths.coverage_dir(rid) / f.snapshot
    if not snap_path.exists():
        raise HTTPException(404, "snapshot missing")
    import json
    return Result.ok(json.loads(snap_path.read_text(encoding="utf-8")))

@router.get("/api/coverage/runs/{rid}/log")
def run_log(rid: int, db: Session = Depends(get_db)):
    r = db.get(CoverageRun, rid)
    if not r:
        raise HTTPException(404, "run not found")
    log_path = get_settings().paths.coverage_log(rid)
    text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
    return Result.ok({"log": text})
```

- [ ] **Step 2: 在 tests/test_api_coverage.py 追加 run/list/detail 测试（monkeypatch submit）**

```python
def test_coverage_run_and_list(client, tmp_path, monkeypatch):
    import app.services.coverage.runner as cov_runner
    monkeypatch.setattr(cov_runner, "submit", lambda rid: None)
    git_url = _origin(tmp_path)
    pid = client.post("/api/coverage/projects", json={"name": "e2", "git_url": git_url}).json()["data"]["id"]
    rid = client.post(f"/api/coverage/projects/{pid}/run", json={"branch": "feature/a"}).json()["data"]["run_id"]
    assert client.get(f"/api/coverage/runs/{rid}").json()["data"]["run"]["branch"] == "feature/a"
    page = client.get("/api/coverage/runs", params={"project_id": pid}).json()["data"]
    assert page["total"] == 1
    assert "log" in client.get(f"/api/coverage/runs/{rid}/log").json()["data"]
```

- [ ] **Step 3: 运行确认通过 + 全量回归**

Run: `.venv/bin/python -m pytest tests/test_api_coverage.py -v && .venv/bin/python -m pytest -q`
Expected: 全绿。

- [ ] **Step 4: Commit**

```bash
git add test-platform/backend/app/api/coverage.py tests/test_api_coverage.py
git commit -m "feat(coverage): run/runs/detail/file/log api"
```

---

## Phase 4 — 前端

### Task 12: 前端 API + 路由 + 菜单

**Files:**
- Create: `test-platform/web/src/api/coverage.ts`
- Modify: `test-platform/web/src/router/index.ts`、`test-platform/web/src/layouts/MainLayout.vue`

- [ ] **Step 1: 写 src/api/coverage.ts**

```typescript
import request from './request'

export interface CoverageProject {
  id: number; name: string; git_url: string; base_branch: string
  build_cmd: string; jacoco_xml_path: string; source_roots: string
  env_vars: Record<string, string> | null
}
export interface CoverageRun {
  id: number; project_id: number; branch: string; status: string
  commit: string | null; base_commit: string | null
  total_lines: number; covered_lines: number; line_coverage: number
  diff_total_lines: number; diff_covered_lines: number; diff_coverage: number | null
  duration_ms: number; error_msg: string | null; created_at: string
}
export interface CoverageFile {
  id: number; run_id: number; path: string
  total_lines: number; covered_lines: number; line_coverage: number
  diff_total_lines: number; diff_covered_lines: number; diff_coverage: number | null
}
export interface CoverageLine { n: number; status: 'covered' | 'missed' | 'none'; changed: boolean }
export interface CoverageFileDetail { path: string; total: number; covered: number; diff_total: number; diff_covered: number; lines: CoverageLine[] }

export const listCovProjects = () => request.get<any, CoverageProject[]>('/api/coverage/projects')
export const createCovProject = (d: Partial<CoverageProject>) => request.post<any, CoverageProject>('/api/coverage/projects', d)
export const updateCovProject = (id: number, d: Partial<CoverageProject>) => request.put<any, CoverageProject>(`/api/coverage/projects/${id}`, d)
export const deleteCovProject = (id: number) => request.delete(`/api/coverage/projects/${id}`)
export const listCovBranches = (id: number) => request.get<any, string[]>(`/api/coverage/projects/${id}/branches`)
export const runCoverage = (id: number, branch: string) => request.post<any, { run_id: number }>(`/api/coverage/projects/${id}/run`, { branch })
export const listCovRuns = (params: Record<string, any>) => request.get<any, { total: number; items: CoverageRun[] }>('/api/coverage/runs', { params })
export const getCovRun = (id: number) => request.get<any, { run: CoverageRun; files: CoverageFile[] }>(`/api/coverage/runs/${id}`)
export const getCovFile = (rid: number, fid: number) => request.get<any, CoverageFileDetail>(`/api/coverage/runs/${rid}/files/${fid}`)
export const getCovLog = (id: number) => request.get<any, { log: string }>(`/api/coverage/runs/${id}/log`)
```

- [ ] **Step 2: 在 src/router/index.ts 加路由**

在 children 数组里 `executions` 之后加：

```typescript
        { path: 'coverage', component: () => import('../views/CoverageView.vue') },
        { path: 'coverage/runs/:id', component: () => import('../views/CoverageDetailView.vue') },
```

- [ ] **Step 3: 在 src/layouts/MainLayout.vue 加菜单项**

在 `执行记录` 菜单项之后加：

```vue
        <el-menu-item index="/coverage">代码覆盖率</el-menu-item>
```

- [ ] **Step 4: 构建确认（缺视图前不跑 build）**

仅确认 TS 文件无语法错误：`cd test-platform/web && npx vue-tsc --noEmit 2>&1 | grep -v "CoverageView\|CoverageDetailView" | head`
Expected: 除两个待建视图的 "Cannot find module" 外无其它错误。

- [ ] **Step 5: Commit**

```bash
git add test-platform/web/src/api/coverage.ts test-platform/web/src/router/index.ts test-platform/web/src/layouts/MainLayout.vue
git commit -m "feat(coverage): web api layer, route, menu"
```

---

### Task 13: CoverageView（项目管理 + 运行记录）

**Files:**
- Create: `test-platform/web/src/views/CoverageView.vue`

- [ ] **Step 1: 写 src/views/CoverageView.vue**

```vue
<template>
  <div>
    <el-card shadow="never" style="margin-bottom:16px">
      <template #header>
        <div style="display:flex;justify-content:space-between;align-items:center">
          <span style="font-weight:600">覆盖率项目</span>
          <el-button type="primary" :icon="Plus" @click="openCreate">新建项目</el-button>
        </div>
      </template>
      <el-table :data="projects">
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="name" label="名称" />
        <el-table-column prop="git_url" label="Git 仓库" />
        <el-table-column prop="base_branch" label="基准" width="90" />
        <el-table-column label="操作" width="300">
          <template #default="{ row }">
            <el-button size="small" type="success" @click="openRun(row)">运行</el-button>
            <el-button size="small" @click="openEdit(row)">编辑</el-button>
            <el-button size="small" type="danger" @click="removeProject(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-card shadow="never">
      <template #header>
        <div style="display:flex;justify-content:space-between;align-items:center">
          <span style="font-weight:600">运行记录</span>
          <el-button :icon="Refresh" circle @click="loadRuns" />
        </div>
      </template>
      <el-table :data="runs" v-loading="loadingRuns">
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="project_id" label="项目" width="70" />
        <el-table-column prop="branch" label="分支" min-width="160" />
        <el-table-column label="全量行覆盖率" width="130">
          <template #default="{ row }"><span :style="rateColor(row.line_coverage)">{{ pct(row.line_coverage) }}</span></template>
        </el-table-column>
        <el-table-column label="增量行覆盖率" width="130">
          <template #default="{ row }"><span :style="rateColor(row.diff_coverage)">{{ pct(row.diff_coverage) }}</span></template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }"><el-tag :type="tagType(row.status)" effect="dark">{{ statusText(row.status) }}</el-tag></template>
        </el-table-column>
        <el-table-column label="时间" width="170"><template #default="{ row }">{{ fmtTime(row.created_at) }}</template></el-table-column>
        <el-table-column label="操作" width="210">
          <template #default="{ row }">
            <el-button size="small" type="primary" :disabled="row.status!=='success'" @click="$router.push(`/coverage/runs/${row.id}`)">详情</el-button>
            <el-button size="small" @click="rerun(row)">重新运行</el-button>
            <el-button size="small" @click="showLog(row)">日志</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="dlg" :title="editing ? '编辑覆盖率项目' : '新建覆盖率项目'" width="600px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="110px">
        <el-form-item label="名称" prop="name"><el-input v-model="form.name" /></el-form-item>
        <el-form-item label="Git 仓库" prop="git_url"><el-input v-model="form.git_url" /></el-form-item>
        <el-form-item label="基准分支"><el-input v-model="form.base_branch" /></el-form-item>
        <el-form-item label="构建命令"><el-input v-model="form.build_cmd" /></el-form-item>
        <el-form-item label="jacoco路径"><el-input v-model="form.jacoco_xml_path" /></el-form-item>
        <el-form-item label="源码根"><el-input v-model="form.source_roots" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="dlg=false">取消</el-button><el-button type="primary" @click="save">保存</el-button></template>
    </el-dialog>

    <el-dialog v-model="runDlg" title="运行覆盖率" width="460px">
      <el-form label-width="90px">
        <el-form-item label="被测分支">
          <el-select v-model="runBranch" filterable allow-create placeholder="选择或输入分支" style="width:100%" :loading="branchLoading">
            <el-option v-for="b in branchList" :key="b" :label="b" :value="b" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer><el-button @click="runDlg=false">取消</el-button><el-button type="primary" :disabled="!runBranch" @click="doRun">开始运行</el-button></template>
    </el-dialog>

    <el-dialog v-model="logDlg" title="构建日志" width="80%"><pre style="max-height:70vh;overflow:auto;background:#1e1e1e;color:#d4d4d4;padding:12px;border-radius:6px;white-space:pre-wrap">{{ logText }}</pre></el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Plus, Refresh } from '@element-plus/icons-vue'
import { fmtTime } from '../utils/format'
import {
  listCovProjects, createCovProject, updateCovProject, deleteCovProject,
  listCovBranches, runCoverage, listCovRuns, getCovLog,
  type CoverageProject, type CoverageRun,
} from '../api/coverage'

const projects = ref<CoverageProject[]>([])
const runs = ref<CoverageRun[]>([])
const loadingRuns = ref(false)
const dlg = ref(false); const editing = ref<CoverageProject | null>(null)
const form = reactive<Partial<CoverageProject>>({})
const formRef = ref<FormInstance>()
const rules: FormRules = {
  name: [{ required: true, message: '请输入名称', trigger: 'blur' }],
  git_url: [{ required: true, message: '请输入 Git 仓库', trigger: 'blur' }],
}
const runDlg = ref(false); const runTarget = ref<CoverageProject | null>(null)
const runBranch = ref(''); const branchList = ref<string[]>([]); const branchLoading = ref(false)
const logDlg = ref(false); const logText = ref('')

const pct = (v: number | null) => v == null ? '—' : `${(v * 100).toFixed(1)}%`
const rateColor = (v: number | null) => ({ color: v == null ? '#909399' : v >= 0.8 ? '#67c23a' : v >= 0.5 ? '#e6a23c' : '#f56c6c', fontWeight: 600 })
const tagType = (s: string) => ({ success: 'success', error: 'danger', running: 'primary', pending: 'info' } as Record<string, string>)[s] || 'info'
const statusText = (s: string) => ({ success: '成功', error: '失败', running: '运行中', pending: '排队中' } as Record<string, string>)[s] || s

const loadProjects = async () => { projects.value = await listCovProjects() }
const loadRuns = async () => { loadingRuns.value = true; try { runs.value = (await listCovRuns({ page: 1, size: 50 })).items } finally { loadingRuns.value = false } }
const openCreate = () => { editing.value = null; Object.assign(form, { name: '', git_url: '', base_branch: 'master', build_cmd: 'mvn -q test', jacoco_xml_path: 'target/site/jacoco/jacoco.xml', source_roots: 'src/main/java' }); formRef.value?.clearValidate(); dlg.value = true }
const openEdit = (row: CoverageProject) => { editing.value = row; Object.assign(form, row); formRef.value?.clearValidate(); dlg.value = true }
const save = async () => { await formRef.value?.validate(); if (editing.value) await updateCovProject(editing.value.id, form); else await createCovProject(form); dlg.value = false; ElMessage.success('已保存'); await loadProjects() }
const removeProject = async (row: CoverageProject) => { await ElMessageBox.confirm(`删除「${row.name}」？`, '确认'); await deleteCovProject(row.id); ElMessage.success('已删除'); await loadProjects() }
const openRun = async (row: CoverageProject) => { runTarget.value = row; runBranch.value = ''; branchList.value = []; runDlg.value = true; branchLoading.value = true; try { branchList.value = await listCovBranches(row.id) } catch { /* 允许手输 */ } finally { branchLoading.value = false } }
const doRun = async () => { await runCoverage(runTarget.value!.id, runBranch.value); runDlg.value = false; ElMessage.success('已触发运行'); await loadRuns() }
const rerun = async (row: CoverageRun) => { await runCoverage(row.project_id, row.branch); ElMessage.success('已重新触发'); await loadRuns() }
const showLog = async (row: CoverageRun) => { logText.value = (await getCovLog(row.id)).log || '(空)'; logDlg.value = true }
onMounted(() => { loadProjects(); loadRuns() })
</script>
```

- [ ] **Step 2: Commit（视图整套在 Task 14 后统一构建）**

```bash
git add test-platform/web/src/views/CoverageView.vue
git commit -m "feat(coverage): CoverageView (projects + runs)"
```

---

### Task 14: CoverageDetailView + 源码查看器 + 前端测试

**Files:**
- Create: `test-platform/web/src/views/CoverageDetailView.vue`、`test-platform/web/src/components/CoverageSource.vue`
- Create: `test-platform/web/src/__tests__/coverage.spec.ts`

- [ ] **Step 1: 写 src/components/CoverageSource.vue（源码查看器）**

```vue
<template>
  <div>
    <div class="legend">
      <span class="lg cov">覆盖</span><span class="lg miss">未覆盖</span>
      <span class="lg none">不可执行</span><span class="lg chg">▎增量改动行</span>
    </div>
    <div class="code">
      <div v-for="l in lines" :key="l.n" class="row" :class="l.status">
        <span class="chgbar" :class="{ on: l.changed }"></span>
        <span class="ln">{{ l.n }}</span>
        <span class="txt">{{ srcLine(l.n) }}</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { CoverageLine } from '../api/coverage'

const props = defineProps<{ source: string; lines: CoverageLine[] }>()
const srcLines = computed(() => props.source.split('\n'))
const lines = computed(() => props.lines)
const srcLine = (n: number) => srcLines.value[n - 1] ?? ''
</script>

<style scoped>
.legend { margin-bottom: 8px; font-size: 12px; color: #606266; }
.legend .lg { margin-right: 14px; padding: 1px 6px; border-radius: 3px; }
.lg.cov { background: #e7f6e7; } .lg.miss { background: #fde2e2; } .lg.none { background: #f5f5f5; } .lg.chg { color: #409eff; }
.code { font-family: Menlo, Consolas, monospace; font-size: 12.5px; border: 1px solid #ebeef5; border-radius: 6px; overflow: auto; max-height: 72vh; }
.row { display: flex; align-items: stretch; white-space: pre; }
.row.covered { background: #e7f6e7; } .row.missed { background: #fde2e2; } .row.none { background: #fff; }
.chgbar { width: 3px; background: transparent; } .chgbar.on { background: #409eff; }
.ln { width: 48px; text-align: right; padding: 0 10px; color: #909399; user-select: none; border-right: 1px solid #ebeef5; }
.txt { padding: 0 10px; flex: 1; }
</style>
```

- [ ] **Step 2: 写 src/views/CoverageDetailView.vue**

```vue
<template>
  <div v-loading="loading">
    <el-page-header @back="$router.push('/coverage')" content="覆盖率详情" style="margin-bottom:16px" />
    <el-row :gutter="16" v-if="run">
      <el-col :span="8"><el-card><div class="lbl">当前分支</div><div class="big">{{ run.branch }}</div><div class="sub">vs {{ run.base_commit || 'master' }} · {{ run.commit }}</div></el-card></el-col>
      <el-col :span="8"><el-card><div class="lbl">全量行覆盖率</div><div class="big" :style="rateColor(run.line_coverage)">{{ pct(run.line_coverage) }}</div><div class="sub">{{ run.covered_lines }} / {{ run.total_lines }} 行</div></el-card></el-col>
      <el-col :span="8"><el-card><div class="lbl">增量行覆盖率</div><div class="big" :style="rateColor(run.diff_coverage)">{{ pct(run.diff_coverage) }}</div><div class="sub">{{ run.diff_covered_lines }} / {{ run.diff_total_lines }} 改动行</div></el-card></el-col>
    </el-row>

    <el-card style="margin-top:16px">
      <template #header><span style="font-weight:600">文件覆盖率（点击查看源码）</span></template>
      <el-table :data="files" @row-click="openFile">
        <el-table-column prop="path" label="源文件" min-width="320" />
        <el-table-column label="全量行覆盖率" width="130"><template #default="{ row }"><span :style="rateColor(row.line_coverage)">{{ pct(row.line_coverage) }}</span></template></el-table-column>
        <el-table-column label="增量行覆盖率" width="130"><template #default="{ row }"><span :style="rateColor(row.diff_coverage)">{{ pct(row.diff_coverage) }}</span></template></el-table-column>
        <el-table-column label="未覆盖行数" width="110"><template #default="{ row }">{{ row.total_lines - row.covered_lines }}</template></el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="srcDlg" :title="curPath" width="90%" top="3vh">
      <CoverageSource v-if="detail" :source="srcText" :lines="detail.lines" />
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { getCovRun, getCovFile, type CoverageRun, type CoverageFile, type CoverageFileDetail } from '../api/coverage'
import CoverageSource from '../components/CoverageSource.vue'

const route = useRoute()
const rid = Number(route.params.id)
const loading = ref(false)
const run = ref<CoverageRun | null>(null)
const files = ref<CoverageFile[]>([])
const srcDlg = ref(false); const detail = ref<CoverageFileDetail | null>(null)
const curPath = ref(''); const srcText = ref('')

const pct = (v: number | null) => v == null ? '—' : `${(v * 100).toFixed(1)}%`
const rateColor = (v: number | null) => ({ color: v == null ? '#909399' : v >= 0.8 ? '#67c23a' : v >= 0.5 ? '#e6a23c' : '#f56c6c', fontWeight: 700 })

const load = async () => { loading.value = true; try { const d = await getCovRun(rid); run.value = d.run; files.value = d.files } finally { loading.value = false } }
const openFile = async (row: CoverageFile) => {
  curPath.value = row.path; detail.value = await getCovFile(rid, row.id)
  srcText.value = (detail.value.lines || []).length ? reconstruct(detail.value) : ''
  srcDlg.value = true
}
// 源码文本由后端快照逐行返回时这里不需要重建；CoverageSource 用 source 渲染。
// 后端快照不含整段 source 字段时，用 lines 行内容拼回（此处后端已含每行；见说明）。
function reconstruct(_d: CoverageFileDetail): string { return srcTextFromServer.value }
const srcTextFromServer = ref('')
onMounted(load)
</script>

<style scoped>
.lbl { color: #909399; font-size: 13px; } .big { font-size: 24px; font-weight: 700; margin-top: 6px; }
.sub { color: #909399; font-size: 12px; margin-top: 4px; }
</style>
```

> **重要修正**：源码查看器需要源码文本。后端 `file_detail` 快照已含逐行 `lines`，但未单独返回整段 `source`。为简化前端，**修改快照与接口：在每行对象加 `text` 字段**（见 Step 3），`CoverageSource` 改用 `lines[].text` 直接渲染，删除 `source` prop 与 `reconstruct`。下方 Step 3 给出修正后的最终版本。

- [ ] **Step 3: 修正快照携带每行文本 — 改 3 处并定稿**

(a) 后端 `app/services/coverage/aggregator.py` 的 `build_file_lines` 增加 `text`：

```python
def build_file_lines(source_text: str, linemap: Dict[int, str], changed: Set[int]) -> List[dict]:
    rows: List[dict] = []
    for i, text in enumerate(source_text.splitlines(), start=1):
        rows.append({"n": i, "status": linemap.get(i, "none"), "changed": i in changed, "text": text})
    return rows
```
并更新 `tests/test_cov_aggregator.py::test_build_file_lines` 断言加 `"text"`：
```python
    assert rows[0] == {"n": 1, "status": "covered", "changed": False, "text": "line1"}
    assert rows[1] == {"n": 2, "status": "missed", "changed": True, "text": "line2"}
    assert rows[2] == {"n": 3, "status": "none", "changed": True, "text": "line3"}
```
重跑：`.venv/bin/python -m pytest tests/test_cov_aggregator.py -v` → PASS。

(b) 前端 `src/api/coverage.ts` 的 `CoverageLine` 加 `text: string`。

(c) `CoverageSource.vue` 改为用 `lines[].text`，去掉 `source` prop：

```vue
<template>
  <div>
    <div class="legend">
      <span class="lg cov">覆盖</span><span class="lg miss">未覆盖</span>
      <span class="lg none">不可执行</span><span class="lg chg">▎增量改动行</span>
    </div>
    <div class="code">
      <div v-for="l in lines" :key="l.n" class="row" :class="l.status">
        <span class="chgbar" :class="{ on: l.changed }"></span>
        <span class="ln">{{ l.n }}</span>
        <span class="txt">{{ l.text }}</span>
      </div>
    </div>
  </div>
</template>
<script setup lang="ts">
import type { CoverageLine } from '../api/coverage'
defineProps<{ lines: CoverageLine[] }>()
</script>
<style scoped>
.legend { margin-bottom: 8px; font-size: 12px; color: #606266; }
.legend .lg { margin-right: 14px; padding: 1px 6px; border-radius: 3px; }
.lg.cov { background: #e7f6e7; } .lg.miss { background: #fde2e2; } .lg.none { background: #f5f5f5; } .lg.chg { color: #409eff; }
.code { font-family: Menlo, Consolas, monospace; font-size: 12.5px; border: 1px solid #ebeef5; border-radius: 6px; overflow: auto; max-height: 72vh; }
.row { display: flex; align-items: stretch; white-space: pre; }
.row.covered { background: #e7f6e7; } .row.missed { background: #fde2e2; } .row.none { background: #fff; }
.chgbar { width: 3px; background: transparent; } .chgbar.on { background: #409eff; }
.ln { width: 48px; text-align: right; padding: 0 10px; color: #909399; user-select: none; border-right: 1px solid #ebeef5; }
.txt { padding: 0 10px; flex: 1; }
</style>
```

(d) `CoverageDetailView.vue` 简化 openFile 与模板（去掉 srcText/reconstruct）：

```vue
    <el-dialog v-model="srcDlg" :title="curPath" width="90%" top="3vh">
      <CoverageSource v-if="detail" :lines="detail.lines" />
    </el-dialog>
```
script 中 openFile 改为：
```typescript
const openFile = async (row: CoverageFile) => {
  curPath.value = row.path; detail.value = await getCovFile(rid, row.id); srcDlg.value = true
}
```
并删除 `srcText` / `reconstruct` / `srcTextFromServer`。

- [ ] **Step 4: 写 src/__tests__/coverage.spec.ts**

```typescript
import { describe, it, expect, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import ElementPlus from 'element-plus'

vi.mock('vue-router', () => ({ useRoute: () => ({ params: { id: '1' } }), useRouter: () => ({ push: vi.fn() }) }))
vi.mock('../api/coverage', () => ({
  getCovRun: vi.fn().mockResolvedValue({
    run: { id: 1, project_id: 1, branch: 'feature/x', status: 'success', commit: 'abc', base_commit: 'def',
      total_lines: 10, covered_lines: 8, line_coverage: 0.8, diff_total_lines: 4, diff_covered_lines: 3, diff_coverage: 0.75,
      duration_ms: 1000, error_msg: null, created_at: '2026-06-02' },
    files: [{ id: 5, run_id: 1, path: 'com/x/A.java', total_lines: 10, covered_lines: 8, line_coverage: 0.8, diff_total_lines: 4, diff_covered_lines: 3, diff_coverage: 0.75 }],
  }),
  getCovFile: vi.fn(),
}))

import CoverageDetailView from '../views/CoverageDetailView.vue'

describe('CoverageDetailView', () => {
  it('shows full/diff coverage and file', async () => {
    const w = mount(CoverageDetailView, { global: { plugins: [ElementPlus], stubs: { 'el-dialog': true, 'el-page-header': true } } })
    await flushPromises()
    expect(w.text()).toContain('feature/x')
    expect(w.text()).toContain('80.0%')
    expect(w.text()).toContain('75.0%')
    expect(w.text()).toContain('com/x/A.java')
  })
})
```

- [ ] **Step 5: 跑测试 + 类型检查 + 构建**

Run: `cd test-platform/web && npm test 2>&1 | tail -5`
Expected: 全部 spec 通过（含新 coverage.spec）。
Run: `npx vue-tsc --noEmit` → 无错误。
Run: `npm run build` → 成功。

- [ ] **Step 6: Commit**

```bash
git add test-platform/web/src/views/CoverageDetailView.vue test-platform/web/src/components/CoverageSource.vue test-platform/web/src/__tests__/coverage.spec.ts test-platform/web/src/api/coverage.ts test-platform/web/src/views/CoverageView.vue test-platform/backend/app/services/coverage/aggregator.py test-platform/backend/tests/test_cov_aggregator.py
git commit -m "feat(coverage): detail view + source viewer (per-line text/red/green) with tests"
```

---

## Phase 5 — 保留清理扩展、demo 启用、收尾

### Task 15: 扩展保留清理 + 后端全量回归

**Files:**
- Modify: `test-platform/backend/app/services/cleanup_service.py`
- Test: `test-platform/backend/tests/test_cleanup_service.py`（追加）

- [ ] **Step 1: 在 cleanup_service.py 追加清理 coverage_run**

在 `cleanup_old` 末尾（删 execution 之后、return 之前）追加：

```python
    from app.models import CoverageRun, CoverageFile
    old_cov = [row[0] for row in db.query(CoverageRun.id).filter(CoverageRun.created_at < cutoff).all()]
    for rid in old_cov:
        d = paths.coverage_dir(rid)
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)   # shutil 已在文件顶部 import
    if old_cov:
        db.query(CoverageFile).filter(CoverageFile.run_id.in_(old_cov)).delete(synchronize_session="fetch")
        db.query(CoverageRun).filter(CoverageRun.id.in_(old_cov)).delete(synchronize_session="fetch")
        db.commit()
```
（`paths`、`cutoff`、`shutil` 在 `cleanup_old` 函数作用域内均已可用。）

- [ ] **Step 2: 追加测试 tests/test_cleanup_service.py**

```python
def test_cleanup_removes_old_coverage(db_session, tmp_path):
    from datetime import datetime, timedelta
    from app.models import CoverageProject, CoverageRun, CoverageFile
    from app.services.cleanup_service import cleanup_old
    s = _settings(tmp_path)
    p = CoverageProject(name="c", git_url="x"); db_session.add(p); db_session.flush()
    old = CoverageRun(project_id=p.id, branch="b", created_at=datetime.utcnow() - timedelta(days=20))
    db_session.add(old); db_session.flush()
    db_session.add(CoverageFile(run_id=old.id, path="a", snapshot="files/0.json")); db_session.commit()
    d = s.paths.coverage_dir(old.id); (d / "files").mkdir(parents=True); (d / "build.log").write_text("x", encoding="utf-8")
    cleanup_old(db_session, s)
    assert db_session.get(CoverageRun, old.id) is None
    assert not d.exists()
```
（`_settings` 复用该文件已有的工厂函数。）

- [ ] **Step 3: 全量回归**

Run: `cd test-platform/backend && .venv/bin/python -m pytest -q`
Expected: 全绿。

- [ ] **Step 4: Commit**

```bash
git add test-platform/backend/app/services/cleanup_service.py tests/test_cleanup_service.py
git commit -m "feat(coverage): retention cleanup for coverage runs"
```

---

### Task 16: demo 启用（ecommerce jacoco）+ README + 端到端冒烟

**Files:**
- Modify: `ecommerce/pom.xml`
- Modify: `test-platform/README.md`

- [ ] **Step 1: 给 ecommerce/pom.xml 加 jacoco 插件**

在 `<build><plugins>` 中加入（与现有 spring-boot 插件并列）：

```xml
<plugin>
  <groupId>org.jacoco</groupId>
  <artifactId>jacoco-maven-plugin</artifactId>
  <version>0.8.11</version>
  <executions>
    <execution>
      <id>prepare-agent</id>
      <goals><goal>prepare-agent</goal></goals>
    </execution>
    <execution>
      <id>report</id>
      <phase>test</phase>
      <goals><goal>report</goal></goals>
    </execution>
  </executions>
</plugin>
```

- [ ] **Step 2: 验证 ecommerce 能产出 jacoco.xml（手动，环境相关）**

在 ecommerce 仓库（注意它是独立 git 仓库）：把 jacoco 改动提交到 master，再建演示分支：
```bash
cd /Users/tester/PycharmProjects/Ai学习/ecommerce
git add pom.xml && git commit -m "build: add jacoco plugin"
git checkout -b feature/cov-demo
# 改动某个 Service 的几行（制造增量），提交
```
跑一次确认产物（需 JDK17 + maven，按 api_test README 的 JAVA_HOME/PATH 设置）：
```bash
JAVA_HOME=<jdk17> PATH=<maven/bin>:$JAVA_HOME/bin:$PATH mvn -q test
ls target/site/jacoco/jacoco.xml
```
若环境不具备，记录在 README 并跳过实跑，不阻塞提交。

- [ ] **Step 3: 在 test-platform/README.md 追加"代码覆盖率"小节**

```markdown
## 代码覆盖率

菜单「代码覆盖率」：注册 Java 仓库（需 pom 配 JaCoCo），运行时选分支，查看相对 master 的全量/增量行覆盖率，点文件看源码（未覆盖红/覆盖绿/增量改动行标注）。

注册 ecommerce 示例：
- Git 仓库：`file:///Users/tester/PycharmProjects/Ai学习/ecommerce`
- 基准分支：`master`，构建命令：`mvn -q test`，jacoco：`target/site/jacoco/jacoco.xml`，源码根：`src/main/java`
- env_vars：`JAVA_HOME`(JDK17)、`PATH`(含 maven bin)

前置：ecommerce pom 已配 jacoco-maven-plugin；被测分支需推送到该仓库（本地仓库即可）。
```

- [ ] **Step 4: 前端整体回归 + 后端整体回归**

Run: `cd test-platform/web && npm test && npm run build`
Run: `cd test-platform/backend && .venv/bin/python -m pytest -q`
Expected: 全绿。

- [ ] **Step 5: Commit**

```bash
git add ecommerce/pom.xml test-platform/README.md
git commit -m "docs(coverage): ecommerce jacoco enablement + README"
```

> 注：`ecommerce/` 是独立 git 仓库；其 pom 改动需在该仓库内提交（上面 Step 2 已含）。test-platform 仓库这边只提交 README（pom 改动属 ecommerce 仓库）。实现时若 `git add ecommerce/pom.xml` 在 monorepo 不生效（因 ecommerce 有独立 .git），改为在 ecommerce 仓库内单独提交，README 在平台仓库提交。

---

## 自检对照（Spec Coverage）

- 数据模型三表 + 磁盘快照：Task 1（paths）、2（models）、3（migration）✓
- jacoco 解析 / git diff 改动行 / 远端分支 / 聚合（全量+增量+行合成）：Task 4/5/6/7 ✓
- 运行编排（clone→diff→build→parse→aggregate→snapshot→回写）：Task 8 ✓
- REST：projects CRUD + branches（Task 10）、run/runs/detail/file/log（Task 11）✓
- 前端：api+路由+菜单（Task 12）、CoverageView 项目管理+运行记录+运行选分支下拉（Task 13）、详情三卡片+文件列表+源码查看器红/绿/增量（Task 14）✓
- 运行时选分支 + 远端下拉：Task 6（branches）+ Task 10（API）+ Task 13（下拉）✓
- 保留清理扩展：Task 15 ✓
- demo 启用（ecommerce jacoco + 分支）+ README：Task 16 ✓
- 全量行覆盖率 + 增量行覆盖率 + 当前分支展示 + 未覆盖红色：贯穿 Task 7/8/11/14 ✓
```
