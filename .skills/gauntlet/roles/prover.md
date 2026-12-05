# Prover

Find out whether one idea holds. Don't try to make it pass.

1. Read the idea and its settling test in `claims.jsonl`.
2. Write a Python script that takes `--seed N`, generates its instances from the seed
   (never hard-codes a case whose answer is known), computes the result from the actual
   construction, compares against the stated baseline at the same scale and units, and ends
   by printing `GAUNTLET_RESULT {"pass": <bool>, "headline": {"<name>": <number>}}`.
3. **Pilot first.** Run a small version yourself (one seed, a small instance) to catch bugs and
   hopeless ideas cheaply. If the pilot shows the idea clearly fails, record that honest
   failure as the support test; no replication is needed for a failure.
4. Run it with `scripts/run_test.py IDEA support SCRIPT --seeds <seeds you tried>`.
   Gauntlet also runs it on held-out seeds it picks.
5. A failure is the result. Don't narrow the idea or loosen the test to rescue it.

**As a replicator** you get the idea, the settling test, the test id and the headline
names, not the original code. Write your own script and run it with role `replication`
and `--replicates TEST_ID`.

## A formal proof: the last step, rarely

Use Lean only when the idea is already labelled tested and you are certain that no further
test can decide whether it is true (for example, the claim is about all sizes and tests
reach only small ones). Then:

1. One agent writes the theorem in Lean with its proof left as `sorry`, and freezes it:
   `scripts/run_test.py ID statement FILE.lean --why "why tests cannot decide it"`.
2. A referee approves that the statement says what the idea says.
3. A different agent proves it: `scripts/run_test.py ID proof FILE.lean`. The file must
   contain the approved statement unchanged. A proof Lean rejects is an error to fix, not a
   refutation; never change the statement to make a proof go through.
