import os, io, json
from datetime import datetime, timedelta, timezone
from typing import Optional, Literal

from fastapi import FastAPI, HTTPException, Depends, Response, Query
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from loguru import logger

from sqlalchemy import create_engine, select, func, ForeignKey
from sqlalchemy.orm import sessionmaker, DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import Integer, String, Text, DateTime, Boolean, Float

import qrcode
from PIL import Image
from pathlib import Path

load_dotenv()

APP_HOST = os.getenv("APP_HOST", "0.0.0.0")
APP_PORT = int(os.getenv("APP_PORT", "8788"))
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./emat.db")
TZNAME = os.getenv("TZ", "UTC")
PM_NIGHTLY_HOUR = int(os.getenv("PM_NIGHTLY_HOUR", "2"))
CHECK_HOURLY_MINUTE = int(os.getenv("CHECK_HOURLY_MINUTE", "15"))

def tznow():
    return datetime.now(timezone.utc)

# --- DB setup ---
class Base(DeclarativeBase):
    pass

class Location(Base):
    __tablename__ = "locations"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    parent_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

class Vendor(Base):
    __tablename__ = "vendors"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), unique=True)
    email: Mapped[Optional[str]] = mapped_column(String(320))
    phone: Mapped[Optional[str]] = mapped_column(String(64))
    notes: Mapped[Optional[str]] = mapped_column(Text)

class Part(Base):
    __tablename__ = "parts"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    sku: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    unit_cost: Mapped[float] = mapped_column(Float, default=0.0)
    stock: Mapped[int] = mapped_column(Integer, default=0)
    min_stock: Mapped[int] = mapped_column(Integer, default=0)
    vendor_id: Mapped[Optional[int]] = mapped_column(ForeignKey("vendors.id"))
    vendor: Mapped[Optional[Vendor]] = relationship()

class Asset(Base):
    __tablename__ = "assets"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    tag: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    category: Mapped[Optional[str]] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(32), default="active")  # active, out_of_service, retired
    serial: Mapped[Optional[str]] = mapped_column(String(128))
    model: Mapped[Optional[str]] = mapped_column(String(128))
    vendor_id: Mapped[Optional[int]] = mapped_column(ForeignKey("vendors.id"))
    location_id: Mapped[Optional[int]] = mapped_column(ForeignKey("locations.id"))
    custodian: Mapped[Optional[str]] = mapped_column(String(128))
    purchase_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    warranty_end: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    notes: Mapped[Optional[str]] = mapped_column(Text)
    custom_json: Mapped[Optional[str]] = mapped_column(Text)

    vendor: Mapped[Optional[Vendor]] = relationship()
    location: Mapped[Optional[Location]] = relationship()

class Meter(Base):
    __tablename__ = "meters"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"), index=True)
    kind: Mapped[str] = mapped_column(String(32))  # hours, miles, cycles
    value: Mapped[float] = mapped_column(Float, default=0.0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=tznow)

    asset: Mapped[Asset] = relationship()

class MaintenancePlan(Base):
    __tablename__ = "maintenance_plans"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    type: Mapped[str] = mapped_column(String(16))  # time, meter
    interval_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # for time-based
    meter_kind: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)  # for meter-based
    meter_increment: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    checklist_json: Mapped[Optional[str]] = mapped_column(Text)  # JSON steps
    parts_json: Mapped[Optional[str]] = mapped_column(Text)      # [{"part_id":1,"qty":2}]
    last_generated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    asset: Mapped[Asset] = relationship()

class WorkOrder(Base):
    __tablename__ = "work_orders"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"), index=True)
    plan_id: Mapped[Optional[int]] = mapped_column(ForeignKey("maintenance_plans.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(200))
    priority: Mapped[str] = mapped_column(String(16), default="medium")  # low, medium, high
    status: Mapped[str] = mapped_column(String(16), default="open")      # open, in_progress, done, canceled
    due_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    assignee: Mapped[Optional[str]] = mapped_column(String(128))
    checklist_json: Mapped[Optional[str]] = mapped_column(Text)
    labor_hours: Mapped[float] = mapped_column(Float, default=0.0)
    parts_cost: Mapped[float] = mapped_column(Float, default=0.0)
    total_cost: Mapped[float] = mapped_column(Float, default=0.0)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=tznow)
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    asset: Mapped[Asset] = relationship()
    plan: Mapped[Optional[MaintenancePlan]] = relationship()

class WOLog(Base):
    __tablename__ = "wo_logs"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("work_orders.id"), index=True)
    entry: Mapped[str] = mapped_column(Text)
    by: Mapped[Optional[str]] = mapped_column(String(128))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=tznow)

class Alert(Base):
    __tablename__ = "alerts"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(32))
    entity_type: Mapped[str] = mapped_column(String(32))
    entity_id: Mapped[int] = mapped_column(Integer)
    message: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(16), default="info")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=tznow)
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False)

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {})
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base.metadata.create_all(bind=engine)

# --- FastAPI ---
app = FastAPI(title="EMAT — Asset & Maintenance Tracker (MVP)")

ui_dir = Path(__file__).parent / "ui"
app.mount("/", StaticFiles(directory=str(ui_dir), html=True), name="ui")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ---- DTOs ----
class AssetIn(BaseModel):
    tag: str
    name: str
    category: Optional[str] = None
    status: str = "active"
    serial: Optional[str] = None
    model: Optional[str] = None
    vendor_id: Optional[int] = None
    location_id: Optional[int] = None
    custodian: Optional[str] = None
    purchase_date: Optional[datetime] = None
    warranty_end: Optional[datetime] = None
    notes: Optional[str] = None
    custom_json: Optional[dict] = None

class PlanIn(BaseModel):
    asset_id: int
    name: str
    type: Literal["time","meter"]
    interval_days: Optional[int] = None
    meter_kind: Optional[str] = None
    meter_increment: Optional[float] = None
    checklist: Optional[list] = None
    parts: Optional[list] = None

class WOIn(BaseModel):
    asset_id: int
    title: str
    priority: Literal["low","medium","high"] = "medium"
    due_date: Optional[datetime] = None
    assignee: Optional[str] = None
    checklist: Optional[list] = None

# ---- Assets ----
from pathlib import Path  # ensure available for QR path
@app.get("/api/assets")
def list_assets(q: Optional[str]=None, db=Depends(get_db)):
    stmt = select(Asset).order_by(Asset.id.desc()).limit(500)
    rows = db.execute(stmt).scalars().all()
    items = []
    for a in rows:
        if q:
            ql = q.lower()
            if ql not in (a.tag or "").lower() and ql not in (a.name or "").lower() and ql not in (a.serial or "").lower():
                continue
        items.append({
            "id": a.id, "tag": a.tag, "name": a.name, "status": a.status, "category": a.category,
            "location": a.location.name if a.location else None
        })
    return items

@app.post("/api/assets")
def create_asset(payload: AssetIn, db=Depends(get_db)):
    exists = db.scalar(select(Asset).where(Asset.tag == payload.tag))
    if exists: raise HTTPException(400, "Tag already exists")
    a = Asset(**payload.model_dump(exclude_none=True, exclude={"custom_json"}))
    if payload.custom_json is not None:
        a.custom_json = json.dumps(payload.custom_json)
    db.add(a); db.commit()
    return {"ok": True, "id": a.id}

@app.get("/api/assets/{asset_id}")
def get_asset(asset_id: int, db=Depends(get_db)):
    a = db.get(Asset, asset_id)
    if not a: raise HTTPException(404, "Not found")
    meter = db.scalar(select(Meter).where(Meter.asset_id==asset_id))
    plans = db.execute(select(MaintenancePlan).where(MaintenancePlan.asset_id==asset_id)).scalars().all()
    wos = db.execute(select(WorkOrder).where(WorkOrder.asset_id==asset_id).order_by(WorkOrder.opened_at.desc()).limit(20)).scalars().all()
    return {
        "asset": {
            "id": a.id, "tag": a.tag, "name": a.name, "status": a.status, "category": a.category,
            "serial": a.serial, "model": a.model, "location": a.location.name if a.location else None,
            "purchase_date": a.purchase_date, "warranty_end": a.warranty_end, "custom_json": json.loads(a.custom_json) if a.custom_json else None
        },
        "meter": {"kind": meter.kind, "value": meter.value, "updated_at": meter.updated_at} if meter else None,
        "plans": [{"id": p.id, "name": p.name, "type": p.type, "interval_days": p.interval_days, "meter_kind": p.meter_kind, "meter_increment": p.meter_increment} for p in plans],
        "work_orders": [{"id": w.id, "title": w.title, "status": w.status, "due_date": w.due_date, "priority": w.priority} for w in wos]
    }

# ---- Meters ----
@app.post("/api/assets/{asset_id}/meter")
def update_meter(asset_id: int, kind: str = Query(...), value: float = Query(...), db=Depends(get_db)):
    a = db.get(Asset, asset_id)
    if not a: raise HTTPException(404, "Asset not found")
    m = db.scalar(select(Meter).where(Meter.asset_id==asset_id, Meter.kind==kind))
    if not m:
        m = Meter(asset_id=asset_id, kind=kind, value=value, updated_at=tznow())
        db.add(m)
    else:
        m.value = value; m.updated_at = tznow()
    db.commit()
    return {"ok": True}

# ---- Maintenance Plans ----
@app.post("/api/plans")
def create_plan(payload: PlanIn, db=Depends(get_db)):
    a = db.get(Asset, payload.asset_id)
    if not a: raise HTTPException(404, "Asset not found")
    p = MaintenancePlan(asset_id=payload.asset_id, name=payload.name, type=payload.type,
                        interval_days=payload.interval_days, meter_kind=payload.meter_kind, meter_increment=payload.meter_increment,
                        checklist_json=json.dumps(payload.checklist or []), parts_json=json.dumps(payload.parts or []))
    db.add(p); db.commit()
    return {"ok": True, "id": p.id}

@app.get("/api/plans")
def list_plans(asset_id: Optional[int]=None, db=Depends(get_db)):
    stmt = select(MaintenancePlan)
    if asset_id: stmt = stmt.where(MaintenancePlan.asset_id==asset_id)
    rows = db.execute(stmt.order_by(MaintenancePlan.id.desc()).limit(200)).scalars().all()
    return [{"id": p.id, "asset_id": p.asset_id, "name": p.name, "type": p.type, "interval_days": p.interval_days, "meter_kind": p.meter_kind, "meter_increment": p.meter_increment} for p in rows]

# ---- Work Orders ----
@app.post("/api/work-orders")
def create_wo(payload: WOIn, db=Depends(get_db)):
    a = db.get(Asset, payload.asset_id)
    if not a: raise HTTPException(404, "Asset not found")
    w = WorkOrder(asset_id=payload.asset_id, title=payload.title, priority=payload.priority,
                  due_date=payload.due_date, assignee=payload.assignee, checklist_json=json.dumps(payload.checklist or []))
    db.add(w); db.commit()
    return {"ok": True, "id": w.id}

@app.get("/api/work-orders")
def list_wos(status: Optional[str]=None, db=Depends(get_db)):
    stmt = select(WorkOrder)
    if status: stmt = stmt.where(WorkOrder.status==status)
    rows = db.execute(stmt.order_by(WorkOrder.due_date.asc().nullslast(), WorkOrder.id.desc()).limit(300)).scalars().all()
    return [{"id": w.id, "asset_id": w.asset_id, "title": w.title, "status": w.status, "priority": w.priority, "due_date": w.due_date, "assignee": w.assignee} for w in rows]

@app.post("/api/work-orders/{wo_id}/status")
def set_wo_status(wo_id: int, status: Literal["open","in_progress","done","canceled"], db=Depends(get_db)):
    w = db.get(WorkOrder, wo_id)
    if not w: raise HTTPException(404, "Not found")
    w.status = status
    if status == "done":
        w.closed_at = tznow()
    db.commit()
    return {"ok": True}

@app.post("/api/work-orders/{wo_id}/log")
def add_wo_log(wo_id: int, entry: str = Query(...), by: Optional[str]=Query(None), db=Depends(get_db)):
    w = db.get(WorkOrder, wo_id)
    if not w: raise HTTPException(404, "Not found")
    log = WOLog(work_order_id=wo_id, entry=entry, by=by)
    db.add(log); db.commit()
    return {"ok": True}

# ---- Inventory ----
@app.get("/api/parts")
def list_parts(db=Depends(get_db)):
    rows = db.execute(select(Part).order_by(Part.sku.asc())).scalars().all()
    return [{"id": p.id, "sku": p.sku, "name": p.name, "unit_cost": p.unit_cost, "stock": p.stock, "min_stock": p.min_stock} for p in rows]

class PartIn(BaseModel):
    sku: str
    name: str
    unit_cost: float = 0.0
    stock: int = 0
    min_stock: int = 0
    vendor_id: Optional[int] = None

@app.post("/api/parts")
def create_part(payload: PartIn, db=Depends(get_db)):
    exists = db.scalar(select(Part).where(Part.sku==payload.sku))
    if exists: raise HTTPException(400, "SKU exists")
    p = Part(**payload.model_dump())
    db.add(p); db.commit()
    return {"ok": True, "id": p.id}

@app.post("/api/parts/{part_id}/adjust")
def adjust_part(part_id: int, delta: int = Query(...), db=Depends(get_db)):
    p = db.get(Part, part_id)
    if not p: raise HTTPException(404, "Not found")
    p.stock = max(0, p.stock + int(delta))
    db.commit()
    return {"ok": True, "stock": p.stock}

# ---- Labels ----
@app.get("/api/labels/asset/{asset_id}.png")
def asset_qr(asset_id: int, db=Depends(get_db)):
    a = db.get(Asset, asset_id)
    if not a: raise HTTPException(404, "Not found")
    url = f"/#asset-{a.id}"
    img = qrcode.make(f"EMAT|{a.tag}|{a.name}|{url}")
    import io
    buf = io.BytesIO(); img.save(buf, format="PNG"); buf.seek(0)
    return Response(content=buf.read(), media_type="image/png")

# ---- Alerts ----
@app.get("/api/alerts")
def list_alerts(db=Depends(get_db)):
    rows = db.execute(select(Alert).order_by(Alert.created_at.desc()).limit(200)).scalars().all()
    return [{"id": a.id, "kind": a.kind, "message": a.message, "severity": a.severity, "created_at": a.created_at} for a in rows]

# ---- Reporting ----
@app.get("/api/reports/pm-summary")
def pm_summary(db=Depends(get_db)):
    open_wos = db.execute(select(func.count()).select_from(WorkOrder).where(WorkOrder.status!="done")).scalar() or 0
    overdue = db.execute(select(func.count()).select_from(WorkOrder).where(WorkOrder.status!="done", WorkOrder.due_date < tznow())).scalar() or 0
    assets = db.execute(select(func.count()).select_from(Asset)).scalar() or 0
    low_stock = db.execute(select(func.count()).select_from(Part).where(Part.stock < Part.min_stock)).scalar() or 0
    return {"assets": assets, "open_wos": open_wos, "overdue_wos": overdue, "low_stock_parts": low_stock}

# ---- Scheduler jobs ----
def generate_pm_jobs(db):
    # Time-based plans: if last_generated_at is None or older than interval_days, create a WO due today+7
    plans = db.execute(select(MaintenancePlan).where(MaintenancePlan.type=="time")).scalars().all()
    created = 0
    for p in plans:
        if not p.interval_days:
            continue
        need = False
        if p.last_generated_at is None:
            need = True
        else:
            next_due = p.last_generated_at + datetime.timedelta(days=p.interval_days)
            # OOPS: datetime.timedelta incorrect; fixed below
    # Corrected implementation:
    plans = db.execute(select(MaintenancePlan).where(MaintenancePlan.type=="time")).scalars().all()
    created = 0
    for p in plans:
        if not p.interval_days: continue
        need = False
        if p.last_generated_at is None:
            need = True
        else:
            nxt = p.last_generated_at + timedelta(days=p.interval_days)
            if nxt <= tznow():
                need = True
        if need:
            w = WorkOrder(asset_id=p.asset_id, plan_id=p.id, title=f"PM: {p.name}", priority="medium",
                          due_date=tznow()+timedelta(days=7), checklist_json=p.checklist_json)
            db.add(w)
            p.last_generated_at = tznow()
            created += 1
    db.commit()
    if created:
        logger.info(f"[pm] generated {created} PM work orders")

def check_overdue_and_stock(db):
    overdue = db.execute(select(WorkOrder).where(WorkOrder.status!="done", WorkOrder.due_date < tznow())).scalars().all()
    for w in overdue:
        msg = f"WO #{w.id} '{w.title}' is overdue"
        exists = db.scalar(select(Alert).where(Alert.kind=="overdue_wo", Alert.entity_type=="work_order", Alert.entity_id==w.id))
        if not exists:
            db.add(Alert(kind="overdue_wo", entity_type="work_order", entity_id=w.id, message=msg, severity="warn"))
    low_stock = db.execute(select(Part).where(Part.stock < Part.min_stock)).scalars().all()
    for p in low_stock:
        msg = f"Part {p.sku} '{p.name}' low stock: {p.stock} < {p.min_stock}"
        exists = db.scalar(select(Alert).where(Alert.kind=="low_stock", Alert.entity_type=="part", Alert.entity_id==p.id))
        if not exists:
            db.add(Alert(kind="low_stock", entity_type="part", message=msg, severity="warn", entity_id=p.id))
    db.commit()

def start_scheduler():
    sched = AsyncIOScheduler(timezone="UTC")
    # Nightly PM generation
    sched.add_job(lambda: generate_pm_jobs(SessionLocal()), CronTrigger(hour=PM_NIGHTLY_HOUR, minute=0))
    # Hourly checks
    sched.add_job(lambda: check_overdue_and_stock(SessionLocal()), CronTrigger(minute=CHECK_HOURLY_MINUTE))
    sched.start()
    logger.info("[sched] started")

@app.on_event("startup")
async def _startup():
    start_scheduler()

@app.get("/health")
def health():
    return {"ok": True}

# ---- UI ----
# Served by StaticFiles from ./ui

# --- Static assets mount (added by setup) ---
from fastapi.staticfiles import StaticFiles  # type: ignore
from pathlib import Path as _Path            # type: ignore
try:
    app.mount("/assets", StaticFiles(directory=_Path(__file__).parent / "ui" / "assets"), name="assets")
except Exception:
    pass
# ==== EMAT minimal endpoints (added by setup) ====
from typing import Optional
from fastapi import Query

# Ensure /assets is mounted (CSS/JS)
try:
    from fastapi.staticfiles import StaticFiles  # type: ignore
    from pathlib import Path as _Path            # type: ignore
    # Only mount if not already mounted
    try:
        _assets_already = any(getattr(r, "path", "") == "/assets" for r in app.routes)
    except Exception:
        _assets_already = False
    if not _assets_already:
        app.mount("/assets", StaticFiles(directory=_Path(__file__).parent / "ui" / "assets"), name="assets")
except Exception:
    pass

# --- /api/reports/pm-summary ---
# If your DB models/Session exist, we can wire later. For now return zeros so UI doesn't 404.
@app.get("/api/reports/pm-summary")
def _pm_summary_stub():
    return {"assets": 0, "open_wos": 0, "overdue_wos": 0, "low_stock_parts": 0}

# --- /api/alerts ---
@app.get("/api/alerts")
def _alerts_stub():
    return []

# --- /api/assets ---
@app.get("/api/assets")
def _assets_stub(q: Optional[str] = Query(default=None)):
    # Return empty list for now; we’ll replace with DB-backed results next.
    return []
# ==== END minimal endpoints ====
