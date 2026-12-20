"""Local smoke test using an ephemeral Postgres 16 container and Edge."""
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time
from urllib.request import urlopen

from playwright.sync_api import sync_playwright
import psycopg2

root = Path(__file__).resolve().parents[1]
os.chdir(root)


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True).strip()


def port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_for(test):
    for _ in range(60):
        try:
            return test()
        except OSError:
            time.sleep(0.5)
    raise RuntimeError("Local server did not start")


def run():
    password = secrets.token_hex(16)
    cid = docker("run", "--pull=never", "--rm", "-d", "-e", "POSTGRES_PASSWORD=" + password,
                 "-p", "127.0.0.1::5432", "postgres:16-alpine")
    servers = []
    try:
        dbport = docker("port", cid, "5432/tcp").split(":")[-1]
        for _ in range(60):
            try:
                db = psycopg2.connect(host="127.0.0.1", port=dbport, user="postgres",
                                      dbname="postgres", password=password)
                break
            except psycopg2.OperationalError:
                time.sleep(0.5)
        else:
            raise RuntimeError("Postgres unavailable")
        with db, db.cursor() as cur:
            cur.execute(Path("deploy/schema.sql").read_text())
            cur.execute("alter role finder_reader password %s", (password,))
            cur.execute("""insert into role_finder.directory(name,company_name,actual_title,published)
                        values ('Demo Person','Example','Chief Technology Officer',true),
                               ('Private Person','Example','CTO',false)""")
        db.close()
        ui, api = port(), port()
        origin = f"http://127.0.0.1:{ui}"
        endpoint = f"http://127.0.0.1:{api}"
        env = dict(os.environ, FRONTEND_ORIGIN=origin,
                   DATABASE_URL=f"postgresql://finder_reader:{password}@127.0.0.1:{dbport}/postgres")
        subprocess.run(["node", "build-public.mjs"], cwd="frontend",
                       env=dict(os.environ, PUBLIC_API_ORIGIN=endpoint), check=True)
        servers.append(subprocess.Popen([sys.executable, "-B", "-m", "uvicorn", "deploy.public_api:app",
                                         "--host", "127.0.0.1", "--port", str(api)], env=env))
        servers.append(subprocess.Popen([sys.executable, "-m", "http.server", str(ui),
                                         "--bind", "127.0.0.1", "--directory", "frontend/public-dist"]))
        assert wait_for(lambda: urlopen(endpoint + "/health", timeout=2)).status == 200
        wait_for(lambda: urlopen(origin, timeout=2)).close()
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge", headless=True)
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(origin)
            page.get_by_label("Role", exact=True).fill("CTO")
            page.get_by_role("button", name="Search").click()
            page.get_by_text("Demo Person").wait_for(timeout=10000)
            assert page.locator("tbody tr").count() == 1
            page.get_by_label("Company", exact=True).fill("No match")
            page.get_by_role("button", name="Search").click()
            page.get_by_text("No matching profiles").wait_for(timeout=10000)
            for path in ["/credentials/gemini", "/agent/start", "/review/1", "/run"]:
                assert page.request.post(endpoint + path).status == 404
            resp = page.request.get(endpoint + "/results", headers={"Origin": "https://other.example"})
            assert "access-control-allow-origin" not in resp.headers
            assert len(resp.json()) == 1
            browser.close()
        print("PASS: PostgreSQL, React, search, visibility, CORS and disabled writes")
    finally:
        for server in servers:
            server.terminate()
            server.wait()
        docker("stop", "-t", "1", cid)


if __name__ == "__main__":
    run()
