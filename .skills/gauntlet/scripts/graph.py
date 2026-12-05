#!/usr/bin/env python3
"""The knowledge graph: questions, sources (by their jargon-free cards), claims, ideas and
bridges, and the links between them. It is derived from the folder's records, never edited
by hand, and shared: every research folder publishes its graph to $GAUNTLET_STORE
(default ~/.gauntlet), so a new problem can see what earlier ones found.

  graph.py show [ID]                       the graph's size, or one node and its links
  graph.py similar ID|"TEXT" [--k 5]       the closest questions and source cards, in any folder
  graph.py fields Q                        which fields answered questions like Q before, and
                                           gaps: fields with similar cards but no bridge tried
  graph.py link A B TYPE --url URL --quote "exact words"
                                           add a link of any type between two nodes, backed by a quote
  graph.py sync                            publish this folder's graph (report.py does this too)
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

from claim import bridge_fields, claims, normalize, quote_in
from lib.similarity import closest, similarity
from question import questions
from scout import misses, same_field
from source import ROOT, Parser, fail, finish, locked, now, source_text, sources, write_file

STORE = Path(os.environ.get("GAUNTLET_STORE") or Path.home() / ".gauntlet") / "graphs"
LINKS = ROOT / "links.jsonl"
ALIKE = 0.3  # questions or cards at least this similar count as the same kind of problem
PASSED = ("tested", "proved")


def links() -> list[dict[str, Any]]:
    return [json.loads(l) for l in LINKS.read_text().splitlines() if l.strip()] if LINKS.exists() else []


def build() -> dict[str, Any]:
    index = sources()
    nodes = [{"id": q["id"], "kind": "question", "text": q["neutral"], "field": q["field"]} for q in questions()]
    nodes += [{"id": s["id"], "kind": "source", "text": s.get("card", ""), "field": s.get("field", ""), "title": s["title"]}
              for s in index.values() if s["status"] == "read"]
    edges = [[p, q["id"], q["move"]] for q in questions() for p in q["parents"]]
    for c in claims():
        bridge = {"question": c["bridges"], "away": sorted(bridge_fields(c, index)[1])} if c.get("bridges") else {}
        nodes.append({"id": c["id"], "kind": "bridge" if bridge else "idea" if "settling_test" in c else "claim",
                      "text": c["statement"], "label": c["label"], **bridge})
        edges += [[c["id"], q["source"], "quotes"] for q in c["quotes"]]
        edges += [[c["id"], q["source"], "borrows"] for q in c.get("prior_work", [])]
        edges += [[p, c["id"], "evolves"] for p in c.get("parents", [])]
        edges += [[c["id"], c["bridges"], "bridges"]] if bridge else []
    return {"folder": str(ROOT), "nodes": nodes, "edges": edges + [[l["a"], l["b"], l["type"]] for l in links()]}


def _slice() -> Path:
    return STORE / (hashlib.sha256(str(ROOT).encode()).hexdigest()[:16] + ".json")


def sync() -> dict[str, Any]:
    graph = build()
    write_file(_slice(), json.dumps(graph, ensure_ascii=False))
    return graph


def everything() -> list[dict[str, Any]]:
    """This folder's graph first, then every other folder's published graph."""
    return [build()] + [json.loads(p.read_text()) for p in sorted(STORE.glob("*.json")) if p != _slice()]


def similar(text: str, k: int = 5, skip: str = "") -> list[dict[str, Any]]:
    found = {f"{i}|{n['id']}": (g["folder"], n) for i, g in enumerate(everything()) for n in g["nodes"]
             if n["kind"] in ("question", "source") and n["text"] and (i, n["id"]) != (0, skip)}
    return [{"folder": found[key][0], **found[key][1], "similarity": round(score, 2)}
            for score, key, _ in closest(text, [(key, n["text"]) for key, (_, n) in found.items()], k)]


def fields(qid: str) -> dict[str, Any]:
    q = next((q for q in questions() if q["id"] == qid), None) or fail(f"no question {qid} (see question.py tree)")
    record: dict[str, dict[str, int]] = {}
    seen = set()
    for i, g in enumerate(everything()):
        alike = {n["id"] for n in g["nodes"] if n["kind"] == "question" and (i, n["id"]) != (0, qid)
                 and similarity(q["neutral"], n["text"]) >= ALIKE}
        for n in g["nodes"]:
            if n["kind"] == "bridge" and n["question"] in alike:
                for f in n["away"]:
                    r = record.setdefault(f, {"tried": 0, "passed": 0, "refuted": 0})
                    r["tried"] += 1
                    r["passed"] += n["label"] in PASSED
                    r["refuted"] += n["label"] == "refuted"
            elif n["kind"] == "source" and n["field"] and n["text"] and similarity(q["neutral"], n["text"]) >= ALIKE:
                seen.add(n["field"])
    done = [q["field"], *misses(qid)] + [f for n in build()["nodes"] if n.get("question") == qid for f in n["away"]]
    return {"record": record, "gaps": sorted(f for f in seen - set(record) if not any(same_field(f, d) for d in done))}


def main() -> None:
    p = Parser(__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("show").add_argument("id", nargs="?")
    s = sub.add_parser("similar")
    s.add_argument("text")
    s.add_argument("--k", type=int, default=5)
    sub.add_parser("fields").add_argument("question")
    l = sub.add_parser("link")
    for name in ("a", "b", "type"):
        l.add_argument(name)
    l.add_argument("--url", required=True)
    l.add_argument("--quote", required=True)
    sub.add_parser("sync")
    a = p.parse_args()

    if a.command == "similar":
        q = next((q for q in questions() if q["id"] == a.text), None)
        finish({"similar": similar(q["neutral"] if q else a.text, a.k, q["id"] if q else "")})
    if a.command == "fields":
        finish(fields(a.question))
    if a.command == "link":
        src = sources().get(a.url)
        if not a.type.strip() or len(normalize(a.quote)) < 20:
            fail("give a link type and a full sentence as the quote")
        if not src or src["status"] != "read" or not quote_in(a.quote, source_text(src)):
            fail("the quote was not found word for word in a saved source (read it with source.py first)", 1)
        missing = [i for i in (a.a, a.b) if i not in {n["id"] for n in build()["nodes"]}]
        if missing:
            fail(f"no such node: {missing} (see graph.py show)")
        with locked(), open(LINKS, "a", encoding="utf-8") as f:
            f.write(json.dumps({"a": a.a, "b": a.b, "type": a.type, "source": src["id"], "url": a.url,
                                "quote": a.quote.strip(), "at": now()}, ensure_ascii=False) + "\n")
        finish({"linked": f"{a.a} -{a.type}-> {a.b}"})
    graph = sync() if a.command == "sync" else build()
    if a.command == "show" and a.id:
        node = next((n for n in graph["nodes"] if n["id"] == a.id), None) or fail(f"no such node: {a.id}")
        finish({"node": node, "links": [e for e in graph["edges"] if a.id in e[:2]]})
    kinds: dict[str, int] = {}
    for n in graph["nodes"]:
        kinds[n["kind"]] = kinds.get(n["kind"], 0) + 1
    finish({"nodes": kinds, "links": len(graph["edges"]), "folders_in_store": len(everything())})


if __name__ == "__main__":
    main()
