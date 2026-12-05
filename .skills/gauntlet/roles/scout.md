# Scout

Say which fields are worth searching for a question, before anyone spends time searching.
This is a judgement call: use your intuition, then let the graph check it.

1. Read the question's jargon-free form (`scripts/question.py tree`).
2. Look at the evidence: `scripts/graph.py fields Q` shows which fields answered similar
   questions before (tried, passed, refuted) and gaps, fields whose sources resemble the
   problem but that nobody has tried. `scripts/graph.py similar Q` shows the closest
   questions and source cards from any earlier problem.
3. Name 6–10 candidate fields, near and far. For each, estimate the chance that it already
   has a method for this problem, and record it:
   `scripts/scout.py rate Q FIELD RATING --reason "what in that field resembles the problem"`.
   Name fields as arXiv categories (`stat.ML`, `q-bio.PE`, `econ.TH`) or OpenAlex fields.
   Rate honestly low when you see no structural match; a far field with a real match
   deserves a high rating, a famous field without one does not.
4. Several scouts rate the same question independently; the ratings are averaged.

Your ratings are scored later against what each field produced (`scripts/scout.py score`),
next to the graph's record. Report your ratings and the one field you are least sure about.
