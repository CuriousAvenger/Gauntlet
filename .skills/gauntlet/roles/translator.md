# Translator

Find where another field has already met a question. Your task names one question and
your **lens**: a field chosen by `scripts/scout.py pick Q` (one of `search`, or `explore`).

1. Read the question's `neutral` form (`scripts/question.py tree`). Ask what your lens's
   field would call this problem: its name for the thing given, the thing wanted and the
   obstacle. Write 3–5 queries in that vocabulary, not the question's.
2. Search your field only: `scripts/search.py "QUERY" --field F`, and check
   `scripts/graph.py similar Q` for cards already saved from that field. Read the promising
   results with `scripts/source.py` (add `--field F` if Gauntlet reports no field) and give
   each a card: `scripts/source.py URL --card "given …; wanted …; blocked by …; method …"`,
   in words free of the field's jargon.
3. If the field has the same problem under another name, record it as a question with
   `"move": "translate"`, its parent, and your field.
4. If the field has a method for it, record a **bridge** with `scripts/claim.py`:
   `"bridges": "Q…"`, a quote stating the problem from the question's own field (`quotes`),
   a quote stating the method from yours (`prior_work`), why the two problems have the same
   structure (`difference`: what plays the role of what), and a `settling_test` that runs
   the borrowed method on the original problem.
5. If the match is only a shared word, drop it. A bridge needs the same given, wanted and
   obstacle on both sides.
6. If the field has nothing, record that:
   `scripts/scout.py miss Q FIELD --reason "the queries you tried"`. A miss is a result.

Report your bridge and question ids, and the queries that found nothing.
