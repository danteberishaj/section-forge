"""Section Library: features, ingest, search rules, novelty, coverage. Synthetic pages, no browser."""

import json

import pytest
from PIL import Image, ImageDraw

from section_forge.library import features as F
from section_forge.library import ingest, novelty, search
from section_forge.library.db import Library


# ---------- helpers: fake segmented pages ----------

def shot(path, dark=False, dense=False, accent=None, w=1440, h=700):
    bg, fg = ("#0b0d12", "#e8e8ea") if dark else ("#ffffff", "#111111")
    img = Image.new("RGB", (w, h), bg)
    d = ImageDraw.Draw(img)
    d.rectangle((120, 80, 900, 150), fill=fg)                      # headline block
    if dense:
        for row in range(6):
            for col in range(4):
                x, y = 120 + col * 300, 220 + row * 75
                d.rectangle((x, y, x + 260, y + 55), outline=fg, width=2)
                d.line((x + 10, y + 20, x + 200, y + 20), fill=fg, width=2)
    if accent:
        d.rectangle((120, h - 140, 360, h - 80), fill=accent)
    img.save(path)


def outline(heading="Title", h3=0, words=40, images=0, buttons=1, price=False, quote=False, inputs=0, h1=0):
    heads = [{"level": 2, "text": heading}] + [{"level": 3, "text": f"Item {i}"} for i in range(h3)]
    return {"heading": heading, "headings": heads, "h1": h1, "images": images, "videos": 0, "svgs": 0, "buttons": buttons,
            "links": buttons, "inputs": inputs, "lists": 0, "words": words, "has_price": price, "has_quote": quote, "has_details": False}


def make_page(tmp, name, sections):
    """sections: list of (archetype, outline, shot kwargs). Returns the segment folder."""
    d = tmp / name
    d.mkdir(parents=True, exist_ok=True)
    out = []
    for i, (arch, ol, look) in enumerate(sections):
        png = f"section-{i:02d}-{arch}.png"
        shot(d / png, **look)
        out.append({"index": i, "selector": f"#s{i}", "tag": "section", "role": None, "name": f"{arch.title()} Section",
                    "fixed": False, "box": {"x": 0, "y": i * 700, "w": 1440, "h": 700}, "outline": ol,
                    "archetype": arch, "archetype_by": "name", "screenshot": png})
    (d / "sections.json").write_text(json.dumps({"page": {"vw": 1440}, "sections": out}), encoding="utf-8")
    return d


@pytest.fixture
def lib(tmp_path, monkeypatch):
    monkeypatch.setenv("SF_DATA", str(tmp_path / "data"))
    with Library() as l:
        yield l


def site(lib, tmp, name, *, dark=False, dense=False, accent=None, pricing_price=True):
    d = make_page(tmp, name, [
        ("hero", outline("Big promise", h1=1, words=25, images=1), {"dark": dark, "accent": accent}),
        ("features", outline("Why us", h3=3, words=90), {"dark": dark, "dense": dense}),
        ("pricing", outline("Plans", h3=3, words=80, price=pricing_price), {"dark": dark, "dense": True}),
        ("testimonials", outline("Kind words", words=60, quote=True), {"dark": dark}),
        ("cta", outline("Start today", words=12), {"dark": dark, "accent": accent or "#ff5a1f"}),
    ])
    return ingest.ingest_segments(lib, d, f"https://{name}.framer.website/", {"slug": name, "ranks": {"best": 3}})


def ids_by_arch(lib, source_url):
    rows = lib.db.execute("SELECT s.id, s.archetype FROM section s JOIN source_site src ON src.id=s.source_site_id WHERE src.url=?",
                          (ingest.norm_url(source_url),)).fetchall()
    return {r["archetype"]: r["id"] for r in rows}


# ---------- features ----------

def test_visual_tags_and_similarity(tmp_path):
    shot(tmp_path / "a.png", dark=True)
    shot(tmp_path / "b.png", dark=False, dense=True)
    a, b = F.visual_features(tmp_path / "a.png"), F.visual_features(tmp_path / "b.png")
    assert "dark" in F.visual_tags(a) and "airy" in F.visual_tags(a)
    assert "light" in F.visual_tags(b) and "dense" in F.visual_tags(b)
    assert F.visual_similarity(a, a) == pytest.approx(1.0)
    assert F.visual_similarity(a, b) < 0.6


def test_content_fit_prefers_matching_shape():
    three_cards_price = F.content_vector(F.content_shape(outline(h3=3, words=80, price=True)))
    lone_quote = F.content_vector(F.content_shape(outline(words=30, quote=True)))
    want = {"items": 3, "price": True, "words": 70}
    assert F.content_fit(want, three_cards_price) > F.content_fit(want, lone_quote) + 0.3


# ---------- ingest ----------

def test_ingest_is_idempotent_and_prunes_resegmented_pages(lib, tmp_path):
    site(lib, tmp_path, "alpha")
    site(lib, tmp_path, "alpha")
    assert lib.db.execute("SELECT COUNT(*) FROM section").fetchone()[0] == 5
    # The page is re-segmented with fewer sections: the dropped one disappears (it was never used or rated)…
    d = make_page(tmp_path, "alpha-v2", [("hero", outline(h1=1), {}), ("features", outline(h3=3), {})])
    ingest.ingest_segments(lib, d, "https://alpha.framer.website/")
    assert lib.db.execute("SELECT COUNT(*) FROM section").fetchone()[0] == 2
    assert lib.db.execute("SELECT COUNT(*) FROM section_vector").fetchone()[0] == 8   # visual, structure, content, expressive × 2


def test_rating_and_manual_archetype_survive_reingest(lib, tmp_path):
    site(lib, tmp_path, "alpha")
    sid = ids_by_arch(lib, "https://alpha.framer.website")["features"]
    ingest.rate_section(lib, sid, score=88, notes="clear 3-up", tags=["editorial"], archetype="services")
    site(lib, tmp_path, "alpha")
    s = lib.section(sid)
    assert s["archetype"] == "services" and s["rubric_score"] == 88 and "editorial" in s["tags"]["agent"]


# ---------- search ----------

def test_search_filters_scores_and_explains(lib, tmp_path):
    site(lib, tmp_path, "alpha", dark=True)
    site(lib, tmp_path, "beta", pricing_price=False)
    r = search.search_sections(lib, "pricing", content_shape={"items": 3, "price": True}, mood=["dark"])
    assert [c["archetype"] for c in r["candidates"]] == ["pricing", "pricing"]
    top = r["candidates"][0]
    assert top["source"]["template"] == "alpha"           # dark + has prices
    assert top["components"]["fit"] > r["candidates"][1]["components"]["fit"]
    assert r["gap"] is True                                 # only 2 candidates


def test_recent_projects_are_excluded_then_decay(lib, tmp_path):
    for n in ("alpha", "beta", "gamma"):
        site(lib, tmp_path, n)
    a = ids_by_arch(lib, "https://alpha.framer.website")
    b = ids_by_arch(lib, "https://beta.framer.website")
    novelty.record_usage(lib, "p1", {"pages": {"home": [a["hero"]]}})
    r = search.search_sections(lib, "hero", project_id="new")
    assert a["hero"] not in [c["section_id"] for c in r["candidates"]] and r["excluded"]["used_recently"] == 1
    for i in range(2, 7):  # five newer projects push p1 out of the last K=5
        novelty.record_usage(lib, f"p{i}", {"pages": {"home": [b["cta"]]}})
    r = search.search_sections(lib, "hero", project_id="new")
    hero = next(c for c in r["candidates"] if c["section_id"] == a["hero"])
    assert hero["components"]["usage_penalty"] > 0.9       # allowed again, but penalised


def test_source_cap_and_mmr(lib, tmp_path):
    site(lib, tmp_path, "alpha", dark=True)
    site(lib, tmp_path, "beta", dark=True)
    site(lib, tmp_path, "gamma", dense=True)
    a = ids_by_arch(lib, "https://alpha.framer.website")
    # Two alpha sections already in a 5-section plan: a third would be 60% > 40%.
    r = search.search_sections(lib, "features", selected=[a["hero"], a["pricing"]], plan_size=5)
    assert all(c["source"]["template"] != "alpha" for c in r["candidates"]) and r["excluded"]["source_cap"] == 1
    # MMR: with beta's dark features chosen as a neighbour, gamma's different-looking section ranks first.
    b = ids_by_arch(lib, "https://beta.framer.website")
    r = search.search_sections(lib, "features", selected=[b["hero"]], plan_size=7)
    sims = {c["source"]["template"]: c["components"]["similarity_to_selected"] for c in r["candidates"]}
    assert sims["gamma"] < sims["alpha"]


# ---------- novelty ----------

def plan_from(lib, sources):
    """One page, sections taken round-robin from the given sources."""
    order = ["hero", "features", "pricing", "testimonials", "cta"]
    by = [ids_by_arch(lib, f"https://{s}.framer.website") for s in sources]
    return {"pages": {"home": [{"section_id": by[i % len(by)][a], "slot": a} for i, a in enumerate(order)]}}


def test_novelty_flags_near_copies_and_rules(lib, tmp_path):
    for n, dark in (("alpha", True), ("beta", True), ("gamma", False), ("delta", False), ("eps", False)):
        site(lib, tmp_path, n, dark=dark, dense=not dark)
    first = plan_from(lib, ["alpha", "beta", "gamma"])
    assert novelty.check_novelty(lib, "p1", first)["novelty"] == 1.0   # nothing to compare yet
    novelty.record_usage(lib, "p1", first, category="saas")

    same = novelty.check_novelty(lib, "p2", first)
    assert not same["ok"] and same["novelty"] < 0.1
    assert any(p["rule"] == "used_in_recent_project" for p in same["rule_problems"])
    assert same["suggest_swap"]["section_id"] in [it["section_id"] for it in first["pages"]["home"]]

    different = plan_from(lib, ["delta", "eps", "gamma"])
    other = novelty.check_novelty(lib, "p2", different)
    assert other["novelty"] > same["novelty"] + 0.2
    # same order of archetypes → sequence distance 0; the difference comes from sections, sources and layout
    assert other["nearest"]["distance"]["sequence"] == 0

    lopsided = plan_from(lib, ["delta", "eps"])
    rules = {p["rule"] for p in novelty.check_novelty(lib, "p3", lopsided)["rule_problems"]}
    assert {"min_sources_per_page", "max_source_share"} <= rules


def test_token_profile_counts_toward_distance(lib, tmp_path):
    for n in ("alpha", "beta", "gamma"):
        site(lib, tmp_path, n)
    plan = plan_from(lib, ["alpha", "beta", "gamma"])
    a = {**plan, "token_profile": {"type_ratio": 1.25, "spacing_base": 8, "radius": 4, "color_temp": -0.5, "contrast": 15, "motion": "none", "dark": 1}}
    b = {**plan, "token_profile": {"type_ratio": 1.6, "spacing_base": 4, "radius": 24, "color_temp": 0.6, "contrast": 7, "motion": "rich", "dark": 0}}
    fa, fb = novelty.fingerprint(lib, a), novelty.fingerprint(lib, b)
    d = novelty.distance(fa, fb)
    assert d["tokens"] > 0.7 and d["combined"] > novelty.distance(fa, fa)["combined"]


# ---------- coverage ----------

def test_coverage_report_lists_gaps(lib, tmp_path):
    for n in ("alpha", "beta", "gamma"):
        site(lib, tmp_path, n)
    r = search.coverage_report(lib, min_candidates=3)
    assert r["archetypes"]["hero"]["eligible"] == 3 and not r["archetypes"]["hero"]["gap"]
    assert "faq" in r["gaps"] and "hero" not in r["gaps"]
    assert r["totals"] == {"sections": 15, "sources": 3}
