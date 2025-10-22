from pydantic import BaseModel, Field
from typing import Optional

class EldReportIn(BaseModel):
    device_id: str = Field(..., min_length=1)
    vehicle_id: Optional[int] = None
    lat: float
    lon: float
    speed: Optional[float] = None
    heading: Optional[float] = None
    timestamp: Optional[str] = None

class EldPosition(BaseModel):
    device_id: str
    vehicle_id: Optional[int] = None
    lat: float
    lon: float
    speed: Optional[float] = None
    heading: Optional[float] = None
    timestamp: Optional[str] = None
