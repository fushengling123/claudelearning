"""Allure 报告服务。"""
import os, subprocess
from fastapi import APIRouter
from database import SessionLocal
from models import Execution

router = APIRouter()


@router.get("/reports/{execution_id}/health")
def report_health(execution_id: int):
    db = SessionLocal()
    e = db.query(Execution).get(execution_id)
    db.close()
    if not e or not e.allure_dir:
        return {"ready": False}
    report_dir = os.path.join(os.path.dirname(e.allure_dir), f"allure-report-{execution_id}")
    if not os.path.exists(report_dir):
        subprocess.run(["allure", "generate", e.allure_dir, "-o", report_dir, "--clean"],
                       capture_output=True, text=True)
    return {"ready": os.path.exists(os.path.join(report_dir, "index.html")), "dir": report_dir}
