from pathlib import Path
from typing import List, Optional
import json

DATA_FILE = Path(__file__).parent / 'data' / 'rewards.json'

# Try DB-backed first
try:
    from sqlmodel import Session, select
    from db import engine, init_db, migrate_from_json
    from models import ActionRule as DBAction, RewardItem as DBReward
    DB_AVAILABLE = True
except Exception:
    DB_AVAILABLE = False

if DB_AVAILABLE:
    try:
        init_db(); migrate_from_json()
    except Exception:
        pass


def list_actions() -> List[dict]:
    if DB_AVAILABLE:
        with Session(engine) as s:
            res = s.exec(select(DBAction)).all(); return [r.model_dump() for r in res]
    try:
        data = json.loads(DATA_FILE.read_text(encoding='utf-8')) if DATA_FILE.exists() else {}
        return data.get('actions', [])
    except Exception:
        return []


def list_rewards() -> List[dict]:
    if DB_AVAILABLE:
        with Session(engine) as s:
            res = s.exec(select(DBReward)).all(); return [r.model_dump() for r in res]
    try:
        data = json.loads(DATA_FILE.read_text(encoding='utf-8')) if DATA_FILE.exists() else {}
        return data.get('rewards', [])
    except Exception:
        return []


def create_action(action: str, points: int) -> dict:
    if DB_AVAILABLE:
        with Session(engine) as s:
            a = DBAction(action=action, points=int(points)); s.add(a); s.commit(); s.refresh(a); return a.model_dump()
    try:
        data = json.loads(DATA_FILE.read_text(encoding='utf-8')) if DATA_FILE.exists() else {}
        actions = data.get('actions', [])
        aid = max([a.get('id',0) for a in actions] + [0]) + 1
        obj = {'id': aid, 'action': action, 'points': int(points)}
        actions.append(obj); data['actions'] = actions; DATA_FILE.parent.mkdir(parents=True, exist_ok=True); DATA_FILE.write_text(json.dumps(data, indent=2), encoding='utf-8'); return obj
    except Exception:
        return {'id': 0, 'action': action, 'points': int(points)}


def create_reward(name: str, cost: int, description: str = '') -> dict:
    if DB_AVAILABLE:
        with Session(engine) as s:
            r = DBReward(name=name, cost=int(cost), description=description); s.add(r); s.commit(); s.refresh(r); return r.model_dump()
    try:
        data = json.loads(DATA_FILE.read_text(encoding='utf-8')) if DATA_FILE.exists() else {}
        rewards = data.get('rewards', [])
        rid = max([r.get('id',0) for r in rewards] + [0]) + 1
        obj = {'id': rid, 'name': name, 'cost': int(cost), 'description': description}
        rewards.append(obj); data['rewards'] = rewards; DATA_FILE.parent.mkdir(parents=True, exist_ok=True); DATA_FILE.write_text(json.dumps(data, indent=2), encoding='utf-8'); return obj
    except Exception:
        return {'id': 0, 'name': name, 'cost': int(cost), 'description': description}


def get_action(aid: int) -> Optional[dict]:
    if DB_AVAILABLE:
        with Session(engine) as s:
            a = s.get(DBAction, aid); return a.model_dump() if a else None
    try:
        data = json.loads(DATA_FILE.read_text(encoding='utf-8')) if DATA_FILE.exists() else {}
        for a in data.get('actions', []):
            if int(a.get('id')) == int(aid): return a
    except Exception:
        return None
    return None


def get_reward(rid: int) -> Optional[dict]:
    if DB_AVAILABLE:
        with Session(engine) as s:
            r = s.get(DBReward, rid); return r.model_dump() if r else None
    try:
        data = json.loads(DATA_FILE.read_text(encoding='utf-8')) if DATA_FILE.exists() else {}
        for r in data.get('rewards', []):
            if int(r.get('id')) == int(rid): return r
    except Exception:
        return None
    return None

# bootstrap defaults if none exist (only when using JSON fallback)
if not DB_AVAILABLE:
    try:
        if not DATA_FILE.exists() or not json.loads(DATA_FILE.read_text(encoding='utf-8')).get('actions'):
            create_action('on_time_delivery', 10)
            create_action('no_incident_day', 5)
    except Exception:
        pass
    try:
        if not DATA_FILE.exists() or not json.loads(DATA_FILE.read_text(encoding='utf-8')).get('rewards'):
            create_reward('Fuel Card $10', 50, 'Redeem 50 points for a $10 fuel card')
            create_reward('Lunch Voucher', 30, 'Redeem 30 points for a meal voucher')
    except Exception:
        pass
