"""Exercise the compiled UI through FastAPI with isolated storage and offline providers."""

import os
import sys
import tempfile
import threading
import time
import socket
import sqlite3
from contextlib import closing
from pathlib import Path
from openpyxl import load_workbook
from playwright.sync_api import sync_playwright, expect
import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def check(tmp, base):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel="msedge" if sys.platform == "win32" else "chromium", headless=True
        )
        p = browser.new_page(viewport={"width": 1440, "height": 960})
        errors = []
        p.on("pageerror", lambda error: errors.append(str(error)))
        p.set_default_timeout(10000)

        def click(name):
            p.get_by_role("button", name=name, exact=True).first.click()

        def nav(name):
            p.locator("nav").get_by_title(name, exact=True).click()

        def visible(name):
            p.get_by_text(name, exact=True).first.wait_for()

        def run(csv):
            p.locator("input[type=file]").set_input_files(
                dict(name="matrix.csv", mimeType="text/csv", buffer=csv)
            )
            visible("CSV imported. Check the search summary.")
            click("Start Agent")
            p.get_by_role("heading", name="Agent Monitor").wait_for()

        try:
            p.goto(base)
            visible("Welcome to Role Finder AI")
            click("Switch theme")
            expect(p.locator(".shell")).to_have_class("shell light")
            click("Switch theme")
            click("Collapse navigation")
            click("Collapse navigation")
            nav("Find People")
            p.get_by_label("company", exact=True).fill("Custom")
            click("Add company")
            click("CEO")
            click("Remove Custom")
            click("Remove CEO")
            run(
                b"company,role\nAcmefixture,CEO\nBetafixture,CEO\nEmptyfixture,CEO\nGammafixture,CEO\n"
            )
            visible("Completed")
            visible("4 / 4")
            print("PASS completed run", flush=True)
            nav("Search Results")
            visible("3 matches")
            p.get_by_placeholder("Name, title or company").fill("Alice")
            visible("1 matches")
            p.get_by_placeholder("Name, title or company").fill("")
            for i in range(3):
                select = p.locator(".filters select").nth(i)
                select.select_option(index=1)
                assert p.locator("main table").first.locator("tbody tr").count() > 0
                select.select_option(index=0)
            p.get_by_label("Min confidence", exact=True).fill("100")
            p.get_by_label("Min confidence", exact=True).fill("0")
            p.locator("main .panelhead select").select_option("name")
            click("cards view")
            visible("Alice Jones")
            click("table view")
            click("View Alice Jones")
            visible("Candidate details")
            click("Close")
            with p.expect_download() as dl:
                p.get_by_text("Export all to Excel").click()
            dl.value.save_as(tmp / "export.xlsx")
            book = load_workbook(tmp / "export.xlsx")
            assert [ws.max_row for ws in book.worksheets[:4]] == [4, 2, 3, 2]
            book.close()
            print("PASS results and workbook", flush=True)
            nav("Review Queue")
            click("Edit")
            p.get_by_label("Actual title").fill("Chief Executive Officer")
            click("Save changes")
            visible("Unscored")
            p.get_by_label("Review notes").first.fill("Checked sources")
            click("Save note")
            visible("Checked sources")
            click("Approve")
            p.locator(".candidate").filter(has_text="Bob Smith").wait_for(
                state="detached"
            )
            click("Reject")
            click("Confirm")
            visible("All caught up")
            with closing(sqlite3.connect(tmp / "isolated.db")) as db:
                assert db.execute("select count(*) from reviews").fetchone()[0] == 4
                assert db.execute("select count(*) from sources").fetchone()[0] == 4
            print("PASS database review", flush=True)
            nav("Companies")
            p.get_by_label("Filter companies").fill("Acme")
            visible("Acmefixture")
            nav("Analytics")
            p.locator("input[type=date]").first.fill("2020-01-01")
            click("Reset")
            nav("API & Integrations")
            visible("Google Gemini")
            click("Set key")
            click("Close")
            click("Test connection")
            visible("Missing key or disabled by local free-tier settings")
            nav("Settings")
            p.get_by_label("Maximum attempts").fill("2")
            click("Save preferences")
            nav("Find People")
            expect(p.get_by_label("Maximum attempts")).to_have_value("2")
            run(b"company,role\nSlowfixture,CEO\n")
            visible("Searching")
            click("Stop Agent")
            click("Confirm stop")
            visible("Stopped")
            print("PASS stop", flush=True)
            nav("Overview")
            p.get_by_label("Global search").fill("Alice")
            p.locator(".popup button").first.click()
            visible("1 matches")
            for width in [1440, 1024, 768, 390]:
                p.set_viewport_size(dict(width=width, height=900))
                for name in [
                    "Overview",
                    "Find People",
                    "Agent Monitor",
                    "Search Results",
                    "Review Queue",
                    "Companies",
                    "Analytics",
                    "API & Integrations",
                    "Settings",
                ]:
                    if width <= 960:
                        click("Open menu")
                    nav(name)
                    p.wait_for_timeout(180)
                    assert p.evaluate(
                        "document.documentElement.scrollWidth <= innerWidth+1"
                    ), (name, width)
            assert not errors, errors
            print("PASS navigation and responsive views")
        except Exception:
            print(errors)
            print(p.locator("body").inner_text()[-1350:], flush=True)
            raise
        finally:
            browser.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        os.environ.update(
            OFFLINE="true",
            LOCAL_ONLY="true",
            DATABASE_URL="sqlite:///" + (tmp / "isolated.db").as_posix(),
        )
        from tests.mock_workflow import install

        install(tmp)
        from api import app
        from database.db import engine
        import connections

        connections.restore = lambda: None
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        base = "http://127.0.0.1:" + str(sock.getsockname()[1])
        server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
        thread = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.05)
            check(tmp, base)
        finally:
            server.should_exit = True
            thread.join(10)
            engine.dispose()
