"""测试执行引擎 — subprocess 调 pytest + SSE 日志流。"""
import subprocess
import threading
import json
import os
import re
import queue
from datetime import datetime

_log_queues: dict[int, queue.Queue] = {}


def get_log_queue(execution_id: int) -> queue.Queue:
    if execution_id not in _log_queues:
        _log_queues[execution_id] = queue.Queue()
    return _log_queues[execution_id]


def run_tests(project_id: int, execution_id: int, marker: str = ""):
    """后台线程执行 pytest。"""
    from database import SessionLocal
    from models import Project, Execution

    db = SessionLocal()
    execution = db.query(Execution).get(execution_id)
    project = db.query(Project).get(project_id)
    if not execution or not project:
        db.close(); return

    PROJECTS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "projects")
    project_dir = os.path.join(PROJECTS_DIR, str(project_id))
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

    def append(line: str):
        log_lines.append(line)
        log_queue.put(line)

    append(f">>> {' '.join(cmd)}\n")

    execution.status = "running"
    execution.started_at = datetime.now()
    db.commit()

    try:
        proc = subprocess.Popen(
            cmd, cwd=project_dir,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace",
            env={**os.environ, **env_vars},
        )
        for line in proc.stdout:
            append(line)
        proc.wait()
        execution.status = "success" if proc.returncode == 0 else "failed"
        execution.finished_at = datetime.now()
        if execution.started_at:
            execution.duration = int((execution.finished_at - execution.started_at).total_seconds())
    except Exception as e:
        append(f"\n!!! Execution error: {e}\n")
        execution.status = "failed"
        execution.finished_at = datetime.now()

    full_log = "".join(log_lines)
    execution.log = full_log
    execution.allure_dir = allure_dir
    m = re.search(r"(\d+)\s+passed", full_log)
    execution.passed = int(m.group(1)) if m else 0
    m = re.search(r"(\d+)\s+failed", full_log)
    execution.failed = int(m.group(1)) if m else 0
    execution.total = execution.passed + execution.failed

    db.commit()
    db.close()
    append("<<< END\n")
