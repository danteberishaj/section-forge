"""Creativity: expressiveness measure, boldness in search and composition, concepts, briefs and the review scorecard."""

import json
import sqlite3
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

from section_forge.build.briefs import concept_section, section_brief
from section_forge import verdicts as V
from section_forge.build.review import accent_fields, creativity_rows, rated_rows
from section_forge.build.tokens import tokens_css
from section_forge.library import expressive as X
from section_forge.library import ingest
from section_forge.library.db import Library
from section_forge.library.search import search_sections
from section_forge.research import brief as B
from section_forge.research import concept as CO
from section_forge.research import creative as CR
from section_forge.research.brief import Slot
from section_forge.research.compose import compose, enforce_creative
from test_build import SYSTEM
from test_library import make_page, outline
from test_research import seed

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def lib(tmp_path, monkeypatch):
    monkeypatch.setenv("SF_DATA", str(tmp_path / "data"))
    with Library() as l:
        yield l


def plain_png(path: Path) -> Path:
    """A quiet section: pale ground, a centred heading and rows of small grey 'text'."""
    im = Image.new("RGB", (1440, 800), "#f7f7f5")
    d = ImageDraw.Draw(im)
    d.rectangle((560, 120, 880, 150), fill="#333333")
    for y in range(220, 700, 18):
        for x in range(200, 1240, 260):
            d.rectangle((x, y, x + 200, y + 6), fill="#9a9a9a")
    im.save(path)
    return path


def bold_png(path: Path) -> Path:
    """A set piece: a saturated field, a giant dark word-shape on one side and a big tilted photo block."""
    im = Image.new("RGB", (1440, 800), "#ff5a1f")
    d = ImageDraw.Draw(im)
    for i, x in enumerate(range(60, 900, 170)):
        d.rectangle((x, 140 + (i % 2) * 40, x + 130, 560), fill="#14110f")
    d.polygon([(980, 180), (1380, 120), (1420, 640), (1020, 700)], fill="#3b82f6")
    im.save(path)
    return path


# ---------- expressiveness ----------

def test_bold_sections_score_above_plain_ones(tmp_path):
    plain = X.raw_features(plain_png(tmp_path / "plain.png"))
    bold = X.raw_features(bold_png(tmp_path / "bold.png"))
    assert plain.shape == (len(X.KEYS),)
    for k in ("scale", "big_forms", "colour"):
        assert bold[X.KEYS.index(k)] > plain[X.KEYS.index(k)], k
    ref = np.stack([plain, bold, (plain + bold) / 2])
    assert X.score_raw(bold, ref) > 0.8 > 0.2 > X.score_raw(plain, ref)
    assert X.label(0.9) == "set-piece" and X.label(0.5) == "steady" and X.label(0.1) == "plain"


def test_agent_tags_override_the_measure():
    assert X.apply_tags(0.2, {"auto": [], "agent": ["set-piece"]}) >= 0.85
    assert X.apply_tags(0.9, ["plain"]) < X.PLAIN
    assert X.apply_tags(0.5, {"auto": ["dark"]}) == 0.5


def _seed(lib, tmp):
    """Two hero sections: one plain, one bold (same outline, so only the look differs)."""
    for name, maker in (("quiet", plain_png), ("loud", bold_png)):
        d = make_page(tmp, name, [("hero", outline("Promise", h1=1, words=25), {})])
        maker(d / "section-00-hero.png")
        ingest.ingest_segments(lib, d, f"https://{name}.framer.website/", {"slug": name})
    return {r["template"]: r["id"] for r in lib.db.execute(
        "SELECT s.id, src.template FROM section s JOIN source_site src ON src.id = s.source_site_id")}


def test_ingest_measures_and_search_weights_boldness(lib, tmp_path):
    ids = _seed(lib, tmp_path)
    assert set(lib.vectors("expressive")) == set(ids.values())
    by = lambda r: {c["section_id"]: c for c in r["candidates"]}
    safe = by(search_sections(lib, "hero", boldness="safe"))
    wild = by(search_sections(lib, "hero", boldness="wild"))
    loud, quiet = ids["loud"], ids["quiet"]
    assert wild[loud]["components"]["expressive"] > wild[quiet]["components"]["expressive"]
    # the expressive term is 0 at safe and 0.5 × expressiveness at wild; everything else is unchanged
    for sid in (loud, quiet):
        assert wild[sid]["score"] - safe[sid]["score"] == pytest.approx(0.5 * wild[sid]["components"]["expressive"], abs=1e-3)
    assert list(wild)[0] == loud


def test_schema_v1_library_migrates_keeping_vectors(tmp_path, monkeypatch):
    root = tmp_path / "old"
    with Library(root) as lib:                       # build a real library, then turn it back into a v1 file
        ids = _seed(lib, tmp_path)
    db = sqlite3.connect(root / "library.db")
    db.executescript("""DELETE FROM section_vector WHERE kind = 'expressive';
        ALTER TABLE section_vector RENAME TO sv; CREATE TABLE section_vector (section_id TEXT NOT NULL REFERENCES section(id)
          ON DELETE CASCADE, kind TEXT NOT NULL CHECK (kind IN ('visual','structure','content')), vec BLOB NOT NULL,
          PRIMARY KEY (section_id, kind)); INSERT INTO section_vector SELECT * FROM sv; DROP TABLE sv; PRAGMA user_version = 1;""")
    db.commit()
    before = db.execute("SELECT COUNT(*) FROM section_vector").fetchone()[0]
    db.close()
    with Library(root) as lib:
        assert lib.db.execute("PRAGMA user_version").fetchone()[0] == 2
        assert lib.db.execute("SELECT COUNT(*) FROM section_vector").fetchone()[0] == before == 3 * len(ids)
        assert set(X.scores(lib)) == set(ids.values())   # the expressive kind is accepted again and backfilled


# ---------- composition rules ----------

def _cand(sid, src, score, ex):
    return {"section_id": sid, "source": {"id": src, "template": src}, "score": score, "components": {"expressive": ex},
            "excluded": None, "tags": []}


def _slot(name, i):
    return Slot(page="/", slot=name, search=name, job="explain", question="?", position=i)


def test_enforce_creative_adds_set_pieces_and_breaks_plain_runs():
    names = ["hero", "overview", "services", "about", "testimonials", "faq", "cta"]
    items = []
    for i, n in enumerate(names):
        cur = _cand(f"{n}-a", f"src{i % 4}", 1.0, 0.2)                 # every first choice is plain
        bold = _cand(f"{n}-b", f"src{(i + 1) % 4 + 4}", 0.95, 0.8)     # a set piece a little lower in score
        far = _cand(f"{n}-c", f"src{i % 4 + 8}", 0.5, 0.95)            # bolder but too far down to take
        items.append((_slot(n, i), cur, [], [cur, bold, far]))
    chosen = {"/": items}
    rep = enforce_creative(chosen, "bold", picks={"faq": "faq-a"}, ratings={})
    got = {s.slot: c["section_id"] for s, c, *_ in chosen["/"]}
    assert got["hero"] == "hero-b"                                      # the hero becomes a set piece
    assert got["faq"] == "faq-a"                                        # the user's pick is never swapped
    assert not any(v.endswith("-c") for v in got.values())             # never beyond the score margin
    assert rep["set_pieces"] >= rep["required_set_pieces"] == 3
    assert not rep["plain_runs"] and not rep["unmet"]
    srcs = [c["source"]["id"] for _, c, *_ in chosen["/"]]
    assert all(a != b for a, b in zip(srcs, srcs[1:]))


def test_safe_changes_nothing_and_unmet_is_reported():
    items = [(_slot(n, i), _cand(f"{n}-a", f"s{i}", 1.0, 0.2), [], [_cand(f"{n}-a", f"s{i}", 1.0, 0.2)])
             for i, n in enumerate(["hero", "about", "faq", "cta"])]
    assert enforce_creative({"/": list(items)}, "safe", {}, {})["swaps"] == []
    rep = enforce_creative({"/": list(items)}, "wild", {}, {})
    assert rep["swaps"] == [] and any("set pieces" in u for u in rep["unmet"]) and any("hero" in u for u in rep["unmet"])


def test_moves_follow_level_concept_and_set_pieces():
    assert CR.moves_for("hero", "safe", 0.2) == []
    assert CR.moves_for("nav", "wild", 0.2) == []
    assert len(CR.moves_for("hero", "bold", 0.2)) == 2 and len(CR.moves_for("hero", "bold", 0.9)) == 1
    assert len(CR.moves_for("about", "wild", 0.2)) == 3
    assert CR.moves_for("cta", "bold", 0.2, concept_moves=["tilt", "deck"])[0] == "tilt"   # concept first, if it suits the slot
    assert all(m in CR.MOVES for s in CR.SLOT_MOVES for m in CR.SLOT_MOVES[s])
    assert CR.plain_runs([("nav", "plain"), ("hero", "plain"), ("about", "plain"), ("footer", "plain")]) == [[1, 2]]
    assert CR.min_set_pieces("bold", 11) == 3 and CR.min_set_pieces("wild", 6) == 3 and CR.min_set_pieces("safe", 9) == 0
    assert CR.level({}) == "bold" and CR.level({"creative": {"boldness": "wild"}}) == "wild"


def test_compose_records_creativity_in_a_valid_plan(lib, tmp_path):
    brief = B.load_brief(ROOT / "examples" / "briefs" / "paceline.json")
    brief["pages"] = [{"route": "/", "required_slots": ["hero", "overview", "testimonials", "pricing", "cta"]}]
    seed(lib, tmp_path, 7)
    slots = B.derive_slots(brief)["pages"]
    plan = compose(lib, slots, brief=brief, project_id="p", mood=[], avoid=[], boldness="bold",
                   concept={"id": "gig-poster", "name": "Gig poster", "moves": ["oversize-type", "marquee"]})
    assert not B.validate(plan, "section-plan.schema.json")
    assert plan["creative"]["boldness"] == "bold" and plan["creative"]["concept"] == "gig-poster"
    hero = plan["pages"][0]["sections"][0]
    assert hero["creative"]["moves"] and hero["creative"]["moves"][0] == "oversize-type"
    assert set(hero["creative"]["moves"]) <= set(hero["variation_operators"])


# ---------- concept ----------

def _whiskerwood():
    return {"project": "pets", "category": "shop",
            "product": {"name": "Whiskerwood", "one_liner": "The neighbourhood pet shop on Mill Lane: good food and gentle grooming."},
            "brand": {"mood": ["warm", "friendly", "local"], "avoid": ["corporate"]}}


def test_concept_draft_is_valid_varied_and_avoids_recent(tmp_path):
    brief = _whiskerwood()
    doc = CO.draft(brief, projects_root=tmp_path)
    assert not B.validate(doc, "concept.schema.json")
    ids = [c["id"] for c in doc["concepts"]]
    assert len(set(ids)) == 3 and doc["picked"] in ids and doc["picked_by"] == "auto"
    assert not ({"swiss-poster", "control-panel"} & set(ids[:1]))      # a pet shop isn't led by a tech territory
    # a recent project that used the top territory pushes it down
    prev = tmp_path / "other" / "plan"
    prev.mkdir(parents=True)
    (prev / "concept.json").write_text(json.dumps({"picked": ids[0], "concepts": [{"id": ids[0], "territory": ids[0]}]}), encoding="utf-8")
    again = CO.draft(brief, projects_root=tmp_path)
    assert again["recent_territories"] == [ids[0]] and again["concepts"][0]["id"] != ids[0]
    assert CO.write(tmp_path / "plan", again) == [] and "← picked" in (tmp_path / "plan" / "concept.md").read_text(encoding="utf-8")


def test_every_territory_is_complete():
    for tid, t in CO.TERRITORIES.items():
        assert len(t["moves"]) >= 4 and all(m in CR.MOVES for m in t["moves"]), tid
        assert len(t["set_pieces"]) >= 2 and t["fits"] and t["mood_tags"], tid


# ---------- briefs, tokens, review ----------

def test_briefs_carry_the_concept_and_moves():
    concept = CO._concept("shop-sign", 1.0, _whiskerwood(), "bold")
    item = {"slot": "pricing", "creative": {"expressive": 0.72, "label": "set-piece", "moves": ["sticker", "color-block"]}}
    md = "\n".join(concept_section(item, concept, "bold"))
    assert "Hand-painted shopfront" in md and "It is a set piece" in md
    assert "`sticker`" in md and "Guardrail: Real information only" in md and "One crafted detail" in md
    assert "Structure is the skeleton" in md and "never on the LCP image" in md
    assert "_No concept picked" in "\n".join(concept_section({"slot": "faq"}, None, "safe"))


def test_poster_type_token_only_when_bold():
    assert "--text-poster" not in tokens_css(SYSTEM)
    bold = json.loads(json.dumps(SYSTEM))
    bold["type"]["poster"] = {"min_px": 64, "vw": 12, "max_px": 224}
    assert "--text-poster: clamp(4rem, 12vw, 14rem);" in tokens_css(bold)


def test_creativity_scorecard_by_level():
    plain = {"hero_display_px": 64, "hero_display_vw": 4.44, "display_ratio": 3.56, "rotated": 0, "overlaps": 1, "colour_bands": 1,
             "banded_sections": 1, "sections": 9, "scroll_moments": 0, "load_animations": 1, "transitions": 10,
             "equal_card_grids": 4, "centred_headings": 6}
    plain = {**plain, "pinned_scenes": 0, "accent_fields": 0}
    bold = {**plain, "hero_display_px": 224, "hero_display_vw": 15.6, "display_ratio": 12.4, "rotated": 1, "overlaps": 18,
            "colour_bands": 3, "scroll_moments": 41, "equal_card_grids": 1, "centred_headings": 1, "pinned_scenes": 2, "accent_fields": 1}
    # every row fails on the plain page except the tilt cap, which a page with no tilts meets
    assert all(ok is False for a, _, ok in creativity_rows(plain, "bold") if not a.startswith("Tilted"))
    assert all(ok for _, _, ok in creativity_rows(bold, "bold"))
    assert all(ok is None for _, _, ok in creativity_rows(plain, "safe"))
    assert not all(ok for _, _, ok in creativity_rows({**bold, "scroll_moments": 6}, "wild"))
    # B's numbers ("fine"): more of everything, but no pinned scene and 8 tilts, so the verdict rows flag it
    b_rows = {a: ok for a, _, ok in creativity_rows({**bold, "rotated": 8, "pinned_scenes": 0}, "bold")}
    assert [a for a, ok in b_rows.items() if ok is False] == [
        "Pinned story scenes (a stage that holds while scroll changes it)", "Tilted elements, a slop tell in numbers (at most)"]
    # a review.json from before these measures shows them as not measured, not as failures
    old = {k: v for k, v in bold.items() if k not in ("pinned_scenes", "accent_fields")}
    assert [v for a, v, ok in creativity_rows(old, "bold") if ok is None] == ["not measured", "not measured"]


def test_verdicts_are_valid_and_feed_concepts_and_the_review():
    root = Path(__file__).resolve().parents[1]
    doc = json.loads((root / "docs" / "design-verdicts.json").read_text(encoding="utf-8"))
    assert not B.validate(doc, "design-verdicts.schema.json")
    vs = doc["verdicts"]
    assert {v["verdict"] for v in vs} == {"good", "fine", "rejected"}
    assert all((root / f).exists() for v in vs for f in v["screenshots"])
    assert V.load() == vs
    # only a failed concept lowers its territory; a good build lifts its own
    adj = V.territory_adjustments(vs)
    assert adj == {"keynote": -0.6, "museum-label": -0.3, "swiss-poster": -0.3, "nature-film": 0.1, "still-life": 0.1, "scrapbook": -0.3,
                   "vending-machine": -0.6, "packaging": -0.3, "control-panel": -0.3}
    # the rejected snaxx-tech approach: its own territory exists (so a drafted concept in it is recognised) and the
    # territories sharing the approach (the site as a literal object) go down at half the penalty
    assert "vending-machine" in CO.TERRITORIES and "keynote" in CO.TERRITORIES
    assert V.territory_adjustments([{"territory": "a", "verdict": "rejected", "territory_at_fault": True,
                                     "related_territories": ["b"]}]) == {"a": -0.6, "b": -0.3}
    # a territory rejected on this brief never comes back for it, however well it fits
    rej = [{"brief": "snaxx-tech", "territory": "keynote", "verdict": "rejected", "territory_at_fault": True}]
    assert V.rejected_for("snaxx-tech", rej) == {"keynote"} and V.rejected_for("other", rej) == set()
    snaxx = {"project": "snaxx-tech", "brand": {"mood": ["serious", "bold"]}, "category": "studio"}
    assert "keynote" not in [t for t, _ in CO.choose_three(snaxx, "bold", [], verdicts=rej)]
    assert V.territory_adjustments([{"territory": "a", "verdict": "rejected", "territory_at_fault": False,
                                     "related_territories": ["b"]}]) == {}
    brief = _whiskerwood()
    words, avoid = CO._brief_words(brief), CO._avoid_words(brief)
    assert CO.fit_score("scrapbook", words, avoid, "bold", [], adj) == round(CO.fit_score("scrapbook", words, avoid, "bold", []) - 0.3, 3)
    assert CO.choose_three(brief, "bold", [], verdicts=[]) != CO.choose_three(
        brief, "bold", [], verdicts=[{"territory": t, "verdict": "rejected", "territory_at_fault": True} for t, _ in CO.choose_three(brief, "bold", [], verdicts=[])])
    # the review shows this build next to the rated ones, good first
    rows = rated_rows({"pinned_scenes": 1, "rotated": 0, "accent_share": 0.07}, vs)
    assert rows[0] == ("| measure | this build | snaxx-tech-still-life (good) | whiskerwood-d (good) | whiskerwood-b (fine) | snaxx-tech-keynote (rejected) "
                       "| snaxx-tech (rejected) |")
    assert "| Pinned story scenes | 1 | 2 | 2 | 0 | 1 | 2 |" in rows
    assert "| Accent share of pixels | 7.0% | 0.0% | 5.8% | 4.4% | 8.7% | 11.1% |" in rows
    assert accent_fields(["rgb(251, 140, 104)", "rgb(31, 66, 55)"], "#fb8c68") == 1


def test_avoided_territories_are_ruled_out_and_modern_moves_exist():
    brief = {"project": "p", "category": "ecommerce", "brand": {"mood": ["warm", "friendly", "natural"], "avoid": []},
             "tone": "warm shop", "product": {"name": "Shop"}, "creative": {"boldness": "bold", "avoid_territories": ["shop-sign", "scrapbook"]}}
    ids = [t for t, _ in CO.choose_three(brief, "bold", [])]
    assert "shop-sign" not in ids and "scrapbook" not in ids and len(ids) == 3
    for m in ("pin-story", "horizontal-run", "mask-reveal", "pointer-play"):
        assert m in CR.MOVES
    assert "mask-reveal" in CR.SLOT_MOVES["hero"] and "pin-story" in CR.SLOT_MOVES["how-it-works"]


def test_rejected_builds_palette_is_not_reused(tmp_path, monkeypatch):
    from section_forge.palette import pipeline as PP
    f = tmp_path / "used.json"
    f.write_text(json.dumps([{"project": "a", "palette": "p-a"}, {"project": "b", "palette": "p-b"}]), encoding="utf-8")
    monkeypatch.setattr(PP, "_used_path", lambda: f)
    # b's own palette is normally free for b (a redesign of the same project)...
    assert PP.recent_palettes("b", verdicts=[]) == {"p-a"}
    # ...but not after the user rejected b's build
    assert PP.recent_palettes("b", verdicts=[{"build": "b", "verdict": "rejected"}]) == {"p-a", "p-b"}
    assert PP.recent_palettes("b", verdicts=[{"build": "b", "verdict": "good"}]) == {"p-a"}
