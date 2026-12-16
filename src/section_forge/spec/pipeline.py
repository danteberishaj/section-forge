"""Library section → deep capture → spec → grey-box verify → library (verified).

Round 1 reuses a capture that already has wireframes; if it fails, round 2 re-captures once (late-loading content and
entrance animations are the usual cause) and verifies again.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
from pathlib import Path
from typing import Callable

from section_forge.library.db import Library
from section_forge.library.ingest import ingest_capture, mark_verified
from section_forge.research.brief import validate

from .build import build_spec
from .check import Thresholds, verify_spec


CAPTURE_TIMEOUT_S = 480   # a normal section takes 1–3 minutes
_CAPTURE = ("import sys; from section_forge.capture.section import capture_section; "
            "print(capture_section(sys.argv[1], sys.argv[2], sys.argv[3]).dir)")


def _kill_tree(proc: subprocess.Popen) -> None:
    if os.name == "nt":   # the Playwright driver and Chromium are grandchildren: kill the whole tree
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    else:
        os.killpg(proc.pid, signal.SIGKILL)


def capture_guarded(url: str, selector: str, out_dir: Path, log: Callable[[str], None] = print,
                    timeout_s: int = CAPTURE_TIMEOUT_S, attempts: int = 2) -> Path:
    """Capture in a child process with a hard time limit. A live page occasionally stalls a capture indefinitely
    (a promise that never settles inside page.evaluate, which has no timeout); the child is killed and retried."""
    for attempt in range(1, attempts + 1):
        kw = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        proc = subprocess.Popen([sys.executable, "-c", _CAPTURE, url, selector, str(out_dir)],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", **kw)
        try:
            out, err = proc.communicate(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            _kill_tree(proc)
            proc.communicate()
            log(f"  capture stalled after {timeout_s}s (attempt {attempt}/{attempts})")
            continue
        if proc.returncode == 0 and out.strip():
            return Path(out.strip().splitlines()[-1])
        raise RuntimeError(f"capture failed: {(err or out).strip().splitlines()[-1:]}")
    raise TimeoutError(f"capture stalled {attempts}× for {url} {selector}")


def _has_wireframes(cap_dir: Path) -> bool:
    try:
        data = json.loads((cap_dir / "capture.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return all(bp.get("wireframe") and (cap_dir / bp["wireframe"]).exists() for bp in data["breakpoints"].values())


def plan_section_ids(plan_path: str | Path) -> list[str]:
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    ids = []
    for page in plan.get("pages", []):
        for s in page.get("sections", []):
            if s.get("section_id") and s["section_id"] not in ids:
                ids.append(s["section_id"])
    return ids


def spec_section(lib: Library, sec_id: str, recapture: bool = False, thresholds: Thresholds | None = None,
                 out_dir: str | Path | None = None, log: Callable[[str], None] = print) -> dict:
    row = lib.section(sec_id)
    if not row:
        raise KeyError(f"section {sec_id} is not in the library")
    out_dir = Path(out_dir) if out_dir else lib.root / "captures"
    src = lib.source(row["source_site_id"]) or {}
    cap_dir = Path(lib.abs(row["capture_path"])) if row.get("capture_path") else None
    rounds, report, spec = 0, None, None
    while rounds < 2:
        rounds += 1
        if recapture or rounds > 1 or not cap_dir or not _has_wireframes(cap_dir):
            log(f"  capturing {row['page_url']} {row['selector']}")
            cap_dir = capture_guarded(row["page_url"], row["selector"], out_dir, log)
        ingest_capture(lib, cap_dir, section_id_=sec_id)
        capture = json.loads((cap_dir / "capture.json").read_text(encoding="utf-8"))
        spec = build_spec(capture, sec_id, row["archetype"] or "unknown", src.get("template"))
        report = verify_spec(spec, cap_dir, thresholds)
        if report["passed"]:
            break
        log(f"  round {rounds}: " + ", ".join(f"{bp} {'ok' if v['passed'] else 'FAIL'}" for bp, v in report["breakpoints"].items()))
    spec["verification"] = {
        "status": "passed" if report["passed"] else "needs-review",
        "rounds": rounds,
        "method": report["method"],
        "diff": {bp: v.get("diff", {"error": v.get("error")}) for bp, v in report["breakpoints"].items()},
        "report": "verify/verify-report.json",
    }
    errors = validate(spec, "section-spec.schema.json")
    spec_path = cap_dir / "spec.json"
    spec_path.write_text(json.dumps(spec, indent=1, ensure_ascii=False), encoding="utf-8")
    verified = report["passed"] and not errors and mark_verified(lib, sec_id, cap_dir / "verify" / "verify-report.json", spec_path)
    if not verified:
        lib.db.execute("UPDATE section SET spec_path=? WHERE id=?", (lib.rel(spec_path), sec_id))
        lib.db.commit()
    return {"id": sec_id, "archetype": row["archetype"], "template": src.get("template"), "spec": str(spec_path),
            "passed": report["passed"], "schema_errors": errors[:5], "verified": verified, "rounds": rounds,
            "breakpoints": {bp: {k: (v.get("diff") or {}).get(k) for k in ("edge_pct", "tile_edge_pct", "ssim")} | {"passed": v["passed"]}
                            for bp, v in report["breakpoints"].items()}}


def run(ids: list[str], recapture: bool = False, log: Callable[[str], None] = print) -> list[dict]:
    results = []
    with Library() as lib:
        for i, sec_id in enumerate(ids, 1):
            log(f"[{i}/{len(ids)}] {sec_id}")
            try:
                r = spec_section(lib, sec_id, recapture=recapture, log=log)
            except Exception as e:  # one bad source must not stop the batch
                r = {"id": sec_id, "passed": False, "verified": False, "error": f"{type(e).__name__}: {e}"}
            log(f"  → {'verified' if r.get('verified') else 'needs review'}" + (f" ({r['error']})" if r.get("error") else ""))
            results.append(r)
    return results
