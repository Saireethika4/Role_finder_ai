"""Run a real browser against a temporary Streamlit app with mock search only."""
import os
from contextlib import closing
import re
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen
from openpyxl import load_workbook
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]


def check(tmp, base):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge" if sys.platform == "win32" else "chromium", headless=True)
        page = browser.new_page(viewport={"width":1500,"height":1050})
        page.set_default_timeout(20000)
        page.goto(base)
        def click(label):
            page.get_by_role("button",name=re.compile(label)).first.click()
        def nav(label, marker):
            click(label)
            page.get_by_text(marker, exact=False).first.wait_for()
            assert not page.locator('[data-testid="stException"]').count(), page.locator("body").inner_text()
            print("PASS",label,flush=True)
        try:
            nav("Input","Define Search Scope")
            page.locator('input[type="file"]').set_input_files(dict(name="matrix.csv",mimeType="text/csv",
                buffer=b"company,role\nAcmefixture,CEO\nBetafixture,CEO\nEmptyfixture,CEO\n"))
            page.get_by_text("3 total search tasks",exact=False).first.wait_for()
            click("Start Agent")
            page.get_by_text("Agent run complete",exact=False).first.wait_for(timeout=60000)
            nav("Dashboard","Coverage")
            nav("Execution","Agent run complete")
            nav("Results","Min Confidence")
            page.get_by_text("Evidence Details",exact=False).first.click()
            click("Show Evidence")
            page.get_by_text("Alice Jones",exact=False).last.wait_for()
            nav("Export","Generate Full Workbook")
            click("Generate Full Workbook")
            with page.expect_download() as downloaded:
                click("Download Full Workbook")
            target = tmp / "download.xlsx"
            downloaded.value.save_as(target)
            book = load_workbook(target)
            assert [s.max_row for s in book.worksheets[:4]] == [3,2,2,2]
            print("PASS downloaded workbook", flush=True)
            nav("Review Queue","Bob Smith")
            if not page.get_by_text("Save changes").first.is_visible():
                page.get_by_text("Bob Smith",exact=False).first.click()
            page.get_by_label("Actual title",exact=True).fill("Chief Executive Officer")
            click("Save changes")
            page.get_by_text("Unscored", exact=False).first.wait_for()
            # Saving changes updates the expander label and Streamlit may collapse it.
            note = page.get_by_label("Add a note",exact=False)
            if not note.is_visible():
                page.get_by_text("Bob Smith",exact=False).first.click()
            note.fill("Test note")
            click("Save Note")
            page.get_by_text("Previous note",exact=False).first.wait_for()
            if not note.is_visible():
                page.get_by_text("Bob Smith",exact=False).first.click()
            click("Approve$")
            page.get_by_text("No candidates pending",exact=False).first.wait_for()
            nav("API Usage","Cache Statistics")
            with closing(sqlite3.connect(tmp / "isolated.db")) as conn:
                assert conn.execute("select count(*) from people where verification_status='verified'").fetchone()[0] == 2
                assert conn.execute("select count(*) from reviews").fetchone()[0] == 3
                assert conn.execute("select count(*) from sources").fetchone()[0] == 3
            nav("Input","Define Search Scope")
            page.locator('input[type="file"]').set_input_files(dict(name="reject.csv",mimeType="text/csv",
                buffer=b"company,role\nGammafixture,CEO\n"))
            page.get_by_text("1 total search tasks",exact=False).first.wait_for()
            click("Start Agent")
            page.get_by_text("Agent run complete",exact=False).first.wait_for()
            nav("Review Queue","Carol Smith")
            if not page.get_by_text("Save changes").first.is_visible():
                page.get_by_text("Carol Smith",exact=False).first.click()
            click("Reject$")
            page.get_by_text("No candidates pending",exact=False).first.wait_for()
            with closing(sqlite3.connect(tmp / "isolated.db")) as conn:
                assert conn.execute("select count(*) from people where verification_status='rejected'").fetchone()[0] == 1
            print("PASS reject", flush=True)
            nav("Input","Define Search Scope")
            page.locator('input[type="file"]').set_input_files(dict(name="stop.csv",mimeType="text/csv",
                buffer=b"company,role\nSlowfixture,CEO\n"))
            page.get_by_text("1 total search tasks",exact=False).first.wait_for()
            click("Start Agent")
            click("Stop Agent")
            page.get_by_text("Agent stopped",exact=False).first.wait_for()
            print("PASS stop", flush=True)
        except Exception:
            print(page.locator("body").inner_text()[-1800:].encode("ascii","replace").decode())
            raise
        finally:
            browser.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port = str(sock.getsockname()[1])
        base = "http://127.0.0.1:" + port
        env = dict(os.environ, DATABASE_URL="sqlite:///" + (tmp/"isolated.db").as_posix(),
                   MOCK_CACHE=folder, LOCAL_ONLY="true", OFFLINE="true", PYTHONUTF8="1")
        server = subprocess.Popen([sys.executable,"-m","streamlit","run","tests/mock_workflow.py",
                    "--server.address=127.0.0.1","--server.port="+port,"--server.headless=true",
                    "--browser.gatherUsageStats=false"], cwd=ROOT, env=env, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL)
        try:
            for _ in range(40):
                try:
                    urlopen(base+"/_stcore/health",timeout=1).close()
                    break
                except OSError:
                    time.sleep(.5)
            check(tmp, base)
        finally:
            server.terminate()
            server.wait(timeout=15)
