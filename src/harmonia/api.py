"""HTTP API and pages.

Members read `GET /api/status` (no login in the pilot). The staff operator changes the state
through `/api/staff/...`, sending the shared token in the `X-Staff-Token` header.

Run locally:  STAFF_TOKEN=change-me .venv/bin/uvicorn harmonia.api:app --app-dir src --reload
"""

import os
import secrets
from datetime import datetime, time
from pathlib import Path
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from harmonia.rules import Activity
from harmonia.status import build_status
from harmonia.store import ConflictError, NotFoundError, Store

CLUB_TIMEZONE = ZoneInfo("America/Sao_Paulo")
WEB_DIR = Path(__file__).parent / "web"
DESIGN_SYSTEM_DIR = Path(__file__).parents[2] / "design" / "sistema"

app = FastAPI(title="Courts System", version="0.1.0")
app.mount("/static/sistema", StaticFiles(directory=DESIGN_SYSTEM_DIR), name="design-system")

_store = Store()


# --- dependencies (replaced in tests) -------------------------------------------------------


def get_store() -> Store:
    return _store


def get_now() -> datetime:
    """Club local time, without timezone info, as the rules expect."""
    return datetime.now(CLUB_TIMEZONE).replace(tzinfo=None, microsecond=0)


def require_staff(x_staff_token: Annotated[str | None, Header()] = None) -> None:
    expected = os.environ.get("STAFF_TOKEN")
    if not expected:
        raise HTTPException(503, "Staff access is not configured: set STAFF_TOKEN")
    if not x_staff_token or not secrets.compare_digest(x_staff_token, expected):
        raise HTTPException(401, "Invalid staff token")


StoreDep = Annotated[Store, Depends(get_store)]
NowDep = Annotated[datetime, Depends(get_now)]
staff_only = [Depends(require_staff)]


# --- request bodies ---------------------------------------------------------------------------


class PlayersIn(BaseModel):
    players: list[str] = Field(min_length=2, max_length=4)


class FromQueueIn(BaseModel):
    group_id: str


class BlockIn(BaseModel):
    activity: Activity
    label: str = Field(default="", max_length=80)
    until: time | None = None  # today, club time; required for lessons and reservations


# --- error translation: domain errors become HTTP status codes -------------------------------


def _run(action):
    try:
        return action()
    except NotFoundError as error:
        raise HTTPException(404, str(error.args[0])) from error
    except ConflictError as error:
        raise HTTPException(409, str(error)) from error
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


# --- members ----------------------------------------------------------------------------------


@app.get("/api/status")
def status(store: StoreDep, now: NowDep) -> dict:
    return build_status(store, now)


# --- staff operator ---------------------------------------------------------------------------


@app.post("/api/staff/check", dependencies=staff_only)
def check_token() -> dict:
    return {"ok": True}


@app.post("/api/staff/queue", status_code=201, dependencies=staff_only)
def add_group(body: PlayersIn, store: StoreDep, now: NowDep) -> dict:
    group = _run(lambda: store.add_group(body.players, now))
    return {"id": group.id}


@app.delete("/api/staff/queue/{group_id}", status_code=204, dependencies=staff_only)
def remove_group(group_id: str, store: StoreDep) -> None:
    _run(lambda: store.remove_group(group_id))


@app.post("/api/staff/courts/{court}/game", status_code=201, dependencies=staff_only)
def start_game(court: int, body: PlayersIn, store: StoreDep, now: NowDep) -> dict:
    _run(lambda: store.start_game(court, body.players, now))
    return {"court": court}


@app.post("/api/staff/courts/{court}/from-queue", status_code=201, dependencies=staff_only)
def start_game_from_queue(court: int, body: FromQueueIn, store: StoreDep, now: NowDep) -> dict:
    _run(lambda: store.start_game_from_queue(body.group_id, court, now))
    return {"court": court}


@app.post("/api/staff/courts/{court}/block", status_code=201, dependencies=staff_only)
def block_court(court: int, body: BlockIn, store: StoreDep, now: NowDep) -> dict:
    end = datetime.combine(now.date(), body.until) if body.until else None
    _run(lambda: store.block_court(court, body.activity, body.label, now, end))
    return {"court": court}


@app.delete("/api/staff/courts/{court}", status_code=204, dependencies=staff_only)
def free_court(court: int, store: StoreDep) -> None:
    _run(lambda: store.free_court(court))


# --- pages ------------------------------------------------------------------------------------


@app.get("/", include_in_schema=False)
def member_page() -> FileResponse:
    return FileResponse(WEB_DIR / "member.html")


@app.get("/staff", include_in_schema=False)
def staff_page() -> FileResponse:
    return FileResponse(WEB_DIR / "staff.html")
