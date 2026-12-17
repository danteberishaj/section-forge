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
from section_forge.library import expressive as X
from section_forge.library.search import MAX_SOURCE_SHARE, search_sections

from . import creative as CR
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


def _compose_once(lib, pages: dict[str, list[Slot]], project_id, mood, avoid, picks, banned, ratings,
                  boldness: str = CR.DEFAULT) -> tuple[dict, list]:
    out, unfilled = {}, []
    reserved = set(picks.values())  # sections the user chose for some slot are never auto-picked elsewhere
    for route, slots in pages.items():
        chosen, ids, prev_src = [], [], None
        for s in slots:
            r = search_sections(lib, s.search, content_shape=s.content_shape or None, mood=mood, avoid=avoid, project_id=project_id,
                                selected=ids, plan_size=len(slots), k=16, include_excluded=bool(picks.get(s.slot)),
                                boldness=boldness)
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
            pool = [x for x in r["candidates"] if not x["excluded"] and x["section_id"] not in reserved
                    and x["section_id"] not in banned.get(s.slot, set())]
            chosen.append((s, c, alternates, pool))
            ids.append(c["section_id"])
            prev_src = c["source"]["id"]
        out[route] = chosen
    return out, unfilled


def compose(lib: Library, pages: dict[str, list[Slot]], *, brief: dict, project_id: str, mood: list[str], avoid: list[str],
            picks: dict[str, str] | None = None, tau: float = TAU, max_rounds: int = 5, density: str | None = None,
            boldness: str = CR.DEFAULT, concept: dict | None = None) -> dict:
    picks = picks or {}
    ratings = {r["id"]: r["rubric_score"] for r in lib.db.execute("SELECT id, rubric_score FROM section")}
    banned: dict[str, set[str]] = {}
    rounds = []
    for rnd in range(1, max_rounds + 1):
        chosen, unfilled = _compose_once(lib, pages, project_id, mood, avoid, picks, banned, ratings, boldness)
        creative = enforce_creative(chosen, boldness, picks, ratings)
        novelty_plan = {"pages": {route: [{"section_id": c["section_id"], "slot": s.slot} for s, c, *_ in items] for route, items in chosen.items()}}
        nov = check_novelty(lib, project_id, novelty_plan, tau=tau)
        rounds.append({"round": rnd, "novelty": round(nov["novelty"], 3), "ok": nov["ok"], "rule_problems": nov["rule_problems"],
                       "swapped": None})
        swap = (nov.get("suggest_swap") or {}).get("section_id")
        if nov["ok"] or not swap:
            break
        slot = next((s.slot for items in chosen.values() for s, c, *_ in items if c["section_id"] == swap), None)
        if not slot or slot in picks:
            break  # the user's own pick is never swapped away silently
        banned.setdefault(slot, set()).add(swap)
        rounds[-1]["swapped"] = {"slot": slot, "section_id": swap}

    plan_pages = []
    for route, items in chosen.items():
        sections = []
        for s, c, alts, _ in items:
            row = lib.section(c["section_id"])
            fit = fit_notes(s, c, row, brief, mood=mood, avoid=avoid, density=density)
            ex = c["components"].get("expressive")
            moves = CR.moves_for(s.slot, boldness, ex, (concept or {}).get("moves"), X.SET_PIECE)
            fit["operators"] = sorted(set(fit["operators"]) | set(moves))
            if moves:
                fit["text"] += f" Creative moves ({boldness}): {', '.join(moves)}."
            entry = {"slot": s.slot, "job": s.job, "question": s.question, "section_id": c["section_id"],
                     "source_site": (lib.source(row["source_site_id"]) or {}).get("url") or row["page_url"],
                     "source_template": c["source"].get("template"), "archetype": row["archetype"],
                     "retrieval_score": c["score"], "components": c["components"], "tags": c["tags"], "depth": row["capture_depth"],
                     "screenshot": lib.abs(row["screenshot"]) if row.get("screenshot") else None,
                     "fit_notes": fit["text"], "content_mapping": fit["mapping"], "capacity": fit["capacity"],
                     "variation_operators": fit["operators"], "media": s.media, "risks": fit["risks"],
                     "interaction": s.interaction, "alternates": alts, "picked_by": "user" if picks.get(s.slot) else "auto",
                     "creative": {"expressive": ex if ex is not None else 0.5, "label": X.label(ex if ex is not None else 0.5), "moves": moves}}
            if row.get("rubric_score") is not None:
                entry["score"] = row["rubric_score"]
                entry["rubric_notes"] = row.get("rubric_notes")
            sections.append(entry)
        plan_pages.append({"route": route, "sections": sections})

    last = rounds[-1]
    return {
        "project": brief["project"], "status": "draft", "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "direction": {"mood_tags": mood, "avoid_tags": avoid, "density": density},
        "creative": {**creative, "concept": (concept or {}).get("id"), "concept_name": (concept or {}).get("name")},
        "pages": plan_pages, "unfilled": unfilled,
        "novelty": {"score": last["novelty"], "threshold": tau, "passed": bool(last["ok"]) and not unfilled,
                    "closest_project": (nov.get("nearest") or {}).get("project_id"), "compared": nov.get("compared", 0),
                    "rule_problems": nov["rule_problems"], "rounds": rounds},
        "approved": False,
    }


# ---------- creativity (docs/design-principles.md §15) ----------

def _ex(c: dict) -> float:
    return c["components"].get("expressive", 0.5)


def _source_ok(items: list, i: int, cand: dict) -> bool:
    """Would putting cand at position i keep the plan's source rules (≤ 40 % per source, neighbours differ)?"""
    srcs = [c["source"]["id"] for j, (_, c, *_r) in enumerate(items) if j != i] + [cand["source"]["id"]]
    if srcs.count(cand["source"]["id"]) / len(srcs) > MAX_SOURCE_SHARE + 1e-9:
        return False
    if len(set(srcs)) < min(3, len(srcs)):
        return False
    near = [items[j][1]["source"]["id"] for j in (i - 1, i + 1) if 0 <= j < len(items)]
    return cand["source"]["id"] not in near


def _try_swap(items: list, i: int, floor: float, tol: float, ratings: dict, taken: set) -> dict | None:
    """Best candidate for position i with expressiveness ≥ floor, within tol of the current pick's score."""
    s, cur, alts, pool = items[i]
    best = None
    for cand in pool:
        if cand["section_id"] in taken or _ex(cand) < floor or cur["score"] - cand["score"] > tol:
            continue
        r = ratings.get(cand["section_id"])
        if r is not None and r < RUBRIC_PICK:
            continue
        if not _source_ok(items, i, cand):
            continue
        if best is None or cand["score"] > best["score"]:
            best = cand
    if best:
        items[i] = (s, best, [x["section_id"] for x in pool if x["section_id"] != best["section_id"]][:3], pool)
        taken.discard(cur["section_id"])
        taken.add(best["section_id"])
        return {"slot": s.slot, "from": cur["section_id"], "to": best["section_id"], "expressive": [round(_ex(cur), 3), round(_ex(best), 3)],
                "score_cost": round(cur["score"] - best["score"], 3)}
    return None


def enforce_creative(chosen: dict, boldness: str, picks: dict, ratings: dict) -> dict:
    """Swap picks (never the user's) so each page has its set pieces and no long run of plain sections.
    Gives up at most `swap_tol` retrieval score per swap; what can't be met is reported, not forced."""
    rules = CR.rules(boldness)
    report = {"boldness": boldness, "set_pieces": 0, "required_set_pieces": 0, "plain_runs": [], "swaps": [], "unmet": []}
    if not rules["min_set_pieces"] and not rules["max_plain_run"]:
        for items in chosen.values():
            report["set_pieces"] += sum(_ex(c) >= X.SET_PIECE for _, c, *_ in items)
        return report
    tol = rules["swap_tol"]
    for route, items in chosen.items():
        taken = {c["section_id"] for _, c, *_ in items}
        free = [i for i, (s, *_r) in enumerate(items) if not picks.get(s.slot) and s.slot not in CR.NOT_IN_RUNS]
        need = CR.min_set_pieces(boldness, len(items))
        report["required_set_pieces"] += need
        hero = next((i for i, (s, *_r) in enumerate(items) if s.slot == "hero"), None)
        if rules["hero_set_piece"] and hero is not None and hero in free and _ex(items[hero][1]) < X.SET_PIECE:
            sw = _try_swap(items, hero, X.SET_PIECE, tol, ratings, taken)
            if sw:
                report["swaps"].append({"page": route, "rule": "hero set piece", **sw})
        # More set pieces: upgrade the positions where it costs least.
        while sum(_ex(c) >= X.SET_PIECE for _, c, *_ in items) < need:
            options = []
            for i in free:
                if _ex(items[i][1]) >= X.SET_PIECE:
                    continue
                trial = list(items)
                sw = _try_swap(trial, i, X.SET_PIECE, tol, ratings, set(taken))
                if sw:
                    options.append((sw["score_cost"], i))
            if not options:
                break
            _, i = min(options)
            sw = _try_swap(items, i, X.SET_PIECE, tol, ratings, taken)
            report["swaps"].append({"page": route, "rule": "set pieces", **sw})
        # Break runs of plain sections: lift the middle of each over-long run to at least "steady".
        if rules["max_plain_run"]:
            for _ in range(len(items)):
                labels = [(s.slot, X.label(_ex(c))) for s, c, *_ in items]
                runs = [r for r in CR.plain_runs(labels) if len(r) > rules["max_plain_run"]]
                if not runs:
                    break
                run = runs[0]
                order = sorted(run, key=lambda i: abs(i - run[len(run) // 2]))
                done = False
                for i in order:
                    if i in free:
                        sw = _try_swap(items, i, X.PLAIN, tol, ratings, taken)
                        if sw:
                            report["swaps"].append({"page": route, "rule": "plain run", **sw})
                            done = True
                            break
                if not done:
                    break
        n = sum(_ex(c) >= X.SET_PIECE for _, c, *_ in items)
        report["set_pieces"] += n
        if n < need:
            report["unmet"].append(f"{route}: {n} of {need} set pieces (no swap within {tol} of the best score); "
                                   "make the builder carry them with creative moves")
        if rules["hero_set_piece"] and hero is not None and _ex(items[hero][1]) < X.SET_PIECE:
            report["unmet"].append(f"{route}: the hero is not a set piece; its moves must make it one")
        labels = [(s.slot, X.label(_ex(c))) for s, c, *_ in items]
        page_runs = [[items[i][0].slot for i in r] for r in CR.plain_runs(labels)
                     if rules["max_plain_run"] and len(r) > rules["max_plain_run"]]
        report["plain_runs"] += page_runs
        if page_runs:
            report["unmet"].append(f"{route}: plain runs remain ({'; '.join(' → '.join(r) for r in page_runs)})")
    return report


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
