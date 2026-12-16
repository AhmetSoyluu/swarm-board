"""Optional UI integration test. Requires Playwright and Chromium or --channel chrome."""

from __future__ import annotations

import argparse
import sys
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "examples"))
sys.path.insert(0, str(ROOT / "runtime" / "scripts"))
from dashboard import Server
from demo import seed
from swarm_core import board


@contextmanager
def run_server(team):
    with tempfile.TemporaryDirectory() as p:
        run = seed(p, team)
        with Server(p, run) as server:
            th = threading.Thread(target=server.loop, args=(120,), daemon=True)
            th.start()
            try:
                yield server
            finally:
                server.stop.set()
                th.join(10)


def inspect(browser, team, shots):
    errors = []
    with run_server(team) as server:
        page = browser.new_page(
            viewport={"width": 1440, "height": 910}, locale="tr-TR", timezone_id="Europe/Istanbul"
        )
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.on(
            "console", lambda msg: errors.append(msg.text[:120]) if msg.type == "error" else None
        )
        page.set_default_timeout(5000)

        def snap(filename):
            assert page.evaluate("document.body.scrollWidth<=innerWidth"), filename
            if shots:
                page.screenshot(path=str(shots / (filename + ".png")))

        try:
            page.goto(server.url)
            page.locator(".entry").first.wait_for()
            assert "#" not in page.url
            assert page.locator("#demo").is_visible()
            if team:
                page.locator("[data-view=project]").click()
                page.get_by_text("Gereksinimler", exact=True).wait_for()
                snap("teamwork")
                page.locator("[data-view=stream]").click()
            else:
                snap("swarm")
                page.locator("[data-view=map]").click()
                assert page.locator(".map g[role=button]").count() >= 6
                snap("graph")
                page.get_by_role("button", name="|‹", exact=True).click()
                assert page.locator(".replay output").inner_text().startswith("1 /")
                page.locator(".replay button").last.click()
                page.locator("[data-view=work]").click()
                assert page.locator(".work-item").count() == 3
                page.locator(".work-item").first.click()
                assert "Kabul ölçütü".casefold() in page.locator(
                    "#detailBody"
                ).inner_text().casefold().replace("i̇", "i")
                page.locator("[data-view=stream]").click()
                page.locator("#query").fill("gün batımı")
                assert page.locator(".entry").count() == 1
                page.locator("#query").fill("")
                page.locator("#query").press("Escape")
                page.keyboard.press("g")
                page.keyboard.press("j")
                page.keyboard.press("Enter")
                assert page.locator(".entry.selected").count() == 1
                page.keyboard.press("Escape")
                page.locator("#language").click()
                assert page.locator("html").get_attribute("lang") == "en"
                page.locator("#language").click()
                page.locator("#keys").click()
                assert page.locator("dialog").is_visible()
                page.keyboard.press("Escape")
            page.set_viewport_size({"width": 390, "height": 844})
            snap("mobile-teamwork" if team else "mobile")
            page.locator("#rosterButton").click()
            page.locator(".person").first.click()
            assert page.locator(".details").is_visible()
            page.locator("#close").click()
            page.locator("#recipient").select_option("coordinator")
            sample = '<img src=x onerror="throw 999"> & test'
            page.locator("#message").fill(sample)
            page.locator("#compose button").click()
            page.locator(".entry p").filter(has_text=sample).first.wait_for()
            assert page.locator(".entry img").count() == 0
            with board(server.project, server.run) as h:
                assert h.events()[-1]["body"] == sample and h.events()[-1]["sender"] == "user"
            page.reload()
            page.locator(".entry").first.wait_for()
            assert not errors, errors
            print("OK", "Teamwork" if team else "Swarm", "desktop / mobile / steering / reload")
        finally:
            if errors:
                print(errors)
            page.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel")
    ap.add_argument("--screenshots", type=Path)
    args = ap.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, channel=args.channel)
        try:
            for team in (False, True):
                inspect(browser, team, args.screenshots)
        finally:
            browser.close()
