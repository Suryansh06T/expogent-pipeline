# Practice pipeline

The practice pipeline turns completed chapters into one subject-wide exam-style
problem set with fully worked solutions.

- **Project:** `note-completion-agent/`
- **Primary agent:** `practice`
- **Command:** `/practice <SUBJECT> [root-dir] [selection]`
- **Builder:** `scripts/build_practice.py`

It is standalone: it reads the chapter pipeline's completed chapters but never
re-runs ingest, planning, or chapter writing.

## Inputs

```
<ROOT>/Output/<SUBJECT>/<stem>/<stem>.completed.md
<ROOT>/Questions/<SUBJECT>/*.pdf          optional, for style hints
```

The past-paper directory is advisory only. If it exists, `note-paper-scout`
distils the papers into a compact exam-hints digest; that digest influences
style and emphasis, never the underlying mathematics. If the scout fails, the
run continues without it.

## Outputs

```
<ROOT>/Output/<SUBJECT>/<stem>/<stem>.practice.tex     per-chapter fragment
<ROOT>/Output/<SUBJECT>/<SUBJECT>-practice.tex          assembled document
<ROOT>/Output/<SUBJECT>/<SUBJECT>-paper-hints.md        optional style digest
<ROOT>/Exposition/<SUBJECT>/<SUBJECT>01.pdf             published PDF
```

## Running

Run from the chapter project:

```bash
cd note-completion-agent
opencode
```

Then:

```text
/practice QM ..
/practice QC .. 01-08
/practice ED .. force
```

The command runs `prompts/practice-orchestrator.txt`. Chapters are processed in
parallel waves of up to four; a chapter that cannot produce a valid fragment is
reported and skipped.

## Stages

### 1. Plan

```bash
python3 scripts/build_practice.py --subject QM --root .. --plan
```

Each completed chapter is reported with its fragment status:

```
STEM=QM03  CHAPTER=...  FRAGMENT=...  STATUS=missing|stale|fresh|force
PENDING=n/total
```

Only `missing`, `stale`, and `force` chapters are generated. `fresh` fragments
are reused. A fragment is stale when the completed chapter is newer.

### 2. Past-paper digest (optional)

If `Questions/<SUBJECT>/` contains PDFs, the orchestrator renders pages at 150
DPI into a scratch directory, asks `note-paper-scout` once to write
`<SUBJECT>-paper-hints.md`, then removes the render scratch. The digest is
passed to every `note-practice` call as style guidance.

### 3. Generate

`note-practice` reads one completed chapter and writes one
`<stem>.practice.tex` fragment. A fragment must contain:

- exactly one `\practiceexposition{stem}{title}` header;
- all of the chapter's questions;
- one `practicesolutions` block with one `practicesolution` per question;
- each solution starts with a `\problem{...}` restatement;
- each question and solution carries a difficulty
  (`foundational`/`standard`/`challenging`) and importance (`1`/`2`/`3`);
- between 3 and 10 questions by default.

`check_practice.py` enforces the grammar, the question budget, the
question/solution correspondence, and safe LaTeX. The agent repairs its own
fragment up to three attempts.

### 4. Assemble and compile

```bash
python3 scripts/build_practice.py --subject QM --root ..
```

The builder validates every fragment, orders chapters by natural stem order,
writes `<SUBJECT>-practice.tex`, and compiles it with the shared
`compile_cramsheet.sh`. The PDF is published to
`Exposition/<SUBJECT>/<SUBJECT>01.pdf`.

### 5. Repair once

If compilation fails, `note-practice-pdf` gets one bounded pass to patch the
offending fragment(s) and re-run the checker/compiler. If it still fails, the
log path is reported and the run stops. There is no unbounded repair loop.

## Selection and force

The third command argument is a comma-separated selection of stems, bare
numbers, or inclusive ranges:

```text
/practice QC .. 01-08,12
/practice QC .. force
```

The literal `force` regenerates every fragment, ignoring freshness. It does not
delete completed chapters or the chapter manifest.

## Builder options

| Option | Meaning |
| --- | --- |
| `--subject SUBJECT` | Subject folder under `Output/` and `Exposition/` |
| `--root DIR` | Workspace root (default: current directory) |
| `--only SPEC` | Stems, bare numbers, or ranges |
| `--fragment FILE` | Assemble one explicit fragment (e.g. a curated end-sem set) |
| `--out NAME` | Published PDF filename (default `<SUBJECT>01.pdf`) |
| `--tex-name NAME` | Assembled `.tex` filename |
| `--label LABEL` | Header/cover label (default `Practice Set`) |
| `--date DATE` | Cover date |
| `--max-questions N` | Per-fragment cap when validating (default 10) |
| `--no-compile` | Write the `.tex` but do not compile |
| `--strict` | Fail on any missing or invalid fragment |
| `--plan` | Show freshness and exit |
| `--force` | With `--plan`, mark every chapter for regeneration |
| `--describe` | Show the fragments that would be assembled and exit |

## Validation

`scripts/check_practice.py` is the hard gate. It rejects:

- a missing or duplicate exposition header;
- a question without a matching solution (or the reverse);
- an out-of-range question count;
- unknown difficulty/importance values;
- nested files, arbitrary macro definitions, or an unbalanced document;
- unsafe constructs that would break the assembled set.

`check_practice.py --strict` promotes warnings to failures; warnings are otherwise advisory.

## Best-effort behavior

The practice set is a study aid, not a chapter gate. A chapter that cannot
produce a valid fragment is skipped and reported; the rest of the subject still
compiles. Pass `--strict` to the builder when you need an all-or-nothing build.

## Troubleshooting

- **No completed chapters:** build chapters first, or check `--root`.
- **Every fragment is stale:** the completed chapter timestamps are newer than
  the fragments; regenerate with `/practice <SUBJECT> .. force`.
- **Compile failure:** inspect `Output/<SUBJECT>/<SUBJECT>-practice.log` and
  the named fragment; run `--no-compile` to inspect the assembled `.tex`.
- **Style digest is missing:** the `Questions/<SUBJECT>/` folder is absent or
  empty; this is not fatal.

See [Troubleshooting](troubleshooting.md) for the general guide.
