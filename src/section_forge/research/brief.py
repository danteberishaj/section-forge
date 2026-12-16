"""Brief → page slots with content shapes, and brand mood → library tags.

Slots follow the arcs in .claude/skills/design-research/references/page-narratives.md. A slot is planned only when
the brief has the real content to fill it (no proof, no proof section); `required_slots` on a page overrides the arc.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parents[3]
SCHEMAS = ROOT / "schemas"

# Brief category → Framer marketplace category (for targeted crawls) and page arc.
CATEGORY = {
    "saas": ("software", "saas"), "software": ("software", "saas"), "product": ("software", "saas"), "ai": ("software", "saas"),
    "app": ("software", "app"), "mobile-app": ("software", "app"),
    "agency": ("agency", "agency"), "studio": ("agency", "agency"),
    "portfolio": ("portfolio", "portfolio"), "personal": ("portfolio", "portfolio"),
    "ecommerce": ("ecommerce", "ecommerce"), "shop": ("ecommerce", "ecommerce"), "store": ("ecommerce", "ecommerce"),
    "event": ("events", "event"), "events": ("events", "event"), "conference": ("events", "event"),
    "professional-services": ("professional-services", "agency"), "health": ("health", "saas"),
    "real-estate": ("real-estate", "agency"), "hospitality": ("hospitality", "agency"), "publishing": ("publishing", "portfolio"),
}

# Arc per site type, in narrative order. Each entry is a slot name from SLOTS.
ARCS = {
    "saas": ["nav", "hero", "trust", "problem", "overview", "features", "how-it-works", "stats", "testimonials",
             "integrations", "pricing", "faq", "cta", "footer"],
    "app": ["nav", "hero", "overview", "features", "stats", "testimonials", "faq", "cta", "footer"],
    "agency": ["nav", "hero", "work", "services", "how-it-works", "trust", "testimonials", "team", "faq", "cta", "footer"],
    "portfolio": ["nav", "hero", "work", "about", "trust", "testimonials", "cta", "footer"],
    "ecommerce": ["nav", "hero", "overview", "work", "testimonials", "comparison", "faq", "cta", "footer"],
    "event": ["nav", "hero", "about", "team", "how-it-works", "pricing", "faq", "trust", "cta", "footer"],
}

# slot → (library archetypes to search, job, the visitor's question)
SLOTS = {
    "nav": ("nav", "navigate", "Where can I go?"),
    "hero": ("hero", "hook", "What is it, and is it for me?"),
    "trust": ("logos", "prove", "Who else uses it?"),
    "problem": ("about|stats", "explain", "Do they get my problem?"),
    "overview": ("features|services", "explain", "How does it solve it?"),
    "features": ("features|services|process", "explain", "Will it do X specifically?"),
    "services": ("services|features", "explain", "What do they offer?"),
    "work": ("work|blog", "prove", "Show me what you've made."),
    "about": ("about|team", "reassure", "Who is behind this?"),
    "how-it-works": ("process|features", "reassure", "Is it hard to start?"),
    "stats": ("stats|about", "prove", "Does it really work?"),
    "testimonials": ("testimonials", "prove", "What do people like me say?"),
    "integrations": ("integrations|logos", "reassure", "Does it fit my stack?"),
    "team": ("team|about", "reassure", "Who are the people?"),
    "comparison": ("comparison|pricing", "reassure", "How does it compare?"),
    "pricing": ("pricing|comparison", "convert", "What does it cost?"),
    "faq": ("faq", "reassure", "What's the catch?"),
    "cta": ("cta|contact", "convert", "OK, what now?"),
    "footer": ("footer", "navigate", "Anything else?"),
}

# Brand adjectives → library mood tags (see docs/RAG.md, "Mood tags"). The direction (plan/direction.json) overrides.
MOOD_WORDS = {
    "calm": ["airy", "muted"], "quiet": ["airy", "muted"], "minimal": ["airy", "muted"], "clean": ["airy"],
    "spacious": ["airy"], "editorial": ["text-led", "airy"], "typographic": ["text-led"],
    "premium": ["muted"], "luxury": ["dark", "muted"], "elegant": ["muted", "airy"], "refined": ["muted"],
    "dark": ["dark"], "moody": ["dark"], "night": ["dark"], "light": ["light"], "bright": ["light", "vivid"], "fresh": ["light"],
    "bold": ["vivid", "dense"], "loud": ["vivid"], "vibrant": ["vivid"], "colourful": ["vivid"], "colorful": ["vivid"],
    "playful": ["vivid", "balanced-colour"], "friendly": ["warm", "balanced-colour"], "warm": ["warm"], "human": ["warm"],
    "cool": ["cool"], "technical": ["cool", "muted"], "precise": ["muted"], "serious": ["muted"], "corporate": ["muted", "cool"],
    "trustworthy": ["muted"], "dense": ["dense"], "rich": ["dense"], "energetic": ["vivid", "motion:rich"],
    "dynamic": ["motion:rich"], "still": ["motion:none"], "subtle": ["motion:subtle"], "cinematic": ["dark", "video", "image-led"],
    "visual": ["image-led"], "photographic": ["image-led"],
}


@dataclass
class Slot:
    page: str
    slot: str
    search: str
    job: str
    question: str
    position: int
    content_shape: dict = field(default_factory=dict)
    content: dict = field(default_factory=dict)     # the brief content this slot carries (for fit notes)
    media: list = field(default_factory=list)       # media needs: {"kind", "count", "have"}
    interaction: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def validate(doc: dict, schema: str) -> list[str]:
    """Return human-readable schema errors (empty when valid)."""
    s = json.loads((SCHEMAS / schema).read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(s)
    return [f"{'/'.join(map(str, e.absolute_path)) or '(root)'}: {e.message}" for e in sorted(v.iter_errors(doc), key=str)]


def load_brief(path: str | Path) -> dict:
    brief = json.loads(Path(path).read_text(encoding="utf-8"))
    errors = validate(brief, "content-brief.schema.json")
    if errors:
        raise ValueError("Brief does not match schemas/content-brief.schema.json:\n  " + "\n  ".join(errors))
    return brief


def site_type(brief: dict) -> tuple[str | None, str]:
    """(Framer category for crawls, page arc)."""
    c = (brief.get("category") or "").lower().strip()
    return CATEGORY.get(c, (None, "saas"))


def _words(*texts) -> int:
    return sum(len(re.findall(r"\w+", str(t))) for t in texts if t)


def _text(item, *keys) -> str:
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        return " ".join(str(item[k]) for k in keys if item.get(k))
    return str(item)


def _have_media(brief: dict, kind: str) -> bool:
    a = brief.get("assets") or {}
    if kind == "product-ui" and a.get("product_screenshots_available"):
        return True
    words = {"product-ui": ("screenshot", "ui", "dashboard", "app", "product"), "photo": ("photo", "portrait", "team", "office", "hero"),
             "logo": ("logo",), "project": ("project", "case", "work")}[kind]
    return any(any(w in (img.get("describes", "") + " " + img.get("file", "")).lower() for w in words) for img in a.get("images", []))


def _allowed(brief: dict, what: str) -> bool:
    return (brief.get("proof_permissions") or {}).get(what, True) is not False


def _shape(brief: dict, name: str) -> tuple[dict, dict, list, str | None] | None:
    """Content shape, carried content, media needs and interaction for a slot, or None when the brief can't fill it."""
    p = brief["product"]
    proof = p.get("proof") or {}
    feats = p.get("features") or []
    ui = _have_media(brief, "product-ui")
    if name == "nav":
        return {}, {"routes": [pg["route"] for pg in brief["pages"]], "cta": brief.get("goal")}, [], None
    if name == "hero":
        return ({"headings": 1, "words": _words(p["name"], p["one_liner"]) + 12, "buttons": 2 if brief.get("goal") else 1, "images": 1},
                {"headline": p["one_liner"], "cta": brief.get("goal")},
                [{"kind": "product-ui" if brief.get("category") in ("saas", "software", "app", "product", "ai") else "photo", "count": 1,
                  "have": ui or _have_media(brief, "photo")}], None)
    if name == "trust":
        logos = proof.get("logos") or []
        if len(logos) < 4 or not _allowed(brief, "customer_logos"):
            return None
        return {"items": len(logos), "images": len(logos), "words": 8}, {"logos": logos}, [{"kind": "logo", "count": len(logos), "have": True}], "marquee" if len(logos) > 8 else None
    if name == "problem":
        if not p.get("problem"):
            return None
        return {"headings": 1, "words": _words(p["problem"]), "images": 0}, {"statement": p["problem"]}, [], None
    if name in ("overview", "features", "services"):
        # 5+ features: overview carries 3 pillars, deep features the rest. 3–4: overview only. 2: features only.
        n = len(feats)
        if name == "services":
            items = p.get("services") or feats
        elif name == "overview":
            items = feats[:3] if n >= 5 else (feats if n >= 3 else [])
        else:
            items = feats[3:] if n >= 5 else (feats if n == 2 else [])
        if len(items) < 2:
            return None
        media = sum(1 for f in items if isinstance(f, dict) and f.get("media"))
        return ({"headings": len(items) + 1, "items": len(items), "words": _words(*[_text(f, "title", "body") for f in items]) + 10,
                 "images": media},
                {"items": [_text(f, "title") for f in items]},
                [{"kind": "product-ui", "count": media, "have": ui}] if media else [],
                "tabs" if len(items) >= 4 and media >= 3 else None)
    if name == "work":
        work = p.get("work") or []
        if len(work) < 2:
            return None
        return ({"headings": len(work) + 1, "items": len(work), "images": len(work), "words": _words(*[_text(w, "title", "summary") for w in work])},
                {"items": [_text(w, "title") for w in work]}, [{"kind": "project", "count": len(work), "have": _have_media(brief, "project")}], None)
    if name == "about":
        if not p.get("about"):
            return None
        return {"headings": 1, "words": _words(p["about"]), "images": 1}, {"text": p["about"]}, [{"kind": "photo", "count": 1, "have": _have_media(brief, "photo")}], None
    if name == "how-it-works":
        steps = p.get("steps") or []
        if len(steps) < 2:
            return None
        return ({"headings": len(steps) + 1, "items": len(steps), "words": _words(*[_text(s, "title", "body") for s in steps]) + 8},
                {"items": [_text(s, "title") for s in steps]}, [], None)
    if name == "stats":
        stats = proof.get("stats") or []
        if len(stats) < 2:
            return None
        return {"items": len(stats), "headings": 1, "words": _words(*[_text(s, "value", "label") for s in stats]) + 8}, {"items": [_text(s, "value", "label") for s in stats]}, [], None
    if name == "testimonials":
        t = proof.get("testimonials") or []
        if not t or not _allowed(brief, "testimonials"):
            return None
        return ({"items": len(t), "quote": True, "words": _words(*[_text(x, "quote", "name", "role") for x in t]), "images": 0},
                {"items": [_text(x, "name", "role") for x in t]}, [{"kind": "photo", "count": len(t), "have": _have_media(brief, "photo"), "optional": True}],
                "carousel" if len(t) > 4 else None)
    if name == "integrations":
        i = p.get("integrations") or []
        if len(i) < 4:
            return None
        return {"items": len(i), "images": len(i), "words": 20}, {"items": i}, [{"kind": "logo", "count": len(i), "have": True}], None
    if name == "team":
        team = p.get("team") or []
        if len(team) < 2:
            return None
        return ({"items": len(team), "images": len(team), "headings": len(team) + 1, "words": _words(*[_text(x, "name", "role") for x in team])},
                {"items": [_text(x, "name", "role") for x in team]}, [{"kind": "photo", "count": len(team), "have": _have_media(brief, "photo")}], None)
    if name == "comparison":
        if not p.get("comparison"):
            return None
        return {"items": len(p["comparison"]), "words": 60}, {"rows": p["comparison"]}, [], None
    if name == "pricing":
        tiers = p.get("pricing") or []
        if not tiers:
            return None
        return ({"items": len(tiers), "price": True, "buttons": len(tiers), "headings": len(tiers) + 1,
                 "words": _words(*[json.dumps(t) for t in tiers]) // 2 + 10},
                {"tiers": [_text(t, "name", "price") for t in tiers]}, [],
                "toggle" if any(isinstance(t, dict) and t.get("price_yearly") for t in tiers) else None)
    if name == "faq":
        faq = p.get("faq") or []
        if len(faq) < 3:
            return None
        return ({"items": len(faq), "headings": 1, "words": _words(*[_text(q, "q", "question") for q in faq]) + 6},
                {"items": [_text(q, "q", "question") for q in faq]}, [], "accordion")
    if name == "cta":
        return {"headings": 1, "words": 18, "buttons": 1}, {"cta": brief.get("goal")}, [], None
    if name == "footer":
        return {}, {"routes": [pg["route"] for pg in brief["pages"]]}, [], None
    raise KeyError(f"Unknown slot {name!r}")


def derive_slots(brief: dict) -> dict:
    """Slots per page in narrative order, plus the slots the arc wanted but the brief can't fill (and why)."""
    _, arc = site_type(brief)
    pages, dropped = {}, []
    for pg in brief["pages"]:
        route = pg["route"]
        names = pg.get("required_slots") or ARCS[arc]
        out = []
        for name in names:
            if name not in SLOTS:
                raise ValueError(f"Page {route}: unknown slot {name!r}. Known: {sorted(SLOTS)}")
            shaped = _shape(brief, name)
            if shaped is None:
                if pg.get("required_slots"):
                    raise ValueError(f"Page {route}: required slot {name!r} has no content in the brief")
                dropped.append({"page": route, "slot": name, "reason": "the brief has no content for it"})
                continue
            shape, content, media, interaction = shaped
            search, job, question = SLOTS[name]
            out.append(Slot(route, name, search, job, question, len(out), shape, content, media, interaction))
        pages[route] = out
    return {"arc": arc, "pages": pages, "dropped": dropped}


def mood_tags(brief: dict, direction: dict | None = None) -> tuple[list[str], list[str]]:
    """(wanted, avoided) library tags. An explicit direction wins; otherwise map the brand's adjectives."""
    if direction and (direction.get("mood_tags") or direction.get("avoid_tags")):
        return list(direction.get("mood_tags") or []), list(direction.get("avoid_tags") or [])
    b = brief.get("brand") or {}
    want, avoid = [], []
    for word in b.get("mood") or []:
        for t in MOOD_WORDS.get(word.lower().strip(), []):
            if t not in want:
                want.append(t)
    for word in b.get("avoid") or []:
        for t in MOOD_WORDS.get(word.lower().strip(), []):
            if t not in avoid and t not in want:
                avoid.append(t)
    return want, avoid


def load_direction(plan_dir: Path) -> dict | None:
    f = plan_dir / "direction.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
