"""Rendered image audit: runs rendered_audit.js in a built page at several viewport widths."""

from __future__ import annotations

from importlib import resources

from playwright.sync_api import Page, sync_playwright

DEFAULT_WIDTHS = (390, 768, 1024, 1440)


def audit_script() -> str:
    return resources.files("section_forge.image_audit").joinpath("rendered_audit.js").read_text(encoding="utf-8")


def scroll_through(page: Page, step_px: int = 600, pause_ms: int = 60) -> None:
    """Scroll to the bottom in steps (so lazy images load), then back to the top."""
    height = page.evaluate("document.documentElement.scrollHeight")
    y = 0
    while y < height:
        y += step_px
        page.evaluate(f"window.scrollTo(0, {y})")
        page.wait_for_timeout(pause_ms)
        height = page.evaluate("document.documentElement.scrollHeight")
    page.wait_for_load_state("networkidle")
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(200)


def audit_page(page: Page) -> dict:
    scroll_through(page)
    return page.evaluate(audit_script())


def audit_url(url: str, widths=DEFAULT_WIDTHS, dpr: float = 2, height: int = 900) -> list[dict]:
    reports = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            for w in widths:
                ctx = browser.new_context(viewport={"width": w, "height": height}, device_scale_factor=dpr)
                page = ctx.new_page()
                page.goto(url, wait_until="networkidle")
                reports.append(audit_page(page))
                ctx.close()
        finally:
            browser.close()
    return reports
