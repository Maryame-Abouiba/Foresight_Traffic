"""Pydantic schemas for input/output validation."""
from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class RouteRequest(BaseModel):
    origin: str = Field(..., description="Origin address or place name")
    destination: str = Field(..., description="Destination address or place name")
    max_congestion_pct: float = Field(100.0, ge=0, le=100)
    avoid_accidents: bool = False
    sensitivity: float = Field(60.0, ge=0, le=100)


class AccidentEvent(BaseModel):
    zone: str
    camera: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    confidence: float = Field(..., ge=0, le=1)
    detected_at: datetime
    expires_at: datetime


class CongestionReading(BaseModel):
    zone_id: str
    zone_name: str
    congestion_index: float = Field(..., ge=0, le=100)
    level_label: str
    timestamp: datetime


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6)
    role: str = Field("user", pattern="^(user|admin)$")


class UserOut(BaseModel):
    id: int
    username: str
    role: str
