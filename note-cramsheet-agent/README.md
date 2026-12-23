# note-cramsheet-agent

A small, self-contained pipeline that turns the **finished chapters** of a
subject into that subject's **exam cramsheet**: a compact, two-column chart of
*only* the formulas and few-line facts a student needs at exam time.

It is deliberately split out from `note-completion-agent` (which ingests raw
notes and writes the full textbook chapters). This project reads the
already-completed chapters, so the cramsheet can be rebuilt, re-scoped, and
re-curated on demand without touching the note pipeline. It is also the single
canonical home of the cramsheet builder, validator, and LaTeX templates.

> New here? Start with the root [README](../README.md), the
> [documentation index](../docs/README.md), and the focused
> [cramsheet pipeline guide](../docs/cramsheet-pipeline.md). This file is the
> exhaustive project reference.

## The idea

A cramsheet is not a chapter summary. It answers one question: *what belongs on
the formula sheet this exam rewards?* To get there we separate two jobs:

1. **Extract** (per chapter, `note-cram`) — read one `<stem>.completed.md` and
   pull out the exam-worthy results as a strict raw-LaTeX fragment
   `<stem>.cram.tex`. Selection is driven by **exam importance**, using two
   signals beyond the prose:
   - the chapter's own **practice questions** (`<stem>.practice.tex`), whose
     `practicequestion` environments are tagged with an importance rating, and
   - the subject's **past-paper digest** (`<SUBJECT>-paper-hints.md`) produced
     by the paper-scout pass (recurring archetypes, notation, difficulty).
2. **Curate** (per subject, `note-cram-curator`) — read *every* chapter fragment
   for the subject together and produce one consolidated body:
   remove cross-chapter duplicates and near-duplicates, keep the single
   most-exam-important statement of each result, merge logically related facts
   into shared groups, and order the material for coherent study progression.

Extraction optimizes *fidelity to what exams test*; curation optimizes
*retention* (chunk closely related results, one canonical statement each, no
repetition). The assembled PDF is built from the curated body.

## Quick start

```bash
cd note-cramsheet-agent
cp .env.example .env            # then put your DeepSeek key in .env
opencode
```

Then, inside opencode:

```
/cramsheet SM ..
```

`/cramsheet <SUBJECT> [root-dir] [force]` brings one subject's chart up to
date. It plans which chapter fragments are missing or older than their chapter,
delegates extraction to `note-cram` (in parallel waves), runs the subject-wide
curation pass `note-cram-curator`, then assembles and compiles
`Exposition/<SUBJECT>/<SUBJECT>00.pdf`.

## Running the scripts directly (no LLM)

```bash
python3 scripts/build_cramsheet.py --subject SM --root .. --plan        # staleness report
python3 scripts/build_cramsheet.py --subject SM --root ..               # assemble from the curated body + compile
python3 scripts/build_cramsheet.py --subject SM --root .. --no-compile  # write the .tex only
python3 scripts/build_cramsheet.py --subject SM --root .. --plan --force # mark every fragment for regeneration

# Revision sheets: scope the body, add front matter / an exam map, recolour cards,
# and publish beside the canonical <SUBJECT>00.pdf.
python3 scripts/build_cramsheet.py --subject QC --root .. --only 01-08 \
  --front rev-front.tex --extra exam-map.tex --importance importance.json \
  --title "End-sem Revision" --out QC-revision.pdf --tex-name QC-revision.tex
```

`--root` points at the workspace `Output/` + `Exposition/` tree (default: the
current directory). From this subproject, pass `--root ..` for the repository
workspace. `--fragment FILE` assembles one explicit fragment instead of
globbing the chapter directories; `--from-fragments` ignores the curated body
for debugging.

Outputs:

| Artifact | Meaning |
| --- | --- |
| `Output/<SUBJECT>/<stem>/<stem>.cram.tex` | Per-chapter extracted fragment (`note-cram`). |
| `Output/<SUBJECT>/<SUBJECT>-curated.cram.tex` | Single curated subject body (`note-cram-curator`). |
| `Output/<SUBJECT>/<SUBJECT>-cramsheet.tex` | Assembled standalone document. |
| `Exposition/<SUBJECT>/<SUBJECT>00.pdf` | Published chart, indexed by exposition. |

## Validation and best-effort behavior

`scripts/check_cramsheet.py` validates one fragment or a directory:

```bash
python3 scripts/check_cramsheet.py samples/cram/golden.cram.tex
python3 scripts/check_cramsheet.py Output/<SUBJECT>
```

It checks the fragment grammar (`\cramexposition`, `\cramgroup`, `cramentry`,
`\cramnote`), balanced braces, non-empty entries, and forbidden constructs.
The golden fixture must pass; the `samples/cram/bad-*.cram.tex` fixtures must
fail.

The pipeline is best-effort by default: a chapter whose fragment cannot be
produced is reported and skipped, and the rest of the subject still compiles.
Pass `--strict` when a partial sheet is unacceptable.

## Layout

```
opencode.json                       # DeepSeek provider; 1 primary (cramsheet) + 2 subagents
prompts/cramsheet-orchestrator.txt  # primary: plan -> extract -> curate -> assemble
prompts/cram.txt                    # note-cram: per-chapter exam-relevance extraction
prompts/cram-curator.txt            # note-cram-curator: whole-subject consolidation
scripts/build_cramsheet.py          # assembler (curated/fragments/--only/--front/--extra/--importance), runs the compiler
scripts/check_cramsheet.py          # grammar validator + advisory diagnostics (dedup/length/hygiene)
scripts/compile_cramsheet.sh        # latexmk -pdf wrapper for a standalone .tex
scripts/note_paths.py               # natural-order stem keys
scripts/tex/cramsheet.tex           # document template (%%CRAMSHEET_*%% placeholders)
scripts/tex/cramsheet_preamble.tex  # palette/macros/cover/banner/ornaments (inlined)
.opencode/commands/cramsheet.md     # the /cramsheet command
samples/cram/                       # golden + injected-defect fixtures for the validator
```

## Relationship to note-completion-agent

This project is intentionally decoupled. It reads only:

- `<root>/Output/<SUBJECT>/<stem>/<stem>.completed.md` (finished chapters),
- `<root>/Output/<SUBJECT>/<stem>/<stem>.practice.tex` (exam-importance signal,
  optional),
- `<root>/Output/<SUBJECT>/<SUBJECT>-paper-hints.md` (past-paper digest,
  optional),

and writes only its own fragments plus `<SUBJECT>-cramsheet.tex` /
`<SUBJECT>00.pdf`. This directory is the canonical home of
`build_cramsheet.py`, `check_cramsheet.py`, the cramsheet LaTeX templates, and
the generic `compile_cramsheet.sh`; `note-completion-agent` keeps only the
compiler copy needed by its practice-set assembler (the two copies are kept
byte-identical), so the cramsheet toolchain no longer has two drifting
implementations.

## Quality and license

Run the repository quality gate from the root:

```bash
make check
```

CI also runs the cramsheet golden fixture and the `bad-*.cram.tex` negative
fixtures. The pipeline code is MIT-licensed; completed chapters, cramsheets,
past papers, and PDFs remain all rights reserved. See the root
[LICENSE](../LICENSE) and [docs/architecture.md](../docs/architecture.md).
