"""Optional local Chromium interaction check; requires preinstalled Playwright."""
import tempfile
import shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
from support import serve_app
from jarvis.api import create_app
from jarvis.agents.runtime import Agent
from jarvis.transport.http import Loopback
from jarvis.transport.operations import LocalClient

OP = "synthetic-op-"+"a"*40
WORK = "synthetic-worker-"+"b"*40

def main():
    with tempfile.TemporaryDirectory() as tmp, serve_app(create_app(
            Path(tmp)/"test.db", OP, {"browser-test":{"token":WORK,
                                         "capabilities":["test.echo"]}})) as port:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=shutil.which("chromium"),
                                                 args=["--no-sandbox"])
            page = browser.new_page(viewport={"width": 1000, "height": 800})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(f"http://127.0.0.1:{port}/dashboard")
            page.locator("#token").fill(OP)
            page.locator("#cap").select_option("test.echo")
            page.locator("#request").fill("Synthetic browser request")
            page.locator("#submit").click()
            page.wait_for_function("document.querySelector('#message').textContent.includes('Accepted task')")
            client = LocalClient(Loopback(f"http://127.0.0.1:{port}"), "browser-test", WORK)
            assert Agent(client, {"test.echo": lambda text: "Browser result: "+text}).once()
            page.locator("#refresh").click()
            page.get_by_text("Browser result: Synthetic browser request", exact=True).wait_for()
            page.get_by_text("browser-test — completed (succeeded)", exact=False).wait_for()
            assert not errors, errors
            browser.close()
    print("PASS: dashboard typed request, API, worker result and activity in Chromium")

if __name__ == "__main__":
    main()
