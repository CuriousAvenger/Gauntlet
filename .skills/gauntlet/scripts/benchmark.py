#!/usr/bin/env python3
"""Measure whether Gauntlet rediscovers known transfers between fields.

  benchmark.py list            the cases: a question and its home field, without the answer
  benchmark.py score CASE      after running the question in this folder (scout, translate,
                               rank): was the known bridge found, and how high was it ranked?

Run one case per research folder, with the case's question in AGENTS.md. The answers are in
benchmark/cases.jsonl: do not show that file to the agents being measured. The famous cases
are in any model's memory, so a hit shows the pipeline works, not that it discovers.
"""
from __future__ import annotations

import json
from pathlib import Path

from claim import bridge_fields, claims
from rank import leaderboard
from scout import same_field
from source import Parser, fail, finish, sources

CASES = Path(__file__).resolve().parents[1] / "benchmark" / "cases.jsonl"

p = Parser(__doc__)
sub = p.add_subparsers(dest="command", required=True)
sub.add_parser("list")
sub.add_parser("score").add_argument("case")
a = p.parse_args()

cases = [json.loads(l) for l in CASES.read_text().splitlines() if l.strip()]
if a.command == "list":
    finish({"cases": [{k: c[k] for k in ("id", "field", "question")} for c in cases]})
answer = (next((c for c in cases if c["id"] == a.case), None) or fail(f"no case {a.case}"))["answer"]
by_id, index = {c["id"]: c for c in claims()}, sources()
ranked = [by_id[r["id"]] for r in leaderboard() if by_id[r["id"]].get("bridges")]
out = {"bridges": len(ranked), "method_found_at_rank": None, "field_found_at_rank": None}
for n, c in enumerate(ranked, 1):
    text = " ".join(q["quote"] for q in c.get("prior_work", [])).lower()
    if out["method_found_at_rank"] is None and any(m in text for m in answer["method"]):
        out["method_found_at_rank"] = n
    if out["field_found_at_rank"] is None and any(same_field(f, g) for f in bridge_fields(c, index)[1] for g in answer["fields"] if f):
        out["field_found_at_rank"] = n
finish(out)
