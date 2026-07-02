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
    env_vars = Column(Text, default="{}")
    created_at = Column(DateTime, default=datetime.datetime.now)


class Execution(Base):
    __tablename__ = "executions"
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    trigger_type = Column(String(20), default="manual")
    status = Column(String(20), default="pending")
    total = Column(Integer, default=0)
    passed = Column(Integer, default=0)
    failed = Column(Integer, default=0)
    error = Column(Integer, default=0)
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)
    duration = Column(Integer, default=0)
    log = Column(Text, default="")
    allure_dir = Column(String(300), default="")


class Schedule(Base):
    __tablename__ = "schedules"
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    cron_expression = Column(String(50), nullable=False)
    enabled = Column(Boolean, default=True)
    test_marker = Column(String(50), default="")
    last_run_at = Column(DateTime, nullable=True)
