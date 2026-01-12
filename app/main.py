"""FastAPI application for Second Brain."""
from datetime import date
from typing import Optional
from fastapi import FastAPI, Depends, HTTPException, Request, Query
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.database import get_db, init_db
from app.models import Capture, Project, DailyDigest
from app.schemas import (
    CaptureCreate,
    CaptureResponse,
    CaptureDetail,
    ProjectCreate,
    ProjectResponse,
)

app = FastAPI(title="Second Brain", description="Personal knowledge management system")

templates = Jinja2Templates(directory="templates")


@app.on_event("startup")
def startup():
    """Initialize database and seed default projects on startup."""
    init_db()
    seed_projects()


def seed_projects():
    """Seed default projects if they don't exist."""
    from app.database import SessionLocal

    default_projects = [
        "member360",
        "langgraph-agents",
        "contact-center",
        "acqueon",
        "medicare-enrollment",
        "team-management",
        "general",
    ]

    db = SessionLocal()
    try:
        for name in default_projects:
            existing = db.query(Project).filter(Project.name == name).first()
            if not existing:
                db.add(Project(name=name))
        db.commit()
    finally:
        db.close()


# === API Endpoints ===

@app.post("/capture", response_model=CaptureResponse)
def create_capture(capture: CaptureCreate, db: Session = Depends(get_db)):
    """Capture a new thought."""
    if not capture.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    db_capture = Capture(raw_text=capture.text.strip())
    db.add(db_capture)
    db.commit()
    db.refresh(db_capture)
    return CaptureResponse(id=db_capture.id, status="captured")


@app.get("/api/captures", response_model=list[CaptureDetail])
def list_captures(
    processed: Optional[bool] = None,
    category: Optional[str] = None,
    project_tag: Optional[str] = None,
    limit: int = Query(default=50, le=200),
    db: Session = Depends(get_db),
):
    """List captures with optional filters."""
    query = db.query(Capture)

    if processed is not None:
        query = query.filter(Capture.processed == processed)
    if category:
        query = query.filter(Capture.category == category)
    if project_tag:
        query = query.filter(Capture.project_tag == project_tag)

    return query.order_by(Capture.created_at.desc()).limit(limit).all()


@app.get("/api/captures/{capture_id}", response_model=CaptureDetail)
def get_capture(capture_id: int, db: Session = Depends(get_db)):
    """Get a specific capture by ID."""
    capture = db.query(Capture).filter(Capture.id == capture_id).first()
    if not capture:
        raise HTTPException(status_code=404, detail="Capture not found")
    return capture


@app.patch("/api/captures/{capture_id}")
def update_capture(
    capture_id: int,
    category: Optional[str] = None,
    project_tag: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Manually update a capture's category or project tag."""
    capture = db.query(Capture).filter(Capture.id == capture_id).first()
    if not capture:
        raise HTTPException(status_code=404, detail="Capture not found")

    if category:
        capture.category = category
    if project_tag:
        capture.project_tag = project_tag

    db.commit()
    return {"status": "updated"}


@app.get("/api/projects", response_model=list[ProjectResponse])
def list_projects(status: Optional[str] = None, db: Session = Depends(get_db)):
    """List all projects."""
    query = db.query(Project)
    if status:
        query = query.filter(Project.status == status)
    return query.order_by(Project.name).all()


@app.post("/api/projects", response_model=ProjectResponse)
def create_project(project: ProjectCreate, db: Session = Depends(get_db)):
    """Create a new project."""
    existing = db.query(Project).filter(Project.name == project.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="Project already exists")

    db_project = Project(name=project.name, status=project.status)
    db.add(db_project)
    db.commit()
    db.refresh(db_project)
    return db_project


# === Web Interface ===

@app.get("/", response_class=HTMLResponse)
def capture_form(request: Request):
    """Render the capture form."""
    return templates.TemplateResponse("capture.html", {"request": request})


@app.get("/inbox", response_class=HTMLResponse)
def inbox_page(request: Request, db: Session = Depends(get_db)):
    """Render the inbox page for low-confidence items."""
    captures = (
        db.query(Capture)
        .filter(
            or_(
                Capture.confidence < 0.7,
                Capture.category == "inbox",
                Capture.processed == False,
            )
        )
        .order_by(Capture.created_at.desc())
        .limit(50)
        .all()
    )
    return templates.TemplateResponse(
        "inbox.html", {"request": request, "captures": captures}
    )


@app.get("/today", response_class=HTMLResponse)
def today_page(request: Request, db: Session = Depends(get_db)):
    """Render today's dashboard."""
    today = date.today()

    # Get today's digest
    digest = db.query(DailyDigest).filter(DailyDigest.digest_date == today).first()

    # Get actions due today or overdue
    actions = (
        db.query(Capture)
        .filter(Capture.category == "action")
        .filter(Capture.due_date <= today)
        .order_by(Capture.due_date)
        .all()
    )

    # Get recent captures (last 24 hours approximation)
    recent = (
        db.query(Capture)
        .order_by(Capture.created_at.desc())
        .limit(10)
        .all()
    )

    return templates.TemplateResponse(
        "today.html",
        {
            "request": request,
            "digest": digest,
            "actions": actions,
            "recent": recent,
            "today": today,
        },
    )


@app.get("/projects", response_class=HTMLResponse)
def projects_page(request: Request, db: Session = Depends(get_db)):
    """Render the projects list."""
    projects = db.query(Project).order_by(Project.name).all()
    return templates.TemplateResponse(
        "projects.html", {"request": request, "projects": projects}
    )


@app.get("/projects/{project_name}", response_class=HTMLResponse)
def project_detail(request: Request, project_name: str, db: Session = Depends(get_db)):
    """Render captures for a specific project."""
    project = db.query(Project).filter(Project.name == project_name).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    captures = (
        db.query(Capture)
        .filter(Capture.project_tag == project_name)
        .order_by(Capture.created_at.desc())
        .all()
    )

    return templates.TemplateResponse(
        "project_detail.html",
        {"request": request, "project": project, "captures": captures},
    )


@app.get("/search", response_class=HTMLResponse)
def search_page(
    request: Request,
    q: Optional[str] = None,
    category: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Search captures."""
    captures = []
    if q:
        query = db.query(Capture).filter(Capture.raw_text.contains(q))
        if category:
            query = query.filter(Capture.category == category)
        captures = query.order_by(Capture.created_at.desc()).limit(50).all()

    return templates.TemplateResponse(
        "search.html",
        {"request": request, "captures": captures, "query": q, "category": category},
    )
