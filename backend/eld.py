from fastapi import APIRouter, Request, HTTPException, status
from fastapi.responses import JSONResponse
from typing import Optional, Dict, Any, List
import json
from pathlib import Path
from .models import EldReportIn, EldPosition

router = APIRouter(prefix="/api/eld", tags=["eld"])

BASE_DIR = Path(__file__).resolve().parent.parent
UI_PATH = BASE_DIR / 'ui'
ELD_DATA_FILE = UI_PATH / 'assets' / 'eld_reports.json'

_eld_latest: Dict[str, Dict[str, Any]] = {}


def _read_eld_reports():
    if not ELD_DATA_FILE.exists():
        return []
    try:
        with open(ELD_DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return []


def _append_eld_report(r: Dict[str, Any]):
    ELD_DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    arr = _read_eld_reports()
    arr.append(r)
    try:
        with open(ELD_DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(arr, f, indent=2)
    except Exception:
        pass


@router.post('/report', status_code=status.HTTP_201_CREATED, response_model=Dict[str, bool])
async def api_eld_report(payload: EldReportIn, req: Request):
    # payload validated by Pydantic
    device = payload.device_id
    if not device:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='device_id required')

    report = {
        'device_id': device,
        'vehicle_id': payload.vehicle_id,
        'lat': float(payload.lat),
        'lon': float(payload.lon),
        'speed': float(payload.speed) if payload.speed is not None else None,
        'heading': float(payload.heading) if payload.heading is not None else None,
        'timestamp': payload.timestamp,
    }

    try:
        _append_eld_report(report)
    except Exception:
        # persistence failed, return 500
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail='failed to persist report')

    _eld_latest[device] = report
    return {'ok': True}


@router.get('/positions')
def api_eld_positions(request: Request, device_id: Optional[str] = None) -> List[EldPosition]:
    # inline the same filtering logic as in app.py for terminal scoping
    from auth import verify_token
    token = request.cookies.get('emat_session')
    user = verify_token(token) if token else None
    items = list(_eld_latest.values())
    if device_id:
        items = [it for it in items if it.get('device_id') == device_id]
    if user and user.get('role') == 'terminal':
        try:
            term_name = (user.get('terminal') or '').lower()
            from terminals_state import list_all
            terms = list_all()
            allowed_ids = set()
            for t in terms:
                if (t.location and term_name and term_name in t.location.lower()) or (t.name and term_name and term_name in t.name.lower()):
                    allowed_ids.add(t.id)
            from app import read_vehicles
            vehicles = {v['id']: v for v in read_vehicles()}
            filtered = []
            for p in items:
                vid = p.get('vehicle_id')
                if vid and vehicles.get(vid) and vehicles.get(vid).get('terminal_id') and int(vehicles.get(vid).get('terminal_id')) in allowed_ids:
                    filtered.append(p)
                elif vid and vehicles.get(vid) and vehicles.get(vid).get('location') and term_name and term_name in vehicles.get(vid).get('location','').lower():
                    filtered.append(p)
            return JSONResponse(content=filtered)
        except Exception:
            return JSONResponse(content=[])
    # coerce into Pydantic response models to ensure consistent shape
    try:
        resp = [EldPosition(**it) for it in items]
        return JSONResponse(content=[r.model_dump() for r in resp])
    except Exception:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail='failed to serialize positions')
