"""Local UI and API share a single runner and the existing repository."""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock, Thread
from typing import Literal
from fastapi import FastAPI, HTTPException, Response, Request
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field
from agent.job_planner import JobPlanner
from agent.agent_runner import AgentRunner
from database.db import init_db, get_db
from database.models import Person
from database.repository import (
    get_dashboard_stats,
    list_jobs,
    list_people,
    get_person,
    update_person_review,
    list_api_usage,
    list_companies,
)
from utils.excel_export import export_to_excel
from verification.evidence import profile
from config import settings
from utils.caching import run_ttl
import connections

_busy = Lock()
_guard = Lock()
_active = None
_state = {"stage": "Idle", "tasks": [], "log": [], "done": 0, "verified": 0}


@asynccontextmanager
async def lifespan(app):
    init_db()
    connections.restore()
    yield


app = FastAPI(title="Role Finder AI", lifespan=lifespan)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)


@app.middleware("http")
async def local_only(request: Request, next_request):
    origin = request.headers.get("origin")
    if (
        request.method not in ("GET", "HEAD")
        and origin
        and origin != str(request.base_url).rstrip("/")
    ):
        return Response(status_code=403)
    response = await next_request(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


class Scope(BaseModel):
    companies: list[str]
    roles: list[str]
    mode: Literal["standard", "fresh", "profiles"] = "standard"
    search: Literal["auto", "tavily", "exa", "searxng"] = "auto"
    ai: Literal["auto", "rules", "gemini", "groq", "openrouter", "ollama"] = "auto"
    attempts: int = Field(default=settings.MAX_SEARCH_ATTEMPTS, ge=1, le=15)
    threshold: int = Field(default=settings.CONFIDENCE_HIGH, ge=0, le=100)
    ttl: int = Field(default=settings.CACHE_TTL_HOURS, ge=0, le=720)


@app.get("/health")
def health():
    with get_db() as db:
        return {"running": _busy.locked(), "stats": get_dashboard_stats(db)}


@app.post("/plan")
def plan(scope: Scope):
    tasks = JobPlanner().plan(scope.roles, scope.companies)
    if not tasks:
        raise HTTPException(422, "Enter at least one company and role")
    return tasks


def record(stage, message):
    _state["log"].append(
        dict(time=datetime.now(timezone.utc).isoformat(), stage=stage, message=message)
    )
    del _state["log"][:-150]


def report(company, role, search, ai, stage, attempt, candidates, message):
    with _guard:
        current = _state["tasks"][_state["done"]]
        changed = current["stage"] != stage
        current["stage"] = stage
        if stage == "Initialising":
            _active._search._active_name = "none"
        _state.update(
            company=company,
            role=role,
            provider=search,
            model=ai,
            stage=stage,
            attempt=attempt
            or (
                0
                if stage in ("Initialising", "Skipped (cached)")
                else getattr(_active._agent, "attempts", 0)
            ),
            candidates=candidates,
            query=getattr(_active._agent, "query", "")
            if stage != "Initialising"
            else "",
        )
        if message or changed:
            record(stage, message or f"{company} / {role}")
        if stage in ("Done", "Skipped (cached)", "Error", "Not Found"):
            _state["done"] += 1
            current["found"] = (
                candidates if stage in ("Done", "Skipped (cached)") else 0
            )
            if current["found"]:
                with get_db() as db:
                    _state["verified"] += db.query(Person.id).filter_by(
                        job_id=_active.current_job_id, verification_status="verified",
                        is_duplicate=False
                    ).count()


def execute(tasks, scope):
    global _active
    token = run_ttl.set(0 if scope.mode == "fresh" else scope.ttl)
    try:
        result = _active.run(tasks, on_status=report)
        with _guard:
            stage = (
                "Stopped"
                if _active._stop_requested and _state["done"] < len(tasks)
                else ("Failed" if result["failed"] else "Completed")
            )
            _state.update(stage=stage, summary=result)
            if stage == "Stopped":
                for task in _state["tasks"][_state["done"] :]:
                    task["stage"] = stage
            record(stage, f"{result['completed']} completed, {result['failed']} failed")
        return result
    except Exception:
        with _guard:
            _state.update(stage="Failed")
            record("Failed", "Run interrupted. Check configuration and local storage.")
        raise
    finally:
        run_ttl.reset(token)
        with _guard:
            _active = None
            _busy.release()


def prepare(scope):
    global _active
    tasks = plan(scope)
    if not _busy.acquire(blocking=False):
        raise HTTPException(409, "An agent is already running")
    try:
        runner = AgentRunner()
        for manager, selection in (
            (runner._ai, scope.ai),
            (runner._search, scope.search),
        ):
            if selection != "auto":
                manager._providers = [
                    p for p in manager._providers if p.name == selection
                ]
                if selection != "rules" and not any(
                    p.is_available() for p in manager._providers
                ):
                    raise HTTPException(
                        409, f"{selection} unavailable. Check API & Integrations."
                    )
        runner._agent.limit = scope.attempts
        runner._agent.profiles_only = scope.mode == "profiles"
        runner.fresh = (
            scope.mode != "standard"
            or scope.ttl == 0
            or scope.threshold != settings.CONFIDENCE_HIGH
        )
        runner.threshold = scope.threshold
        with _guard:
            _active = runner
            _state.clear()
            _state.update(
                stage="Initializing",
                done=0,
                verified=0,
                log=[],
                limit=scope.attempts,
                tasks=[
                    dict(company=t.company, role=t.requested_role, stage="Queued")
                    for t in tasks
                ],
            )
        return tasks
    except Exception:
        _busy.release()
        raise


@app.post("/run")
def run(scope: Scope):
    return execute(prepare(scope), scope)


@app.post("/agent/start")
def start(scope: Scope):
    tasks = prepare(scope)
    Thread(target=execute, args=(tasks, scope), daemon=True).start()
    return {"started": len(tasks)}


@app.get("/agent")
def monitor():
    from copy import deepcopy

    with _guard:
        view = dict(deepcopy(_state), running=_busy.locked())
        if _active:
            view["provider"] = _active._search.active_provider
            view["model"] = _active._ai.active_model_name
        return view


@app.post("/stop")
def stop():
    with _guard:
        if _active:
            _active.stop()
            _state["stopping"] = True
            record("Stopping", "Waiting for the current request to finish")
        return {"stop_requested": bool(_active)}


def columns(row):
    return {c.name: getattr(row, c.name) for c in row.__table__.columns}


@app.get("/results")
def results():
    with get_db() as db:
        return {
            "people": [columns(p) for p in list_people(db)],
            "jobs": [
                dict(columns(j), company=j.company.name, role=j.role.requested_role)
                for j in list_jobs(db)
            ],
            "companies": [columns(c) for c in list_companies(db)],
            "usage": [columns(u) for u in list_api_usage(db)],
            "stats": get_dashboard_stats(db),
            "defaults": dict(
                attempts=settings.MAX_SEARCH_ATTEMPTS,
                threshold=settings.CONFIDENCE_HIGH,
                ttl=settings.CACHE_TTL_HOURS,
            ),
        }


class Decision(BaseModel):
    action: Literal["approved", "rejected", "edited", "noted", "not_found"]
    note: str = ""
    name: str = ""
    title: str = ""
    link: str = ""


@app.post("/review/{person_id}")
def review(person_id: int, change: Decision):
    with get_db() as db:
        p = get_person(db, person_id)
        if not p or p.verification_status not in ("needs_review", "pending"):
            raise HTTPException(409, "This review is no longer pending")
        if change.action == "edited":
            if (
                not change.name.strip()
                or not change.title.strip()
                or (change.link and not profile(change.link))
            ):
                raise HTTPException(
                    422, "Check the name, title and public LinkedIn URL"
                )
            p.name, p.actual_title, p.linkedin_url = (
                change.name.strip(),
                change.title.strip(),
                profile(change.link),
            )
            p.confidence_score, p.confidence_level = 0, "Unscored"
            p.confidence_reason = "Edited by reviewer. Check the original sources."
        status = {
            "approved": "verified",
            "rejected": "rejected",
            "not_found": "not_found",
        }.get(change.action, "needs_review")
        update_person_review(db, person_id, change.action, change.note.strip(), status)
    return {"status": status}


@app.get("/export.xlsx")
def export():
    with get_db() as db:
        data = export_to_excel(
            list_people(db), [j for j in list_jobs(db) if j.status == "not_found"]
        )
    return Response(
        data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=role_finder.xlsx"},
    )


app.include_router(connections.router)
dist = Path(__file__).parent / "frontend" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
