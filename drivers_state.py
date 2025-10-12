from typing import List, Optional
from pathlib import Path
import json
import datetime

# Try to use SQLModel-backed persistence if available; otherwise fall back to JSON file storage
try:
    from sqlmodel import Session, select
    from db import engine, init_db, migrate_from_json
    from models import Driver as DBDriver, Shift as DBShift, Bonus as DBBonus
    DB_AVAILABLE = True
except Exception:
    DB_AVAILABLE = False

DATA_FILE = Path(__file__).parent / "data" / "drivers.json"

if DB_AVAILABLE:
    # ensure DB initialized and data migrated on import
    try:
        init_db()
        migrate_from_json()
    except Exception:
        pass


def list_drivers() -> List[dict]:
    if DB_AVAILABLE:
        with Session(engine) as s:
            res = s.exec(select(DBDriver)).all()
            return [r.model_dump() for r in res]
    # fallback JSON
    try:
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data.get('drivers', [])
    except Exception:
        return []


def create_driver(name: str, badge: str = '') -> dict:
    if DB_AVAILABLE:
        with Session(engine) as s:
            drv = DBDriver(name=name, badge=badge, active=True, points=0)
            s.add(drv); s.commit(); s.refresh(drv)
            return drv.model_dump()
    # fallback JSON append
    try:
        data = {}
        if DATA_FILE.exists():
            data = json.loads(DATA_FILE.read_text(encoding='utf-8'))
        drivers = data.get('drivers', [])
        nid = max([d.get('id', 0) for d in drivers] + [0]) + 1
        drv = {'id': nid, 'name': name, 'badge': badge, 'active': True, 'points': 0}
        drivers.append(drv)
        data['drivers'] = drivers
        DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
        DATA_FILE.write_text(json.dumps(data, indent=2), encoding='utf-8')
        return drv
    except Exception:
        return {'id': 0, 'name': name, 'badge': badge, 'active': True, 'points': 0}


def get_driver(did: int) -> Optional[dict]:
    if DB_AVAILABLE:
        with Session(engine) as s:
            drv = s.get(DBDriver, did)
            return drv.model_dump() if drv else None
    try:
        if not DATA_FILE.exists(): return None
        data = json.loads(DATA_FILE.read_text(encoding='utf-8'))
        for d in data.get('drivers', []):
            if int(d.get('id')) == int(did): return d
    except Exception:
        return None
    return None


def record_shift_start(driver_id: int, notes: str = '') -> dict:
    now = datetime.datetime.utcnow().isoformat()
    if DB_AVAILABLE:
        with Session(engine) as s:
            sh = DBShift(driver_id=driver_id, start_ts=now, notes=notes)
            s.add(sh); s.commit(); s.refresh(sh)
            return sh.model_dump()
    # fallback JSON
    try:
        data = {}
        if DATA_FILE.exists(): data = json.loads(DATA_FILE.read_text(encoding='utf-8'))
        shifts = data.get('shifts', [])
        sid = max([s.get('id', 0) for s in shifts] + [0]) + 1
        sh = {'id': sid, 'driver_id': driver_id, 'start_ts': now, 'end_ts': None, 'notes': notes}
        shifts.append(sh)
        data['shifts'] = shifts
        DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
        DATA_FILE.write_text(json.dumps(data, indent=2), encoding='utf-8')
        return sh
    except Exception:
        return {'id': 0, 'driver_id': driver_id, 'start_ts': now, 'end_ts': None, 'notes': notes}


def record_shift_end(shift_id: int) -> Optional[dict]:
    now = datetime.datetime.utcnow().isoformat()
    if DB_AVAILABLE:
        with Session(engine) as s:
            sh = s.get(DBShift, shift_id)
            if not sh: return None
            sh.end_ts = now
            s.add(sh); s.commit(); s.refresh(sh)
            return sh.model_dump()
    try:
        if not DATA_FILE.exists(): return None
        data = json.loads(DATA_FILE.read_text(encoding='utf-8'))
        for s in data.get('shifts', []):
            if int(s.get('id')) == int(shift_id):
                s['end_ts'] = now
                DATA_FILE.write_text(json.dumps(data, indent=2), encoding='utf-8')
                return s
    except Exception:
        return None
    return None


def list_shifts_for_driver(driver_id: int) -> List[dict]:
    if DB_AVAILABLE:
        with Session(engine) as s:
            res = s.exec(select(DBShift).where(DBShift.driver_id == driver_id)).all()
            return [r.model_dump() for r in res]
    try:
        if not DATA_FILE.exists(): return []
        data = json.loads(DATA_FILE.read_text(encoding='utf-8'))
        return [s for s in data.get('shifts', []) if int(s.get('driver_id')) == int(driver_id)]
    except Exception:
        return []


def add_bonus(driver_id: int, amount: float, notes: str = '') -> dict:
    now = datetime.datetime.utcnow().isoformat()
    if DB_AVAILABLE:
        with Session(engine) as s:
            bn = DBBonus(driver_id=driver_id, ts=now, amount=float(amount), notes=notes)
            s.add(bn); s.commit(); s.refresh(bn)
            return bn.model_dump()
    try:
        data = {}
        if DATA_FILE.exists(): data = json.loads(DATA_FILE.read_text(encoding='utf-8'))
        bonuses = data.get('bonuses', [])
        bid = max([b.get('id', 0) for b in bonuses] + [0]) + 1
        bn = {'id': bid, 'driver_id': driver_id, 'ts': now, 'amount': float(amount), 'notes': notes}
        bonuses.append(bn)
        data['bonuses'] = bonuses
        DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
        DATA_FILE.write_text(json.dumps(data, indent=2), encoding='utf-8')
        return bn
    except Exception:
        return {'id': 0, 'driver_id': driver_id, 'ts': now, 'amount': float(amount), 'notes': notes}


def list_bonuses_for_driver(driver_id: int) -> List[dict]:
    if DB_AVAILABLE:
        with Session(engine) as s:
            res = s.exec(select(DBBonus).where(DBBonus.driver_id == driver_id)).all()
            return [r.model_dump() for r in res]
    try:
        if not DATA_FILE.exists(): return []
        data = json.loads(DATA_FILE.read_text(encoding='utf-8'))
        return [b for b in data.get('bonuses', []) if int(b.get('driver_id')) == int(driver_id)]
    except Exception:
        return []


def get_points(driver_id: int) -> int:
    if DB_AVAILABLE:
        with Session(engine) as s:
            drv = s.get(DBDriver, driver_id)
            return int(drv.points) if drv else 0
    try:
        drv = get_driver(driver_id)
        return int(drv.get('points', 0)) if drv else 0
    except Exception:
        return 0


def add_points(driver_id: int, amount: int) -> Optional[int]:
    if DB_AVAILABLE:
        with Session(engine) as s:
            drv = s.get(DBDriver, driver_id)
            if not drv: return None
            drv.points = int(drv.points or 0) + int(amount)
            s.add(drv); s.commit(); s.refresh(drv)
            return int(drv.points)
    try:
        drv = get_driver(driver_id)
        if not drv: return None
        drv['points'] = int(drv.get('points', 0)) + int(amount)
        # persist back to file
        data = json.loads(DATA_FILE.read_text(encoding='utf-8')) if DATA_FILE.exists() else {'drivers':[]}
        for i,d in enumerate(data.get('drivers', [])):
            if int(d.get('id')) == int(driver_id): data['drivers'][i] = drv
        DATA_FILE.write_text(json.dumps(data, indent=2), encoding='utf-8')
        return int(drv['points'])
    except Exception:
        return None


def deduct_points(driver_id: int, amount: int) -> Optional[int]:
    if DB_AVAILABLE:
        with Session(engine) as s:
            drv = s.get(DBDriver, driver_id)
            if not drv: return None
            if int(amount) > int(drv.points or 0): return None
            drv.points = int(drv.points or 0) - int(amount)
            s.add(drv); s.commit(); s.refresh(drv)
            return int(drv.points)
    try:
        drv = get_driver(driver_id)
        if not drv: return None
        cur = int(drv.get('points', 0))
        if int(amount) > cur: return None
        drv['points'] = cur - int(amount)
        data = json.loads(DATA_FILE.read_text(encoding='utf-8')) if DATA_FILE.exists() else {'drivers':[]}
        for i,d in enumerate(data.get('drivers', [])):
            if int(d.get('id')) == int(driver_id): data['drivers'][i] = drv
        DATA_FILE.write_text(json.dumps(data, indent=2), encoding='utf-8')
        return int(drv['points'])
    except Exception:
        return None

