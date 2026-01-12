"""Pydantic schemas for API request/response validation."""
from datetime import datetime, date
from typing import Optional
from pydantic import BaseModel


class CaptureCreate(BaseModel):
    """Schema for creating a new capture."""
    text: str


class CaptureResponse(BaseModel):
    """Schema for capture creation response."""
    id: int
    status: str = "captured"


class CaptureDetail(BaseModel):
    """Full capture details."""
    id: int
    raw_text: str
    created_at: datetime
    processed: bool
    confidence: Optional[float] = None
    category: Optional[str] = None
    project_tag: Optional[str] = None
    summary: Optional[str] = None
    next_action: Optional[str] = None
    due_date: Optional[date] = None

    class Config:
        from_attributes = True


class ProjectCreate(BaseModel):
    """Schema for creating a project."""
    name: str
    status: str = "active"


class ProjectResponse(BaseModel):
    """Full project details."""
    id: int
    name: str
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class DigestResponse(BaseModel):
    """Daily digest response."""
    id: int
    digest_date: date
    content: str
    created_at: datetime

    class Config:
        from_attributes = True
