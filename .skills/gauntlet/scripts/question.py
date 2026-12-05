#!/usr/bin/env python3
"""Record a question, or list the questions with the bridges found for each.

  question.py <<'EOF'
  {"question": "the question, in its own field's words", "field": "the field it belongs to",
   "neutral": "the same problem with no field's jargon: what is given, what is wanted, what blocks it",
   "parents": ["Q1"], "move": "decompose", "generation": 1}
  EOF
  question.py tree

The first question (no parents) is the root. Every other question names its parents and the
move that produced it: decompose (a part of the parent), generalise, specialise, invert
(drop or reverse an assumption), translate (the same problem as another field would pose it)
or combine (two parents). Near-duplicates of existing questions are refused. Name the field
as source.py does (an arXiv category or an OpenAlex field).

Questions are scored by what their bridges achieved: 2 per bridge that passed its test, 1 per
field reached, the best bridge's rating above the starting 1200 (per 100), minus 1 per
refuted bridge. A question is closed when three fields were searched without a bridge
(scout.py miss). New questions may build only on open questions in the better-scoring half
of those tried (at least the best three), or on untried ones; "invert" is allowed on any, to learn from a failure.

A bridge is an idea recorded with claim.py ("bridges": "Q3") that carries a method from
another field to a question. This file owns questions.jsonl.
"""
from __future__ import annotations

import json
import sys
from typing import Any

from lib.similarity import similarity
from source import ROOT, fail, finish, locked, sources, write_file

QUESTIONS = ROOT / "questions.jsonl"
MOVES = ("decompose", "generalise", "specialise", "invert", "translate", "combine")
DUPLICATE = 0.9
CLOSE = 3


def questions() -> list[dict[str, Any]]:
    return [json.loads(l) for l in QUESTIONS.read_text().splitlines() if l.strip()] if QUESTIONS.exists() else []


def tree() -> list[dict[str, Any]]:
    from claim import bridge_fields, claims  # imported here: claim.py imports this file
    from rank import START, ratings
    from scout import misses
    elo, index = ratings()[0], sources()
    bridges = [c for c in claims() if c.get("bridges")]
    out = []
    for q in questions():
        mine = [{"id": c["id"], "label": c["label"], "elo": round(elo.get(c["id"], START)),
                 "from_field": sorted(bridge_fields(c, index)[1]), "statement": c["statement"]}
                for c in bridges if c["bridges"] == q["id"]]
        live = [b for b in mine if b["label"] in ("untested", "tested", "proved")]
        score = (2 * sum(b["label"] in ("tested", "proved") for b in mine) + len({f for b in live for f in b["from_field"]})
                 + (max((b["elo"] for b in live), default=START) - START) / 100 - sum(b["label"] == "refuted" for b in mine))
        out.append({**q, "score": round(score, 2), "closed": not live and len(misses(q["id"])) >= CLOSE, "bridges": mine})
    return out


def main() -> None:
    if sys.argv[1:2] in (["-h"], ["--help"]):
        print(__doc__)
        sys.exit(0)
    if sys.argv[1:2] == ["tree"]:
        finish({"questions": tree()})
    try:
        req = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        fail(f"stdin is not valid JSON: {e}")
    q = {k: str(req.get(k, "")).strip() for k in ("question", "neutral", "field")}
    parents = req.get("parents", [])
    if not all(q.values()):
        fail("give question, neutral (the problem without any field's jargon) and field")
    if parents and req.get("move") not in MOVES:
        fail(f"move must be one of {MOVES}")
    with locked():
        rows = questions()
        if rows and not parents:
            fail("the root question exists; give parents and move")
        missing = [p for p in parents if p not in {r["id"] for r in rows}]
        if missing:
            fail(f"unknown parents: {missing}")
        scored = {t["id"]: t for t in tree()}
        tried = sorted((i for i, t in scored.items() if t["bridges"]), key=lambda i: -scored[i]["score"])
        weak = [p for p in parents if scored[p]["closed"] or p in tried[max(3, (len(tried) + 1) // 2):]]
        if weak and req["move"] != "invert":
            fail(f"{weak} are closed or low-scoring (question.py tree); build on a stronger question, "
                 "or invert an assumption of these", 1)
        for r in rows:
            if similarity(q["question"], r["statement"]) >= DUPLICATE:
                fail(f"near-duplicate of {r['id']}: \"{r['statement']}\"", 1)
        row = {"id": f"Q{len(rows) + 1}", "statement": q["question"], "neutral": q["neutral"], "field": q["field"],
               "move": req["move"] if parents else "root", "parents": parents, "generation": int(req.get("generation", 1))}
        write_file(QUESTIONS, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows + [row]))
    finish({"id": row["id"]})


if __name__ == "__main__":
    main()
