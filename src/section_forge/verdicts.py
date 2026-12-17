"""The user's verdicts on finished builds (docs/design-verdicts.json, written up in docs/design-verdicts.md).

Read by concept drafting (a territory the user judged poorly is pushed down; one behind a good build gets a small lift)
and by the design review (this build's scorecard is shown next to every rated build's)."""

from __future__ import annotations

import json
from pathlib import Path

VERDICTS = Path(__file__).resolve().parents[2] / "docs" / "design-verdicts.json"
RANK = {"rejected": 0, "fine": 1, "good": 2}

# Territory score adjustments. Only verdicts where the territory itself was at fault push it down: C v1's shopfront
# concept was approved and its execution failed, so it carries no penalty.
TERRITORY_ADJUST = {"rejected": -0.6, "fine": -0.3, "good": 0.1}


def load(path: Path | None = None) -> list[dict]:
    f = path or VERDICTS
    try:
        return json.loads(f.read_text(encoding="utf-8")).get("verdicts", [])
    except (OSError, json.JSONDecodeError):
        return []


def territory_adjustments(verdicts: list[dict]) -> dict[str, float]:
    """Territory → score change. A good verdict lifts a territory; a poor one lowers it only when the territory failed."""
    out: dict[str, float] = {}
    for v in verdicts:
        t = v.get("territory")
        if not t:
            continue
        if v["verdict"] == "good" or v.get("territory_at_fault"):
            out[t] = min(out.get(t, 0.0), TERRITORY_ADJUST[v["verdict"]]) if TERRITORY_ADJUST[v["verdict"]] < 0 \
                else out.get(t, 0.0) + TERRITORY_ADJUST[v["verdict"]]
    return out


def rated(verdicts: list[dict]) -> list[dict]:
    """Builds with a scorecard, best verdict first."""
    return sorted((v for v in verdicts if v.get("scorecard")), key=lambda v: -RANK[v["verdict"]])
