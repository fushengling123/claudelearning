"""执行记录 API + SSE 日志流。"""
from fastapi import APIRouter, Depends, HTTPException
from sse_starlette.sse import EventSourceResponse
from sqlalchemy.orm import Session
from database import get_db
from models import Project, Execution
from schemas import ExecutionOut
from services.executor import run_tests, get_log_queue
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
    if not e: raise HTTPException(404, "Not found")
    return e


@router.post("/executions/{project_id}/run", response_model=ExecutionOut)
def run_execution(project_id: int, marker: str = "", db: Session = Depends(get_db)):
    project = db.query(Project).get(project_id)
    if not project: raise HTTPException(404, "Project not found")
    execution = Execution(project_id=project_id, trigger_type="manual", status="pending", log="")
    db.add(execution); db.commit(); db.refresh(execution)
    t = threading.Thread(target=run_tests, args=(project_id, execution.id, marker))
    t.start()
    return execution


@router.post("/executions/{execution_id}/retry", response_model=ExecutionOut)
def retry_execution(execution_id: int, db: Session = Depends(get_db)):
    old = db.query(Execution).get(execution_id)
    if not old: raise HTTPException(404, "Not found")
    execution = Execution(project_id=old.project_id, trigger_type="manual", status="pending", log="")
    db.add(execution); db.commit(); db.refresh(execution)
    t = threading.Thread(target=run_tests, args=(old.project_id, execution.id))
    t.start()
    return execution


@router.get("/executions/{execution_id}/log/stream")
async def stream_log(execution_id: int):
    queue = get_log_queue(execution_id)
    async def gen():
        while True:
            try:
                line = queue.get(timeout=1)
                yield {"event": "log", "data": line}
                if "<<< END" in line:
                    break
            except Exception:
                yield {"event": "ping", "data": ""}
    return EventSourceResponse(gen())
