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
            from select_profiles import selected_sql
            selected = dict(name="O'Brien", company_name="Example", actual_title="Tester",
                            checked_date="2026-12-20", verification_status="verified", is_duplicate=False)
            for _ in range(2):
                cur.execute(selected_sql(selected))
            cur.execute("select name from role_finder.published_people")
            assert cur.fetchall() == [("O'Brien",)]
            cur.execute("update role_finder.directory set published = false")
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
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.route("https://en.wikipedia.org/**", lambda route: route.fulfill(
                headers={"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "Api-User-Agent"},
                json={"query": {"pages": {"1": {"title": "Sample Candidate", "pageid": 1,
                       "extract": "Sample Candidate was chief technology officer of Example."}}}}))
            page.goto(origin)
            page.get_by_role("heading", name="Welcome to Role Finder AI").wait_for()
            page.get_by_role("button", name="Find People", exact=True).last.click()
            page.get_by_label("company", exact=True).fill("Example")
            page.get_by_label("role", exact=True).fill("CTO")
            page.get_by_role("button", name="Start Agent").click()
            page.locator("main .badge").filter(has_text="Completed").wait_for(timeout=12000)
            page.set_viewport_size({"width": 1900, "height": 945})
            page.locator("nav button[title='Search Results']").click()
            page.get_by_text("Demo Person", exact=True).first.wait_for(timeout=5000)
            page.get_by_text("Sample Candidate", exact=True).first.wait_for(timeout=5000)
            assert not page.get_by_text("Private Person").count()
            page.locator("nav button[title='Review Queue']").click()
            page.get_by_role("button", name="Approve", exact=True).click()
            page.get_by_text("All caught up").wait_for(timeout=4000)
            page.reload()
            page.get_by_text("All caught up").wait_for(timeout=4000)
            other = browser.new_page()
            other.goto(origin + "/#search-results")
            other.get_by_text("No matching people").wait_for(timeout=4000)
            assert not other.get_by_text("Sample Candidate").count()
            other.close()
            for title in ["Agent Monitor", "Search Results", "Review Queue", "Companies",
                          "Analytics", "API & Integrations", "Settings", "Overview"]:
                page.locator("nav button[title='" + title + "']").click()
                expected = "Welcome to Role Finder AI" if title == "Overview" else title
                page.locator("main h1").filter(has_text=expected).wait_for(timeout=4000)
            page.locator(".recharts-area-curve").first.wait_for()
            page.locator(".recharts-pie-sector").first.wait_for()
            assert not errors, errors
            if os.environ.get("PUBLIC_PREVIEW"):
                page.wait_for_timeout(1500)
                page.screenshot(path=os.environ["PUBLIC_PREVIEW"])
            for path in ["/credentials/gemini", "/agent/start", "/review/1", "/run"]:
                assert page.request.post(endpoint + path).status == 404
            resp = page.request.get(endpoint + "/results", headers={"Origin": "https://other.example"})
            assert "access-control-allow-origin" not in resp.headers
            assert len(resp.json()) == 1
            browser.close()
        from fastapi.testclient import TestClient
        sys.path.insert(0, str(root))
        import connect_owner as adapter
        client = TestClient(adapter.app, base_url="http://127.0.0.1:8503")
        assert client.get("/results", headers={"origin": adapter.ORIGIN}).status_code == 403
        auth = {"Authorization": "Bearer " + adapter.TOKEN}
        assert client.get("/results", headers={**auth, "origin":"https://other.example"}).status_code == 403
        assert client.post("/credentials/test", headers={**auth, "origin":adapter.ORIGIN}).status_code == 404
        print("PASS: PostgreSQL, React, search, visibility, CORS and disabled writes")
    finally:
        for server in servers:
            server.terminate()
            server.wait()
        docker("stop", "-t", "1", cid)


if __name__ == "__main__":
    run()
