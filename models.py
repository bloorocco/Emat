from sqlmodel import SQLModel, Field, Relationship
from typing import Optional
import datetime

class Driver(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    badge: Optional[str] = ''
    active: bool = True
    points: int = 0

class Shift(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    driver_id: int = Field(foreign_key="driver.id")
    start_ts: str
    end_ts: Optional[str] = None
    notes: Optional[str] = ''

class Bonus(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    driver_id: int = Field(foreign_key="driver.id")
    ts: str
    amount: float
    notes: Optional[str] = ''

class ActionRule(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    action: str
    points: int

class RewardItem(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    cost: int
    description: Optional[str] = ''


class Vehicle(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    type: str
    location: Optional[str] = None
    name: str
    plate: Optional[str] = None
    notes: Optional[str] = ''
    vin_number: Optional[str] = None
    gps_number: Optional[str] = None
    in_service: Optional[bool] = True
    terminal_id: Optional[int] = None


class EldReport(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    device_id: str
    vehicle_id: Optional[int] = None
    lat: float
    lon: float
    speed: Optional[float] = None
    heading: Optional[float] = None
    timestamp: Optional[str] = None
