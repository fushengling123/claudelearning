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
    db.add(s); db.commit(); db.refresh(s)
    if s.enabled:
        add_schedule(s.id, s.cron_expression, s.project_id, s.test_marker)
    return s


@router.put("/schedules/{schedule_id}", response_model=ScheduleOut)
def update_schedule(schedule_id: int, data: ScheduleUpdate, db: Session = Depends(get_db)):
    s = db.query(Schedule).get(schedule_id)
    if not s: raise HTTPException(404, "Not found")
    remove_schedule(s.id)
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(s, k, v)
    db.commit(); db.refresh(s)
    if s.enabled:
        add_schedule(s.id, s.cron_expression, s.project_id, s.test_marker)
    return s


@router.delete("/schedules/{schedule_id}")
def delete_schedule(schedule_id: int, db: Session = Depends(get_db)):
    s = db.query(Schedule).get(schedule_id)
    if not s: raise HTTPException(404, "Not found")
    remove_schedule(s.id)
    db.delete(s); db.commit()
    return {"ok": True}
