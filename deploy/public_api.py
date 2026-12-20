"""Read-only public entry point. Never import the local agent or credential vault."""
import os
import re

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

from agent.job_planner import expand_role

origin = os.environ["FRONTEND_ORIGIN"]
url = make_url(os.environ["DATABASE_URL"])
local = url.host in {"127.0.0.1", "localhost"} and "RENDER" not in os.environ
if url.drivername not in {"postgres", "postgresql", "postgresql+psycopg2"}:
    raise ValueError("PostgreSQL required")
if local:
    if not re.fullmatch(r"http://127\.0\.0\.1:\d+", origin):
        raise ValueError("Use a loopback test frontend")
elif not (
    re.fullmatch(r"https://[a-z0-9-]+\.vercel\.app", origin)
    and (url.host or "").endswith(".pooler.supabase.com")
    and url.port == 5432
    and (url.username or "").startswith("finder_reader.")
    and url.query.get("sslmode") in {"require", "verify-full"}
):
    raise ValueError("Check the Vercel origin and Supabase session pooler reader URL")

engine = create_engine(url.set(drivername="postgresql+psycopg2"), pool_size=2,
                       max_overflow=0, pool_timeout=4, pool_pre_ping=True,
                       connect_args={"connect_timeout": 6})
app = FastAPI(title="Role Finder AI", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(CORSMiddleware, allow_origins=[origin], allow_methods=["GET"])


def read(statement, params=None):
    try:
        with engine.connect() as conn:
            return [dict(row) for row in conn.execute(text(statement), params or {}).mappings()]
    except SQLAlchemyError:
        raise HTTPException(503, "Directory unavailable. Please try again later.") from None


@app.get("/health")
def health():
    read("select 1 from role_finder.published_people limit 1")
    return {"status": "ok"}


@app.get("/results")
def results(company: str = Query("", max_length=100), role: str = Query("", max_length=100)):
    terms = [role.strip()] if not role.strip() else expand_role(role.strip())
    return read("""
        select id, name, company_name, actual_title, checked_date
        from role_finder.published_people
        where strpos(lower(company_name), lower(:company)) > 0
          and exists (select 1 from unnest(cast(:terms as text[])) as t(term)
                      where strpos(lower(actual_title), lower(term)) > 0)
        order by checked_date desc, id desc limit 50
    """, {"company": company.strip(), "terms": list(terms)})
