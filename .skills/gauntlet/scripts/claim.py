#!/usr/bin/env python3
"""Record a claim or an idea. Reads one JSON object on stdin:

  claim from sources:  {"statement": "...", "quotes": [{"url": "...", "quote": "exact words", "disagrees": false}]}
  new idea:            {"statement": "...", "settling_test": "the test that would settle it",
                        "prior_work": [{"url": "...", "quote": "the closest existing work, exact words"}],
                        "difference": "what this idea adds beyond that prior work",
                        "lens": "the field or angle it came from", "parents": ["I2"], "generation": 1,
                        "distinct_from": {"I4": "how it differs, if Gauntlet says it is similar"}}
  bridge:              an idea plus {"bridges": "Q3", "quotes": [{"url": "...", "quote": "the question's
                        side of the problem, from its own field"}]}; prior_work then quotes the
                        method from another field, and difference says why the two match
  more evidence:       {"add_to": "C3", "quotes": [...]}   or   {"add_to": "I3", "prior_work": [...], "difference": "..."}

  claim.py <<'EOF'
  {...}
  EOF

Read each URL with source.py first. Quotes are checked word for word against the saved copy,
and every number in the statement must appear in a quote. Problems come back under "fix";
a claim stays pending until a referee labels it.

An idea is labelled untested only once it is grounded: its closest prior work is quoted
word for word and the difference is stated. Near-duplicates of existing ideas are refused;
similar ones need "distinct_from". The reply lists the closest passages in the sources
already read, to help find the prior work.

A bridge carries a method from one field to a question (question.py) in another. It is
grounded only if both sides are quoted from sources whose recorded fields differ.

This file also owns claims.jsonl and the quote and number checks.
"""
from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from typing import Any

from lib.similarity import closest, passages, similarity
from question import questions
from source import ROOT, fail, finish, locked, now, sha256, source_text, sources, write_file

CLAIMS = ROOT / "claims.jsonl"
MAX_IDEAS = int(os.environ.get("GAUNTLET_MAX_IDEAS", "60"))  # caps exploration cost
DUPLICATE = 0.9      # at or above: the same idea reworded, refused
SIMILAR = 0.6        # at or above: accepted only with a stated difference (distinct_from)


def claims() -> list[dict[str, Any]]:
    return [json.loads(line) for line in CLAIMS.read_text().splitlines() if line.strip()] if CLAIMS.exists() else []


def save_claims(rows: list[dict[str, Any]]) -> None:
    rows = sorted(rows, key=lambda c: (c["id"][0], int(c["id"][1:])))
    write_file(CLAIMS, "".join(json.dumps(c, ensure_ascii=False) + "\n" for c in rows))


def get_claim(cid: str) -> dict[str, Any]:
    found = next((c for c in claims() if c["id"] == cid), None)
    if found is None:
        fail(f"no claim {cid} (see claims.jsonl)")
    return found


def put_claim(claim: dict[str, Any]) -> None:
    save_claims([c for c in claims() if c["id"] != claim["id"]] + [claim])


# ---- quote and number checks -------------------------------------------------------------

_CHARS = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-",
                        "−": "-", " ": " "})


def normalize(text: str, hyphen: str = "") -> str:
    """Case, whitespace, curly quotes, dashes and hyphenated line breaks; never drops words."""
    text = unicodedata.normalize("NFKC", text).translate(_CHARS)
    text = re.sub(r"(\w)-\s*\n\s*(\w)", rf"\1{hyphen}\2", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def quote_in(quote: str, text: str) -> bool:
    """Word for word after normalising; '...' skips text, and the pieces must appear in order.
    A hyphen at a line break may split a word or be a real hyphen, so both readings are tried."""
    return any(_in_order(quote, normalize(text, h)) for h in ("", "-"))


def _in_order(quote: str, hay: str) -> bool:
    pos, found = 0, False
    for piece in re.split(r"\.\.\.|…", quote):
        piece = normalize(piece).strip(" .")
        if piece:
            pos = hay.find(piece, pos)
            if pos < 0:
                return False
            pos, found = pos + len(piece), True
    return found


def numbers(text: str) -> list[tuple[float, int]]:
    """(value, decimals shown) for each number; '1,000' is one thousand; ids like C12 are ignored."""
    out = []
    for tok in re.findall(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?(?:[eE][-+]?\d+)?", unicodedata.normalize("NFKC", text)):
        tok = tok.replace(",", "") if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", tok) else tok.split(",")[0]
        mantissa = tok.lower().split("e")[0]
        out.append((float(tok), len(mantissa.split(".")[1]) if "." in mantissa else 0))
    return out


def quote_problems(claim: dict[str, Any]) -> list[str]:
    problems, index = [], sources()
    for q in claim["quotes"] + claim.get("prior_work", []):
        src = index.get(q["url"])
        if not src or src["status"] != "read":
            problems.append(f"{q['source']}: source was not read")
        elif src.get("retracted") or src.get("withdrawn"):
            problems.append(f"{q['source']}: the paper was retracted or withdrawn")
        elif sha256(ROOT / src["file"]) != src["sha256"]:
            problems.append(f"{q['source']}: saved copy was edited after it was fetched")
        elif len(normalize(q["quote"])) < 20:
            problems.append(f"{q['source']}: quote a full sentence, not a fragment")
        elif not quote_in(q["quote"], source_text(src)):
            problems.append(f"{q['source']}: quote not found word for word in the saved copy")
    return problems


_REFERENCE = re.compile(r"\b(?:fig(?:ure)?s?|tables?|eqs?|equations?|sections?|chapters?|appendix|refs?)\.?\s*"
                        r"\d+[a-z]?|\[\d+(?:\s*[,\u2013-]\s*\d+)*\]", re.I)


def number_problems(claim: dict[str, Any]) -> list[str]:
    """Each number in the statement must appear in a quote or a test log, allowing rounding to
    the precision the statement shows (a log value 8.14 supports "8", not "8.0"). Years and
    references to figures, tables, equations or citations are not measurements, so they are
    exempt."""
    evidence = " ".join(q["quote"] for q in claim["quotes"] + claim.get("prior_work", []))
    for run in (r for t in claim["tests"] for r in t["runs"]):
        log = ROOT / run["log"]
        evidence += "\n" + (log.read_text(errors="replace") if log.exists() else "")
    known = [v for v, _ in numbers(evidence)]
    statement = _REFERENCE.sub(" ", claim["statement"])
    return [f"the number {v:g} is not in any quote or test log"
            for v, places in numbers(statement)
            if not (places == 0 and 1900 <= v <= 2100) and not any(round(k, places) == round(v, places) for k in known)]


def bridge_fields(idea: dict[str, Any], index: dict[str, Any]) -> tuple[set[str], set[str]]:
    """Fields of the sources quoted for the question's side and for the borrowed method."""
    home, away = ({index.get(q["url"], {}).get("field", "") for q in idea.get(k, [])} for k in ("quotes", "prior_work"))
    return home, away


def grounding_problems(idea: dict[str, Any]) -> list[str]:
    """An idea is grounded when its closest prior work is quoted word for word and the
    difference from it is stated. Novelty is argued from evidence, never asserted."""
    problems = []
    if not idea.get("prior_work"):
        problems.append("quote the closest prior work (prior_work), even if it only partly overlaps")
    if not idea.get("difference", "").strip():
        problems.append("state what the idea adds beyond its prior work (difference)")
    if idea.get("bridges"):
        home, away = bridge_fields(idea, sources())
        if not home or not away or "" in home | away:
            problems.append("a bridge quotes the question's field (quotes) and the other field (prior_work), "
                            "from sources with a recorded field (source.py URL --field F)")
        elif home & away:
            problems.append(f"both sides of the bridge come from {sorted(home & away)}; quote the method from another field")
    return problems + quote_problems({"quotes": idea.get("quotes", []), "prior_work": idea.get("prior_work", [])})


def closest_in_sources(text: str, k: int = 3) -> list[dict[str, Any]]:
    """The passages in the sources read that are most similar to `text`."""
    by_key, candidates = {}, []
    for url, src in sources().items():
        if src["status"] == "read":
            for n, passage in enumerate(passages(source_text(src))):
                key = f"{src['id']}#{n}"
                by_key[key] = (src["id"], url)
                candidates.append((key, passage))
    return [{"source": by_key[key][0], "url": by_key[key][1], "text": passage[:400], "similarity": round(score, 2)}
            for score, key, passage in closest(text, candidates, k)]


# ---- the command ---------------------------------------------------------------------------

def _entries(items: list[dict[str, Any]], index: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for q in items:
        src = index.get(q.get("url"))
        if not q.get("quote"):
            fail("each quote needs a url and a quote")
        if not src:
            fail(f"read {q.get('url')} with source.py first, then quote from it", 1)
        if src["status"] != "read":
            fail(f"{q['url']} could not be read ({src['reason']}), so it cannot be cited", 1)
        if src.get("retracted") or src.get("withdrawn"):
            fail(f"{q['url']} was retracted or withdrawn, so it cannot be cited", 1)
        out.append({"source": src["id"], "url": q["url"], "quote": q["quote"].strip(), "disagrees": bool(q.get("disagrees"))})
    return out


def _check_duplicates(statement: str, distinct_from: dict[str, str]) -> None:
    for other in (c for c in claims() if "settling_test" in c):
        score = similarity(statement, other["statement"])
        if score >= DUPLICATE:
            fail(f"near-duplicate of {other['id']} (similarity {score:.2f}): \"{other['statement']}\". "
                 "Don't reword it; propose a different idea or add evidence to that one.", 1)
        if score >= SIMILAR and not distinct_from.get(other["id"], "").strip():
            fail(f"similar to {other['id']} (similarity {score:.2f}): \"{other['statement']}\". If it really is a "
                 f"different idea, say how in \"distinct_from\": {{\"{other['id']}\": \"...\"}}; otherwise drop it.", 1)


def main() -> None:
    if sys.argv[1:2] in (["-h"], ["--help"]):
        print(__doc__)
        sys.exit(0)
    try:
        req = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        fail(f"stdin is not valid JSON: {e}")

    with locked():
        index = sources()
        quotes = _entries(req.get("quotes", []), index)
        prior = _entries(req.get("prior_work", []), index)

        def new_id(prefix):
            return f"{prefix}{1 + sum(c['id'].startswith(prefix) for c in claims())}"

        if req.get("add_to"):
            claim = get_claim(req["add_to"])
            claim["quotes"] += quotes
            if "settling_test" in claim:
                claim["prior_work"] = claim.get("prior_work", []) + prior
                claim["difference"] = req.get("difference", claim.get("difference", "")).strip()
        elif req.get("settling_test"):
            if sum("settling_test" in c for c in claims()) >= MAX_IDEAS:
                fail(f"the idea limit ({MAX_IDEAS}, set by GAUNTLET_MAX_IDEAS) is reached; evolve or test existing ideas", 1)
            statement = req.get("statement", "").strip()
            distinct = req.get("distinct_from") or {}
            _check_duplicates(statement, distinct)
            known = {c["id"] for c in claims()}
            missing = [p for p in req.get("parents", []) if p not in known]
            if missing:
                fail(f"unknown parents: {missing}")
            if req.get("bridges") and req["bridges"] not in [q["id"] for q in questions()]:
                fail(f"no question {req['bridges']} (see question.py tree)")
            claim = {"id": new_id("I"), "statement": statement, "quotes": quotes, "prior_work": prior,
                     "difference": req.get("difference", "").strip(), "settling_test": req["settling_test"].strip(),
                     "lens": req.get("lens", ""), "parents": req.get("parents", []),
                     "generation": int(req.get("generation", 1)), "distinct_from": distinct,
                     **({"bridges": req["bridges"]} if req.get("bridges") else {}), "tests": [], "label": "pending"}
        elif quotes:
            claim = {"id": new_id("C"), "statement": req.get("statement", "").strip(), "quotes": quotes,
                     "tests": [], "label": "pending"}
        else:
            fail("give quotes (a claim from sources), settling_test (an idea), or add_to with more evidence")
        if not claim["statement"]:
            fail("the statement is empty")
        out: dict[str, Any] = {"id": claim["id"]}
        if "settling_test" in claim:
            problems = grounding_problems(claim)
            if claim["label"] == "pending" and not problems:
                claim["label"] = "untested"
                claim.setdefault("history", []).append({"label": "untested", "at": now(),
                                                        "reason": "grounded: prior work quoted, difference stated"})
            out["closest_in_sources"] = closest_in_sources(claim["statement"] + " " + claim.get("difference", ""))
        else:
            problems = quote_problems(claim) + number_problems(claim)
        put_claim(claim)
        out["label"] = claim["label"]
        if problems:
            out["fix"] = problems
    finish(out)


if __name__ == "__main__":
    main()
