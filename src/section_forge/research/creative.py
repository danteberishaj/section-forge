"""Creativity rules shared by research, build briefs and review (docs/design-principles.md §15).

Boldness is the brief's `creative.boldness` (safe | bold | wild, default bold). It changes what gets picked, how a page
is composed, which creative moves each section is asked to make and what the review expects. It never changes the
QA gate: accessibility, performance and the content rules are the same at every level.
"""

from __future__ import annotations

import math

LEVELS = ("safe", "bold", "wild")
DEFAULT = "bold"

# Page composition per level. Set pieces = sections whose expressiveness (library/expressive.py) is ≥ SET_PIECE.
# `per` scales the minimum with page length (one set piece per `per` sections); `max_plain_run` caps consecutive plain
# content sections (nav, footer and logo rows don't count: they are plain by nature); `swap_tol` is how much retrieval
# score the composer may give up to satisfy the rules.
PAGE_RULES = {
    "safe": {"min_set_pieces": 0, "per": 99, "max_plain_run": None, "hero_set_piece": False, "swap_tol": 0.0, "moves": 0},
    "bold": {"min_set_pieces": 3, "per": 3, "max_plain_run": 2, "hero_set_piece": True, "swap_tol": 0.12, "moves": 2},
    "wild": {"min_set_pieces": 4, "per": 2, "max_plain_run": 1, "hero_set_piece": True, "swap_tol": 0.20, "moves": 3},
}
NOT_IN_RUNS = {"nav", "footer", "trust", "integrations"}


def level(brief: dict | None) -> str:
    b = ((brief or {}).get("creative") or {}).get("boldness")
    return b if b in LEVELS else DEFAULT


def rules(boldness: str) -> dict:
    return PAGE_RULES.get(boldness, PAGE_RULES[DEFAULT])


def min_set_pieces(boldness: str, n_sections: int) -> int:
    r = rules(boldness)
    return min(r["min_set_pieces"], math.ceil(n_sections / r["per"])) if r["min_set_pieces"] else 0


# Creative moves: variation operators that change expression, not content or reading order. Each carries how to do it
# and the guardrail that keeps it inside the QA gate. The builder picks up the ones the plan assigns per section.
MOVES = {
    "oversize-type": ("Set the section's key word, name or number as display type (≥ 12vw on desktop, clamp()ed) and let it be the image.",
                      "Real text in a heading, not an image; fluid size so 320 px doesn't overflow; ≥ 3:1 as large text."),
    "break-grid": ("Pull one element off the column grid: bleed past the container, offset it vertically, or span an odd number of columns.",
                   "DOM order = reading order; `overflow-x: clip` on the section so nothing scrolls sideways."),
    "overlap": ("Let two elements overlap on purpose (photo over the foot of a word, a card over a band's edge).",
                "No text under an image; z-order follows reading order; focus rings stay visible."),
    "tilt": ("Rotate a photo, card or sticker 2–8° so the page feels made by hand.",
             "|angle| ≤ 8° for media, ≤ 3° for text blocks; never rotate body copy."),
    "color-block": ("Give the section, or each item, a full field of a palette role (bands, panels, tiles in different roles).",
                    "Every text pair ≥ 4.5:1 on its block; ≤ 1 full-bleed band per 3 sections (§5)."),
    "collage": ("Compose images at mixed sizes and aspects on an editorial grid instead of an even row.",
                "Approved photos only; every crop checked by image-audit; one heading card keeps the reading order."),
    "sticker": ("A small rotated badge, stamp or seal carrying a real fact (a year, 'most booked', a place).",
                "Real information only; ≥ 14 px; drawn shapes, not emoji."),
    "marquee": ("One slow moving line of words or items.",
                "aria-hidden duplicate track, a pause button, ≥ 30 s loop, stopped under reduced motion (§8)."),
    "deck": ("Items as a stacked deck you flip through (cards behind cards, tossed and pulled).",
             "Cards behind are inert and aria-hidden; buttons, polite live counter, no autoplay."),
    "stagger-layout": ("Offset items progressively (a staircase, a zigzag, rising bars) so a list reads as a shape.",
                       "Same DOM order; bars keep ≥ 45 ch measure on phones."),
    "scroll-moment": ("A scroll-linked transform (drift, settle, swing, draw) on CSS scroll/view timelines.",
                      "Transform only, ≤ 20 % offset, visible before it runs, off under reduced motion, never on the LCP image during load (§7)."),
    # Modern composition and motion (the award bar, docs/design-verdicts.md): what current award-level sites do.
    "pin-story": ("Pin the section's stage (position: sticky) while its content changes as you scroll: steps, captions or images swap in place.",
                  "Native scroll, never hijacked; every step is real text in DOM order and reads as a plain list without JS, under reduced motion and on phones if needed."),
    "horizontal-run": ("A row that travels sideways as you scroll down (sticky track moved by a scroll timeline): a reel of items.",
                       "No horizontal page overflow; without scroll-timeline support or under reduced motion it is a normal swipeable, keyboard-focusable row."),
    "mask-reveal": ("Reveal an image or a word through a growing shape (clip-path circle, inset or the letters themselves) on scroll or entry.",
                    "Never hides the LCP image or text at rest; clip-path/transform only; fully visible without JS and under reduced motion."),
    "pointer-play": ("Something answers the visitor's pointer: a photo that leans or follows, a spotlight or reveal under the cursor, magnetic actions.",
                     "Decorative only: nothing needs a pointer to read or act; off on touch and under reduced motion; transform/clip only, rAF-throttled."),
}

# Which moves suit which slot, most characteristic first. The concept's own moves are tried first (concept.py).
SLOT_MOVES = {
    "hero": ["oversize-type", "mask-reveal", "pointer-play", "overlap", "tilt", "sticker", "scroll-moment"],
    "trust": ["marquee"], "integrations": ["marquee", "break-grid"],
    "problem": ["oversize-type", "color-block", "stagger-layout"],
    "overview": ["horizontal-run", "color-block", "break-grid", "collage", "stagger-layout"],
    "features": ["pin-story", "break-grid", "color-block", "stagger-layout", "collage"],
    "services": ["pin-story", "color-block", "collage", "break-grid", "tilt"],
    "work": ["horizontal-run", "collage", "break-grid", "scroll-moment", "tilt"],
    "about": ["mask-reveal", "oversize-type", "collage", "overlap", "sticker"],
    "how-it-works": ["pin-story", "stagger-layout", "color-block", "oversize-type"],
    "stats": ["oversize-type", "stagger-layout", "color-block"],
    "testimonials": ["horizontal-run", "deck", "oversize-type", "tilt", "color-block"],
    "team": ["collage", "tilt", "break-grid"],
    "comparison": ["color-block", "sticker"],
    "pricing": ["color-block", "sticker", "break-grid"],
    "faq": ["break-grid", "oversize-type", "color-block"],
    "cta": ["mask-reveal", "pointer-play", "oversize-type", "color-block", "overlap", "tilt"],
    "footer": ["oversize-type", "color-block"],
    "nav": [],
}


def moves_for(slot: str, boldness: str, expressive: float | None, concept_moves: list[str] | None = None,
              set_piece: float = 0.65) -> list[str]:
    """The creative moves a section should make: the concept's moves first, then the slot's; a section that is already a
    set piece needs one fewer (it brings its own boldness)."""
    n = rules(boldness)["moves"]
    if not n or slot == "nav":
        return []
    if expressive is not None and expressive >= set_piece:
        n -= 1
    pool = SLOT_MOVES.get(slot, ["color-block", "break-grid"])
    ordered = [m for m in (concept_moves or []) if m in pool] + [m for m in pool if m not in (concept_moves or [])]
    return ordered[:max(1, n)] if n > 0 else ordered[:1]


def plain_runs(labels: list[tuple[str, str]]) -> list[list[int]]:
    """Runs of consecutive plain content sections: labels are (slot, label) in page order; returns index runs."""
    runs, cur = [], []
    for i, (slot, lab) in enumerate(labels):
        if slot in NOT_IN_RUNS:
            continue
        if lab == "plain":
            cur.append(i)
        else:
            if cur:
                runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    return runs
