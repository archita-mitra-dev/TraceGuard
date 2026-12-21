from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.services.demo import demo_project, seed_demo

router = APIRouter(prefix="/demo", tags=["demo"])


@router.get("/status")
def status(db: Session = Depends(get_db)):
    project = demo_project(db)
    return {"enabled": get_settings().demo_mode, "seeded": bool(project), "project_id": project and project.id}


@router.post("/reset")
def reset(db: Session = Depends(get_db)):
    if not get_settings().demo_mode:
        raise HTTPException(403, "Demo mode is disabled")
    return {"project_id": seed_demo(db, reset=True).id}
