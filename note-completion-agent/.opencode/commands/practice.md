---
description: Build or update one subject's practice problem set PDF (questions with worked solutions) from its completed chapters. Usage: /practice <SUBJECT> [root-dir] [selection]
agent: practice
---

Run the standalone practice pipeline exactly as defined in
prompts/practice-orchestrator.txt.

Subject to build: "$1"   (the subject folder under Output/ and Exposition/,
e.g. QM, LA)

Workspace root: "$2"   (the folder holding Output/, Exposition/, and
Questions/; if empty, the current working directory is used).

Optional selection: "$3"   (a comma-separated list of exposition stems, bare
numbers, or inclusive ranges such as `02-08`; if empty, every completed
exposition is covered).

If "$3" or "$2" is the literal word "force", regenerate every exposition's
fragment instead of only the missing/stale ones.

The command plans which chapter fragments are missing or older than their
completed chapter, optionally distills the subject's past question papers into
an advisory style hint, delegates question+solution writing to the
`note-practice` subagent, then runs the deterministic assembler and compiler.
The result is written to Exposition/<SUBJECT>/<SUBJECT>01.pdf (with the
standalone .tex kept under Output/<SUBJECT>/). This command is best-effort:
chapters whose fragment cannot be produced are skipped and reported, not fatal.
