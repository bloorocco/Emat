from fastapi import APIRouter, Form
from fastapi.responses import FileResponse, RedirectResponse, HTMLResponse
from pathlib import Path
from terminals_state import create
from fastapi import Request
from auth import verify_token

router = APIRouter()
BASE = Path(__file__).resolve().parent

@router.get("/terminals")
def terminals_page():
    return FileResponse(BASE / "ui" / "terminals.html")


@router.get("/login")
def login_page():
    return FileResponse(BASE / "ui" / "login.html")

@router.get("/terminals/{tid:int}")
def terminal_detail_page(tid: int):
    return FileResponse(BASE / "ui" / "terminal_detail.html")


def _serve_with_prefill(path: Path, request: Request):
    # if requester is a terminal user, inject a small script to prefill the page
    token = request.cookies.get('emat_session')
    user = verify_token(token) if token else None
    if user and user.get('role') == 'terminal':
        # attempt to match terminal id by listing terminals
        try:
            from terminals_state import list_all
            tlist = list_all()
            term_name = (user.get('terminal') or '').lower()
            match = next((t for t in tlist if (t.location and term_name in t.location.lower()) or (t.name and term_name in t.name.lower())), None)
            tid = match.id if match else ''
        except Exception:
            tid = ''
        # read file and inject a JSON-safe script right before closing </head'
        txt = path.read_text(encoding='utf-8')
        import json, logging
        pre = {'role':'terminal', 'terminal': user.get('terminal'), 'terminal_id': tid}
        script = "\n<script>window.__EMAT_PREFILL = %s;</script>\n" % json.dumps(pre)
        if '</head>' in txt:
            txt = txt.replace('</head>', script + '</head>')
        # structured logging: record injection at INFO level
        try:
            import logging
            logger = logging.getLogger(__name__)
            logger.info('Injected __EMAT_PREFILL for terminal=%s id=%s', user.get('terminal'), tid)
        except Exception:
            pass
        return HTMLResponse(content=txt, media_type='text/html')
    return FileResponse(path)


@router.get("/admin/assign")
def admin_assign_page():
    return FileResponse(BASE / "ui" / "admin" / "assign.html")


@router.get('/trucks')
def trucks_page(request: Request):
    p = BASE / 'ui' / 'trucks' / 'index.html'
    out = _serve_with_prefill(p, request)
    return out


@router.get('/trailers')
def trailers_page(request: Request):
    p = BASE / 'ui' / 'trailers' / 'index.html'
    out = _serve_with_prefill(p, request)
    return out

@router.post("/terminals/create")
def terminals_create(name: str = Form(...), location: str = Form(...)):
    name = (name or "").strip()
    location = (location or "").strip()
    if len(name) < 2 or len(location) < 2:
        # bounce back with a friendly error message
        from urllib.parse import urlencode
        q = urlencode({"error":"Name and Location must be at least 2 characters."})
        return RedirectResponse(url=f"/terminals?{q}", status_code=303)
    t = create(name, location)
    return RedirectResponse(url=f"/terminals/{t.id}", status_code=303)
