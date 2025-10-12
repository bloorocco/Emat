# EMAT — Equipment, Maintenance & Asset Tracker (MVP)

- Asset registry with QR labels
- Preventive maintenance plans (time/meter)
- Work orders: open/complete, logs
- Inventory: parts & vendors (basic)
- Scheduler: nightly PM generation, hourly alerts (overdue PMs, low stock)
- Minimal web UI

## Quick start
```bash
python -m venv .venv && source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app:app --reload --host 0.0.0.0 --port 8788
```
Open http://localhost:8788

## Notes
- SQLite by default; change `DATABASE_URL` for Postgres.
- Uploads/attachments not included in MVP (stubs ready).
- Barcode & QR supported for asset labels via `/api/labels/asset/{id}.png`.
