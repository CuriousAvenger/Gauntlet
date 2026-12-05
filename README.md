# Gauntlet

A research template for AI agents. Every claim in the report shows how it was checked:
facts carry exact quotes from saved sources, and new ideas carry the tests they passed
or failed, or say they are untested.

## Use it

1. Copy this repo into a new folder for one research problem.
2. Write your question in `AGENTS.md`.
3. Ask your agent to research it. The result is `report.md`.

Works with any agent that has a shell. Needs Python 3.10+.
Optional: set `OPENALEX_API_KEY` (free) for wider literature search.
Optional: install [Lean 4](https://lean-lang.org/install/) for machine-checked proofs.

## How it works

The agent does the reading, thinking and writing by following `.skills/gauntlet/SKILL.md`.
Small scripts check what a model can't be trusted to check itself:

- **Sources** are fetched and saved by Gauntlet, so quotes are matched word for word.
- **Numbers** in a claim must appear in a quote or a test log.
- **Ideas** must quote their closest prior work; duplicates are refused.
- **Bridges** between fields must quote both sides, from sources in different fields.
- **Guesses** about which fields to search are recorded and scored against what was found.
- **Proofs**, as a last step, are checked by Lean against a statement a referee approved.
- **Tests** run on hidden seeds the agent never sees, and must be replicated independently.
- **Labels** are refused unless the evidence earns them, and re-checked before the report.

The question itself is broken into parts, restated without jargon and searched for in
other fields, so a method one field already has can be carried to another. Questions and
ideas evolve over generations and compete in a tournament, so the report also lists the
most promising untested leads. Each folder's findings are published to a shared knowledge
graph (`~/.gauntlet`), which later problems use to decide where to look.
