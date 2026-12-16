"""Compose a draft section plan: one section per slot, page rules, novelty swaps, fit-note drafts.

The draft is a starting point for the design-research skill. The agent scores candidates with the rubric (cached via
`rate_section`, which this composer then prefers), overrides picks with `picks`, and rewrites the fit notes.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from section_forge.library import features as F
from section_forge.library.db import Library
from section_forge.library.novelty import TAU, check_novelty
from section_forge.library.search import search_sections

from .brief import Slot

RUBRIC_PICK = 65          # rubric scores below this are only picked when nothing better exists (section-rubric.md)
NEAR = 0.08               # a lower-ranked candidate within this score of the best may be taken to vary the source
FLEX_LISTS = {"trust", "integrations", "faq", "testimonials", "stats"}   # lists whose length flexes without re-gridding


class PickError(ValueError):
    pass


def _rank(cands: list[dict], ratings: dict[str, float | None]) -> list[dict]:
    """Search order, except rubric-rejected sections (< 65) go last."""
    return sorted(cands, key=lambda c: (ratings.get(c["section_id"]) is not None and ratings[c["section_id"]] < RUBRIC_PICK,))


def _choose(cands: list[dict], prev_source: str | None) -> dict:
    """Best candidate, but avoid two adjacent sections from the same source when a near-equal alternative exists."""
    best = cands[0]
    if best["source"]["id"] != prev_source:
        return best
    for c in cands[1:4]:
        if c["source"]["id"] != prev_source and best["score"] - c["score"] <= NEAR:
            return c
    return best


def _compose_once(lib, pages: dict[str, list[Slot]], project_id, mood, avoid, picks, banned, ratings) -> tuple[dict, list]:
    out, unfilled = {}, []
    reserved = set(picks.values())  # sections the user chose for some slot are never auto-picked elsewhere
    for route, slots in pages.items():
        chosen, ids, prev_src = [], [], None
        for s in slots:
            r = search_sections(lib, s.search, content_shape=s.content_shape or None, mood=mood, avoid=avoid, project_id=project_id,
                                selected=ids, plan_size=len(slots), k=12, include_excluded=bool(picks.get(s.slot)))
            want = picks.get(s.slot)
            if want:
                hit = next((c for c in r["candidates"] if c["section_id"] == want), None)
                if not hit:
                    raise PickError(f"{s.slot}: {want} is not a {s.search} section in the library")
                if hit["excluded"]:
                    raise PickError(f"{s.slot}: {want} breaks a plan rule ({hit['excluded']})")
                c = hit
            else:
                cands = _rank([c for c in r["candidates"] if not c["excluded"] and c["section_id"] not in banned.get(s.slot, set())
                               and c["section_id"] not in reserved], ratings)
                if not cands:
                    unfilled.append({"page": route, "slot": s.slot, "search": s.search, "reason": "no eligible candidate"})
                    continue
                c = _choose(cands, prev_src)
            alternates = [x["section_id"] for x in r["candidates"] if not x["excluded"] and x["section_id"] != c["section_id"]][:3]
            chosen.append((s, c, alternates))
            ids.append(c["section_id"])
            prev_src = c["source"]["id"]
        out[route] = chosen
    return out, unfilled


def compose(lib: Library, pages: dict[str, list[Slot]], *, brief: dict, project_id: str, mood: list[str], avoid: list[str],
            picks: dict[str, str] | None = None, tau: float = TAU, max_rounds: int = 5, density: str | None = None) -> dict:
    picks = picks or {}
    ratings = {r["id"]: r["rubric_score"] for r in lib.db.execute("SELECT id, rubric_score FROM section")}
    banned: dict[str, set[str]] = {}
    rounds = []
    for rnd in range(1, max_rounds + 1):
        chosen, unfilled = _compose_once(lib, pages, project_id, mood, avoid, picks, banned, ratings)
        novelty_plan = {"pages": {route: [{"section_id": c["section_id"], "slot": s.slot} for s, c, _ in items] for route, items in chosen.items()}}
        nov = check_novelty(lib, project_id, novelty_plan, tau=tau)
        rounds.append({"round": rnd, "novelty": round(nov["novelty"], 3), "ok": nov["ok"], "rule_problems": nov["rule_problems"],
                       "swapped": None})
        swap = (nov.get("suggest_swap") or {}).get("section_id")
        if nov["ok"] or not swap:
            break
        slot = next((s.slot for items in chosen.values() for s, c, _ in items if c["section_id"] == swap), None)
        if not slot or slot in picks:
            break  # the user's own pick is never swapped away silently
        banned.setdefault(slot, set()).add(swap)
        rounds[-1]["swapped"] = {"slot": slot, "section_id": swap}

    plan_pages = []
    for route, items in chosen.items():
        sections = []
        for s, c, alts in items:
            row = lib.section(c["section_id"])
            fit = fit_notes(s, c, row, brief, mood=mood, avoid=avoid, density=density)
            entry = {"slot": s.slot, "job": s.job, "question": s.question, "section_id": c["section_id"],
                     "source_site": (lib.source(row["source_site_id"]) or {}).get("url") or row["page_url"],
                     "source_template": c["source"].get("template"), "archetype": row["archetype"],
                     "retrieval_score": c["score"], "components": c["components"], "tags": c["tags"], "depth": row["capture_depth"],
                     "screenshot": lib.abs(row["screenshot"]) if row.get("screenshot") else None,
                     "fit_notes": fit["text"], "content_mapping": fit["mapping"], "capacity": fit["capacity"],
                     "variation_operators": fit["operators"], "media": s.media, "risks": fit["risks"],
                     "interaction": s.interaction, "alternates": alts, "picked_by": "user" if picks.get(s.slot) else "auto"}
            if row.get("rubric_score") is not None:
                entry["score"] = row["rubric_score"]
                entry["rubric_notes"] = row.get("rubric_notes")
            sections.append(entry)
        plan_pages.append({"route": route, "sections": sections})

    last = rounds[-1]
    return {
        "project": brief["project"], "status": "draft", "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "direction": {"mood_tags": mood, "avoid_tags": avoid, "density": density},
        "pages": plan_pages, "unfilled": unfilled,
        "novelty": {"score": last["novelty"], "threshold": tau, "passed": bool(last["ok"]) and not unfilled,
                    "closest_project": (nov.get("nearest") or {}).get("project_id"), "compared": nov.get("compared", 0),
                    "rule_problems": nov["rule_problems"], "rounds": rounds},
        "approved": False,
    }


# ---------- fit notes ----------

def _shape_of(row: dict) -> dict:
    return F.content_shape(row.get("outline") or {})


def fit_notes(s: Slot, cand: dict, row: dict, brief: dict, *, mood: list[str], avoid: list[str], density: str | None) -> dict:
    """Draft fit note from measurable facts. The agent rewrites it after looking at the section."""
    src = _shape_of(row)
    want = s.content_shape or {}
    tags = set(cand.get("tags") or [])
    notes, ops, risks = [], [], []

    mapping = {}
    for k, v in (s.content or {}).items():
        if v:
            mapping[k] = "; ".join(map(str, v)) if isinstance(v, list) else str(v)

    capacity = None
    if "items" in want and want["items"]:
        have, need = src["items"], want["items"]
        capacity = {"source_items": have, "brief_items": need}
        if have == need:
            notes.append(f"Capacity matches: {need} items.")
        elif s.slot in FLEX_LISTS:
            notes.append(f"Source shows {have} items, brief has {need}: the list {'grows' if need > have else 'shrinks'}; keep the item pattern.")
        else:
            notes.append(f"Source fits {have} items, brief has {need}: re-grid (e.g. {need} columns or a {2 if need == 4 else need}-up layout) rather than pad or cut.")
            ops.append("re-grid")

    if want.get("price") and not src["price"]:
        notes.append("Source has no visible prices: pricing cards must be added in the spec.")
        risks.append("structure change for prices")

    for need in s.media:
        if need.get("optional"):
            if not need["have"] and src["images"]:
                notes.append(f"Source uses {need['kind']} images the brief lacks; drop them (they're optional here).")
                ops.append("media-swap")
        elif not need["have"] and need["count"]:
            notes.append(f"Needs {need['count']} {need['kind']} image(s) the user doesn't have yet: get them or swap the media.")
            risks.append(f"missing {need['kind']} imagery")
            ops.append("media-swap")
    if src["videos"] and not any(m["kind"] == "video" for m in s.media):
        notes.append("Source relies on video; replace with product UI stills or a CSS motion treatment.")
        ops.append("media-swap")

    if density == "airy" and "dense" in tags or density == "dense" and "airy" in tags:
        notes.append(f"Source is {'dense' if 'dense' in tags else 'airy'}; adjust spacing to the {density} direction.")
        ops.append("density")
    bad = sorted(tags & set(avoid))
    if bad:
        notes.append(f"Carries avoided traits ({', '.join(bad)}): re-skin must remove them.")
        ops.append("surface")
    if "dark" in tags and "light" in mood or "light" in tags and "dark" in mood:
        notes.append("Opposite tone to the direction: keep the structure, take colour from the brand tokens.")

    if want.get("words") and src["words"] and want["words"] > src["words"] * 1.6:
        risks.append(f"brief copy (~{want['words']} words) is much longer than the source's (~{src['words']}): check measure and wrapping")
    if s.slot == "hero" and src["buttons"] >= 2:
        notes.append("§1 one primary action: one filled button for the goal, the second demoted to a text link.")
    if s.interaction:
        notes.append(f"Needs a {s.interaction}: spec all states, keyboard and reduced motion.")

    if not notes:
        notes.append("Structure fits as is; re-skin with brand tokens.")
    return {"text": " ".join(notes), "mapping": mapping, "capacity": capacity, "operators": sorted(set(ops)), "risks": risks}


def plan_for_novelty(plan: dict) -> dict:
    """The {pages: {route: [{section_id, slot, operators}]}} form check_novelty / record_usage take."""
    return {"pages": {p["route"]: [{"section_id": s["section_id"], "slot": s["slot"], "operators": s.get("variation_operators", [])}
                                   for s in p["sections"]] for p in plan["pages"]}}


def dumps(plan: dict) -> str:
    return json.dumps(plan, indent=1, ensure_ascii=False)
