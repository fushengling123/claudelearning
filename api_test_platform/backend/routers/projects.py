"""项目 CRUD + Git 操作。"""
import os
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from models import Project
from schemas import ProjectCreate, ProjectUpdate, ProjectOut
from services.git_service import git_clone, git_pull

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
    p = db.query(Project).get(project_id)
    if not p:
        raise HTTPException(404, "Not found")
    return p


@router.put("/projects/{project_id}", response_model=ProjectOut)
def update_project(project_id: int, data: ProjectUpdate, db: Session = Depends(get_db)):
    p = db.query(Project).get(project_id)
    if not p:
        raise HTTPException(404, "Not found")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(p, k, v)
    db.commit()
    db.refresh(p)
    return p


@router.delete("/projects/{project_id}")
def delete_project(project_id: int, db: Session = Depends(get_db)):
    p = db.query(Project).get(project_id)
    if not p:
        raise HTTPException(404, "Not found")
    db.delete(p)
    db.commit()
    return {"ok": True}


@router.post("/projects/{project_id}/git-pull")
def pull_project(project_id: int, db: Session = Depends(get_db)):
    p = db.query(Project).get(project_id)
    if not p:
        raise HTTPException(404, "Not found")
    ok, output = git_pull(os.path.join(PROJECTS_DIR, str(p.id)))
    return {"success": ok, "output": output}
