import gzip
import json
import urllib.request
from pathlib import Path

import pytest

from section_forge.build.briefs import section_brief
from section_forge.build.qa import _shingles, approved_media, media_urls
from section_forge.build.record import usage_plan
from section_forge.build.scaffold import TEMPLATE, site_content
from section_forge.build.serve import serve
from section_forge.build.tokens import fonts_ts, token_profile, tokens_css

ROLES = {"bg": "#F4F1EA", "surface": "#e9e5dd", "border": "#cfcabe", "text": "#0F1B2D", "text-muted": "#5b6573", "accent": "#E8673A",
         "accent-button": "#E8673A", "on-accent": "#0F1B2D", "accent-text": "#c1430e", "focus": "#e46437",
         "inverse-bg": "#0F1B2D", "inverse-text": "#F4F1EA"}

SYSTEM = {
    "project": "t", "density": "airy", "why": {},
    "fonts": {"display": {"family": "Geist", "import": "Geist"}, "body": {"family": "Source Sans 3", "import": "Source_Sans_3"}},
    "type": {"ratio": 1.25, "body_px": 18, "sizes_px": {"xs": 13, "sm": 14.4, "base": 18, "lg": 22.5, "xl": 28.1, "2xl": 35.2, "3xl": 43.9},
             "display": {"min_px": 40, "max_px": 64}},
    "space": {"base_px": 4, "container_px": 1168, "gutter_px": 20, "section_y": ["3.5rem", "6vw", "5rem"]},
    "radius": {"card_px": 16, "button": "8px"},
    "motion": {"fast_ms": 150, "ui_ms": 240, "enter_ms": 500, "ease_out": "cubic-bezier(0.16, 1, 0.3, 1)",
               "ease_in_out": "cubic-bezier(0.65, 0, 0.35, 1)", "stagger_ms": 60},
    "colors": ROLES,
}


# ---------- unit ----------

def test_tokens_css_uses_only_palette_roles():
    css = tokens_css(SYSTEM)
    assert "--color-*: initial;" in css  # Tailwind's default palette is cleared: only roles exist
    for role, hex_ in ROLES.items():
        assert f"--color-{role}: {hex_};" in css
    assert "--text-display: clamp(2.5rem, 1.5rem + 4vw, 4rem);" in css
    assert "--radius-card: 16px;" in css and "--section-y: clamp(3.5rem, 6vw, 5rem);" in css


def test_fonts_are_open_families_via_next_font():
    ts = fonts_ts(SYSTEM)
    assert 'from "next/font/google"' in ts and "Geist(" in ts and "Source_Sans_3(" in ts
    assert "--font-display-face" in ts and "--font-body-face" in ts


def test_token_profile_contrast_is_a_wcag_ratio():
    tp = token_profile(SYSTEM)
    assert 15 < tp["contrast"] < 17  # navy on cream
    assert tp["dark"] is False and tp["radius"] == 16 and tp["type_ratio"] == 1.25


def test_section_brief_joins_plan_and_spec():
    item = {"slot": "hero", "question": "What is it?", "section_id": "abc", "archetype": "hero", "source_template": "src",
            "variation_operators": ["media-swap"], "fit_notes": "Keep the split.", "content_mapping": {"cta": "Start free"},
            "risks": ["grid at 390"]}
    spec = {"verification": {"status": "passed"},
            "layout": {"1440": {"container_width": 1440, "content_inset": 120, "height": 760, "columns": 2, "background": "#fff"},
                       "390": {"container_width": 390, "content_inset": -30, "height": 900, "columns": 1, "background": "#fff"}},
            "tokens": {"type": {"t1": {"size": 72, "weight": 500, "line_height": 1, "tracking": -0.03, "case": "none", "count": 1,
                                       "family_metrics": {"category": "serif"}}}},
            "content_slots": [{"id": "heading", "type": "heading", "count": 1, "length": {"min": 10, "ideal": 30, "max": 50}}],
            "interactions": {"states": [{"state": "hover", "delta": {"transform": [0, 1]}, "transition": {"duration_ms": 200}}]},
            "accessibility": {"landmark": "section", "headings": [{"level": 1}], "contrast": []}}
    md = section_brief(2, item, spec, Path("/cap"), SYSTEM)
    assert "**Fit.** Keep the split." in md and "- cta: Start free" in md and "media-swap" in md
    assert "| 1440 | 1200 px | 120 px |" in md
    assert "| 390 | — (content spans past the inset) |" in md  # a nonsense inset isn't printed as a width
    assert "hover: transform over 200 ms" in md and "Never a source colour" in md


def test_site_content_is_the_briefs_words():
    brief = json.loads(Path("examples/briefs/paceline.json").read_text(encoding="utf-8"))
    c = site_content(brief)
    assert c["meta"]["title"] == "Paceline: On-call that doesn't burn out your engineers"
    assert c["meta"]["themeColor"] == "#F4F1EA" and c["product"] == brief["product"]


def test_usage_plan_shape_for_novelty():
    plan = {"pages": [{"route": "/", "sections": [{"section_id": "a", "slot": "hero", "variation_operators": ["mirror"]}]}]}
    up = usage_plan(plan, {"token_profile": {"radius": 16}})
    assert up == {"pages": {"home": [{"section_id": "a", "slot": "hero", "operators": ["mirror"]}]}, "token_profile": {"radius": 16}}


def test_shingles_catch_copied_runs_only():
    src = _shingles("Tessel turns workflows, data and AI agents into blocks your team can stack")
    assert _shingles("we said: turns workflows, data and AI agents into blocks!") & src
    assert not (_shingles("Fair rotations, quiet nights, and handoffs nobody forgets.") & src)


def test_template_has_the_stack():
    pkg = json.loads((TEMPLATE / "package.json").read_text(encoding="utf-8"))
    for dep in ("next", "react", "motion", "tailwindcss", "typescript", "lighthouse"):
        assert dep in pkg["dependencies"] or dep in pkg["devDependencies"]
    assert 'output: "export"' in (TEMPLATE / "next.config.ts").read_text(encoding="utf-8")
    # Motion is CSS-first: the template's helpers ship no JS animation, and every effect sits behind reduced motion.
    for f in ("src/app/layout.tsx", "src/components/ui/Reveal.tsx", "src/components/ui/FillIn.tsx"):
        assert "motion/react" not in (TEMPLATE / f).read_text(encoding="utf-8"), f
    css = (TEMPLATE / "src/app/globals.css").read_text(encoding="utf-8")
    for util in (".sv-rise", ".sv-pop", ".sv-parallax", "animation-timeline: view()", "prefers-reduced-motion: reduce"):
        assert util in css, util
    motion_css = css[css.index("Motion system"):]
    assert "opacity" not in motion_css.split("*/", 1)[1]   # never animate text opacity (QA gate: no dimmed text)


def test_serve_gzips_text_and_caches_hashed_assets(tmp_path):
    (tmp_path / "index.html").write_text("<!doctype html><title>x</title>" + "a" * 2000, encoding="utf-8")
    (tmp_path / "_next" / "static").mkdir(parents=True)
    (tmp_path / "_next" / "static" / "app.js").write_text("console.log(1)", encoding="utf-8")
    with serve(tmp_path) as url:
        r = urllib.request.urlopen(urllib.request.Request(url, headers={"Accept-Encoding": "gzip"}))
        assert r.headers["Content-Encoding"] == "gzip" and gzip.decompress(r.read()).startswith(b"<!doctype html>")
        r = urllib.request.urlopen(url + "_next/static/app.js")
        assert "immutable" in r.headers["Cache-Control"] and r.read() == b"console.log(1)"


# ---------- browser: negative controls for the QA gate ----------

BAD = """<!doctype html><html><head><title>t</title></head><body>
<a href="#main">Skip to content</a>
<main id="main"><h1>Hello</h1><h3>Skipped a level</h3>
<p style="opacity:0">Hidden until an animation that never runs</p>
<p>Lorem ipsum dolor sit amet.</p>
<a href="#nowhere">Broken anchor</a>
<img src="stock.jpg" alt="">
<p style="color:#bbb">Low contrast text that axe must catch on a white page.</p>
<div style="width:2000px">wide</div>
</main></body></html>"""

GOOD = """<!doctype html><html lang="en"><head><title>t</title><meta name="description" content="d">
<style>:focus-visible{outline:2px solid #e46437;outline-offset:3px} a{display:inline-block;padding:12px}</style></head><body>
<header><a href="#main">Skip to content</a><nav aria-label="Main"><a href="#a">A</a></nav></header>
<main id="main"><h1>Title</h1><h2 id="a">Section</h2><p>Plain text, fully visible.</p></main>
<footer><p>Footer</p></footer></body></html>"""


@pytest.fixture
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


def _site(tmp_path, html):
    (tmp_path / "index.html").write_text(html, encoding="utf-8")
    return tmp_path


@pytest.mark.browser
def test_gate_fails_a_bad_page(tmp_path, browser):
    from section_forge.build import qa
    with serve(_site(tmp_path, BAD)) as url:
        checks = {c["id"]: c for c in qa.axe(browser, url) + qa.overflow(browser, url) + qa.no_js(browser, url)
                  + qa.content(browser, url, None, {"assets": {"images": []}})}
    assert not checks["axe@1440"]["passed"]
    assert not checks["overflow.320-1920"]["passed"]
    assert not checks["content-without-js"]["passed"]
    s = checks["structure"]["measured"]
    assert not checks["structure"]["passed"] and s["heading_skips"] == ["h1→h3"] and "header" in s["missing_landmarks"] and not s["lang"]
    assert checks["anchors"]["measured"]["missing_targets"] == ["#nowhere"]
    assert set(checks["no-placeholder-copy"]["measured"]["found"]) >= {"Lorem", "ipsum"}
    assert not checks["no-unapproved-media"]["passed"]


@pytest.mark.browser
def test_gate_passes_a_clean_page(tmp_path, browser):
    from section_forge.build import qa
    with serve(_site(tmp_path, GOOD)) as url:
        checks = qa.axe(browser, url) + qa.overflow(browser, url) + qa.no_js(browser, url) + qa.reduced_motion(browser, url) \
                 + qa.content(browser, url, None, {"assets": {"images": []}})
        kb = qa.keyboard(browser, url)[0]
    assert all(c["passed"] for c in checks), [c for c in checks if not c["passed"]]
    assert kb["passed"] and kb["measured"]["reached"] == 2, kb


def test_media_urls_split_srcsets_and_backgrounds():
    got = media_urls(["http://x/images/a-768.avif", "/images/a-480.avif 480w, /images/a-768.avif 768w",
                      'background-image: url("/images/bg.webp")', None, "data:image/gif;base64,AA"])
    assert got == ["http://x/images/a-768.avif", "/images/a-480.avif", "/images/a-768.avif", "/images/bg.webp"]


def test_approved_media_reads_the_export_manifest(tmp_path):
    (tmp_path / "plan").mkdir()
    (tmp_path / "plan" / "image-manifest.export.json").write_text(json.dumps({"images": [
        {"file": "../app/public/images/hero-480.avif", "rights": "generated"},
        {"file": "../app/public/images/odd-480.avif", "rights": "unknown"}]}), encoding="utf-8")
    names = approved_media(tmp_path, {"assets": {"images": [{"path": "assets/logo.svg"}]}})
    assert names == {"hero-480.avif", "logo.svg"}
    assert approved_media(None, {}) == set()


SRCSET = """<!doctype html><html lang="en"><head><title>t</title><style>body{margin:0}</style></head><body>
<img id="p" alt="x" width="350" height="350" style="width:350px;height:350px" sizes="350px"
     srcset="{a} 768w">
<div role="tablist"><button role="tab" aria-selected="true">One</button><button role="tab" tabindex="-1">Two</button></div>
</body></html>"""


@pytest.mark.browser
def test_srcset_resolution_and_roving_tabindex(tmp_path, browser):
    """naturalWidth of a 768w candidate shown at 350px reads ≈350 (density-corrected); the audit must use 768.
    A tab with tabindex=-1 is not a Tab stop."""
    from PIL import Image
    from section_forge.build import qa
    from section_forge.image_audit.rendered import audit_page
    Image.new("RGB", (768, 768), "#8a6").save(tmp_path / "a.png")
    _site(tmp_path, SRCSET.replace("{a}", "a.png"))
    with serve(tmp_path) as url:
        ctx = browser.new_context(viewport={"width": 390, "height": 800}, device_scale_factor=2)
        page = ctx.new_page(); page.goto(url, wait_until="networkidle")
        res = audit_page(page)
        natural = page.evaluate("document.getElementById('p').naturalWidth"); ctx.close()
        focusables = browser.new_page(); focusables.goto(url)
        n = focusables.evaluate(qa.JS_FOCUSABLES); focusables.close()
    assert natural < 400  # the trap: density-corrected
    fails = [f for f in res["findings"] if f.get("check") == "resolution" and f.get("status") == "fail"]
    assert not fails, fails
    assert n == 1


@pytest.mark.browser
def test_a_radio_group_is_one_tab_stop_and_tab_reaches_every_counted_stop(browser):
    """Tab enters a native radio group once (arrow keys move inside it), so the gate counts one stop per group;
    the stops it counts are exactly the ones Tab reaches."""
    from section_forge.build import qa
    page = browser.new_page()
    page.set_content("""<a href="#a">a</a><fieldset><input type=radio name=s id=x><input type=radio name=s checked id=y>
      <input type=radio name=s id=z></fieldset><input type=radio name=t><input type=radio name=t><button>b</button>""")
    n = page.evaluate(qa.JS_FOCUSABLES)
    reached = []
    for _ in range(n + 2):
        page.keyboard.press("Tab")
        i = page.evaluate("document.activeElement.dataset.qaI")
        if i is None or i in reached:
            break
        reached.append(i)
    page.close()
    assert n == 4  # link, the checked radio of s, the first radio of t, button
    assert len(reached) == n


def test_contrast_serif_is_a_serif_display_with_a_serif_fallback(tmp_path):
    from section_forge.build.tokens import FONTS, _fallback
    family, imp, notes = FONTS["contrast-serif"]
    system = {"fonts": {"display": {"family": family, "import": imp, "generic": "serif" if "serif" in notes else "sans-serif"},
                        "body": {"family": "Manrope", "import": "Manrope", "generic": "sans-serif"}}}
    ts = fonts_ts(system)
    assert "Playfair_Display(" in ts and "Manrope(" in ts
    assert _fallback(system["fonts"]["display"]) == "ui-serif, Georgia, serif"


def test_fonts_ts_names_the_weight_of_one_weight_families():
    from section_forge.build.tokens import FONTS, fonts_ts

    fam = lambda p: {"family": FONTS[p][0], "import": FONTS[p][1], "generic": "serif",
                     **({"options": FONTS[p][3]} if len(FONTS[p]) > 3 else {})}
    ts = fonts_ts({"fonts": {"display": fam("sign-serif"), "body": fam("sturdy-grotesk")}})
    assert 'Young_Serif({ subsets: ["latin"], weight: "400", display: "swap"' in ts
    assert 'Archivo({ subsets: ["latin"], display: "swap"' in ts      # variable: no weight
    assert "import { Archivo, Young_Serif }" in ts


def test_finish_rows_have_no_allowance_for_broken_details():
    from section_forge.build.review import finish_rows
    clean = {"overflow": [], "collisions": [], "clipped": [], "shadowed_display": [], "caps_headings": ["h1"], "headings": 6}
    assert all(ok for _, _, ok in finish_rows({1440: clean, 390: clean}))
    broken = {**clean, "overflow": ['dd "1,400+" out of div']}
    rows = {label: ok for label, _, ok in finish_rows({1440: clean, 390: broken})}
    assert rows["Text overflowing its box"] is False
    assert not all(ok for _, _, ok in finish_rows({1440: {**clean, "caps_headings": ["a", "b", "c"]}}))


@pytest.mark.browser
@pytest.mark.parametrize("page, expect", [
    ("broken", {"overflow": 1, "collisions": 1, "clipped": 1, "shadowed_display": 3, "caps_headings": 3}),
    # collage sticker over a giant word, a stacked deck, a marquee window, tight stacked display lines, closed FAQ
    # answers, a sticky header and a small caps label: none of them is a defect
    ("clean", {"overflow": 0, "collisions": 0, "clipped": 0, "shadowed_display": 0, "caps_headings": 0}),
])
def test_finish_finds_broken_details_and_spares_designed_overlaps(fixture_server, page, expect):
    from playwright.sync_api import sync_playwright
    from section_forge.build.review import JS_FINISH
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_context(viewport={"width": 1000, "height": 700}).new_page()
        pg.goto(f"{fixture_server}/finish/{page}.html")
        pg.evaluate("scrollTo(0, 400)")   # measured from the top whatever the scroll position
        found = pg.evaluate(JS_FINISH)
        b.close()
    assert {k: len(found[k]) for k in expect} == expect, found


@pytest.mark.browser
def test_review_counts_pinned_scenes_but_not_sticky_headings(browser):
    """A pinned story scene is a tall section holding a sticky stage most of a viewport high (docs/design-verdicts.md)."""
    from section_forge.build import review
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.set_content("""<body style="margin:0;font-size:18px"><main>
      <section id="hero" style="height:2400px"><div style="position:sticky;top:0;height:100vh"><h1 style="font-size:160px">Title</h1></div></section>
      <section id="faq" style="height:2000px"><h2 style="position:sticky;top:0">Asked at the counter</h2></section>
      <section id="short" style="height:600px;background:#fb8c68"><div style="position:sticky;top:0;height:100vh"></div></section>
      </main></body>""")
    c = page.evaluate(review.JS_CREATIVE)
    page.close()
    assert c["pinned_scenes"] == 1
    assert review.accent_fields(c["band_colours"], "#fb8c68") == 1
