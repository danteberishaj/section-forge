"""Creative concept: three contrasting ideas for the site, each borrowed from a world outside web design.

Websites that look like websites are forgettable. A concept takes its visual language from somewhere else (a shop
sign, a seed packet, a museum label, a gig poster) and carries it through type, layout, colour, images and motion,
so the site has one idea people remember. `draft()` proposes three that fit the brief and differ from each other and
from recent projects; the agent rewrites them for the brief, picks the boldest that fits (picked_by: agent) and explains
why; the user can veto it when approving the plan. The picked concept steers search (mood tags), composition (the moves
each section is asked to make) and the build briefs.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from section_forge import verdicts as V

from . import creative as C

# Each territory: what it borrows, and how that becomes a website. Moves are keys of creative.MOVES.
# `fits` lists brief words (mood, category, tone) it suits; `clash` lists words it fights.
TERRITORIES: dict[str, dict] = {
    "shop-sign": {
        "name": "Hand-painted shopfront", "borrowed_from": "sign-writing, shop fascias, chalkboards, price tickets",
        "type_voice": "A sign-writer's display face (high contrast serif or brush script) set huge, with a plain text face beneath.",
        "layout": ["fascia-style bands across the full width", "price tickets and swing tags as UI", "window-display grids of products"],
        "colour": "Two painted colours on a warm ground; one band per screen in a solid painted colour.",
        "imagery": "Real photos pinned or taped up like a shop window, slight tilts.",
        "motion": "Things settle like hung signs: a small swing on scroll, tickets that flip.",
        "set_pieces": ["the name painted across the hero like a fascia", "prices as hanging tickets", "opening hours as a door sign"],
        "moves": ["oversize-type", "tilt", "sticker", "color-block", "scroll-moment"],
        "mood_tags": ["warm", "vivid"], "fits": ["shop", "local", "friendly", "warm", "independent", "neighbourhood", "food", "cafe", "bakery", "pet"],
        "clash": ["technical", "corporate", "minimal"],
    },
    "seed-packet": {
        "name": "Seed packet & field guide", "borrowed_from": "seed packets, botanical plates, field guides, specimen labels",
        "type_voice": "A bookish serif for names with small caps labels; numbers set like plate numbers.",
        "layout": ["specimen cards with plate numbers", "labelled diagrams with leader lines", "index-like lists"],
        "colour": "Printed inks on paper: two or three muted inks, one bright packet colour as the accent band.",
        "imagery": "Cut-out subjects on flat colour, like illustrated plates; captions in small caps.",
        "motion": "Leader lines draw in; cards fan like a field guide's pages.",
        "set_pieces": ["a specimen plate for the hero product", "an index of everything on offer", "a packet-front call to action"],
        "moves": ["collage", "color-block", "stagger-layout", "scroll-moment"],
        "mood_tags": ["warm", "muted", "text-led"], "fits": ["natural", "organic", "garden", "food", "calm", "honest", "craft", "pet", "health"],
        "clash": ["loud", "neon", "futuristic"],
    },
    "gig-poster": {
        "name": "Gig poster", "borrowed_from": "screen-printed gig posters, flyposting, risograph zines",
        "type_voice": "Condensed or super-bold grotesk at poster size, words stacked and cropped by the edge.",
        "layout": ["stacked headline blocks that fill the width", "overprinted colour shapes", "dates and lists as a line-up"],
        "colour": "Two or three flat spot colours that overprint; paper or black ground.",
        "imagery": "Photos as duotones in the spot colours, cropped hard.",
        "motion": "Marquee line-ups, shapes that slide in from the edges on scroll.",
        "set_pieces": ["a poster-sized hero headline", "a line-up list of services or dates", "a tear-off strip CTA"],
        "moves": ["oversize-type", "color-block", "marquee", "break-grid", "overlap"],
        "mood_tags": ["vivid", "dense"], "fits": ["event", "music", "bold", "loud", "young", "energetic", "agency", "festival", "bar"],
        "clash": ["calm", "luxury", "trustworthy", "quiet"],
    },
    "museum-label": {
        "name": "Museum & gallery", "borrowed_from": "gallery wall labels, exhibition wayfinding, catalogues",
        "type_voice": "One precise grotesk in a few sizes; numbers and labels tabular; huge room numbers.",
        "layout": ["work-on-wall framing with generous space", "wall labels beside each item", "room numbers as section markers"],
        "colour": "Gallery white or a single wall colour per room; colour comes from the work.",
        "imagery": "Photographed like artworks: square on, framed, with captions.",
        "motion": "Slow parallax like walking past; labels slide in beside work.",
        "set_pieces": ["room-number section openers", "one item hung alone like a masterpiece", "a catalogue index"],
        "moves": ["oversize-type", "break-grid", "scroll-moment", "color-block"],
        "mood_tags": ["airy", "muted", "light"], "fits": ["portfolio", "premium", "calm", "editorial", "design", "art", "architecture", "precise"],
        "clash": ["playful", "loud", "cheap"],
    },
    "menu-board": {
        "name": "Menu board", "borrowed_from": "café menu boards, letter boards, diner menus",
        "type_voice": "A bold rounded or slab display face with dotted leaders and right-aligned prices.",
        "layout": ["menu columns with leaders", "specials boards", "letter-board headlines"],
        "colour": "Dark board or bright enamel ground, chalky light type, one bright special colour.",
        "imagery": "Close, appetising crops in round or arched frames.",
        "motion": "Leaders draw across, specials stickers pop.",
        "set_pieces": ["a full menu board of services and prices", "a daily special sticker", "a letter-board hero"],
        "moves": ["color-block", "sticker", "oversize-type", "stagger-layout"],
        "mood_tags": ["warm", "vivid"], "fits": ["cafe", "food", "restaurant", "bakery", "shop", "salon", "pet", "friendly", "local"],
        "clash": ["technical", "minimal", "corporate"],
    },
    "swiss-poster": {
        "name": "Swiss poster", "borrowed_from": "International Typographic Style posters, transit maps",
        "type_voice": "One neo-grotesk, flush left, huge weight contrast; numbers as graphic shapes.",
        "layout": ["a strict visible grid with one element breaking it", "big numbers as structure", "asymmetric balance"],
        "colour": "White or black plus one hot signal colour, used in big solid fields.",
        "imagery": "Few images, cut square and placed on the grid like blocks.",
        "motion": "Precise slides along grid lines; nothing bounces.",
        "set_pieces": ["one huge number per section", "a colour field that splits the page", "a grid diagram of how it works"],
        "moves": ["oversize-type", "break-grid", "color-block", "stagger-layout"],
        "mood_tags": ["muted", "light"], "fits": ["saas", "software", "precise", "technical", "clear", "modern", "finance", "agency"],
        "clash": ["cosy", "rustic", "handmade"],
    },
    "travel-ticket": {
        "name": "Tickets & stamps", "borrowed_from": "rail tickets, passport stamps, luggage labels, postcards",
        "type_voice": "A typewriter or ticket mono for details, a bold display for destinations.",
        "layout": ["perforated ticket cards", "stamps and postmarks as badges", "itineraries as timelines"],
        "colour": "Card stock colours with one ink and one stamp colour.",
        "imagery": "Postcard-shaped photos with white borders, overlapping.",
        "motion": "Tickets tear and slide, stamps thump in.",
        "set_pieces": ["a ticket-shaped booking CTA", "stamps for proof", "a postcard collage"],
        "moves": ["tilt", "sticker", "collage", "deck", "overlap"],
        "mood_tags": ["warm", "balanced-colour"], "fits": ["travel", "event", "hospitality", "booking", "adventure", "friendly", "local"],
        "clash": ["corporate", "technical"],
    },
    "packaging": {
        "name": "Product packaging", "borrowed_from": "cereal boxes, tins, labels and cartons",
        "type_voice": "Chunky, characterful display type set on curves and badges; a sturdy sans for facts.",
        "layout": ["panels like box faces", "nutrition-label tables", "badges and seals"],
        "colour": "Saturated brand colour fields with a contrasting label colour.",
        "imagery": "Products cut out and oversized, breaking out of their panels.",
        "motion": "Products pop and tilt; badges spin slowly with scroll.",
        "set_pieces": ["a product bursting out of the hero panel", "a nutrition-label comparison", "seals of proof"],
        "moves": ["color-block", "overlap", "sticker", "oversize-type", "tilt"],
        "mood_tags": ["vivid", "warm"], "fits": ["ecommerce", "food", "drink", "consumer", "playful", "fun", "bold", "shop", "pet"],
        "clash": ["luxury", "serious", "quiet"],
    },
    # Rejected by the user (snaxx-tech, 2026-12-17: "I hate this approach"). Kept so a drafted concept in this
    # territory is recognised and scored down (docs/design-verdicts.json), not offered as new.
    "still-life": {
        "name": "Still life campaign", "borrowed_from": "brand campaign still lifes: hard sun, saturated seamless paper, objects that stand for a story",
        "type_voice": "One heavy grotesk with character at billboard scale over photographs; a plain sans for reading; small numbered tags.",
        "layout": ["the photograph is the page, full bleed", "a giant name crossing photo and colour field", "real screens on the photo's colour"],
        "colour": "Every colour comes from the photographs' backdrops, used as whole fields; one constant accent for actions.",
        "imagery": "Art-directed campaign photography (generated with approval when the client has none) plus real product screens.",
        "motion": "Push-ins: scroll moves the camera into an object in the photo and through it into the next photograph.",
        "set_pieces": ["a still-life hero whose objects are the index", "a push-in through an object into its world", "a full-bleed closing shot"],
        "moves": ["scroll-moment", "oversize-type", "color-block", "mask-reveal", "pin-story", "overlap"],
        "mood_tags": ["vivid", "image-led", "warm"], "fits": ["studio", "brand", "products", "apps", "bold", "crafted", "confident"],
        "clash": ["minimal", "quiet"],
    },
    "keynote": {
        "name": "The Keynote", "borrowed_from": "product launch keynotes: a dark stage, one line at a time",
        "type_voice": "One heavy grotesk at poster scale on a dark stage; mono labels.",
        "layout": ["one statement per scene", "products revealed full screen", "a spec sheet beside each product"],
        "colour": "Near-black stage, off-white type, one signal colour as whole scenes.",
        "imagery": "Product screens, square-on.",
        "motion": "Pinned scenes; each product scales up as you scroll.",
        "set_pieces": ["a statement built word by word", "a pinned product run", "a signal-colour cut"],
        "moves": ["oversize-type", "scroll-moment", "color-block", "mask-reveal"],
        "mood_tags": ["dark", "vivid"], "fits": ["software", "studio", "tech", "apps", "serious"],
        "clash": ["warm", "playful"],
    },
    "vending-machine": {
        "name": "Vending machine", "borrowed_from": "vending machines, snack packs, coils, keypads and drop trays",
        "type_voice": "Ultra-wide, fat display letters like a pack front; mono for codes and the LED strip.",
        "layout": ["the hero as the machine front with a glass window", "a keypad that picks a product", "a drop tray"],
        "colour": "One loud machine colour, dark glass, a colour per product pack.",
        "imagery": "Products as packs on coils behind glass.",
        "motion": "A coil turns and a pack drops into the tray as you scroll; keys press.",
        "set_pieces": ["a pack vending into the tray", "a keypad product picker", "a coin-slot contact"],
        "moves": ["color-block", "oversize-type", "overlap", "scroll-moment"],
        "mood_tags": ["vivid", "warm"], "fits": ["snack", "food", "playful", "fun", "studio", "products", "apps"],
        "clash": ["luxury", "serious", "quiet"],
    },
    "broadsheet": {
        "name": "Broadsheet newspaper", "borrowed_from": "newspaper front pages, magazine features",
        "type_voice": "A newspaper serif with big headlines, decks and bylines; columns with rules.",
        "layout": ["multi-column front page", "headline-deck-body hierarchy", "pull quotes and rules"],
        "colour": "Newsprint and ink, with one spot colour for the masthead.",
        "imagery": "Captioned photos with credits, set into columns.",
        "motion": "Rules draw, columns settle; very little else.",
        "set_pieces": ["a masthead hero", "a front page of features", "a giant pull quote"],
        "moves": ["oversize-type", "break-grid", "collage", "scroll-moment"],
        "mood_tags": ["text-led", "muted"], "fits": ["publishing", "editorial", "media", "news", "serious", "trustworthy", "consultancy"],
        "clash": ["playful", "neon"],
    },
    "control-panel": {
        "name": "Instrument panel", "borrowed_from": "hi-fi front panels, cockpit gauges, synthesizers",
        "type_voice": "A technical mono plus a compact grotesk; numbers on readouts.",
        "layout": ["panels with labelled controls", "readouts and meters", "patch-cable diagrams"],
        "colour": "Dark brushed surface or warm-grey panel with signal lights in one colour.",
        "imagery": "Product UI framed as screens in the panel.",
        "motion": "Meters fill, toggles click, readouts count on scroll.",
        "set_pieces": ["a hero panel with live-looking readouts", "a patchbay of integrations", "meters for stats"],
        "moves": ["color-block", "stagger-layout", "scroll-moment", "break-grid"],
        "mood_tags": ["dark", "cool"], "fits": ["saas", "software", "dev", "technical", "data", "music", "audio", "precise"],
        "clash": ["cosy", "rustic", "soft"],
    },
    "scrapbook": {
        "name": "Scrapbook & notice board", "borrowed_from": "community notice boards, scrapbooks, polaroids, tape",
        "type_voice": "A warm serif or marker hand for notes, a plain sans for facts.",
        "layout": ["pinned and taped cards at angles", "handwritten notes beside photos", "torn-paper edges"],
        "colour": "Cork, paper and two marker colours.",
        "imagery": "Instant-photo frames, overlapping, with captions.",
        "motion": "Cards drop and settle, notes flip, a deck you shuffle.",
        "set_pieces": ["a pinned-up hero collage", "a deck of reviews", "a notice-board visit card"],
        "moves": ["tilt", "collage", "deck", "sticker", "overlap"],
        "mood_tags": ["warm", "balanced-colour"], "fits": ["community", "local", "friendly", "family", "school", "charity", "pet", "shop"],
        "clash": ["luxury", "corporate", "technical"],
    },
    "nature-film": {
        "name": "Wildlife documentary", "borrowed_from": "nature documentaries, film title sequences, field-camera footage",
        "type_voice": "A big, confident grotesk for title cards, with a calm text face for subtitles and field notes.",
        "layout": ["full-bleed frames with letterbox bars", "chapter title cards between scenes", "subtitles and timecodes as captions"],
        "colour": "A rich grade taken from the footage, with one vivid title colour; scenes alternate dark and light.",
        "imagery": "Photos as film frames: full-bleed, tight crops, slow camera moves (pan, push-in).",
        "motion": "Camera moves on scroll: the letterbox opens, frames push in, a scene pins while its subtitles change.",
        "set_pieces": ["an opening title sequence", "a pinned scene with changing subtitles", "a horizontal reel of frames"],
        "moves": ["oversize-type", "mask-reveal", "pin-story", "horizontal-run", "scroll-moment"],
        "mood_tags": ["image-led", "vivid"], "fits": ["natural", "nature", "animals", "pet", "outdoors", "story", "warm", "wildlife", "film", "adventure"],
        "clash": ["technical", "corporate", "minimal"],
    },
    "atelier": {
        "name": "Atelier & lookbook", "borrowed_from": "fashion lookbooks, perfume ads, atelier tags",
        "type_voice": "A refined high-contrast serif at huge sizes with wide-tracked small caps.",
        "layout": ["full-bleed images with type over the fold", "asymmetric editorial spreads", "swing-tag details"],
        "colour": "One deep or one pale ground with a metallic or muted accent.",
        "imagery": "Moody, cinematic photography, cropped tall.",
        "motion": "Slow reveals and parallax, images unzoom.",
        "set_pieces": ["a lookbook spread", "a product hung like a garment tag", "a slow full-bleed reel"],
        "moves": ["oversize-type", "overlap", "break-grid", "scroll-moment"],
        "mood_tags": ["dark", "muted", "image-led"], "fits": ["luxury", "fashion", "beauty", "perfume", "premium", "elegant", "hotel"],
        "clash": ["playful", "cheap", "technical"],
    },
}


def _brief_words(brief: dict) -> set[str]:
    b = brief.get("brand") or {}
    words = {w.lower() for w in (b.get("mood") or [])}
    words |= {w.lower() for w in str(b.get("tone") or "").replace(",", " ").split()}
    words.add(str(brief.get("category") or "").lower())
    text = " ".join(str((brief.get("product") or {}).get(k) or "") for k in ("one_liner", "about", "problem")).lower()
    for t in TERRITORIES.values():
        words |= {f for f in t["fits"] if f in text}
    return words


def _avoid_words(brief: dict) -> set[str]:
    return {w.lower() for w in ((brief.get("brand") or {}).get("avoid") or [])}


def recent_territories(projects_root: Path, exclude: str | None = None, n: int = 5) -> list[str]:
    """Territories picked by the n most recent other projects (projects/*/plan/concept.json)."""
    found = []
    for f in projects_root.glob("*/plan/concept.json"):
        if exclude and f.parent.parent.name == exclude:
            continue
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        picked = next((x for x in d.get("concepts", []) if x["id"] == d.get("picked")), None)
        if picked:
            found.append((f.stat().st_mtime, picked["territory"]))
    return [t for _, t in sorted(found, reverse=True)[:n]]


def fit_score(tid: str, words: set[str], avoid: set[str], boldness: str, recent: list[str],
              adjust: dict[str, float] | None = None) -> float:
    t = TERRITORIES[tid]
    s = 0.25 * len(words & set(t["fits"])) - 0.5 * len(words & set(t["clash"])) - 0.6 * len(avoid & set(t["fits"]))
    if avoid & set(t["mood_tags"]):
        s -= 0.3
    if tid in recent:
        s -= 0.6 if tid == (recent[:1] or [None])[0] else 0.3
    # Bolder briefs lean to territories with more expressive moves.
    loud = sum(m in ("oversize-type", "color-block", "overlap", "tilt", "marquee") for m in t["moves"])
    s += {"safe": -0.05, "bold": 0.04, "wild": 0.09}.get(boldness, 0.04) * loud
    # The user's verdicts (docs/design-verdicts.json): a territory whose concept failed is pushed down, one behind a
    # good build gets a small lift. Recency still applies, so a good territory isn't repeated straight away.
    s += (adjust or {}).get(tid, 0.0)
    return round(s, 3)


def _distance(a: str, b: str) -> float:
    ta, tb = TERRITORIES[a], TERRITORIES[b]
    ma, mb = set(ta["moves"]), set(tb["moves"])
    ga, gb = set(ta["mood_tags"]), set(tb["mood_tags"])
    return 1 - (len(ma & mb) / len(ma | mb) * 0.6 + len(ga & gb) / max(1, len(ga | gb)) * 0.4)


def choose_three(brief: dict, boldness: str, recent: list[str], verdicts: list[dict] | None = None) -> list[tuple[str, float]]:
    """The best-fitting territory, then the two that best trade fit against contrast with those already chosen."""
    words, avoid = _brief_words(brief), _avoid_words(brief)
    vs = V.load() if verdicts is None else verdicts
    adjust = V.territory_adjustments(vs)
    banned = set((brief.get("creative") or {}).get("avoid_territories") or [])
    # a territory the user rejected on this same brief is ruled out too
    banned |= V.rejected_for(brief.get("project", ""), vs)
    # the brief's avoid_territories are ruled out, not just penalised (a strong fit must not bring one back)
    scored = {tid: fit_score(tid, words, avoid, boldness, recent, adjust) for tid in TERRITORIES if tid not in banned}
    chosen = [max(scored, key=scored.get)]
    while len(chosen) < 3:
        rest = [t for t in scored if t not in chosen]
        w = 0.8 if len(chosen) == 1 else 1.6   # the third is the wildcard: contrast counts double
        chosen.append(max(rest, key=lambda t: scored[t] + w * min(_distance(t, c) for c in chosen)))
    return [(t, scored[t]) for t in chosen]


def _concept(tid: str, score: float, brief: dict, boldness: str) -> dict:
    t = TERRITORIES[tid]
    name = (brief.get("product") or {}).get("name") or brief["project"]
    return {
        "id": tid, "territory": tid, "name": t["name"], "borrowed_from": t["borrowed_from"], "fit": score,
        "big_idea": f"{name} as {t['name'].lower()}: {t['borrowed_from'].split(',')[0]} turned into a website.",
        "type_voice": t["type_voice"], "layout_devices": t["layout"], "colour_behaviour": t["colour"],
        "image_treatment": t["imagery"], "motion_signature": t["motion"], "set_pieces": t["set_pieces"],
        "moves": t["moves"], "mood_tags": t["mood_tags"],
        "risks": [f"Must still read as {name}, not a pastiche of {t['borrowed_from'].split(',')[0]}.",
                  "Every move keeps the QA gate: contrast, reading order, reduced motion, LCP."],
    }


def draft(brief: dict, *, projects_root: Path = Path("projects")) -> dict:
    boldness = C.level(brief)
    recent = recent_territories(projects_root, exclude=brief["project"])
    # territories the brief rules out (e.g. used by an earlier variant without a concept.json) count as most recent
    recent = list(dict.fromkeys(((brief.get("creative") or {}).get("avoid_territories") or []) + recent))
    three = choose_three(brief, boldness, recent)
    concepts = [_concept(tid, s, brief, boldness) for tid, s in three]
    # The agent picks the boldest concept that fits; the draft pre-selects the best fit and the agent may change it.
    return {
        "project": brief["project"], "status": "draft", "boldness": boldness,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "recent_territories": recent, "concepts": concepts, "picked": concepts[0]["id"], "picked_by": "auto",
        "rationale": "Draft: best fit to the brief's mood, category and wording. Rewrite each concept for this brief, pick the "
                     "boldest that fits, and say why (picked_by: agent).",
    }


def load(plan_dir: Path) -> dict | None:
    f = Path(plan_dir) / "concept.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def picked(concept_doc: dict | None) -> dict | None:
    if not concept_doc:
        return None
    return next((c for c in concept_doc.get("concepts", []) if c["id"] == concept_doc.get("picked")), None)


def concept_md(doc: dict) -> str:
    L = [f"# Concept: {doc['project']}", "", f"Boldness: **{doc['boldness']}** · status: {doc['status']} · picked by: {doc['picked_by']}", ""]
    if doc.get("recent_territories"):
        L += [f"Recent projects used: {', '.join(doc['recent_territories'])} (penalised).", ""]
    for c in doc["concepts"]:
        mark = " ← picked" if c["id"] == doc["picked"] else ""
        L += [f"## {c['name']}{mark}", "", f"**Big idea.** {c['big_idea']}", "", f"Borrowed from: {c['borrowed_from']}.", "",
              f"- **Type:** {c['type_voice']}", f"- **Layout:** {'; '.join(c['layout_devices'])}", f"- **Colour:** {c['colour_behaviour']}",
              f"- **Images:** {c['image_treatment']}", f"- **Motion:** {c['motion_signature']}",
              f"- **Set pieces:** {'; '.join(c['set_pieces'])}", f"- **Moves:** {', '.join(c['moves'])}",
              f"- **Risks:** {' '.join(c['risks'])}", ""]
    L += ["## Why this one", "", doc["rationale"], ""]
    return "\n".join(L)


def write(plan_dir: Path, doc: dict) -> list[str]:
    from .brief import validate

    errors = validate(doc, "concept.schema.json")
    if errors:
        return errors
    plan_dir.mkdir(parents=True, exist_ok=True)
    (plan_dir / "concept.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    (plan_dir / "concept.md").write_text(concept_md(doc), encoding="utf-8")
    return []
