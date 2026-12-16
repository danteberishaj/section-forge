"""`sf capture …` commands."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Optional

import typer

capture_app = typer.Typer(help="Capture and compare website sections.", no_args_is_help=True)


@capture_app.command("section")
def section_cmd(
    url: Annotated[str, typer.Argument(help="Page URL")],
    selector: Annotated[str, typer.Option("--selector", "-s", help="CSS selector of the section")],
    out: Annotated[Path, typer.Option(help="Output folder")] = Path("data/captures"),
    breakpoints: Annotated[str, typer.Option(help="Viewport widths")] = "1440,1024,768,390",
    dpr: Annotated[float, typer.Option(help="Device pixel ratio")] = 2,
    states: Annotated[bool, typer.Option(help="Capture hover/active states")] = True,
    motion: Annotated[bool, typer.Option(help="Capture entrance, scroll and CSS/WAAPI animations")] = True,
    a11y: Annotated[bool, typer.Option(help="Aria snapshot, keyboard walk, axe")] = True,
    stress: Annotated[bool, typer.Option(help="Overflow checks at 320 and 1920 px")] = True,
    ignore_robots: Annotated[bool, typer.Option(help="Skip robots.txt (only for your own sites)")] = False,
    as_json: Annotated[bool, typer.Option("--json", help="Print the summary as JSON")] = False,
) -> None:
    """Deep-capture one section into <out>/<id>/capture.json + screenshots."""
    from section_forge.capture.robots import RobotsDisallowed
    from section_forge.capture.section import CaptureOptions, capture_section

    opts = CaptureOptions(breakpoints=tuple(int(b) for b in breakpoints.split(",")), dpr=dpr, states=states,
                          motion=motion, a11y=a11y, stress=stress, respect_robots=not ignore_robots)
    try:
        res = capture_section(url, selector, out, opts)
    except RobotsDisallowed as e:
        typer.echo(f"Not captured: {e}", err=True)
        raise typer.Exit(3)
    except ValueError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(2)
    if as_json:
        typer.echo(json.dumps({"dir": str(res.dir), **res.summary}, indent=2))
    else:
        typer.echo(f"Captured {res.id} → {res.dir}")
        for k, v in res.summary.items():
            if k != "id":
                typer.echo(f"  {k}: {v}")


@capture_app.command("diff")
def diff_cmd(
    a: Annotated[Path, typer.Argument(help="Reference screenshot")],
    b: Annotated[Path, typer.Argument(help="Screenshot to compare")],
    out: Annotated[Optional[Path], typer.Option(help="Write a diff image here")] = None,
    max_edge_pct: Annotated[float, typer.Option(help="Max layout (edge) difference %")] = 3.0,
    min_ssim: Annotated[float, typer.Option(help="Minimum SSIM")] = 0.90,
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Compare two screenshots (pixel %, layout-edge %, SSIM). Exit 1 if outside thresholds."""
    from section_forge.capture.diff import compare

    r = compare(a, b, out)
    ok = r.passed(max_edge_pct, min_ssim)
    if as_json:
        typer.echo(json.dumps({**r.to_dict(), "passed": ok}, indent=2))
    else:
        typer.echo(f"{'✅' if ok else '❌'} pixel {r.pixel_pct}%  layout-edge {r.edge_pct}%  SSIM {r.ssim}"
                   + ("  (sizes differ)" if r.size_mismatch else ""))
    raise typer.Exit(0 if ok else 1)


@capture_app.command("segment")
def segment_cmd(
    url: Annotated[str, typer.Argument(help="Page URL")],
    out: Annotated[Path, typer.Option(help="Output folder")] = Path("data/segments"),
    width: Annotated[int, typer.Option(help="Viewport width")] = 1440,
    ignore_robots: Annotated[bool, typer.Option(help="Skip robots.txt (only for your own sites)")] = False,
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Split one page into sections and shallow-capture them (screenshot, outline, archetype guess)."""
    from playwright.sync_api import sync_playwright

    from section_forge.capture.robots import RobotsDisallowed, check_allowed
    from section_forge.capture.section import capture_id
    from section_forge.capture.segment import shallow_capture
    from section_forge.image_audit.rendered import scroll_through

    if not ignore_robots:
        try:
            check_allowed(url)
        except RobotsDisallowed as e:
            typer.echo(f"Not captured: {e}", err=True)
            raise typer.Exit(3)
    target = out / capture_id(url, "page")
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": 900})
        page.goto(url, wait_until="networkidle")
        scroll_through(page)
        segs = shallow_capture(page, target)
        browser.close()
    if as_json:
        typer.echo(json.dumps({"dir": str(target), "sections": segs}, indent=2))
    else:
        typer.echo(f"{len(segs)} sections → {target}")
        for s in segs:
            typer.echo(f"  {s['index']:>2}  {s['archetype']:<13} {round(s['box']['h']):>5}px  {s.get('name') or s['outline'].get('heading') or ''}")


@capture_app.command("crawl")
def crawl_cmd(
    source: Annotated[str, typer.Option(help="Only framer-marketplace for now")] = "framer-marketplace",
    lists: Annotated[str, typer.Option("--list", help="trending,best,recent (aliases: featured→trending, top-rated→best)")] = "trending,best",
    category: Annotated[Optional[str], typer.Option(help="portfolio, software, agency, ecommerce, …")] = None,
    max_templates: Annotated[int, typer.Option(help="Templates to open")] = 5,
    skip: Annotated[str, typer.Option(help="Comma-separated template slugs to skip (already in the library)")] = "",
    rate_limit: Annotated[float, typer.Option(help="Seconds between requests to one host")] = 3.0,
    out: Annotated[Path, typer.Option(help="Output folder")] = Path("data/crawls"),
    base_url: Annotated[str, typer.Option(hidden=True)] = "https://www.framer.com",
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """List marketplace templates, open their previews and shallow-capture each page's sections."""
    from section_forge.capture.crawl import CATEGORIES, CrawlOptions, crawl

    if source != "framer-marketplace":
        typer.echo(f"Unknown source {source!r}", err=True)
        raise typer.Exit(2)
    if category and category not in CATEGORIES:
        typer.echo(f"Warning: {category!r} is not a known category ({', '.join(CATEGORIES)})", err=True)
    opts = CrawlOptions(lists=tuple(x.strip() for x in lists.split(",") if x.strip()), category=category,
                        max_templates=max_templates, rate_limit_s=rate_limit, base_url=base_url,
                        skip={s.strip() for s in skip.split(",") if s.strip()})
    index = crawl(out, opts, log=(lambda *_: None) if as_json else typer.echo)
    if as_json:
        typer.echo(json.dumps(index, indent=2))
    else:
        ok = [t for t in index["templates"] if "sections" in t]
        typer.echo(f"\n{len(ok)}/{len(index['templates'])} templates captured → {index['dir']}")


@capture_app.command("verify")
def verify_cmd(
    capture_dir: Annotated[Path, typer.Argument(help="Folder of the original capture (has capture.json)")],
    rebuild_url: Annotated[str, typer.Argument(help="URL of the rebuilt section (local dev server)")],
    selector: Annotated[str, typer.Option("--selector", "-s", help="Selector of the rebuilt section")],
    max_edge_pct: Annotated[float, typer.Option(help="Max layout (edge) difference %")] = 3.0,
    min_ssim: Annotated[float, typer.Option(help="Minimum SSIM")] = 0.90,
    box_px: Annotated[float, typer.Option(help="Max element box difference, px")] = 2.0,
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Capture the rebuild the same way and compare: screenshots, element boxes, animation timings. Exit 1 on fail."""
    from section_forge.capture.verify import VerifyThresholds, verify

    r = verify(capture_dir, rebuild_url, selector, thresholds=VerifyThresholds(max_edge_pct, min_ssim, box_px))
    if as_json:
        typer.echo(json.dumps(r, indent=2))
    else:
        for bp, v in r["breakpoints"].items():
            d = v["diff"]
            typer.echo(f"{'✅' if v['passed'] else '❌'} {bp:>5}  layout-edge {d['edge_pct']}%  SSIM {d['ssim']}  box misses {len(v['box_misses'])}/{v['box_checked']}")
        if r["timing_misses"]:
            typer.echo(f"❌ timing: {r['timing_misses']}")
        typer.echo(("PASS" if r["passed"] else "FAIL") + f" → {r['rebuild']}")
    raise typer.Exit(0 if r["passed"] else 1)
