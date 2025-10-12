# =========================
# EMAT — Asset & Maintenance Tracker
# Clean rebuilt version with frontend flare
# =========================

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path

# ------------------------------------------------------------
# Basic setup
# ------------------------------------------------------------
app = FastAPI(title="EMAT — Asset & Maintenance Tracker")

# Determine folder paths
BASE_DIR = Path(__file__).parent
UI_DIR = BASE_DIR / "ui"
ASSETS_DIR = UI_DIR / "assets"

# Mount static assets (CSS / JS)
app.mount("/assets", StaticFiles(directory=ASSETS_DIR), name="assets")

# ------------------------------------------------------------
# UI Route
# ------------------------------------------------------------
@app.get("/", response_class=FileResponse)
def serve_index():
    """Serve the main EMAT dashboard UI."""
    index_path = UI_DIR / "index.html"
    return FileResponse(index_path)

# ------------------------------------------------------------
# API stubs — ready for DB hookup later
# ------------------------------------------------------------
@app.get("/api/reports/pm-summary")
def pm_summary():
    """Dashboard metrics stub."""
    return {"assets": 0, "open_wos": 0, "overdue_wos": 0, "low_stock_parts": 0}


@app.get("/api/alerts")
def alerts():
    """Alert feed stub."""
    return [
        {"id": 1, "kind": "INFO", "message": "Welcome to EMAT!", "created_at": "2025-10-08T00:00:00Z"},
        {"id": 2, "kind": "SYSTEM", "message": "Scheduler running.", "created_at": "2025-10-08T00:00:00Z"}
    ]


@app.get("/api/assets")
def list_assets(q: str | None = Query(default=None)):
    """Asset list stub."""
    assets = [
        {"id": 1, "tag": "ASSET-001", "name": "Generator", "status": "active"},
        {"id": 2, "tag": "ASSET-002", "name": "Compressor", "status": "active"}
    ]
    if q:
        q = q.lower()
        assets = [a for a in assets if q in a["name"].lower() or q in a["tag"].lower()]
    return assets


# ------------------------------------------------------------
# Health check
# ------------------------------------------------------------
@app.get("/health")
def health():
    return {"status": "ok"}

# ------------------------------------------------------------
# Run info (only shows when executed directly)
# ------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="127.0.0.1", port=8099, reload=True)

