from sqlmodel import SQLModel, create_engine, Session
from pathlib import Path
from typing import Optional
from models import Driver, Shift, Bonus, ActionRule, RewardItem
import json

DB_PATH = Path(__file__).parent / 'data' / 'emat.db'
DB_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(DB_URL, echo=False)

def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    SQLModel.metadata.create_all(engine)

# migration helper: load JSON files and insert into DB if tables empty
def migrate_from_json():
    # Drivers
    from drivers_state import DATA_FILE as DRV_FILE
    try:
        with open(DRV_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception:
        data = {}
    with Session(engine) as session:
        # drivers
        if session.exec("SELECT COUNT(*) FROM driver").one_or_none() is None:
            # simple check; but we'll just attempt to insert if table empty
            pass
        # insert drivers
        drivers = data.get('drivers', [])
        for d in drivers:
            drv = Driver(id=d.get('id'), name=d.get('name'), badge=d.get('badge',''), active=d.get('active', True), points=d.get('points',0))
            session.merge(drv)
        # shifts
        for s in data.get('shifts', []):
            sh = Shift(id=s.get('id'), driver_id=s.get('driver_id'), start_ts=s.get('start_ts'), end_ts=s.get('end_ts'), notes=s.get('notes',''))
            session.merge(sh)
        # bonuses
        for b in data.get('bonuses', []):
            bn = Bonus(id=b.get('id'), driver_id=b.get('driver_id'), ts=b.get('ts'), amount=b.get('amount'), notes=b.get('notes',''))
            session.merge(bn)
        session.commit()
    # rewards
    from rewards_state import DATA_FILE as RWD_FILE
    try:
        with open(RWD_FILE, 'r', encoding='utf-8') as f:
            rdata = json.load(f)
    except Exception:
        rdata = {}
    with Session(engine) as session:
        for a in rdata.get('actions', []):
            ar = ActionRule(id=a.get('id'), action=a.get('action'), points=a.get('points'))
            session.merge(ar)
        for r in rdata.get('rewards', []):
            rr = RewardItem(id=r.get('id'), name=r.get('name'), cost=r.get('cost'), description=r.get('description',''))
            session.merge(rr)
        session.commit()
