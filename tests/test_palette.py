"""Colour-palette skill: extraction, tone, scoring, roles, sources (offline), pipeline."""

import io
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw
from typer.testing import CliRunner

from section_forge.palette import sources
from section_forge.palette.color import contrast, from_oklch, hex_to_rgb, to_oklch
from section_forge.palette.extract import palette_from_image, swatch_strip
from section_forge.palette.pipeline import recent_palettes, record_use, run
from section_forge.palette.score import build_roles, check_roles, score_palette
from section_forge.palette.tone import tone_profile

ROOT = Path(__file__).resolve().parents[1]
PACELINE = ROOT / "examples" / "briefs" / "paceline.json"


def close(a: str, b: str, tol: int = 6) -> bool:
    return max(abs(x - y) for x, y in zip(hex_to_rgb(a), hex_to_rgb(b))) <= tol


def palette_card(colours: list[str], logo: bool = True) -> Image.Image:
    """Design-Seeds-like card: noisy photo on top, chips with white gutters below, a white logo on the last chip."""
    w, h = 600, 640
    rng = np.random.default_rng(1)
    im = Image.new("RGB", (w, h), "white")
    im.paste(Image.fromarray(rng.integers(0, 255, (400, w, 3), dtype=np.uint8)), (0, 0))
    d = ImageDraw.Draw(im)
    n, gap = len(colours), 12
    cw = (w - gap * (n - 1)) // n
    for i, c in enumerate(colours):
        d.rectangle((i * (cw + gap), 412, i * (cw + gap) + cw - 1, h - 1), fill=c)
    if logo:
        x = (n - 1) * (cw + gap)
        d.ellipse((x + 20, 560, x + 60, 600), fill="white")
    return im


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("SF_DATA", str(tmp_path / "data"))
    return tmp_path


def brief(**brand) -> dict:
    b = json.loads(PACELINE.read_text(encoding="utf-8"))
    b["brand"] = {**b["brand"], **brand}
    return b


# ---------- colour + extraction ----------

def test_contrast_and_oklch_round_trip():
    assert contrast("#000000", "#ffffff") == pytest.approx(21, abs=0.01)
    for c in ("#0f1b2d", "#e8673a", "#f4f1ea", "#3b82f6"):
        assert close(from_oklch(*to_oklch(c)), c, 1)


def test_swatch_strip_reads_chips_and_ignores_logo(tmp_path):
    cols = ["#f5e5ce", "#ecd7c4", "#d3b9a8", "#93746c", "#ee876c", "#f5ce94"]
    p = tmp_path / "card.png"
    palette_card(cols).save(p)
    got = palette_from_image(p)
    assert got["method"] == "strip"
    assert sorted(got["colors"]) == sorted(got["colors"]) and len(got["colors"]) == 6
    for c in cols:
        assert any(close(c, g) for g in got["colors"]), c


def test_photo_without_chips_falls_back_to_dominant(tmp_path):
    im = Image.new("RGB", (300, 200), "#204060")
    ImageDraw.Draw(im).rectangle((150, 0, 300, 200), fill="#e0c080")
    assert swatch_strip(Image.fromarray((np.asarray(im) + np.random.default_rng(0).integers(0, 30, (200, 300, 3))).astype(np.uint8))) == []
    p = tmp_path / "photo.png"
    im.save(p)
    got = palette_from_image(p)
    assert got["method"] in ("dominant", "swatches")
    assert any(close(c, "#204060", 10) for c in got["colors"]) and any(close(c, "#e0c080", 10) for c in got["colors"])


# ---------- tone ----------

def test_tone_from_paceline_brief():
    p = tone_profile(json.loads(PACELINE.read_text(encoding="utf-8")))
    assert p.surface == "light" and p.chroma == "muted" and p.warmth >= 0.7 and p.accents == 1
    assert p.anchors == ["#0F1B2D", "#F4F1EA", "#E8673A"]


def test_tone_loud_brand_and_dark_brand():
    loud = tone_profile(brief(mood=["bold", "playful", "energetic"], avoid=[], colors=[]))
    assert loud.chroma == "vivid" and loud.accents == 2
    dark = tone_profile(brief(mood=["premium", "nocturnal"], avoid=[], colors=["#101014", "#c9a86a"]))
    assert dark.surface == "dark"


def test_direction_overrides_brief_mood():
    p = tone_profile(json.loads(PACELINE.read_text(encoding="utf-8")), {"mood_tags": ["dark", "cool"], "avoid_tags": []})
    assert p.surface == "dark" and p.warmth <= 0.3


# ---------- scoring + roles ----------

WARM = {"id": "warm", "source": "design-seeds", "title": "warm", "colors": ["#f4efe6", "#efc28a", "#d96d4b", "#644d3e", "#1d2433"]}
NEON = {"id": "neon", "source": "design-seeds", "title": "neon", "colors": ["#0a0a0a", "#00ff88", "#ff00cc", "#00e5ff"]}


def test_on_tone_palette_beats_off_tone_and_recent_use_penalised():
    p = tone_profile(json.loads(PACELINE.read_text(encoding="utf-8")))
    assert score_palette(WARM, p)["score"] > score_palette(NEON, p)["score"] + 30
    assert score_palette(WARM, p, used={"warm"})["score"] < score_palette(WARM, p)["score"] - 20


def test_roles_keep_brand_anchors_and_pass_contrast():
    p = tone_profile(json.loads(PACELINE.read_text(encoding="utf-8")))
    r = build_roles(WARM, p)
    assert (r["bg"], r["text"], r["accent"]) == ("#F4F1EA", "#0F1B2D", "#E8673A")
    assert r["on-accent"] == "#0F1B2D"          # white on this orange is only 3.3:1
    assert "accent-2" in r and contrast(r["accent-2"], r["text"]) >= 4.5
    assert all(c["pass"] for c in check_roles(r, p.text_contrast)), check_roles(r, p.text_contrast)


@pytest.mark.parametrize("pal", [WARM, NEON, {"id": "y", "source": "user", "title": "y", "colors": ["#fff8e0", "#ffd400", "#2a2a2a"]}])
def test_roles_without_anchors_always_pass(pal):
    p = tone_profile(brief(colors=[], mood=["bold", "playful"], avoid=[]))
    checks = check_roles(build_roles(pal, p), p.text_contrast)
    assert all(c["pass"] for c in checks), [c for c in checks if not c["pass"]]


# ---------- sources (offline) ----------

def fake_seeds(cards: dict[str, list[str]]):
    """Fake fetch: one feed per label, each entry pointing at a generated palette card."""
    calls = []

    def fetch(url: str) -> bytes:
        calls.append(url)
        if "/feeds/" in url:
            label = url.split("/-/")[1].split("?")[0]
            entries = [{"id": {"$t": f"post-{label}-{i}"}, "title": {"$t": f"{label} {i}"},
                        "link": [{"rel": "alternate", "href": f"https://www.design-seeds.com/{label}-{i}.html"}],
                        "category": [{"term": label}],
                        "content": {"$t": f'<img src="https://img.example/{label}-{i}.png">'}}
                       for i, _ in enumerate(cards.get(label, []))]
            return json.dumps({"feed": {"entry": entries}}).encode()
        label, i = url.rsplit("/", 1)[1][:-4].rsplit("-", 1)
        buf = io.BytesIO()
        palette_card(cards[label][int(i)]).save(buf, "PNG")
        return buf.getvalue()

    return fetch, calls


def test_design_seeds_extracts_and_caches(data):
    fetch, calls = fake_seeds({"oranges": [["#f4efe6", "#efc28a", "#d96d4b", "#644d3e"]]})
    got = sources.design_seeds(["oranges"], fetch=fetch)
    assert len(got) == 1 and got[0]["source"] == "design-seeds" and got[0]["tags"] == ["oranges"]
    assert any(close(c, "#d96d4b") for c in got[0]["colors"])
    n = len(calls)
    sources.design_seeds(["oranges"], fetch=fetch)
    assert len(calls) == n + 1          # only the feed again; the image comes from the cache


def test_seed_labels_follow_anchors_then_mood():
    p = tone_profile(json.loads(PACELINE.read_text(encoding="utf-8")))
    labels = sources.seed_labels(p)
    assert labels[0] in ("blues", "neutrals") and "neutrals" in labels and len(labels) <= 5


# ---------- pipeline ----------

def test_run_writes_valid_palette_and_respects_recent_use(data, tmp_path):
    fetch, _ = fake_seeds({lbl: [["#f4efe6", "#efc28a", "#d96d4b", "#644d3e"], ["#f0d6c8", "#e9ab84", "#d47355", "#43393f"]]
                           for lbl in ("blues", "neutrals", "reds", "oranges", "slow living", "mineral", "autumn", "browns")})
    out = tmp_path / "plan"
    doc = run(PACELINE, out, fetch=True, fetcher=fetch, log=lambda m: None)
    assert (out / "palette.json").exists() and (out / "palette.md").exists() and (out / doc["chosen"]["preview"]).exists()
    assert doc["chosen"]["passes"] and doc["chosen"]["roles"]["accent"] == "#E8673A"
    first = doc["chosen"]["id"]
    record_use("someone-else", first)
    assert first in recent_palettes("paceline")
    again = run(PACELINE, out, fetch=False, log=lambda m: None)
    assert again["chosen"]["id"] != first


def test_user_images_are_candidates_and_pick_works(data, tmp_path):
    img = tmp_path / "pin.png"
    palette_card(["#f2ede4", "#e3c9a0", "#cf6a43", "#3b3f4a"]).save(img)
    doc = run(PACELINE, tmp_path / "plan", fetch=False, images=[str(img)], log=lambda m: None)
    assert doc["chosen"]["source"]["source"] == "user"
    with pytest.raises(KeyError):
        run(PACELINE, tmp_path / "plan", fetch=False, images=[str(img)], pick="nope", log=lambda m: None)


def test_cli_validate_and_tokens(data, tmp_path):
    from section_forge.cli import app

    img = tmp_path / "pin.png"
    palette_card(["#f2ede4", "#e3c9a0", "#cf6a43", "#3b3f4a"]).save(img)
    run(PACELINE, tmp_path / "plan", fetch=False, images=[str(img)], log=lambda m: None)
    r = CliRunner().invoke(app, ["palette", "validate", str(tmp_path / "plan" / "palette.json")])
    assert r.exit_code == 0 and "valid" in r.output
    r = CliRunner().invoke(app, ["palette", "tokens", str(tmp_path / "plan" / "palette.json")])
    assert "--color-accent: #E8673A;" in r.output


def test_plan_dir_defaults_next_to_brief(tmp_path):
    from section_forge.research.pipeline import plan_dir_for
    brief_path = tmp_path / "projects" / "acme" / "brief.json"
    assert plan_dir_for({"project": "acme"}, brief_path, None) == brief_path.parent / "plan"


def test_balanced_direction_beats_playful_words():
    from section_forge.palette.tone import tone_profile
    brief = {"brand": {"mood": ["warm", "friendly"]}, "tone": "Warm and a little playful."}
    assert tone_profile(brief).chroma == "vivid"
    p = tone_profile(brief, {"mood_tags": ["light", "warm", "balanced-colour"]})
    assert (p.chroma, p.accents) == ("balanced", 1)


def test_direction_colour_families_lead_the_search():
    from section_forge.palette.sources import seed_labels
    from section_forge.palette.tone import tone_profile
    p = tone_profile({"brand": {"mood": ["warm"]}}, {"mood_tags": ["light", "warm"], "colour_families": ["Greens"]})
    assert seed_labels(p)[0] == "greens"
