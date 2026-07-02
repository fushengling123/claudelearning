"""APScheduler 定时调度管理。"""
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

scheduler = BackgroundScheduler()
scheduler.start()

_job_map: dict[int, str] = {}


def add_schedule(schedule_id: int, cron_expr: str, project_id: int, marker: str):
    from services.executor import run_tests
    from database import SessionLocal
    from models import Execution

    def job_func():
        db = SessionLocal()
        execution = Execution(project_id=project_id, trigger_type="cron", status="pending", log="")
        db.add(execution); db.commit(); db.refresh(execution); db.close()
        run_tests(project_id, execution.id, marker)

    job = scheduler.add_job(job_func, CronTrigger.from_crontab(cron_expr), id=f"sch_{schedule_id}")
    _job_map[schedule_id] = job.id


def remove_schedule(schedule_id: int):
    job_id = _job_map.pop(schedule_id, None)
    if job_id:
        scheduler.remove_job(job_id)


def load_all_schedules():
    from database import SessionLocal
    from models import Schedule
    db = SessionLocal()
    for s in db.query(Schedule).filter(Schedule.enabled == True).all():
        add_schedule(s.id, s.cron_expression, s.project_id, s.test_marker)
    db.close()
