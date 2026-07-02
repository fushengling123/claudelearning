"""Pydantic 模型。"""
from pydantic import BaseModel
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
    id: int; name: str; git_url: str; git_branch: str
    test_path: str; env_vars: str; created_at: datetime
    model_config = {"from_attributes": True}


class ExecutionOut(BaseModel):
    id: int; project_id: int; trigger_type: str; status: str
    total: int; passed: int; failed: int; error: int
    started_at: Optional[datetime] = None; finished_at: Optional[datetime] = None
    duration: int; log: str = ""; allure_dir: str = ""
    model_config = {"from_attributes": True}


class ScheduleCreate(BaseModel):
    project_id: int; cron_expression: str
    enabled: bool = True; test_marker: str = ""


class ScheduleUpdate(BaseModel):
    cron_expression: Optional[str] = None
    enabled: Optional[bool] = None
    test_marker: Optional[str] = None


class ScheduleOut(BaseModel):
    id: int; project_id: int; cron_expression: str
    enabled: bool; test_marker: str; last_run_at: Optional[datetime] = None
    model_config = {"from_attributes": True}
