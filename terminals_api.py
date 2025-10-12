from typing import List, Optional
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from terminals_state import Terminal, TerminalCreate, list_all, create, get, replace

router = APIRouter(prefix="/api/terminals", tags=["terminals"])

@router.get("", response_model=List[Terminal])
def api_list(request: Request):
    # if terminal user, only return their terminal
    from auth import verify_token
    token = request.cookies.get('emat_session')
    user = verify_token(token) if token else None
    if user and user.get('role') == 'terminal':
        term_name = (user.get('terminal') or '').lower()
        for t in list_all():
            if (t.location and term_name and term_name in t.location.lower()) or (t.name and term_name and term_name in t.name.lower()):
                return [t]
        return []
    return list_all()

@router.post("", response_model=Terminal, status_code=201)
def api_create(payload: TerminalCreate):
    return create(payload.name, payload.location)

@router.get("/{tid}", response_model=Terminal)
def api_get(request: Request, tid: int):
    from auth import verify_token
    token = request.cookies.get('emat_session')
    user = verify_token(token) if token else None
    t = get(tid)
    if not t:
        raise HTTPException(404, "Terminal not found")
    if user and user.get('role') == 'terminal':
        term_name = (user.get('terminal') or '').lower()
        if not ((t.location and term_name and term_name in t.location.lower()) or (t.name and term_name and term_name in t.name.lower())):
            raise HTTPException(403, "forbidden")
    return t

class AssignPayload(BaseModel):
    name: Optional[str] = None
    location: Optional[str] = None
    staff: Optional[list[str]] = None
    trucks: Optional[list[str]] = None
    trailers: Optional[list[str]] = None

@router.patch("/{tid}", response_model=Terminal)
def api_patch(tid: int, payload: AssignPayload):
    t = get(tid)
    if not t:
        raise HTTPException(404, "Terminal not found")
    data = t.model_dump()
    for key in ("name", "location", "staff", "trucks", "trailers"):
        val = getattr(payload, key)
        if val is not None:
            data[key] = val
    t = Terminal(**data)
    replace(t)
    return t


@router.delete("/{tid}", status_code=204)
def api_delete(tid: int):
    from terminals_state import delete
    ok = delete(tid)
    if not ok:
        raise HTTPException(404, "Terminal not found")
    return None


# append endpoints (add items to lists instead of replacing)
class ItemsPayload(BaseModel):
    items: list[str]


@router.post("/{tid}/staff", response_model=Terminal)
def api_add_staff(tid: int, payload: ItemsPayload):
    from terminals_state import append_items
    t = append_items(tid, 'staff', payload.items)
    if not t:
        raise HTTPException(404, "Terminal not found")
    return t


@router.post("/{tid}/trucks", response_model=Terminal)
def api_add_trucks(tid: int, payload: ItemsPayload):
    from terminals_state import append_items
    t = append_items(tid, 'trucks', payload.items)
    if not t:
        raise HTTPException(404, "Terminal not found")
    return t


@router.post("/{tid}/trailers", response_model=Terminal)
def api_add_trailers(tid: int, payload: ItemsPayload):
    from terminals_state import append_items
    t = append_items(tid, 'trailers', payload.items)
    if not t:
        raise HTTPException(404, "Terminal not found")
    return t


@router.delete("/{tid}/staff", response_model=Terminal)
def api_remove_staff(tid: int, name: str):
    from terminals_state import remove_item
    t = remove_item(tid, 'staff', name)
    if not t:
        raise HTTPException(404, "Terminal or staff item not found")
    return t


@router.delete("/{tid}/trucks", response_model=Terminal)
def api_remove_trucks(tid: int, name: str):
    from terminals_state import remove_item
    t = remove_item(tid, 'trucks', name)
    if not t:
        raise HTTPException(404, "Terminal or truck not found")
    return t


@router.delete("/{tid}/trailers", response_model=Terminal)
def api_remove_trailers(tid: int, name: str):
    from terminals_state import remove_item
    t = remove_item(tid, 'trailers', name)
    if not t:
        raise HTTPException(404, "Terminal or trailer not found")
    return t
