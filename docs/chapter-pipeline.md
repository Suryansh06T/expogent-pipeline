# Chapter pipeline

The chapter pipeline is the primary workflow: one raw note file or scanned PDF
becomes a complete, self-contained exposition and a compiled PDF.

- **Project:** `note-completion-agent/`
- **Primary agent:** `note-completion`
- **Command:** `/complete-notes <notes.md-or.pdf> [root-dir]`
- **Batch runner:** `scripts/build_expositions.py`

## Input conventions

A chapter input lives at:

```
<ROOT>/Notes/<SUBJECT>/<STEM>.md
<ROOT>/Notes/<SUBJECT>/<STEM>.pdf
```

`<SUBJECT>` is the parent folder name (`ED`, `LA`, `QM`, `CM`, `SM`, `MM`, ...).
`<STEM>` is the filename without its extension (`ED05`, `LA12`, ...). The
pipeline never writes next to the input.

For a PDF input, the ingest stage renders pages, transcribes them with the
multimodal model, and continues from the transcript. Markdown inputs skip the
ingest stage.

## Paths and root inference

All artifacts are split between two trees:

```
<ROOT>/Output/<SUBJECT>/<STEM>/...        build artifacts
<ROOT>/Exposition/<SUBJECT>/<STEM>.pdf    final PDF
```

By default `<ROOT>` is three levels above the input: for
`<ROOT>/Notes/LA/LA02.pdf` the root is `<ROOT>`. Pass the root as the second
command argument (`/complete-notes <input> <root>`) when the input is elsewhere
or the inference would reach the filesystem root. Deterministic scripts use the
equivalent `--root DIR` flag.

`scripts/note_paths.py` derives every path deterministically:

```bash
cd note-completion-agent
python3 scripts/note_paths.py ../Notes/LA/LA02.pdf --json
python3 scripts/note_paths.py ../Notes/LA/LA02.pdf --mkdir
```

It also reports the immediately preceding chapter for continuity:
`PRIOR_STEM` is the closest earlier sibling input and `PRIOR_CHAPTER` is its
completed markdown, if one exists. If the predecessor is known but incomplete,
the run warns and proceeds without a continuity link.

## Running one chapter

Run from the subproject directory so OpenCode loads the right config and
commands:

```bash
cd note-completion-agent
opencode
```

Then, in the OpenCode session:

```text
/complete-notes ../Notes/LA/LA02.pdf
/complete-notes ../Notes/LA/LA02.md ..
```

The command runs `prompts/orchestrator.txt` exactly, in order. Do not skip
stages or invoke subagents manually unless you are debugging a specific stage.

## Stage walkthrough

### 1. Resume probe

`resume_probe.py` inspects the build directory and reports which stages are
already complete and valid. A fresh input starts at ingest/plan; a retry resumes
at the first missing or invalid artifact. The final layout check is never
skipped.

### 2. Ingest (PDF only)

`render_pdf.sh` rasterizes pages to `Output/<SUBJECT>/<STEM>/.build/ingest/` at
300 DPI. `note-ingest` transcribes them into `<STEM>.ingested.md`, preserving
numbered fragments, boxed results, strikethrough corrections, illegible marks,
and diagram references. `preprocess_pages.py` optionally normalizes scanned
pages (opt-in via `EXPOGENT_PREPROCESS=1`).

### 3. Plan

`prior_digest.py` condenses the previous chapter into a short continuity digest.
`note-planner` reads the source (or transcript) and the digest, then writes
`<STEM>.manifest.json`. The planner returns only a one-line status.

The orchestrator then runs:

```bash
python3 scripts/normalize_manifest.py <manifest>
python3 scripts/repair_manifest.py <manifest>       # only if needed
python3 scripts/validate_manifest.py <manifest>
```

`normalize_manifest.py` canonicalizes legacy/rough shape without changing
meaning. `repair_manifest.py` fixes mechanical id/link defects only. If the
manifest cannot be validated after bounded repair, the run fails before writing
prose.

### 4. Figures

`figure_resolve.py` walks the manifest's figures and materializes every figure
it can without a model call (library, template, fuzzy reuse). It reports the
remaining free-form ids. `note-figure` is invoked only for those, one at a time,
and `check_figure.py` compiles and renders each result. `pick_title_figure.py`
deterministically chooses a title-page figure from the chapter's resolved figure
blocks, with a generic fallback when the chapter has none.

### 5. Write

`section_prompt.py` builds an isolated prompt for one section: that section's
manifest slice, the relevant figure LaTeX, and the minimum continuity context.
`note-writer` writes one section file, then `check_section.py` validates it.
Hard errors trigger a repair of the named item only; advisory warnings are
recorded and do not trigger a model call.

### 6. Assemble and compile

`assemble_chapter.py` joins the section drafts into
`<STEM>.completed.md`. `compile_pdf.sh` preprocesses Obsidian callouts and
wikilinks, runs pandoc with the Lua filter, and compiles with
`latexmk`/`pdflatex` into `<STEM>.tex` and the PDF. `verify_output.py` checks the
final structure and links.

### 7. Visual QA

`render_pdf.sh` renders the compiled PDF at 150 DPI. `note-visual` inspects the
pages for overflow, collisions, unreadable figures, and layout defects. It may
apply one minimal layout patch and recompile once; the orchestrator then re-runs
the deterministic checks. It never rewrites content or drops anchors.

## Outputs

| Path | Contents |
| --- | --- |
| `Output/<SUBJECT>/<STEM>/<STEM>.ingested.md` | PDF transcript (PDF inputs only) |
| `Output/<SUBJECT>/<STEM>/<STEM>.prior-digest.md` | Condensed continuity digest |
| `Output/<SUBJECT>/<STEM>/<STEM>.manifest.json` | Planned chapter contract |
| `Output/<SUBJECT>/<STEM>/<STEM>.manifest.debug.txt` | Human-readable manifest dump (ignored) |
| `Output/<SUBJECT>/<STEM>/<STEM>.figures/` | Resolved figure snippets |
| `Output/<SUBJECT>/<STEM>/sections/` | Per-section drafts |
| `Output/<SUBJECT>/<STEM>/<STEM>.completed.md` | Final Obsidian chapter |
| `Output/<SUBJECT>/<STEM>/<STEM>.tex` | Generated LaTeX |
| `Output/<SUBJECT>/<STEM>/<STEM>.pdf` | Build copy of the PDF |
| `Exposition/<SUBJECT>/<STEM>.pdf` | Published PDF |
| `Output/<SUBJECT>/<STEM>/.build/` | Scratch: renders, compile logs, temp files (ignored) |

The `.figure-library/` at `Output/.figure-library/` is shared across chapters.
It caches compile-checked snippets by reuse key.

## Continuity

The previous chapter is used for continuity, not copied:

- definitions and proofs already established are not repeated;
- notation stays consistent;
- forward references to the prior chapter use external links with a
  `target_chapter`.

If the predecessor has no completed exposition, the run warns and proceeds. The
chapter remains self-contained; continuity is an enhancement, not a hard
dependency.

## Batch runs

Build every unbuilt chapter in a notes tree:

```bash
cd note-completion-agent
python3 scripts/build_expositions.py ../Notes --dry-run
python3 scripts/build_expositions.py ../Notes
```

Common options:

| Option | Meaning |
| --- | --- |
| `--subject ED` | Restrict to one subject folder |
| `--only ED05,ED07` | Restrict to named stems |
| `--attempts N` | Retry a chapter up to N times if it produces no PDF |
| `--jobs N` | Run N chapters concurrently (default: 1) |
| `--timeout SECONDS` | Per-attempt timeout |
| `--log-dir DIR` | Where to write combined stdout/stderr logs |
| `--dry-run` | Print the plan without running |

The runner is idempotent: it skips chapters whose final PDF already exists, and
retries transient failures. Logs are written under `Output/.build-logs/` by
default and are ignored by Git.

## Resume and recovery

A failed run leaves durable artifacts behind. Re-running the same command
resumes at the first invalid stage:

```bash
cd note-completion-agent
opencode
# then: /complete-notes ../Notes/LA/LA02.pdf
```

Useful diagnostics:

```bash
python3 scripts/resume_probe.py ../Notes/LA/LA02.pdf
python3 scripts/validate_manifest.py ../Output/LA/LA02/LA02.manifest.json
python3 scripts/verify_output.py ../Output/LA/LA02/LA02.manifest.json \
  ../Output/LA/LA02/LA02.completed.md
python3 scripts/check_section.py <manifest> <section-id> <section-file> --json
```

See [Troubleshooting](troubleshooting.md) for the symptom-to-fix guide.

## Manual deterministic helpers

These run without a model call and are safe to use while debugging:

```bash
python3 scripts/note_paths.py ../Notes/LA/LA02.pdf --json
python3 scripts/prior_digest.py ../Output/LA/LA01/LA01.completed.md \
  --out ../Output/LA/LA02/LA02.prior-digest.md
python3 scripts/figure_resolve.py ../Output/LA/LA02/LA02.manifest.json \
  ../Output/LA/LA02/LA02.figures --json
python3 scripts/check_figure.py ../Output/LA/LA02/LA02.figures
python3 scripts/check_section.py \
  ../Output/LA/LA02/LA02.manifest.json intro \
  ../Output/LA/LA02/sections/01-intro.md --json
python3 scripts/assemble_chapter.py \
  ../Output/LA/LA02/LA02.manifest.json \
  ../Output/LA/LA02/sections \
  ../Output/LA/LA02/LA02.completed.md
```

## Limitations

- The pipeline is designed for physics/chemistry/mathematics exposition, not
  arbitrary documents.
- A scanned PDF with unreadable handwriting can lose content; the ingest stage
  marks illegible regions rather than inventing text.
- Visual QA is a single pass with at most one minimal patch and recompile, not
  an unbounded repair loop.
- The pipeline assumes a POSIX-like environment for the shell steps. Use WSL on
  Windows.
