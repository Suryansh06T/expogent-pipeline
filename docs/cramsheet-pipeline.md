# Cramsheet pipeline

A cramsheet is not a chapter summary. It is the compact, two-column formula
chart a student wants in the final hours before an exam: only the results,
formulas, conventions, and few-line facts that the exam rewards.

- **Project:** `note-cramsheet-agent/`
- **Primary agent:** `cramsheet`
- **Command:** `/cramsheet <SUBJECT> [root-dir] [force]`
- **Builder:** `scripts/build_cramsheet.py`

## Inputs

The pipeline reads only completed chapters:

```
<ROOT>/Output/<SUBJECT>/<stem>/<stem>.completed.md
```

It does not read raw notes. That is deliberate: a cramsheet should be built from
the vetted exposition, not from a fresh, unvalidated interpretation of the
source.

## Outputs

```
<ROOT>/Output/<SUBJECT>/<stem>/<stem>.cram.tex        per-chapter extraction
<ROOT>/Output/<SUBJECT>/<SUBJECT>-curated.cram.tex    subject-level curation
<ROOT>/Output/<SUBJECT>/<SUBJECT>-cramsheet.tex       assembled document
<ROOT>/Exposition/<SUBJECT>/<SUBJECT>00.pdf           published PDF
```

The `.tex` is kept so the sheet can be recompiled without re-running the model.
The PDF is written to `Exposition/` and mirrors to the Drive destination when
publishing is configured.

## Running

Run from the cramsheet subproject:

```bash
cd note-cramsheet-agent
opencode
```

Then:

```text
/cramsheet QM ..
/cramsheet QC .. force
```

The command drives `prompts/cramsheet-orchestrator.txt`. It plans fragment
freshness, delegates extraction to `note-cram`, runs one curation pass with
`note-cram-curator`, then assembles and compiles deterministically.

## Stages

### 1. Plan

```bash
python3 scripts/build_cramsheet.py --subject QM --root .. --plan
```

This prints one line per completed chapter with its fragment status
(missing/fresh/stale), plus the curated-body status. With `--plan`, `--force`
marks every chapter and the curated body as needing regeneration.

### 2. Extract

For each stale or missing chapter, `note-cram` reads
`<stem>.completed.md` and writes a strict raw-LaTeX fragment:

```latex
\cramexposition{<STEM>}{<Chapter title>}
\cramgroup{<Group title>}
\begin{cramentry}{<Name>}
\[ <formula> \]
\cramnote{<Optional one-line caveat or convention>}
\end{cramentry}
```

Selection is driven by exam importance, using the chapter's own practice
questions, boxed results, and explicit emphasis as signals. The fragment must
pass `check_cramsheet.py` before it is accepted.

### 3. Curate

One subject-level pass (`note-cram-curator`) deduplicates repeated results,
merges overlapping notation, orders the material for exam use, and writes
`<SUBJECT>-curated.cram.tex`. The curated body contains the per-exposition
banners, so the final table of contents doubles as an exposition index.

### 4. Assemble and compile

`build_cramsheet.py` validates the fragments, orders them by natural stem order,
writes `<SUBJECT>-cramsheet.tex`, and runs the shared
`scripts/compile_cramsheet.sh` (`latexmk`/`pdflatex`). The PDF is copied to
`Exposition/<SUBJECT>/<SUBJECT>00.pdf`.

## Revision sheets

The builder can produce a revision sheet beside the canonical cramsheet without
overwriting it:

```bash
# Only chapters 01-08
python3 scripts/build_cramsheet.py --subject QC --root .. --only 01-08 \
  --out QC00-midterm.pdf

# Add front matter and an exam map
python3 scripts/build_cramsheet.py --subject QC --root .. \
  --front front-matter.tex --extra exam-map.tex \
  --out QC00-final.pdf

# Assemble from one curated fragment
python3 scripts/build_cramsheet.py --subject QC --root .. \
  --fragment ../Output/QC/QC-Endsem.cram.tex \
  --importance importance.json \
  --out QC00-endsem.pdf
```

Useful options:

| Option | Meaning |
| --- | --- |
| `--only SPEC` | Stems, bare numbers, or inclusive ranges (`02-08`) |
| `--fragment FILE` | Assemble one explicit fragment instead of globbing |
| `--front FILE` | Front matter printed after the index |
| `--extra FILE` | Append a fragment after the chapter body (repeatable) |
| `--importance FILE` | JSON map of entry titles to `must`/`moderate` |
| `--out NAME` | Published PDF filename (default `<SUBJECT>00.pdf`) |
| `--tex-name NAME` | Assembled `.tex` filename |
| `--date`, `--title`, `--subtitle`, `--source`, `--short` | Cover/header text |
| `--no-compile` | Write the `.tex` but do not compile |
| `--strict` | Fail on any missing or invalid fragment |
| `--from-fragments` | Ignore the curated body and concatenate extracts (debug) |
| `--plan` | Show freshness and exit |
| `--describe` | Show the fragments that would be assembled and exit |

## Validation

`scripts/check_cramsheet.py` validates one fragment or a directory. It checks:

- balanced braces and a valid `cramgroup`/`cramentry` structure;
- no empty entry names or bodies;
- no forbidden macros or constructs;
- at least one entry where required;
- the fragment is valid raw LaTeX for the shared template.

The pipeline is best-effort by default: a chapter whose fragment cannot be
produced is reported and skipped. Pass `--strict` when a partial sheet is not
acceptable.

## Relationship to the chapter pipeline

The cramsheet project is standalone and has its own OpenCode config, prompts,
agents, and builder. It reads the chapter pipeline's `Output/` tree but does not
modify it. The generic `compile_cramsheet.sh` is kept byte-identical in both
projects; the cramsheet project is the canonical source.

## Troubleshooting

- **No completed chapters found:** build at least one chapter first, or check
  the `--root` argument.
- **A chapter is skipped:** inspect its `.cram.tex` with
  `check_cramsheet.py`; the curator can work without it.
- **PDF compile fails:** run `--no-compile` and inspect
  `Output/<SUBJECT>/<SUBJECT>-cramsheet.tex` and the compiler log.
- **The sheet is too dense or too sparse:** use `--importance` or regenerate
  with `force`; extraction is the main lever, not template styling.

See [Troubleshooting](troubleshooting.md) for the general guide.
