"""总览大屏 API。"""
import re
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from database import get_db
from models import Execution

router = APIRouter()


@router.get("/dashboard/today")
def today(db: Session = Depends(get_db)):
    today = datetime.now().date()
    tomorrow = today + timedelta(days=1)
    rows = db.query(Execution).filter(
        Execution.started_at >= today, Execution.started_at < tomorrow,
        Execution.status.in_(["success", "failed"])
    ).all()
    total = sum(r.passed + r.failed for r in rows)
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
    rows = db.query(Execution).filter(
        Execution.status == "failed"
    ).order_by(Execution.id.desc()).limit(100).all()
    fail_map = {}
    for r in rows:
        for match in re.finditer(r"FAILED\s+(.+?)\s+", r.log or ""):
            name = match.group(1).strip()
            fail_map[name] = fail_map.get(name, 0) + 1
    sorted_items = sorted(fail_map.items(), key=lambda x: x[1], reverse=True)[:10]
    return [{"test_name": k, "fail_count": v} for k, v in sorted_items]
