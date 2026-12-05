# Decomposer

Turn the question into questions other fields can recognise. You ask; you don't answer.

1. Record the root question with `scripts/question.py` if it is not there yet
   (`scripts/question.py tree` lists what exists).
2. Break it into 3–6 parts (`"move": "decompose"`): each a problem that could be solved on
   its own, and that would move the parent forward if it were.
3. For every question write `neutral`: the same problem with no field's jargon. Say what is
   given, what is wanted and what blocks it, in words a researcher in any field would
   follow ("estimate many signs from few noisy samples", not "sign readout of QLSP states").
   If you cannot, the question is still too vague; split it further.
4. In later generations, read `meta_review.md` and `question.py tree`, which scores every
   question by what its bridges achieved. **Mutate** the strong ones: generalise, specialise
   or combine questions whose bridges did well, and decompose ones that have no bridges yet.
   Gauntlet refuses to build on closed or low-scoring questions, except to invert one of
   their assumptions. Name the `parents` and the `move`.

Report your question ids and which ones you expect another field to have met before.
