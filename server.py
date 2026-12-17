"""Azulendar Lite — Open-source public-safety watch & shift roster core (Apache 2.0)."""

from __future__ import annotations

import csv
import io
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import db

WEB_DIR = Path(__file__).resolve().parent / "web"

WatchType = Literal["1st Watch", "2nd Watch", "3rd Watch"]
ShiftStatusType = Literal["Scheduled", "On Duty", "Covered", "Off"]
TradeDecisionType = Literal["Approved", "Denied", "Pending"]


def _sanitize_csv_cell(value: object) -> str:
    """Neutralize spreadsheet formula injection characters in CSV exports."""
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{text}"
    return text


class ShiftCreate(BaseModel):
    officer_name: str = Field(..., min_length=2, max_length=120)
    badge_number: str = Field(..., min_length=2, max_length=40)
    rank: str = Field(default="Officer", min_length=2, max_length=60)
    division: str = Field(..., min_length=2, max_length=80)
    watch: WatchType
    shift_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    start_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    end_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    beat: str = Field(default="", max_length=40)
    status: ShiftStatusType = "Scheduled"
    notes: str = Field(default="", max_length=300)


class ShiftUpdate(BaseModel):
    officer_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    badge_number: Optional[str] = Field(default=None, min_length=2, max_length=40)
    rank: Optional[str] = Field(default=None, min_length=2, max_length=60)
    division: Optional[str] = Field(default=None, min_length=2, max_length=80)
    watch: Optional[WatchType] = None
    shift_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    start_time: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    end_time: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    beat: Optional[str] = Field(default=None, max_length=40)
    status: Optional[ShiftStatusType] = None
    notes: Optional[str] = Field(default=None, max_length=300)


class TradeCreate(BaseModel):
    shift_id: int = Field(..., ge=1)
    requesting_officer: str = Field(..., min_length=2, max_length=120)
    covering_officer: str = Field(..., min_length=2, max_length=120)
    reason: str = Field(default="", max_length=300)


class TradeReview(BaseModel):
    status: TradeDecisionType
    reviewed_by: str = Field(default="Watch Commander", min_length=2, max_length=120)


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init_db()
    yield


app = FastAPI(
    title="Azulendar Lite API",
    version="1.0.0",
    description=(
        "Open-source public-safety watch and shift roster core (Apache 2.0) by GESHA LLC (Agints.com). "
        "Provides watch roster management, shift assignment updates, peer shift-trade workflows, "
        "and open CSV roster exports."
    ),
    lifespan=lifespan,
)


@app.get("/health", tags=["System"])
def health_check() -> dict[str, str]:
    """Liveness and database readiness probe."""
    conn = db.get_connection()
    try:
        conn.execute("SELECT 1").fetchone()
    finally:
        conn.close()
    return {
        "status": "ok",
        "service": "azulendar-lite",
        "edition": "lite",
        "license": "Apache-2.0",
        "database": "ok",
    }


@app.get("/api/shifts", tags=["Roster"])
def get_shifts(
    watch: Optional[WatchType] = Query(default=None),
    division: Optional[str] = Query(default=None),
    status: Optional[ShiftStatusType] = Query(default=None),
    q: Optional[str] = Query(default=None, max_length=100),
) -> dict[str, object]:
    shifts = db.list_shifts(watch=watch, division=division, status=status, q=q)
    return {"agency": "Metro Police Department", "count": len(shifts), "shifts": shifts}


@app.post("/api/shifts", status_code=201, tags=["Roster"])
def post_shift(payload: ShiftCreate) -> dict[str, object]:
    created = db.create_shift(payload.model_dump())
    return {"shift": created}


@app.patch("/api/shifts/{shift_id}", tags=["Roster"])
def patch_shift(shift_id: int, payload: ShiftUpdate) -> dict[str, object]:
    updated = db.update_shift(shift_id, payload.model_dump(exclude_none=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Shift not found")
    return {"shift": updated}


@app.get("/api/trades", tags=["Shift Trades"])
def get_trades(status: Optional[TradeDecisionType] = Query(default=None)) -> dict[str, object]:
    trades = db.list_trades(status=status)
    return {"count": len(trades), "trades": trades}


@app.post("/api/trades", status_code=201, tags=["Shift Trades"])
def post_trade(payload: TradeCreate) -> dict[str, object]:
    if payload.requesting_officer.strip().lower() == payload.covering_officer.strip().lower():
        raise HTTPException(status_code=400, detail="Covering officer must differ from requesting officer")
    created = db.create_trade(payload.model_dump())
    if not created:
        raise HTTPException(status_code=404, detail="Referenced shift not found")
    return {"trade": created}


@app.patch("/api/trades/{trade_id}", tags=["Shift Trades"])
def patch_trade(trade_id: int, payload: TradeReview) -> dict[str, object]:
    updated = db.review_trade(trade_id, status=payload.status, reviewed_by=payload.reviewed_by)
    if not updated:
        raise HTTPException(status_code=404, detail="Shift trade request not found")
    return {"trade": updated}


@app.get("/api/export/roster.csv", tags=["Export"])
def export_roster_csv(
    watch: Optional[WatchType] = Query(default=None),
    division: Optional[str] = Query(default=None),
    status: Optional[ShiftStatusType] = Query(default=None),
) -> Response:
    shifts = db.list_shifts(watch=watch, division=division, status=status)
    buf = io.StringIO()
    writer = csv.writer(buf)
    headers = [
        "id",
        "officer_name",
        "badge_number",
        "rank",
        "division",
        "watch",
        "shift_date",
        "start_time",
        "end_time",
        "beat",
        "status",
        "notes",
        "updated_at",
    ]
    writer.writerow(headers)
    for row in shifts:
        writer.writerow([_sanitize_csv_cell(row.get(col, "")) for col in headers])

    return Response(
        content=buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="azulendar-lite-roster.csv"'},
    )


if WEB_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    index_path = WEB_DIR / "index.html"
    if not index_path.is_file():
        raise HTTPException(status_code=404, detail="UI assets not found")
    return FileResponse(index_path)
