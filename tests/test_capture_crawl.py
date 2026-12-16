import json

import pytest
from playwright.sync_api import sync_playwright

from section_forge.capture.crawl import CrawlOptions, crawl, list_url
from section_forge.capture.segment import guess_archetype, segment_page
from section_forge.capture.verify import verify
from section_forge.capture.section import CaptureOptions, capture_section


def test_list_urls_and_aliases():
    assert list_url("trending", None, "https://www.framer.com") == "https://www.framer.com/marketplace/templates/"
    assert list_url("top-rated", None, "https://www.framer.com").endswith("/explore/best/")
    assert list_url("best", "agency", "https://www.framer.com").endswith("/categories/agency/")
    with pytest.raises(ValueError):
        list_url("nope", None, "https://www.framer.com")


def test_archetype_from_structure():
    seg = {"tag": "section", "role": None, "name": None, "fixed": False, "box": {"h": 500},
           "outline": {"heading": "Pick a plan", "headings": [{"level": 2, "text": "Pick a plan"}], "h1": 0, "images": 0,
                       "videos": 0, "svgs": 0, "buttons": 0, "links": 0, "inputs": 0, "lists": 0, "words": 20,
                       "has_price": True, "has_quote": False, "has_details": False}}
    assert guess_archetype(seg, 3, 6)[0] == "pricing"


@pytest.mark.browser
@pytest.mark.parametrize("preview,expected", [
    ("alpha", ["nav", "hero", "logos", "work", "testimonials", "pricing", "footer"]),
    ("beta", ["nav", "hero", "faq", "pricing", "testimonials", "footer"]),
])
def test_segment_previews(fixture_server, preview, expected):
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={"width": 1440, "height": 900})
        page.goto(f"{fixture_server}/previews/{preview}/index.html")
        segs, meta = segment_page(page)
        # selectors must point back at the same blocks
        for s in segs:
            assert page.locator(s["selector"]).count() == 1, s["selector"]
        b.close()
    assert [s["archetype"] for s in segs] == expected


@pytest.mark.browser
def test_crawl_fixture_marketplace(fixture_server, tmp_path):
    opts = CrawlOptions(lists=("trending", "top-rated"), max_templates=3, rate_limit_s=0, base_url=fixture_server, skip={"zeta"})
    index = crawl(tmp_path, opts, log=lambda *_: None)
    slugs = [t["slug"] for t in index["templates"]]
    assert slugs == ["alpha", "beta", "gamma"]  # list order, de-duplicated
    by = {t["slug"]: t for t in index["templates"]}
    assert by["alpha"]["list"] == "trending" and by["gamma"]["list"] == "top-rated"
    assert by["alpha"]["name"] == "Alpha" and by["alpha"]["price"] == "Free" and by["alpha"]["creator"] == "Some Creator"
    assert by["gamma"]["error"] == "no preview link"
    assert len(by["alpha"]["sections"]) == 7
    run = tmp_path / next(p.name for p in tmp_path.iterdir())
    assert json.loads((run / "index.json").read_text(encoding="utf-8"))["templates"]
    shots = list((run / "alpha").glob("section-*.png"))
    assert len(shots) == 7
    assert by["beta"]["ranks"] == {"trending": 2, "best": 1}

    # crawl → library
    from section_forge.library.db import Library
    from section_forge.library.ingest import ingest_crawl
    from section_forge.library.search import search_sections
    with Library(tmp_path / "lib") as lib:
        r = ingest_crawl(lib, run)
        assert len(r["sources"]) == 2 and len(r["sections"]) == 7 + 6
        assert lib.source(r["sources"][1])["lists"] == {"trending": 2, "best": 1}
        found = search_sections(lib, "pricing")
        assert {c["source"]["template"] for c in found["candidates"]} == {"alpha", "beta"}


@pytest.mark.browser
def test_verify_self_passes_and_shift_fails(fixture_server, tmp_path):
    url = f"{fixture_server}/capture/page.html"
    orig = capture_section(url, "#features", tmp_path / "orig",
                           CaptureOptions(breakpoints=(1024, 390), states=False, a11y=False, stress=False))
    same = verify(orig.dir, url, "#features", tmp_path / "same")
    assert same["passed"], same
    shifted = verify(orig.dir, f"{fixture_server}/capture/page-shifted.html", "#features", tmp_path / "shifted")
    assert not shifted["passed"]
    assert shifted["breakpoints"]["1024"]["box_misses"]
