"""SQLAlchemy models for Second Brain."""
from datetime import datetime, date
from sqlalchemy import Column, Integer, String, Text, Float, Boolean, Date, DateTime
from app.database import Base


class Capture(Base):
    """Raw captured thoughts and notes."""
    __tablename__ = "captures"

    id = Column(Integer, primary_key=True, index=True)
    raw_text = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    processed = Column(Boolean, default=False)
    confidence = Column(Float, nullable=True)
    category = Column(String(50), nullable=True)  # people, project, idea, action, admin, inbox
    project_tag = Column(String(100), nullable=True)
    summary = Column(Text, nullable=True)
    next_action = Column(Text, nullable=True)
    due_date = Column(Date, nullable=True)


class Project(Base):
    """Active projects for tagging captures."""
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, unique=True)
    status = Column(String(20), default="active")  # active, paused, completed
    created_at = Column(DateTime, default=datetime.utcnow)


class DailyDigest(Base):
    """Generated daily summaries."""
    __tablename__ = "daily_digests"

    id = Column(Integer, primary_key=True, index=True)
    digest_date = Column(Date, nullable=False, unique=True)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
