from pathlib import Path
import asyncio, json, random, math, contextlib
from typing import List, Dict, Any, Literal, Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import re
from auth import make_token, verify_token
import os

# Configurable auth settings (env overrides)
ADMIN_CODE = os.environ.get('EMAT_ADMIN_CODE', 'H73JJ1')
TERMINAL_CODE = os.environ.get('EMAT_TERMINAL_CODE', '000000')
ALLOWED_TERMINALS = [t.strip() for t in os.environ.get('EMAT_ALLOWED_TERMINALS', 'Savannah,Dallas,Tampa,Austin,Houston,Jacksonville,Atlanta,Miami').split(',') if t.strip()]
SECURE_COOKIES = os.environ.get('EMAT_SECURE_COOKIES', None)

def _resolve_secure_cookie(request: Optional[Request] = None) -> bool:
    """Determine whether cookies should be Secure.

    Priority:
      1. If EMAT_SECURE_COOKIES env var is explicitly set to 1/true -> True
      2. If EMAT_SECURE_COOKIES env var is explicitly set to 0/false -> False
      3. If a Request is provided, prefer X-Forwarded-Proto header or request.url.scheme == 'https'
      4. Default to False (useful for local development)
    """
    v = SECURE_COOKIES
    # default to secure cookies in production unless explicitly overridden
    if ENV == 'production' and v is None:
        return True
    if isinstance(v, str):
        if v.lower() in ('1', 'true', 'yes'):
            return True
        if v.lower() in ('0', 'false', 'no'):
            return False
    # if env var not set to an explicit value, try to infer from request
    if request is not None:
        proto = request.headers.get('x-forwarded-proto') or request.url.scheme
        try:
            return str(proto).lower() == 'https'
        except Exception:
            return False
    return False

def _cookie_options(request: Optional[Request] = None) -> Dict[str, Any]:
    return {
        'httponly': True,
        'max_age': 60 * 60 * 8,
        'path': '/',
        'samesite': 'lax',
        'secure': _resolve_secure_cookie(request),
    }
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

app = FastAPI(title="Landmark Fleet Dashboard")

# ENV: 'production' when deployed; default to '' for local dev
ENV = os.environ.get('ENV', '').lower()
if ENV != 'production':
    # Load local .env for development convenience (do NOT use in production)
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except Exception:
        pass

# Configure CORS in production only (restrict to a single domain or list via CORS_ORIGINS)
if ENV == 'production':
    cors_origins = os.environ.get('CORS_ORIGINS', 'https://YOURDOMAIN')
    origins = [o.strip() for o in cors_origins.split(',') if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )
from terminals_api import router as terminals_api_router
app.include_router(terminals_api_router)
from terminals_routes import router as terminals_router
app.include_router(terminals_router)

from drivers_state import (
    create_driver,
    list_drivers,
    get_driver,
    record_shift_start,
    record_shift_end,
    list_shifts_for_driver,
    add_bonus,
    list_bonuses_for_driver,
    get_points,
    add_points,
    deduct_points,
)
from rewards_state import list_actions, create_action, list_rewards, create_reward, get_reward


def _to_dict(obj):
    """Normalize a return value to a plain dict for JSONResponse.
    Works with SQLModel objects (have model_dump), pydantic models (dict), or plain dicts.
    """
    try:
        if hasattr(obj, 'model_dump'):
            return obj.model_dump()
        if hasattr(obj, 'dict'):
            return obj.dict()
        if isinstance(obj, dict):
            return obj
        return obj
    except Exception:
        return obj


# ----------------- Authentication endpoints (server-side) -----------------
@app.post("/api/auth/login")
async def api_login(req: Request):
    body = await req.json()
    code = (body.get("code") or "").strip()
    typ = body.get("type")
    terminal = body.get("terminal")
    # Admin
    if typ == "AS Login" and code == ADMIN_CODE:
        token = make_token({"role": "admin"})
        resp = JSONResponse({"ok": True, "role": "admin"})
        resp.set_cookie("emat_session", token, **_cookie_options(req))
        return resp
    # Terminal login
    allowed = set(ALLOWED_TERMINALS)
    if typ == "Terminal" and terminal in allowed and code == TERMINAL_CODE:
        token = make_token({"role": "terminal", "terminal": terminal})
        resp = JSONResponse({"ok": True, "role": "terminal", "terminal": terminal})
        resp.set_cookie("emat_session", token, **_cookie_options(req))
        return resp
    return JSONResponse({"ok": False, "error": "Invalid code or terminal"}, status_code=401)


@app.post("/api/auth/logout")
async def api_logout():
    resp = JSONResponse({"ok": True})
    resp.delete_cookie("emat_session", path="/")
    return resp


@app.get("/api/auth/config")
def api_auth_config(request: Request):
    # expose whether the server will mark cookies as Secure (useful for the UI)
    return JSONResponse({"terminals": ALLOWED_TERMINALS, "secure_cookies": _resolve_secure_cookie(request)})


@app.get("/api/auth/whoami")
def api_auth_whoami(request: Request):
    token = request.cookies.get('emat_session')
    user = verify_token(token) if token else None
    if not user:
        return JSONResponse({'ok': False}, status_code=200)
    # only return non-sensitive claims
    out = {k: v for k, v in user.items() if k in ('role', 'terminal', 'exp')}
    out['ok'] = True
    return JSONResponse(out)


# ---------------- Drivers / Driver portal ----------------
@app.post('/api/drivers')
def api_create_driver(payload: Dict[str, Any]):
    name = payload.get('name')
    badge = payload.get('badge', '')
    if not name:
        return JSONResponse({'detail': 'name required'}, status_code=400)
    d = create_driver(name=name, badge=badge)
    return JSONResponse(content=_to_dict(d))


@app.get('/api/drivers')
def api_list_drivers():
    items = list_drivers()
    return JSONResponse(content=[_to_dict(d) for d in items])


@app.post('/api/drivers/login')
async def api_driver_login(request: Request):
    # simple badge-based login: payload { badge: 'ABC123' }
    try:
        body = await request.json()
    except Exception:
        body = None
    badge = (body.get('badge') or '').strip() if body else ''
    if not badge:
        return JSONResponse({'ok': False, 'error': 'badge required'}, status_code=400)
    # find driver by badge
    ds = [d for d in list_drivers() if (d.badge or '') == badge]
    if not ds:
        return JSONResponse({'ok': False, 'error': 'driver not found'}, status_code=404)
    d = ds[0]
    token = make_token({'role': 'driver', 'driver_id': d.id})
    resp = JSONResponse({'ok': True, 'driver_id': d.id, 'name': d.name})
    resp.set_cookie('emat_session', token, **_cookie_options(request))
    return resp


@app.post('/api/drivers/logout')
def api_driver_logout():
    resp = JSONResponse({'ok': True})
    resp.delete_cookie('emat_session', path='/')
    return resp


@app.get('/api/drivers/whoami')
def api_driver_whoami(request: Request):
    token = request.cookies.get('emat_session')
    user = verify_token(token) if token else None
    if not user or user.get('role') != 'driver':
        return JSONResponse({'ok': False}, status_code=200)
    return JSONResponse({'ok': True, 'role': 'driver', 'driver_id': user.get('driver_id')})


@app.post('/api/drivers/{did}/shifts')
def api_start_shift(did: int, payload: Dict[str, Any], request: Request):
    # Only allow if session belongs to this driver or admin
    token = request.cookies.get('emat_session')
    user = verify_token(token) if token else None
    if not user:
        return JSONResponse({'detail': 'auth required'}, status_code=403)
    if not (user.get('role') == 'admin' or (user.get('role') == 'driver' and int(user.get('driver_id')) == int(did))):
        return JSONResponse({'detail': 'forbidden'}, status_code=403)
    notes = payload.get('notes','') if payload else ''
    sh = record_shift_start(driver_id=did, notes=notes)
    return JSONResponse(content=_to_dict(sh))


@app.get('/api/drivers/{did}/shifts')
def api_list_shifts(did: int, request: Request):
    token = request.cookies.get('emat_session')
    user = verify_token(token) if token else None
    if not user:
        return JSONResponse({'detail': 'auth required'}, status_code=403)
    if not (user.get('role') == 'admin' or (user.get('role') == 'driver' and int(user.get('driver_id')) == int(did))):
        return JSONResponse({'detail': 'forbidden'}, status_code=403)
    items = list_shifts_for_driver(driver_id=did)
    return JSONResponse(content=[_to_dict(s) for s in items])


@app.post('/api/shifts/{sid}/end')
def api_end_shift(sid: int, request: Request):
    token = request.cookies.get('emat_session')
    user = verify_token(token) if token else None
    if not user:
        return JSONResponse({'detail': 'auth required'}, status_code=403)
    # fetch shift and authorize
    # lightweight: check driver id matches session
    allshifts = list_shifts_for_driver(user.get('driver_id')) if user.get('role') == 'driver' else []
    if user.get('role') == 'driver':
        if not any(s.id == sid for s in allshifts):
            return JSONResponse({'detail': 'forbidden'}, status_code=403)
    sh = record_shift_end(shift_id=sid)
    if not sh:
        return JSONResponse({'detail': 'shift not found'}, status_code=404)
    # award points for completing a shift (simple rule: 5 points)
    try:
        # find the driver and add points
        drv_id = sh.driver_id
        add_points(int(drv_id), 5)
    except Exception:
        pass
    return JSONResponse(content=_to_dict(sh))


@app.post('/api/drivers/{did}/bonuses')
def api_add_bonus(did: int, payload: Dict[str, Any], request: Request):
    token = request.cookies.get('emat_session')
    user = verify_token(token) if token else None
    if not user:
        return JSONResponse({'detail': 'auth required'}, status_code=403)
    if not (user.get('role') == 'admin' or (user.get('role') == 'driver' and int(user.get('driver_id')) == int(did))):
        return JSONResponse({'detail': 'forbidden'}, status_code=403)
    amount = float(payload.get('amount', 0)) if payload else 0
    notes = payload.get('notes','') if payload else ''
    if amount <= 0:
        return JSONResponse({'detail': 'amount must be > 0'}, status_code=400)
    bn = add_bonus(driver_id=did, amount=amount, notes=notes)
    return JSONResponse(content=_to_dict(bn))


@app.get('/api/drivers/{did}/bonuses')
def api_list_bonuses(did: int, request: Request):
    token = request.cookies.get('emat_session')
    user = verify_token(token) if token else None
    if not user:
        return JSONResponse({'detail': 'auth required'}, status_code=403)
    if not (user.get('role') == 'admin' or (user.get('role') == 'driver' and int(user.get('driver_id')) == int(did))):
        return JSONResponse({'detail': 'forbidden'}, status_code=403)
    items = list_bonuses_for_driver(driver_id=did)
    return JSONResponse(content=[_to_dict(b) for b in items])


@app.get('/api/drivers/{did}/points')
def api_get_points(did: int, request: Request):
    token = request.cookies.get('emat_session')
    user = verify_token(token) if token else None
    if not user:
        return JSONResponse({'detail': 'auth required'}, status_code=403)
    # only allow driver themselves or admin to view
    if not (user.get('role') == 'admin' or (user.get('role') == 'driver' and int(user.get('driver_id')) == int(did))):
        return JSONResponse({'detail': 'forbidden'}, status_code=403)
    pts = get_points(did)
    return JSONResponse({'ok': True, 'points': pts})


@app.post('/api/drivers/{did}/points')
def api_add_points(did: int, payload: Dict[str, Any], request: Request):
    # admin-only: add arbitrary points to a driver
    if not _is_admin_request(request):
        return JSONResponse({'detail': 'admin required'}, status_code=403)
    amt = int(payload.get('amount') or 0) if payload else 0
    if amt == 0:
        return JSONResponse({'detail': 'amount required'}, status_code=400)
    newbal = add_points(did, amt)
    if newbal is None:
        return JSONResponse({'detail': 'driver not found'}, status_code=404)
    return JSONResponse({'ok': True, 'points': newbal})


# ---------------- Rewards / Admin configuration ----------------
def _is_admin_request(request: Request) -> bool:
    token = request.cookies.get('emat_session')
    user = verify_token(token) if token else None
    return bool(user and user.get('role') == 'admin')


@app.get('/api/rewards/actions')
def api_list_actions(request: Request):
    # admin-only listing of configured action->points rules
    if not _is_admin_request(request):
        return JSONResponse({'detail': 'admin required'}, status_code=403)
    items = list_actions()
    return JSONResponse(content=[_to_dict(a) for a in items])


@app.post('/api/rewards/actions')
def api_create_action(payload: Dict[str, Any], request: Request):
    if not _is_admin_request(request):
        return JSONResponse({'detail': 'admin required'}, status_code=403)
    action = (payload.get('action') or '').strip()
    points = int(payload.get('points') or 0)
    if not action or points <= 0:
        return JSONResponse({'detail': 'action and positive points required'}, status_code=400)
    a = create_action(action=action, points=points)
    return JSONResponse(content=_to_dict(a))


@app.get('/api/rewards')
def api_list_rewards():
    items = list_rewards()
    return JSONResponse(content=[_to_dict(r) for r in items])


@app.post('/api/rewards')
def api_create_reward(payload: Dict[str, Any], request: Request):
    if not _is_admin_request(request):
        return JSONResponse({'detail': 'admin required'}, status_code=403)
    name = (payload.get('name') or '').strip()
    cost = int(payload.get('cost') or 0)
    desc = payload.get('description') or ''
    if not name or cost <= 0:
        return JSONResponse({'detail': 'name and positive cost required'}, status_code=400)
    r = create_reward(name=name, cost=cost, description=desc)
    return JSONResponse(content=_to_dict(r))


# Driver redeem endpoint
@app.post('/api/drivers/{did}/redeem')
def api_driver_redeem(did: int, payload: Dict[str, Any], request: Request):
    # only the driver themselves or admin may redeem for this driver
    token = request.cookies.get('emat_session')
    user = verify_token(token) if token else None
    if not user:
        return JSONResponse({'detail': 'auth required'}, status_code=403)
    if not (user.get('role') == 'admin' or (user.get('role') == 'driver' and int(user.get('driver_id')) == int(did))):
        return JSONResponse({'detail': 'forbidden'}, status_code=403)
    reward_id = int(payload.get('reward_id') or 0) if payload else 0
    if not reward_id:
        return JSONResponse({'detail': 'reward_id required'}, status_code=400)
    reward = get_reward(reward_id)
    if not reward:
        return JSONResponse({'detail': 'reward not found'}, status_code=404)
    # check points
    current = get_points(did)
    if current is None:
        return JSONResponse({'detail': 'driver not found'}, status_code=404)
    if current < int(reward.cost):
        return JSONResponse({'detail': 'insufficient points', 'points': current}, status_code=400)
    # deduct points and create a bonus/redemption record
    newbal = deduct_points(did, int(reward.cost))
    if newbal is None:
        return JSONResponse({'detail': 'failed to deduct points'}, status_code=500)
    # record a bonus-style redemption note
    note = f"redeemed: {reward.name} (cost {reward.cost} pts)"
    bn = add_bonus(driver_id=did, amount=0.0, notes=note)
    return JSONResponse({'ok': True, 'reward': _to_dict(reward), 'points_remaining': newbal, 'redemption': _to_dict(bn)})


@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    path = request.url.path
    method = request.method.upper()
    # allow auth and static and ui paths
    if path.startswith("/api/auth") or path.startswith("/assets") or path.startswith("/ui") or path.startswith("/map") or path.startswith("/docs") or path.startswith("/openapi.json"):
        return await call_next(request)

    # only enforce for /api/terminals subpaths; other APIs remain public
    if not path.startswith("/api/terminals"):
        # Server-side: if a driver session is attempting to access the main
        # dashboard pages, redirect them to the Driver Portal. This is a
        # safety-net for clients without JS or with stale caches.
        try:
            dashboard_paths = ('/', '/index.html', '/trucks', '/trailers', '/terminals')
            token = request.cookies.get('emat_session')
            user = verify_token(token) if token else None
            if user and user.get('role') == 'driver' and path in dashboard_paths:
                from fastapi.responses import RedirectResponse
                return RedirectResponse(url='/drivers/portal.html')
        except Exception:
            pass
        return await call_next(request)

    token = request.cookies.get("emat_session")
    user = verify_token(token) if token else None

    def is_admin():
        return bool(user and user.get("role") == "admin")

    # POST /api/terminals -> create terminal -> admin only
    if path == "/api/terminals" and method == "POST":
        if not is_admin():
            return JSONResponse({"detail": "admin required"}, status_code=403)
        return await call_next(request)

    # DELETE /api/terminals/{tid} -> admin only
    m = re.match(r"^/api/terminals/(\d+)$", path)
    if m and method == "DELETE":
        if not is_admin():
            return JSONResponse({"detail": "admin required"}, status_code=403)
        return await call_next(request)

    # POST/DELETE /api/terminals/{tid}/(staff|trucks|trailers)
    m2 = re.match(r"^/api/terminals/(\d+)/(staff|trucks|trailers)$", path)
    if m2 and method in ("POST", "DELETE"):
        tid = int(m2.group(1))
        # admin allowed
        if is_admin():
            return await call_next(request)
        # terminal users allowed only for their own terminal
        if user and user.get("role") == "terminal":
            # look up the terminal id's location
            from terminals_state import get as get_terminal
            term = get_terminal(tid)
            if term and term.location:
                # allow if the user's terminal string appears in the stored location (case-insensitive)
                try:
                    if user.get("terminal", "").lower() in term.location.lower():
                        return await call_next(request)
                except Exception:
                    pass
                return await call_next(request)
        return JSONResponse({"detail": "forbidden"}, status_code=403)

    return await call_next(request)


BASE_DIR = Path(__file__).parent
UI_PATH = BASE_DIR / "ui"
DATA_FILE = UI_PATH / "assets" / "vehicles.json"

# --------- Models ---------
VehicleType = Literal["truck", "trailer"]

# allow locations for all terminals we support
VehicleLocation = Literal["Dallas", "Austin", "Houston", "Jacksonville", "Miami", "Tampa", "Atlanta", "Savannah", "Angleton"]

class VehicleIn(BaseModel):
    type: VehicleType
    location: VehicleLocation
    name: str = Field(..., min_length=2, max_length=60)
    plate: str = Field(..., min_length=2, max_length=30)
    notes: str = ""
    vin_number: Optional[str] = ""
    gps_number: Optional[str] = ""   # <- NEW (optional)
    in_service: Optional[bool] = True
    terminal_id: Optional[int] = None

class Vehicle(VehicleIn):
    id: int

# --------- Data helpers ---------
def read_vehicles() -> List[Dict[str, Any]]:
    if not DATA_FILE.exists():
        return []
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def write_vehicles(items: List[Dict[str, Any]]) -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(items, f, indent=2)

# --------- API: Vehicles ---------
@app.get("/api/vehicles")
def api_vehicles(request: Request):
    items = read_vehicles()
    token = request.cookies.get('emat_session')
    user = verify_token(token) if token else None
    # if terminal user, restrict to vehicles assigned to their terminal
    if user and user.get('role') == 'terminal':
        try:
            term_name = (user.get('terminal') or '').lower()
            from terminals_state import list_all
            terms = list_all()
            allowed_ids = set()
            for t in terms:
                if (t.location and term_name and term_name in t.location.lower()) or (t.name and term_name and term_name in t.name.lower()):
                    allowed_ids.add(t.id)
            filtered = []
            for v in items:
                # prefer explicit terminal_id link
                if v.get('terminal_id') and int(v.get('terminal_id')) in allowed_ids:
                    filtered.append(v)
                    continue
                # fallback to location match
                if term_name and v.get('location') and term_name in v.get('location', '').lower():
                    filtered.append(v)
                    continue
            return JSONResponse(content=filtered)
        except Exception:
            return JSONResponse(content=[])
    return JSONResponse(content=items)

@app.post("/api/vehicles", status_code=201)
def api_add_vehicle(v: VehicleIn, request: Request):
    items = read_vehicles()
    next_id = (max([it["id"] for it in items]) + 1) if items else 1
    new_item = {"id": next_id, **v.model_dump()}
    items.append(new_item)
    write_vehicles(items)
    # attempt to append this vehicle's name to a matching terminal (server-side)
    try:
        from terminals_state import list_all, append_items, get
        # If the request is from a terminal user, force assignment to their terminal
        token = request.cookies.get('emat_session')
        user = verify_token(token) if token else None
        matched = None
        # prefer explicit terminal_id provided in payload
        tid = getattr(v, 'terminal_id', None)
        if user and user.get('role') == 'terminal':
            # override and pick the terminal that matches the user's terminal name
            term_name = (user.get('terminal') or '').lower()
            terms = list_all()
            for t in terms:
                if (t.location and term_name and term_name in t.location.lower()) or (t.name and term_name and term_name in t.name.lower()):
                    matched = t
                    break
            if matched:
                new_item['terminal_id'] = matched.id
                # ensure location is set from terminal
                if matched.location:
                    new_item['location'] = matched.location
        else:
            # admin or anonymous: if a terminal_id was explicitly provided, use it (exact match)
            if tid:
                try:
                    t = get(int(tid))
                    if t:
                        matched = t
                except Exception:
                    matched = None
            if not matched:
                loc = (new_item.get('location') or '').lower()
                terms = list_all()
                for t in terms:
                    if (t.location and loc and loc in t.location.lower()) or (t.name and loc and loc in t.name.lower()):
                        matched = t
                        break
        if matched:
            key = 'trucks' if new_item.get('type') == 'truck' else 'trailers'
            append_items(matched.id, key, [new_item.get('name')])
    except Exception:
        # non-fatal: continue
        pass
    return JSONResponse(content=new_item)


@app.get('/api/vehicles/export')
def api_export_vehicles(request: Request, type: Optional[str] = None):
    # produce CSV of vehicles, optional filter by type (truck/trailer)
    items = read_vehicles()
    if type and type in ('truck', 'trailer'):
        items = [it for it in items if it.get('type') == type]
    import io, csv
    out = io.StringIO()
    writer = csv.writer(out)
    header = ['id', 'type', 'name', 'plate', 'vin_number', 'gps_number', 'location', 'terminal_id', 'notes', 'in_service']
    writer.writerow(header)
    for it in items:
        row = [it.get('id'), it.get('type'), it.get('name'), it.get('plate'), it.get('vin_number',''), it.get('gps_number',''), it.get('location',''), it.get('terminal_id',''), it.get('notes',''), it.get('in_service', True)]
        writer.writerow(row)
    csvtxt = out.getvalue()
    from fastapi.responses import PlainTextResponse
    resp = PlainTextResponse(csvtxt, media_type='text/csv')
    resp.headers['Content-Disposition'] = 'attachment; filename="vehicles.csv"'
    return resp




@app.get("/api/vehicles/{vid}")
def api_get_vehicle(vid: int):
    items = read_vehicles()
    for it in items:
        if int(it.get('id')) == int(vid):
            return JSONResponse(content=it)
    return JSONResponse({'detail': 'vehicle not found'}, status_code=404)


@app.patch("/api/vehicles/{vid}")
def api_patch_vehicle(vid: int, payload: Dict[str, Any], request: Request):
    items = read_vehicles()
    found = False
    for i, it in enumerate(items):
        if int(it.get('id')) == int(vid):
            # update allowed fields
            for k in ('name', 'plate', 'notes', 'gps_number', 'vin_number', 'location', 'terminal_id', 'in_service'):
                if k in payload:
                    it[k] = payload.get(k)
            items[i] = it
            found = True
            break
    if not found:
        return JSONResponse({'detail': 'vehicle not found'}, status_code=404)
    write_vehicles(items)
    return JSONResponse(content=it)
 


@app.post("/api/vehicles/{vid}/assign")
def api_assign_vehicle(vid: int, payload: Dict[str, Any], request: Request):
    # admin-only
    token = request.cookies.get('emat_session')
    user = verify_token(token) if token else None
    if not user or user.get('role') != 'admin':
        return JSONResponse({'detail': 'admin required'}, status_code=403)
    items = read_vehicles()
    for i, it in enumerate(items):
        if it.get('id') == vid:
            # find terminal to assign
            term_id = payload.get('terminal_id')
            try:
                from terminals_state import get as get_terminal, append_items
                term = get_terminal(int(term_id)) if term_id else None
            except Exception:
                term = None
            # enforce the rule: set terminal_id to 1111 for created assignments
            it['terminal_id'] = 1111
            # if we found a terminal, update vehicle location to the terminal's location and append the vehicle name to that terminal
            if term:
                it['location'] = term.location or it.get('location')
                try:
                    key = 'trucks' if it.get('type') == 'truck' else 'trailers'
                    append_items(term.id, key, [it.get('name')])
                except Exception:
                    pass
            items[i] = it
            write_vehicles(items)
            return JSONResponse(content=it)
    return JSONResponse({'detail': 'vehicle not found'}, status_code=404)

# --------- Live positions (simulated GPS) ---------
CITY_COORDS = {
    "Savannah": (32.0809, -81.0912),
    "Tampa":    (27.9506, -82.4572),
    "Angleton": (29.1694, -95.4319),
}

_positions: Dict[int, Dict[str, Any]] = {}
# map WebSocket -> allowed terminal ids (None => admin/all)
_ws_clients: Dict[WebSocket, Optional[set[int]]] = {}
_sim_task: Optional[asyncio.Task] = None  # Python 3.9-friendly

def _seed_positions():
    vehicles = read_vehicles()
    if not vehicles:
        return
    for v in vehicles:
        lat0, lon0 = CITY_COORDS.get(v["location"], CITY_COORDS["Tampa"])
        lat = lat0 + random.uniform(-0.02, 0.02)
        lon = lon0 + random.uniform(-0.02, 0.02)
        _positions[v["id"]] = {
            "vehicle_id": v["id"],
            "type": v["type"],
            "name": v["name"],
            "plate": v["plate"],
            "gps_number": v.get("gps_number") or "",
            "location": v["location"],
            "lat": lat,
            "lon": lon,
            "speed": random.uniform(0, 55),
            "heading": random.uniform(0, 360),
            "source": "sim",
        }

# ELD endpoints moved to backend. Include the router here so the app entrypoint remains the same.
from backend.eld import router as eld_router
app.include_router(eld_router)

def _step_position(p: Dict[str, Any]) -> None:
    meters = random.uniform(10, 40)
    dlat = (meters / 111_320) * math.cos(math.radians(p["heading"]))
    dlon = (meters / 111_320) * math.sin(math.radians(p["heading"]))
    p["lat"] += dlat
    p["lon"] += dlon
    p["heading"] = (p["heading"] + random.uniform(-10, 10)) % 360
    p["speed"] = max(0, min(65, p["speed"] + random.uniform(-3, 3)))
    # derive a simple status from speed for richer UI: idle, slow, moving
    sp = p.get("speed", 0)
    if sp < 5:
        p["status"] = "idle"
    elif sp < 25:
        p["status"] = "slow"
    else:
        p["status"] = "moving"

async def _broadcast_positions():
    if not _ws_clients:
        return
    # load vehicles once to map vehicle_id -> terminal_id (if any)
    vehicles = {v['id']: v for v in read_vehicles()}
    dead = []
    for ws, allowed_ids in list(_ws_clients.items()):
        try:
            if allowed_ids is None:
                data = list(_positions.values())
            else:
                # filter positions whose vehicle belongs to allowed terminal ids
                filtered = []
                for p in _positions.values():
                    vid = p.get('vehicle_id')
                    v = vehicles.get(vid) if vid is not None else None
                    tid = v.get('terminal_id') if v and v.get('terminal_id') else None
                    if tid and int(tid) in allowed_ids:
                        filtered.append(p)
                        continue
                    # fallback: match by location string
                    if v and v.get('location') and any(tid_item for tid_item in allowed_ids if False):
                        # no-op; keep for clarity
                        pass
                data = filtered
            await ws.send_json({"type": "positions", "data": data})
        except Exception:
            dead.append(ws)
    for ws in dead:
        with contextlib.suppress(KeyError):
            del _ws_clients[ws]

async def _sim_loop():
    try:
        while True:
            for p in _positions.values():
                _step_position(p)
            await _broadcast_positions()
            await asyncio.sleep(3)
    except asyncio.CancelledError:
        # Expected during shutdown; exit quietly
        return
    except Exception:
        # Log unexpected exceptions and exit the loop to avoid destabilizing shutdown
        import traceback
        traceback.print_exc()
        return

@app.get("/api/positions")
def api_positions(request: Request):
    items = list(_positions.values())
    token = request.cookies.get('emat_session')
    user = verify_token(token) if token else None
    if user and user.get('role') == 'terminal':
        try:
            term_name = (user.get('terminal') or '').lower()
            from terminals_state import list_all
            terms = list_all()
            allowed_ids = set()
            for t in terms:
                if (t.location and term_name and term_name in t.location.lower()) or (t.name and term_name and term_name in t.name.lower()):
                    allowed_ids.add(t.id)
            # map vehicles
            vehicles = {v['id']: v for v in read_vehicles()}
            filtered = []
            for p in items:
                v = vehicles.get(p.get('vehicle_id'))
                if v and v.get('terminal_id') and int(v.get('terminal_id')) in allowed_ids:
                    filtered.append(p)
                elif v and v.get('location') and term_name and term_name in v.get('location','').lower():
                    filtered.append(p)
            return JSONResponse(content=filtered)
        except Exception:
            return JSONResponse(content=[])
    return JSONResponse(content=items)

@app.websocket("/ws/positions")
async def ws_positions(ws: WebSocket):
    # accept connection then determine allowed terminals from cookie
    await ws.accept()
    # extract token from cookie header
    token = None
    try:
        token = ws.cookies.get('emat_session') if hasattr(ws, 'cookies') else None
    except Exception:
        token = None
    user = verify_token(token) if token else None
    allowed_ids = None
    if user and user.get('role') == 'terminal':
        term_name = (user.get('terminal') or '').lower()
        try:
            from terminals_state import list_all
            terms = list_all()
            allowed_ids = set(t.id for t in terms if ((t.location and term_name and term_name in t.location.lower()) or (t.name and term_name and term_name in t.name.lower())))
        except Exception:
            allowed_ids = set()
    # store client with allowed ids (None == admin/all)
    _ws_clients[ws] = None if (not user or user.get('role') == 'admin') else allowed_ids
    # send initial filtered payload
    try:
        vehicles = {v['id']: v for v in read_vehicles()}
        if _ws_clients[ws] is None:
            await ws.send_json({"type": "positions", "data": list(_positions.values())})
        else:
            filtered = []
            for p in _positions.values():
                v = vehicles.get(p.get('vehicle_id'))
                if v and v.get('terminal_id') and int(v.get('terminal_id')) in _ws_clients[ws]:
                    filtered.append(p)
                elif v and v.get('location') and any(True for _ in []):
                    pass
            await ws.send_json({"type": "positions", "data": filtered})
    except Exception:
        pass
    try:
        while True:
            await asyncio.sleep(60)
    except WebSocketDisconnect:
        with contextlib.suppress(KeyError):
            del _ws_clients[ws]

@app.on_event("startup")
async def _startup():
    _seed_positions()
    global _sim_task
    _sim_task = asyncio.create_task(_sim_loop())

@app.on_event("shutdown")
async def _shutdown():
    global _sim_task
    if _sim_task:
        _sim_task.cancel()
        try:
            await _sim_task
        except asyncio.CancelledError:
            # Task was cancelled — this is expected, swallow it.
            pass
        except Exception:
            # Unexpected error while awaiting shutdown; log and continue
            import traceback
            traceback.print_exc()
        finally:
            _sim_task = None


@app.get("/health")
def api_health(request: Request):
    """Basic health check. Returns ok:false when we cannot read persisted vehicles."""
    try:
        items = read_vehicles()
        return JSONResponse({"ok": True, "vehicles_count": len(items)})
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@app.get("/healthz")
def api_healthz():
    """Simple liveness probe used by platforms."""
    return JSONResponse({"ok": True})


@app.get("/health/env")
def api_health_env():
    """Return which required environment variables are missing.
    Required always: SECRET_KEY, ENV
    If ENV == 'production' then DATABASE_URL is also required (Postgres or a production DB URL)
    """
    required = ["SECRET_KEY", "ENV"]
    if os.environ.get('ENV', '').lower() == 'production':
        required.append('DATABASE_URL')
    missing = [k for k in required if not os.environ.get(k)]
    return JSONResponse({"ok": True, "missing_env": missing})


@app.get('/api/stats/summary')
def api_stats_summary(days: int = 30):
    """Return synthetic time-series for the dashboard:

    - avg_delivery_time: average delivery time in minutes per day
    - mileage: total miles driven per day
    - fuel: liters consumed per day

    The generator uses existing vehicle counts and simple randomness to produce
    plausible looking series for charts and demos.
    """
    try:
        items = read_vehicles()
    except Exception:
        items = []

    import datetime, random

    # base factors derived from fleet size
    trucks = len([v for v in items if v.get('type') == 'truck'])
    trailers = len([v for v in items if v.get('type') == 'trailer'])
    fleet = max(1, trucks + trailers)

    today = datetime.date.today()
    days = max(1, int(days))
    labels = []
    mileage = []
    fuel = []
    avg_delivery_time = []

    # simple baseline per-vehicle per-day mileage and fuel
    base_miles_per_truck = 180
    base_liters_per_mile = 0.4  # crude conversion (liters per mile)

    for i in range(days - 1, -1, -1):
        d = today - datetime.timedelta(days=i)
        labels.append(d.isoformat())
        # seasonal / weekday effect
        weekday = d.weekday()
        weekday_factor = 1.0 if weekday < 5 else 0.7
        noise = random.uniform(0.85, 1.15)

        day_mileage = int(trucks * base_miles_per_truck * weekday_factor * noise)
        day_fuel = round(day_mileage * base_liters_per_mile + random.uniform(-50, 50), 1)
        day_avg_delivery = round(45 + (random.uniform(-12, 18) * (1.0 / max(1, trucks))), 1)

        mileage.append(day_mileage)
        fuel.append(max(0.0, day_fuel))
        avg_delivery_time.append(max(5.0, day_avg_delivery))

    return JSONResponse({
        'ok': True,
        'labels': labels,
        'series': {
            'mileage': mileage,
            'fuel': fuel,
            'avg_delivery_time': avg_delivery_time,
        }
    })


@app.get("/ready")
def api_ready(request: Request):
    """Readiness probe: ensure data directory is writable (attempts to touch the vehicles file)."""
    try:
        DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
        # touch the file safely
        if not DATA_FILE.exists():
            DATA_FILE.write_text('[]', encoding='utf-8')
        else:
            # try opening for append then close
            with open(DATA_FILE, 'a', encoding='utf-8'):
                pass
        return JSONResponse({"ok": True})
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)

# --------- Static UI (mount after dynamic routes so websocket endpoints work) ---------
app.mount("/assets", StaticFiles(directory=str(UI_PATH / "assets")), name="assets")
app.mount("/trucks", StaticFiles(directory=str(UI_PATH / "trucks"), html=True), name="trucks")
app.mount("/trailers", StaticFiles(directory=str(UI_PATH / "trailers"), html=True), name="trailers")
app.mount("/map", StaticFiles(directory=str(UI_PATH / "map"), html=True), name="map")
app.mount("/", StaticFiles(directory=str(UI_PATH), html=True), name="root")

# Terminals feature is provided by separate routers in terminals_api.py and terminals_routes.py
# Those routers are included near the top of this file; keep this file focused on vehicles and static UI.
