# section_forge.research

The mechanical half of the [design-research skill](../../../.claude/skills/design-research/SKILL.md): brief → slots → Section Library (+ crawls for gaps only) → draft section plan. The agent supplies the judgement: the direction, rubric scores, final picks and fit notes.

| File | Role |
|---|---|
| `concept.py` | Three contrasting creative concepts per brief from territories outside web design (shop sign, seed packet, gig poster, museum label, …), fitted to the brief's words, varied against each other and the last five builds → `plan/concept.json` + `concept.md` (`schemas/concept.schema.json`) |
| `creative.py` | Boldness levels (safe / bold / wild), page rules (set pieces, plain runs), the creative moves with their how and guardrail, moves per slot |
| `brief.py` | Validate the brief; category → page arc and Framer category; slots with content shapes from the brief's real content (slots it can't fill are left out); brand mood words → library tags |
| `gather.py` | Search every slot; while slots have gaps (< 6 eligible or stale), crawl small batches of not-yet-captured templates (category → Trending → Best) within a budget, ingest, search again; contact sheets per slot |
| `compose.py` | One section per slot: page rules, rubric-rejected last, neighbours from different sources, user picks kept, creativity swaps (set pieces incl. the hero, no long plain runs, within a score margin), novelty swaps (≤ 5 rounds); fit-note drafts (capacity, media, density, avoided traits, copy length), variation operators and creative moves |
| `report.py` | `section-plan.md` with thumbnails, `image-report.md` |
| `pipeline.py` | `run()`: all of the above → `projects/<name>/plan/`, validated against `schemas/section-plan.schema.json` |
| `cli.py` | `sf research concept / slots / run / render / validate` |

```
uv run sf research concept examples/briefs/paceline.json --out projects/paceline/plan
uv run sf research slots examples/briefs/paceline.json
uv run sf research run examples/briefs/paceline.json --budget 8
uv run sf research run examples/briefs/paceline.json --no-crawl --pick hero=<section_id>
uv run sf research validate projects/paceline/plan/section-plan.json
```

On Windows without long-path support keep `SF_DATA` (and the project) at a short path: crawl screenshots are written several folders deep and fail past 260 characters. The crawler warns when this is likely.
