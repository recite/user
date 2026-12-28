"""Exercise the actual static pages and downloads with Python Playwright."""

import json
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def exercise(page, url):
    snapshot = json.loads((ROOT / "docs/data/dashboard.json").read_text())
    name, n, files, rank = snapshot["rows"][0]
    total = snapshot["stats"]["totalRepos"]
    share = f"{n / total:.2%}"
    page.route("https://img.shields.io/**", lambda route: route.abort())
    page.goto(url)
    rows = page.locator("#rankings tr")
    expect(rows).to_have_count(25)
    expect(rows.first.locator("td")).to_have_text(
        [str(rank), name, f"{n:,}", share, f"{files:,}"]
    )
    page.locator("#limit").select_option("10")
    page.locator("#next").click()
    expect(rows.first.locator("a")).to_have_text(snapshot["rows"][10][0])
    page.locator("#prev").click()
    page.get_by_role("button", name="Files").click()
    expect(rows.first.locator("td").last).to_have_text(
        f"{max(row[2] for row in snapshot['rows']):,}"
    )
    page.locator("#query").fill("pandas")
    expect(rows.first.locator("a")).to_have_text("pandas")
    with page.expect_download() as download:
        page.locator("#download").click()
    assert (
        download.value.path().read_bytes()
        == (ROOT / "data/library_counts.csv").read_bytes()
    )
    page.locator("#query").fill(name)
    page.locator("#query").press("Enter")
    expect(page.locator("#details")).to_contain_text(share)
    expect(page.locator("#details input")).to_have_count(3)
    assert share in page.locator("#details input").nth(1).input_value()
    page.goto(url + "package.html?package=REQUESTS")
    expect(page.locator("#details")).to_contain_text("capitalization")
    page.goto(url + "package.html?package=not%3Can%3Eimport")
    expect(page.locator("#details")).to_contain_text("No matching imports")
    page.set_viewport_size({"width": 360, "height": 800})
    for route in ["", "package.html?package=PIL", "methodology.html"]:
        page.goto(url + route)
        if route != "methodology.html":
            expect(page.locator("#snapshot")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#theme").click()
    expect(page.locator("#theme")).to_have_attribute("aria-pressed", "true")
    for status in (200, 503):
        page.route(
            "**/dashboard.json", lambda route: route.fulfill(status=status, body="{}")
        )
        page.goto(url)
        expect(page.locator("#status")).to_contain_text("unavailable")
        expect(rows).to_have_count(0)
    print(
        "Browser verified ranks, filters, CSV, badge values, layout and load failures."
    )


if __name__ == "__main__":
    handler = partial(SimpleHTTPRequestHandler, directory=str(ROOT / "docs"))
    with ThreadingHTTPServer(
        ("127.0.0.1", 0), handler
    ) as server, sync_playwright() as p:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        try:
            exercise(browser.new_page(), f"http://127.0.0.1:{server.server_port}/")
        finally:
            browser.close()
            server.shutdown()
