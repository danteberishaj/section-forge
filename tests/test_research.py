"""Design research pipeline: slots, mood, gap-only crawling, composition rules, plan output. No network."""

import copy
import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from section_forge.cli import app
from section_forge.library import ingest, novelty
from section_forge.library.db import Library
from section_forge.research import brief as B
from section_forge.research.compose import PickError, compose, plan_for_novelty
from section_forge.research.gather import gather
from section_forge.research.pipeline import run, validate_plan
from test_library import make_page, outline

ROOT = Path(__file__).resolve().parents[1]
PACELINE = ROOT / "examples" / "briefs" / "paceline.json"

SMALL_SLOTS = ["hero", "overview", "testimonials", "pricing", "cta"]
LOOKS = [{"dark": True}, {}, {"dense": True}, {"accent": "#2a7"}, {"dark": True, "dense": True}, {"accent": "#c52"},
         {}, {"dark": True, "accent": "#36f"}, {"dense": True, "accent": "#a3c"}, {}]


@pytest.fixture
def paceline():
    return B.load_brief(PACELINE)


@pytest.fixture
def small(paceline):
    b = copy.deepcopy(paceline)
    b["pages"] = [{"route": "/", "required_slots": SMALL_SLOTS}]
    return b


@pytest.fixture
def lib(tmp_path, monkeypatch):
    monkeypatch.setenv("SF_DATA", str(tmp_path / "data"))
    with Library() as l:
        yield l


def template_page(tmp, slug, i):
    look = LOOKS[i % len(LOOKS)]
    return make_page(tmp, slug, [
        ("hero", outline("Promise", h1=1, words=25 + i, images=1), look),
        ("features", outline("Why", h3=3 + i % 2, words=70 + i, images=3), look),
        ("testimonials", outline("Words", words=60, quote=True), look),
        ("pricing", outline("Plans", h3=3, words=60, price=True), {**look, "dense": True}),
        ("cta", outline("Start", words=12), look),
    ])


class FakeCrawler:
    """Stands in for `sf capture crawl`: each call 'captures' n new templates as a crawl run folder."""

    def __init__(self, tmp, available=20):
        self.tmp, self.calls, self.next, self.available = tmp, [], 0, available

    def __call__(self, lists, category, n, skip):
        self.calls.append({"lists": lists, "category": category, "n": n, "skip": set(skip)})
        run = self.tmp / f"run{len(self.calls)}"
        run.mkdir(parents=True)
        templates = []
        while len(templates) < n and self.next < self.available:
            slug = f"tpl{self.next:02d}"
            self.next += 1
            if slug in skip:
                continue
            template_page(run, slug, self.next)
            templates.append({"slug": slug, "preview_url": f"https://{slug}.framer.website/", "sections": [{}], "ranks": {"trending": self.next}})
        (run / "index.json").write_text(json.dumps({"templates": templates}), encoding="utf-8")
        return run if templates else None


def seed(lib, tmp, n):
    for i in range(n):
        d = template_page(tmp / "seed", f"seed{i}", i + 3)
        ingest.ingest_segments(lib, d, f"https://seed{i}.framer.website/", {"slug": f"seed{i}"})


# ---------- slots & mood ----------

def test_paceline_slots_follow_the_saas_arc(paceline):
    d = B.derive_slots(paceline)
    names = [s.slot for s in d["pages"]["/"]]
    assert names == ["nav", "hero", "trust", "problem", "overview", "features", "how-it-works", "stats", "testimonials",
                     "integrations", "pricing", "faq", "cta", "footer"]
    by = {s.slot: s for s in d["pages"]["/"]}
    assert by["overview"].content_shape["items"] == 3 and by["features"].content_shape["items"] == 3  # 6 features split 3 + 3
    assert by["pricing"].content_shape["price"] is True and by["pricing"].interaction == "toggle"
    assert by["faq"].interaction == "accordion" and by["trust"].content_shape["items"] == 6
    assert B.site_type(paceline) == ("software", "saas")


def test_slots_without_content_are_left_out(paceline):
    b = copy.deepcopy(paceline)
    b["product"]["proof"] = {}
    b["product"].pop("problem")
    b["proof_permissions"] = {"testimonials": False}
    d = B.derive_slots(b)
    names = [s.slot for s in d["pages"]["/"]]
    assert not {"trust", "stats", "testimonials", "problem"} & set(names)
    assert {x["slot"] for x in d["dropped"]} == {"trust", "stats", "testimonials", "problem"}


def test_required_slots_override_and_unknown_slot(small):
    assert [s.slot for s in B.derive_slots(small)["pages"]["/"]] == SMALL_SLOTS
    small["pages"][0]["required_slots"] = ["hero", "carousel"]
    with pytest.raises(ValueError, match="unknown slot"):
        B.derive_slots(small)


def test_mood_tags_from_brand_and_direction(paceline):
    want, avoid = B.mood_tags(paceline)
    assert {"airy", "muted", "warm"} <= set(want) and {"vivid", "cool"} <= set(avoid)
    assert B.mood_tags(paceline, {"mood_tags": ["dark"], "avoid_tags": ["dense"]}) == (["dark"], ["dense"])


def test_invalid_brief_is_rejected(tmp_path, paceline):
    b = copy.deepcopy(paceline)
    del b["product"]["one_liner"]
    f = tmp_path / "brief.json"
    f.write_text(json.dumps(b), encoding="utf-8")
    with pytest.raises(ValueError, match="one_liner"):
        B.load_brief(f)


# ---------- gather: crawl only for gaps ----------

def test_crawls_only_while_there_are_gaps(lib, tmp_path, small):
    seed(lib, tmp_path, 2)
    slots = B.derive_slots(small)["pages"]["/"]
    crawler = FakeCrawler(tmp_path / "crawls")
    g = gather(lib, slots, project_id="p", mood=[], avoid=[], framer_category="software", crawl=crawler, budget=10, batch=2)
    assert g["gaps_before"] and not g["gaps_after"]
    assert g["crawled_templates"] == 4                     # 2 seeded + 4 crawled = 6 candidates per slot → stop
    assert crawler.calls[0]["category"] == "software"      # brief's category first
    assert crawler.calls[1]["skip"] >= {"seed0", "seed1", "tpl00", "tpl01"}   # never re-crawl what the library has

    again = FakeCrawler(tmp_path / "crawls2")
    g2 = gather(lib, slots, project_id="p", mood=[], avoid=[], framer_category="software", crawl=again)
    assert not g2["gaps_before"] and again.calls == []     # nothing missing → no crawl at all


def test_crawl_budget_and_exhausted_feeds(lib, tmp_path, small):
    slots = B.derive_slots(small)["pages"]["/"]
    capped = gather(lib, slots, project_id="p", mood=[], avoid=[], framer_category=None, crawl=FakeCrawler(tmp_path / "a"), budget=3)
    assert capped["crawled_templates"] == 3 and capped["gaps_after"]
    dry = FakeCrawler(tmp_path / "b", available=0)
    g = gather(lib, slots, project_id="p", mood=[], avoid=[], framer_category="software", crawl=dry, budget=6)
    assert [c["category"] for c in dry.calls] == ["software", None, None]   # category, trending, best, then give up


# ---------- compose ----------

def test_compose_respects_page_rules_and_validates(lib, tmp_path, small):
    seed(lib, tmp_path, 7)
    slots = B.derive_slots(small)["pages"]
    plan = compose(lib, slots, brief=small, project_id="p", mood=["dark"], avoid=["vivid"])
    secs = plan["pages"][0]["sections"]
    assert [s["slot"] for s in secs] == SMALL_SLOTS
    sources = [s["source_site"] for s in secs]
    assert len(set(sources)) >= 3 and max(sources.count(x) for x in sources) / len(sources) <= 0.4
    assert all(a != b for a, b in zip(sources, sources[1:]))  # neighbours come from different sites here
    assert plan["novelty"]["passed"] and not B.validate(plan, "section-plan.schema.json")
    pricing = next(s for s in secs if s["slot"] == "pricing")
    assert pricing["capacity"] == {"source_items": 3, "brief_items": 3} and pricing["alternates"]


def test_picks_ratings_and_fit_notes(lib, tmp_path, small):
    seed(lib, tmp_path, 7)
    slots = B.derive_slots(small)["pages"]
    first = compose(lib, slots, brief=small, project_id="p", mood=[], avoid=[])
    hero = first["pages"][0]["sections"][0]
    ingest.rate_section(lib, hero["section_id"], score=40, notes="two equal CTAs")
    second = compose(lib, slots, brief=small, project_id="p", mood=[], avoid=[])
    assert second["pages"][0]["sections"][0]["section_id"] != hero["section_id"]      # rubric < 65 → last resort
    forced = compose(lib, slots, brief=small, project_id="p", mood=[], avoid=[], picks={"hero": hero["section_id"]})
    h = forced["pages"][0]["sections"][0]
    assert h["section_id"] == hero["section_id"] and h["picked_by"] == "user" and h["score"] == 40
    with pytest.raises(PickError, match="not a hero"):
        compose(lib, slots, brief=small, project_id="p", mood=[], avoid=[], picks={"hero": "nope"})
    overview = next(s for s in first["pages"][0]["sections"] if s["slot"] == "overview")
    if overview["capacity"]["source_items"] != 3:
        assert "re-grid" in overview["variation_operators"]
    assert overview["content_mapping"]["items"].startswith("Fair rotations")


def test_a_users_pick_is_reserved_for_its_slot(lib, tmp_path, small):
    seed(lib, tmp_path, 7)
    small["pages"][0]["required_slots"] = ["hero", "overview", "features", "cta"]   # overview and features share archetypes
    slots = B.derive_slots(small)["pages"]
    auto = {s["slot"]: s["section_id"] for s in compose(lib, slots, brief=small, project_id="p", mood=[], avoid=[])["pages"][0]["sections"]}
    plan = compose(lib, slots, brief=small, project_id="p", mood=[], avoid=[], picks={"features": auto["overview"]})
    got = {s["slot"]: s["section_id"] for s in plan["pages"][0]["sections"]}
    assert got["features"] == auto["overview"] and got["overview"] != auto["overview"]


def test_novelty_swaps_away_from_a_past_build(lib, tmp_path, small):
    seed(lib, tmp_path, 9)
    slots = B.derive_slots(small)["pages"]
    past = compose(lib, slots, brief=small, project_id="old", mood=[], avoid=[])
    novelty.record_usage(lib, "old", plan_for_novelty(past))
    # Same brief, new project, a threshold the identical plan can't meet unless sections change.
    plan = compose(lib, slots, brief=small, project_id="new", mood=[], avoid=[], tau=0.5)
    old_ids = {s["section_id"] for s in past["pages"][0]["sections"]}
    new_ids = {s["section_id"] for s in plan["pages"][0]["sections"]}
    assert not old_ids & new_ids   # used in a recent project → excluded outright
    assert plan["novelty"]["closest_project"] == "old" and plan["novelty"]["compared"] == 1


# ---------- pipeline & CLI ----------

def test_run_writes_a_valid_plan(lib, tmp_path, small):
    f = tmp_path / "proj" / "paceline" / "brief.json"
    f.parent.mkdir(parents=True)
    f.write_text(json.dumps(small), encoding="utf-8")
    r = run(f, crawl_fn=FakeCrawler(tmp_path / "crawls"), budget=8, log=lambda *_: None)
    d = Path(r["plan_dir"])
    assert d == f.parent / "plan"
    for name in ("section-plan.json", "section-plan.md", "image-report.md", "candidates.json"):
        assert (d / name).exists(), name
    assert validate_plan(d / "section-plan.json") == []
    assert r["plan"]["research"]["crawled_templates"] >= 6 and not r["plan"]["research"]["gaps_after"]
    assert len(list((d / "candidates").glob("*.jpg"))) == len(SMALL_SLOTS)
    md = (d / "section-plan.md").read_text(encoding="utf-8")
    assert "hero → overview → testimonials → pricing → cta" in md and "thumbs/00-hero.jpg" in md
    assert "photo | optional, none" in (d / "image-report.md").read_text(encoding="utf-8")


def test_cli_slots_and_validate(tmp_path):
    runner = CliRunner()
    r = runner.invoke(app, ["research", "slots", str(PACELINE)])
    assert r.exit_code == 0 and "how-it-works" in r.output and "software" in r.output
    bad = tmp_path / "plan.json"
    bad.write_text(json.dumps({"project": "x", "pages": []}), encoding="utf-8")
    r = runner.invoke(app, ["research", "validate", str(bad)])
    assert r.exit_code == 1 and "novelty" in r.output
