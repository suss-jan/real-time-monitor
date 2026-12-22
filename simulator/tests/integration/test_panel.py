import shutil
import socket
import sys

import pytest
from playwright.sync_api import expect, sync_playwright

from simulator.config import CONFIG

from .test_live_orders import server


@pytest.mark.integration
def test_panel(tmp_path):
    # Run a separate panel with an isolated scenario directory
    directory = tmp_path / "simulator" / "scenarios"
    shutil.copytree(CONFIG.parent, directory)
    script = "import sys; from pathlib import Path; from simulator.ui import main; main(Path(sys.argv[1]),int(sys.argv[2]))"
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    with (
        server(
            [sys.executable, "-c", script, str(directory / CONFIG.name), str(port)],
            "simulator",
            url,
        ),
        sync_playwright() as pw,
    ):
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page()
        page.goto(url)

        def click(name):
            page.get_by_role("button", name=name, exact=True).click()

        # Stop a running replay
        click("Start")
        expect(page.get_by_text("Running", exact=True)).to_be_visible()
        click("Stop")
        expect(page.get_by_text("Stopped", exact=True)).to_be_visible()

        # Run with temporary overrides
        page.get_by_label("Interval (ms)", exact=True).fill("0")
        page.get_by_label("Repeat", exact=True).fill("3")
        click("Start")
        expect(page.get_by_text("Completed", exact=True)).to_be_visible()
        expect(page.get_by_text("12 / 12 events", exact=True)).to_be_visible()

        # Confirm the isolated reset
        click("Reset database")
        click("Clear orders")
        expect(page.get_by_text("Cleared", exact=True)).to_be_visible()
        browser.close()
