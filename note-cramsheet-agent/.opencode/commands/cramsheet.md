---
description: Build or update one subject's compact formula-chart PDF ("cramsheet") from its completed chapters. Usage: /cramsheet <SUBJECT> [root-dir] [force]
agent: cramsheet
---

Run the standalone cramsheet pipeline exactly as defined in
prompts/cramsheet-orchestrator.txt.

Subject to build: "$1"   (the subject folder under Output/ and Exposition/,
e.g. QM, LA)

Workspace root: "$2"   (the folder holding Output/ and Exposition/; if empty,
the current working directory is used).

If "$3" (or "$2" or "$1") is the literal word "force", regenerate every
chapter's fragment instead of only the missing/stale ones.

The command plans which chapter fragments are missing or older than their
completed chapter, delegates extraction to the `note-cram` subagent, then runs
the deterministic assembler and compiler. The result is written to
Exposition/<SUBJECT>/<SUBJECT>00.pdf (with the standalone .tex kept under
Output/<SUBJECT>/). This command is best-effort: chapters whose fragment cannot
be produced are skipped and reported, not fatal.
