#!/usr/bin/env python3
"""Decide which fields are worth searching for a question, and check those guesses later.

  scout.py rate Q FIELD RATING --reason "..."   your estimate (0 to 1) that FIELD already has a
                                                method for Q; the graph's record for that field
                                                is stored beside it
  scout.py pick Q [--k 3]                       the fields to search: the k best rated, plus one
                                                to explore (a gap in the graph, else the lowest rated)
  scout.py miss Q FIELD --reason "queries tried"
                                                a translator searched FIELD and found no bridge
  scout.py score                                how often ratings, and the graph's record,
                                                predicted which fields produced a bridge that passed

Name fields as source.py does (an arXiv category such as stat.ML, or an OpenAlex field); a
prefix such as "stat" covers its sub-fields. This file owns scouts.jsonl.
"""
from __future__ import annotations

import json
from statistics import mean
from typing import Any

from source import ROOT, Parser, fail, finish, locked, now

SCOUTS = ROOT / "scouts.jsonl"
PASSED = ("tested", "proved")


def scouts() -> list[dict[str, Any]]:
    return [json.loads(l) for l in SCOUTS.read_text().splitlines() if l.strip()] if SCOUTS.exists() else []


def same_field(a: str, b: str) -> bool:
    a, b = a.lower(), b.lower()
    return a.startswith(b) or b.startswith(a)


def misses(qid: str) -> list[str]:
    """Distinct fields searched without a bridge; "stat" and "stat.ML" count once."""
    out: list[str] = []
    for f in sorted({s["field"].lower() for s in scouts() if s["q"] == qid and s.get("miss")}, key=len):
        if not any(same_field(f, g) for g in out):
            out.append(f)
    return out


def _ratings(qid: str) -> dict[str, float]:
    by_field: dict[str, list[float]] = {}
    for s in scouts():
        if s["q"] == qid and "rating" in s:
            by_field.setdefault(s["field"], []).append(s["rating"])
    return {f: mean(v) for f, v in by_field.items()}


def _outcome(qid: str, field: str, bridges: list[dict[str, Any]], index: dict[str, Any]) -> bool | None:
    """True: a bridge from the field passed. False: its bridges were refuted, or a search found none."""
    from claim import bridge_fields
    labels = [c["label"] for c in bridges if c["bridges"] == qid
              and any(same_field(field, f) for f in bridge_fields(c, index)[1])]
    if any(l in PASSED for l in labels):
        return True
    return False if "refuted" in labels or any(same_field(field, f) for f in misses(qid)) else None


def score() -> dict[str, Any]:
    from claim import claims
    from source import sources
    bridges, index = [c for c in claims() if c.get("bridges")], sources()
    tally = {k: {"fields": 0, "passed": 0} for k in ("rated_likely", "rated_unlikely", "graph_likely", "graph_unlikely")}
    seen = set()
    for s in scouts():
        if "rating" not in s or (s["q"], s["field"]) in seen:
            continue
        seen.add((s["q"], s["field"]))
        hit = _outcome(s["q"], s["field"], bridges, index)
        if hit is None:
            continue
        record = s.get("evidence") or {}
        for key in ("rated_likely" if _ratings(s["q"])[s["field"]] >= 0.5 else "rated_unlikely",
                    *(["graph_likely" if record.get("passed") else "graph_unlikely"] if record else [])):
            tally[key]["fields"] += 1
            tally[key]["passed"] += hit
    return tally


def main() -> None:
    p = Parser(__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    for name in ("rate", "miss"):
        s = sub.add_parser(name)
        s.add_argument("question")
        s.add_argument("field")
        if name == "rate":
            s.add_argument("rating", type=float)
        s.add_argument("--reason", required=True)
    k = sub.add_parser("pick")
    k.add_argument("question")
    k.add_argument("--k", type=int, default=3)
    sub.add_parser("score")
    a = p.parse_args()

    if a.command == "score":
        finish(score())
    if a.command in ("rate", "miss"):
        a.field = a.field.strip() or fail("give a field")
    from graph import fields
    graph = fields(a.question)  # also checks the question exists
    if a.command == "pick":
        rated = sorted(_ratings(a.question).items(), key=lambda x: -x[1])
        search = [f for f, _ in rated[:a.k]]
        spare = [f for f in graph["gaps"] if not any(same_field(f, s) for s in search)] + [f for f, _ in rated[a.k:]][-1:]
        finish({"search": search, "explore": spare[0] if spare else None,
                "ratings": {f: round(r, 2) for f, r in rated}, "graph": graph})
    if a.command == "rate" and not 0 <= a.rating <= 1:
        fail("RATING is a probability between 0 and 1")
    row = {"q": a.question, "field": a.field, "reason": a.reason.strip(), "at": now(),
           **({"miss": True} if a.command == "miss" else
              {"rating": a.rating, "evidence": next((r for f, r in graph["record"].items() if same_field(a.field, f)), None)})}
    with locked(), open(SCOUTS, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    finish({"recorded": row})


if __name__ == "__main__":
    main()
