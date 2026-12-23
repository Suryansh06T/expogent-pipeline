---
description: Complete messy lecture notes (.md) or a scanned PDF into a rigorous Obsidian chapter and polished PDF. Usage: /complete-notes <notes.md-or.pdf> [root-dir]
agent: note-completion
---

Run the note-completion pipeline exactly as defined in prompts/orchestrator.txt.
Follow that sequence step by step and do not skip any of its steps.

Input file to process: "$1"   (markdown OR pdf; the orchestrator auto-detects
and runs the multimodal ingest stage first when the input is a PDF)

Build files go to Output/<subject>/<stem>/ and the final PDF to
Exposition/<subject>/<stem>.pdf (where <subject> is the input's parent folder
and <stem> its basename). "$2", if non-empty and not "--pdf", overrides the
workspace ROOT that contains those two folders; otherwise the root is inferred
(see prompts/orchestrator.txt).

The immediately preceding chapter of the same subject is auto-detected and
used for continuity (no repeated definitions/proofs, continued notation); if it
has no completed exposition yet the run warns and proceeds without it.

A PDF is always produced and written to Exposition/<subject>/<stem>.pdf. The
"--pdf" flag is accepted for backward compatibility and ignored.
