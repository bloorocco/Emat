from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field
from pathlib import Path
import json

DATA_FILE = Path(__file__).parent / "data" / "terminals.json"


class TerminalCreate(BaseModel):
    name: str = Field(..., min_length=2)
    location: str = Field(..., min_length=2)


class Terminal(TerminalCreate):
    id: int
    staff: List[str] = []
    trucks: List[str] = []
    trailers: List[str] = []


_TERMINALS: Dict[int, Terminal] = {}
_NEXT_TID: int = 1


def _load() -> None:
    global _TERMINALS, _NEXT_TID
    if not DATA_FILE.exists():
        return
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            items = json.load(f)
        max_id = 0
        for it in items:
            t = Terminal(**it)
            _TERMINALS[t.id] = t
            if t.id > max_id:
                max_id = t.id
        _NEXT_TID = max_id + 1
    except Exception:
        # corrupted file? start fresh
        _TERMINALS = {}
        _NEXT_TID = 1


def _save() -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    items: List[Dict[str, Any]] = [t.model_dump() for t in _TERMINALS.values()]
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(items, f, indent=2)


def next_tid() -> int:
    global _NEXT_TID
    t = _NEXT_TID
    _NEXT_TID += 1
    return t


def list_all() -> List[Terminal]:
    return list(_TERMINALS.values())


def create(name: str, location: str) -> Terminal:
    tid = next_tid()
    t = Terminal(id=tid, name=name, location=location, staff=[], trucks=[], trailers=[])
    _TERMINALS[tid] = t
    _save()
    return t


def get(tid: int) -> Optional[Terminal]:
    return _TERMINALS.get(tid)


def replace(t: Terminal) -> None:
    _TERMINALS[t.id] = t
    _save()


def append_items(tid: int, key: str, items: list[str]) -> Optional[Terminal]:
    """Append items to a list field (staff/trucks/trailers) and save. Returns updated Terminal or None if not found."""
    t = _TERMINALS.get(tid)
    if not t:
        return None
    current = getattr(t, key, []) or []
    # append while avoiding exact duplicates
    for it in items:
        v = it.strip()
        if not v:
            continue
        if v not in current:
            current.append(v)
    data = t.model_dump()
    data[key] = current
    nt = Terminal(**data)
    _TERMINALS[tid] = nt
    _save()
    return nt


def remove_item(tid: int, key: str, item: str) -> Optional[Terminal]:
    """Remove a single item from a list field (staff/trucks/trailers) and save. Returns updated Terminal or None if not found."""
    t = _TERMINALS.get(tid)
    if not t:
        return None
    current = getattr(t, key, []) or []
    # remove all exact matches
    new_list = [v for v in current if v != item]
    data = t.model_dump()
    data[key] = new_list
    nt = Terminal(**data)
    _TERMINALS[tid] = nt
    _save()
    return nt


# load existing terminals at import
_load()

def delete(tid: int) -> bool:
    """Remove a terminal by id. Returns True if removed, False if not found."""
    if tid in _TERMINALS:
        del _TERMINALS[tid]
        _save()
        return True
    return False
