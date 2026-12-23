# note-completion-agent

A specialized agentic CLI (built on [opencode](https://opencode.ai)) that turns
messy, shorthand lecture/class notes — **or a scanned/handwritten PDF** — into
rigorous, publication-quality [Obsidian](https://obsidian.md) markdown
chapters, and compiles them to a polished PDF. It is a
single-purpose tool, not a general coding assistant: one command in, one
textbook-quality chapter (and a `.pdf` + `.tex`) out. The separate
`note-cramsheet-agent` project distills completed chapters into an exam
cramsheet; it is not part of this pipeline.

> New here? Start with the root [README](../README.md) and the
> [documentation index](../docs/README.md). This file is the exhaustive
> reference for this project's stages, checkers, and scripts; the `docs/` pages
> are the guided tour.

Raw notes may contain numbered fragments, "item N" backreferences, boxed
final results, strikethrough corrections, `[illegible]` marks, references to
hand-drawn diagrams, and pointers to homework problems. The output reads like
a complete, correct textbook section. **It never contains meta-commentary
about what was wrong with or missing from the source notes.** Errors and gaps
are corrected silently; diagrams are regenerated as real LaTeX.

A PDF input is first transcribed by the **multimodal DeepSeek Flash vision
model** into a highly detailed raw markdown transcript; the rest of the
pipeline then runs on that transcript. Hand-drawn diagrams are turned into
clean typeset figures (the original page image is consulted only for labels and
notation), and the finished PDF is rendered and visually checked for layout
defects before the run ends.

## How it works: one multimodal DeepSeek model, one pipeline

| Stage | Agent | Model | Runs | Job |
|---|---|---|---|---|
| Ingest *(PDFs only)* | `note-ingest` | `deepseek/deepseek-flash` (multimodal) | once per ≤10-page batch | Reads the rendered page images **as a scribe**: exhaustively transcribes every glyph, formula, "item N" backref, boxed result, strikethrough and diagram structure into `<stem>.ingested.md`. Never cleans or corrects — that's downstream's job. Unreadable passages become `[illegible]` / `[?]`. |
| Render *(PDFs only)* | `scripts/render_pdf.sh` | **no LLM** | deterministic | `pdftoppm -png -r <dpi>` turns the PDF into ordered page images for the vision model. DPI defaults to 300 (suits handwriting, used by ingest); pass a third `dpi` argument for layout-only stages (visual QA uses 150). |
| Plan | `note-planner` *(delegated)* | `deepseek-flash` | once per chapter | The planner subagent reads the whole (ingested) notes file **once**, in full, in its own context, and writes one structured JSON **manifest** to `<stem>.manifest.json`: every axiom/definition/theorem/lemma/**proof**/example/counterexample/exercise/**solution** with a stable id, every "item N" reference resolved to the id it points at, every logical dependency declared in `requires` (strictly-backward only, so no assertion rests on a later result), every gap that needs filling, every illegible mark's best-guess reading, and every figure the chapter needs (deciding pedagogically whether a figure helps at all, which engine is most efficient, and a one-line reason), with an optional source `page` locator used only as a reference. Items are **atomic** (one definition = one notion; one theorem = one result) and each proof is its own item linked to the statement it proves via `proves`. Definitions only define, theorems are stated self-contained (`Let ... Then ...`), and each section must illustrate what it defines/proves with at least one example or counterexample; every exercise is followed by its own solution item. When the preceding chapter of the same subject has already been completed, the planner also reads that chapter and continues from it: it does not re-define or re-prove what was already established, keeps the notation consistent, and links back to the predecessor's exact block-ids. It returns only a one-line status, never the JSON. The planner is told to **write the manifest file first** and never end a turn without it; if it returns an empty reply and no file exists, the orchestrator retries up to **three attempts** before giving up. A deterministic `normalize_manifest.py` step then renames any colliding gap/figure anchor id before validation. |
| Design figures | `figure_resolve.py` + `note-figure` | `deepseek-flash` (multimodal, free-form only) | deterministic first; model only for free-form ids | After the deterministic resolver has materialized exact-library, template, and conservative fuzzy-library figures, designs the remaining free-form ids and writes a compilable `<id>.tex` for each **before** any section is written. For each free-form figure it picks the most efficient engine: a LaTeX one (`tikz` / `tikz-cd` / `quantikz` / `pgfplots`) or, when that is simpler, a `python` matplotlib/networkx script that `build_figure.py` runs into a LaTeX-native pgf picture (with a `\includegraphics` PDF/PNG fallback). For PDF inputs it consults the source page image only for the correct labels and notation — it designs a clean typeset figure, it does not copy the hand-drawn layout. It self-checks each figure with `check_figure.py --render` (compile + legibility/style inspection) for up to three repair rounds. Writes only its own figure files. |
| Write | `note-writer` *(delegated)* | `deepseek-flash` | once per section | The writer subagent runs `section_prompt.py` itself to build its own deterministic brief (the section's JSON slice + a lightweight index of the other sections' ids/titles + a dependency index resolving each item's `requires` targets + any pre-generated figure LaTeX), then writes that section to its own scratch file as Obsidian callouts with `^block-id`s, a `^<gap-id>` anchor per filled gap, rewritten `[[#^id|...]]` links, and a citation of every `requires` target at its point of use. Proofs become their own `> [!proof]` callouts, separate from the statement box; a short unboxed `intro` paragraph may open the section. Figures become fenced ` ```latex ` blocks (the pre-generated snippet pasted verbatim when one was supplied). It self-checks with `check_section.py`, then returns only `wrote <path>` -- the brief and the markdown never enter the orchestrator's context. |
| Assemble | `scripts/assemble_chapter.py` | **no LLM** | deterministic | Concatenates the per-section files in manifest order into `<stem>.completed.md`, checking each section's heading. Idempotent, so a repaired section can be re-assembled without rewriting the chapter. |
| PDF fix | `note-pdf` | `deepseek-flash` | only on compile failure | Reads the compiler log, patches the one offending block, recompiles once. |
| Compile | `scripts/compile_pdf.sh` | **no LLM** | deterministic shell | pandoc (Lua filter) + latexmk/pdflatex: statement callouts → numbered tcolorbox theorem environments, `> [!proof]` → an unnumbered `proof` environment, ` ```latex ` blocks → real TikZ/tikz-cd/quantikz/pgfplots figures under a shared `tex/figstyle.tex` palette (`\includegraphics` figures resolve through an injected `\graphicspath`). Renders a `report`-class chapter with a title page (carrying the notes id, e.g. `LA12`, as a kicker and a seeded-random figure drawn from the chapter), table of contents, fancy headers, a custom palette (Palatino text/math via `mathpazo`), colored hyperlinks, and optional Prerequisites / Looking-ahead boxes. Publishes the PDF to `Exposition/<subject>/<stem>.pdf` and keeps `<stem>.tex` / `<stem>.log` in the build folder (a trailing `.completed` is stripped from the chapter stem). |
| Visual check | `note-visual` | `deepseek-flash` (multimodal) | once per PDF | Renders the finished PDF to page images and inspects them for layout defects (content past the margins, boxes split across pages, orphan headings, blank pages, wildly scaled figures). On a defect it patches the chapter minimally (page breaks, figure scale, `\sloppy`) and recompiles once, after which the content checks are re-run. |

Before the figure stage asks the model for anything,
`scripts/figure_resolve.py` materializes every figure it can without a model
call: exact library reuse, a parameterized template, or a near-duplicate
library entry guarded by a high token-Jaccard threshold. `note-figure` runs only
for the remaining free-form ids. A wrong reused figure is worse than a paid
call, so the router is deliberately conservative.

Why this shape: every stage runs on the same fast DeepSeek Flash model
(`deepseek/deepseek-flash`), which is now multimodal. The primary is a thin
scheduler: it derives paths, runs the deterministic validators, and delegates
all reading and content generation. Its `edit` permission is allowed so it can
make targeted repairs, but it never authors a section, and it never reads the
notes, the prior chapter, the section briefs, or the assembled chapter -- those
large texts live
only in the planner's or a single writer's context and are then discarded. That
is what keeps the primary from hitting its context window and compacting
mid-run. Each writer builds its own brief from the section it owns, so a
section's prose is consistent with its own plan, and the deterministic checkers
(`validate_manifest.py`, `check_section.py`, `verify_output.py`) are re-run by
the orchestrator so a subagent's self-report is never taken on faith. Only the
ingest scribe and the figure stage read the original page images, and the
visual stage is the last look, on the actual rendered pages. The PDF step
itself is a compiler invocation, not a reasoning task.

## Setup

```bash
cd note-completion-agent
cp .env.example .env
# then fill in:
#   DEEPSEEK_API_KEY=...   (from https://platform.deepseek.com)
```

`opencode.json` reads the key from the environment via
`{env:DEEPSEEK_API_KEY}` — it is never hardcoded.
`.env` is git-ignored.

The agents and the `/complete-notes` command are loaded from this project's
config, so **run opencode from inside `note-completion-agent/`**:

```bash
opencode        # the default agent is note-completion (the orchestrator)
```

> Config is loaded at startup. If you add/edit agents or commands, quit and
> restart opencode for the change to take effect.

## Usage

```text
/complete-notes <notes.md-or-pdf> [root-dir]
```

- Input can be a messy markdown file **or a scanned/handwritten PDF**. A PDF
  automatically triggers the DeepSeek ingest stage first.
- Outputs are split into two trees under a workspace **root** (by default the
  folder that holds the notes collection):
  - `Output/<subject>/<stem>/` — every build file (transcript, manifest,
    chapter, `.tex`, logs, and the `.build/` scratch dirs), and
  - `Exposition/<subject>/<stem>.pdf` — the finished PDF.
  `<subject>` is the input's parent folder name and `<stem>` its basename. So
  for `Notes/LA/LA02.pdf` the build files land in `Output/LA/LA02/` and the PDF
  in `Exposition/LA/LA02.pdf`.
- `root-dir` is optional. If omitted, the root is inferred as three levels up
  from the input (`.../Notes/LA/LA02.pdf` → `...`); pass it to override where
  the `Output/` and `Exposition/` trees are created.
- The polished chapter is always compiled to PDF, and the standalone LaTeX
  source is kept in the build folder.

Examples (no API calls needed for the deterministic tests; the live run does
use your DeepSeek key):

```text
/complete-notes samples/example_raw_notes.md         # markdown input
/complete-notes ~/notes/Notes/scan1.pdf              # scanned PDF input
/complete-notes ../Notes/LA/LA02.pdf                 # -> ../Output/LA/LA02/ + ../Exposition/LA/LA02.pdf
/complete-notes ~/notes/Notes/hw1.md ~/published     # custom root for Output/ + Exposition/
```

### Batch runs

To build every chapter that does not have a PDF yet, use the retry wrapper
instead of driving chapters by hand:

```bash
python3 scripts/build_expositions.py ../Notes --dry-run   # list the queue only
python3 scripts/build_expositions.py ../Notes             # build the queue, one at a time
python3 scripts/build_expositions.py ../Notes --subject QM --attempts 3
python3 scripts/build_expositions.py ../Notes --only QM07,QM08
```

It scans `<root>/Notes` (override with the positional `notes_dir` or `--root`),
skips any chapter whose `Exposition/<subject>/<stem>.pdf` already exists, runs
the rest through `opencode run --agent note-completion` in natural stem order,
retries a chapter up to `--attempts` times when no PDF appears, and logs each
attempt under `<root>/Output/.build-logs/`. It is idempotent: re-running it only
touches chapters still missing a PDF, and it exits non-zero if any chapter
failed. It expects `opencode` on `PATH` and `DEEPSEEK_API_KEY` set.

### Outputs

For an input `<root>/<subject>/<stem>.md` or `<root>/<subject>/<stem>.pdf`,
the pipeline writes (with `<build>` = `<root>/Output/<subject>/<stem>`):

| File | Contents |
|---|---|
| `<build>/<stem>.ingested.md` | *(PDF inputs only)* the DeepSeek transcript — reviewable/editable raw markdown. |
| `<build>/<stem>.manifest.json` | The validated manifest (JSON), written by `note-planner`. |
| `<build>/<stem>.completed.md` | The finished Obsidian chapter (the deliverable). |
| `<root>/Exposition/<subject>/<stem>.pdf` | Polished PDF. |
| `<build>/<stem>.tex` | Standalone LaTeX source (preamble inlined) — recompiles with `latexmk -pdf` on its own. |
| `<build>/<stem>.log` | Compiler log, kept when a PDF compile fails. |
| `<build>/.build/<stem>-ingest/` | Page renders for the ingest and figure stages — removed once the figures are designed. |
| `<build>/.build/<stem>-figures/` | Per-figure LaTeX snippets written by `note-figure` (plus `.render.png` QA renders and any `python`-engine build artifacts) — removed after a successful run. |
| `<build>/.build/<stem>-sections/` | Per-section markdown written by `note-writer` — removed after a successful run. |
| `<build>/.build/<stem>-visual/` | Page renders of the finished PDF for `note-visual` — removed when the visual check finishes. |
| `<build>/.build/<stem>.completed/` | latexmk intermediates — removed on success, kept on failure for diagnosis. |

Inputs are never modified and nothing is written next to them. The root is
inferred (three levels up from the input) or supplied as the command's second
argument; run `python3 scripts/note_paths.py <input>` to see the exact paths
the pipeline will use.

## Continuity across chapters

A subject is a sequence of chapters (`CM02`, `CM03`, `CM04`, ...). Before
planning, `note_paths.py` auto-detects the **immediately preceding** chapter of
the same subject and reports it as `PRIOR_STEM` / `PRIOR_CHAPTER`. It is
discovered by stem order from the sibling inputs plus any completed chapters
under `Output/<subject>/` (and the legacy flat `Notes/output/`), so no extra
argument is needed.

When the predecessor has a completed `<stem>.completed.md`, the orchestrator
passes that path to `note-planner`, which reads it in full before planning and
treats it as established ground:

- **No repeats.** Notions already defined and results already proved are not
  defined or proved again; a restatement in the raw notes becomes at most a
  short `remark` or a link.
- **Continues the flow.** The predecessor's notation and conventions carry
  over, and the chapter's `prerequisites` / first-section `intro` connect it to
  where the previous one left off.
- **Links, not duplicates.** References to earlier material become `external`
  `resolved_links` pointing at the predecessor's real block-ids (the planner
  reads them out of the completed chapter; it never guesses).
- **Nothing missed.** If the notes rely on something that is neither in the
  file nor in the predecessor, it is surfaced as a gap or prerequisite for the
  writer to supply, not silently invented.

If the predecessor exists but has no completed exposition yet, the run proceeds
**without** continuity context and reports the warning in its summary (it does
not fall back to the raw predecessor or to an older chapter). If there is no
earlier chapter, nothing is reported.

## What the pipeline guarantees

- The manifest is validated against `schemas/manifest.schema.json` before any
  section is written (`scripts/validate_manifest.py`); a malformed manifest
  stops the run — it never reaches the writing step. Validation also enforces
  referential integrity: section/item/gap/figure ids are unique across the
  manifest, every internal `resolved_links` target names a real item, and
  every external link carries a `target_chapter`. Section, item, gap, and
  figure ids all become `^<id>` anchors in the rendered chapter, so they share
  one namespace: the validator rejects **any** cross-kind collision
  (gap↔figure and item↔section included), and the planner is asked to keep the
  kinds disjoint by prefixing gap ids with `gap-` and figure ids with `fig-`.
  Before validation, the deterministic `scripts/normalize_manifest.py` repairs
  the safe side of any slip — it renames a colliding or duplicate gap/figure id
  to a unique `-gap`/`-fig` variant (never a section/item id, which are
  referenced elsewhere) and rewrites the manifest in place. Proof links are
  checked too:
  every `proof` item must set `proves` to a `theorem`/`lemma` that appears
  earlier in the same section, and no other item type may set `proves`.
  Logical dependencies are checked as a DAG: every `requires` target must exist,
  must be established **strictly earlier** in reading order (no forward
  references), and must not be a `proof`/`solution` — an item depends on the
  statement a proof establishes, never on the proof itself.
- The same validator emits non-fatal `WARNING:` lines for atomicity and
  proof-separation smells that hard schema checks cannot express: a
  `theorem`/`lemma` not immediately followed by its own `proof` item, a
  proof/derivation hidden in a statement's `gaps`, a statement item with more
  than one gap, an item with more than one figure, a figure with an empty
  pedagogical `reason`, or a definition referenced before it is introduced. It
  also warns when a section full of definitions/results carries no `example` or
  `counterexample`, when an `exercise` is not immediately followed by a
  `solution` item (or a `solution` has no preceding exercise), and when an item
  that asserts or works something out has no `requires`/`resolved_links`/`gaps`
  at all — a possible ungrounded claim.
  Warnings never stop a run and do not trigger a repair; they are advisory and
  are surfaced in the summary. `--strict` promotes them to a non-zero exit for
  CI.
- Each written section is checked *before* it enters the chapter
  (`scripts/check_section.py`): the section file must be non-empty, open with
  the exact `## <title>` heading, carry an anchor for every item and every
  gap, carry a fenced latex block marked `% figure: <id>` for every figure the
  manifest declares, and cite every `requires` target inside its item's own
  callout as a wikilink. A malformed or empty (or uncited-dependency) section
  file is rewritten once, then fails the run.
- Every declared figure is resolved *before* its section is written. The
  deterministic resolver handles exact-library, template, and conservative
  fuzzy-library figures; the multimodal `note-figure` stage designs only the
  remaining free-form figures. The writer pastes the resulting LaTeX verbatim.
  The engine is chosen for the figure, not the input: for markdown inputs (no
  page image) and for PDF inputs whose pages are illegible, the figure is
  designed from the plan's description and optional source `page`; the page
  image is a reference for labels and notation only, never a layout to copy.
- After a successful compile the multimodal `note-visual` stage
  renders the actual pages and inspects them for layout defects. If it patches
  the chapter, the deterministic output checks are re-run; at most one
  repair-and-recompile cycle is allowed.
- The output checkers (`check_section.py`, `verify_output.py`) also warn when a
  statement callout (`axiom`/`definition`/`theorem`/`lemma`) embeds a proof
  marker (`**Proof.**`, `\blacksquare`, ...) or a bundled structural
  sub-heading (`**Definition.**`, `**Configuration.**`, ...). They further warn
  when a definition asserts a provable consequence (`... Then d is indeed a
  metric ...`) instead of merely defining, and when a `theorem`/`lemma` opens
  without an explicit hypothesis (no `Let ...`/`If ...` before its claim, and no
  `iff` form). Again non-fatal by default, `--strict` for CI.
- Every `gaps[].id` the planner flags must carry its own `^<gap-id>` anchor
  inside the owning callout, with real content around it; a silently dropped
  gap fails the run loudly (`scripts/verify_output.py`), and the offending
  section is re-written once and re-assembled.
- Every internal `[[#^id|...]]` backreference must resolve to a `^id` block
  that exists in the file; every manifest item must have its own unique
  `^block-id`. External continuity links (`[[<chapter>#^id|...]]`) are resolved
  against the sibling completed chapter when it is present in the workspace, so
  a continuity reference that points at a nonexistent block fails the run
  instead of silently degrading. In the PDF an external link has no target
  inside the standalone chapter, so it is rendered as a navy (non-clickable)
  reference rather than dropped.
- Every logical dependency the manifest declares in an item's `requires` must be
  cited by a wikilink inside that item's own callout. `check_section.py`
  enforces it per section and `verify_output.py` re-checks it across the
  assembled chapter, so an assertion can never lean on an earlier result (or a
  later one) without pointing the reader back to it and showing the connecting
  step.
- For PDF inputs, the ingested transcript is sanity-checked before planning
  begins. The text stages (planning and writing) never read the PDF or its page
  images; only the vision stages (`note-ingest`, `note-figure`) do, and
  `note-figure` sees a page only as a label/notation reference for a figure.
- The manifest is written straight to `<stem>.manifest.json` by `note-planner`
  with the `write` tool — so there is no final message for reasoning (or the
  JSON itself) to leak into the orchestrator's context — kept **minified,
  single-line** to stay within the model's output budget (raised in
  `opencode.json`), and gated by `validate_manifest.py`. The planner is told to
  write the file before reasoning and to never end a turn without it; on an
  empty reply the orchestrator re-checks the file and retries up to three
  attempts. Before validation it runs the deterministic
  `scripts/normalize_manifest.py`, which canonicalizes legacy/rough shape and
  renames any colliding gap/figure anchor id so the common collision failure
  never needs a planner rewrite.
  `scripts/parse_planner_output.py` remains available to recover a balanced
  JSON object from a raw reply if one is ever captured (it strips `<think>`
  blocks and fences and reports truncation as a clear failure).
- The orchestrator is context-flat: it never reads the notes source, the prior
  chapter, a section brief, or the assembled chapter. Its `edit` permission is
  allowed, but the prompt restricts it to targeted repairs and maintenance; it
  never authors a section. It holds only path lines, one-line validator output,
  the manifest
  it reads once to drive the section loop, and each subagent's one-line
  confirmation. That is what prevents the context overflow and mid-run
  compaction that a single agent doing the reading and writing would hit.
- The PDF compile is hardened against the three hazards that broke real runs,
  deterministically and without an LLM: `preamble.tex` loads `longtable` (so a
  pipe table in a callout no longer dies with `Environment longtable
  undefined`), and the `compile_pdf.sh` pre-pass rewrites TeX-style `\(...\)` /
  `\[...\]` delimiters and raw Unicode math glyphs into pdflatex-safe LaTeX via
  `scripts/_nc_text.py` (applied to both the chapter body and the title-page
  metadata). `needspace` is applied before the theorem boxes so short boxes
  prefer to move whole rather than strand a titleless fragment across a page
  break.
- Because the PDF repair stage edits the chapter *after* the output checks, the
  checks are re-run once the compile succeeds. The meta-commentary scan is a
  heuristic blocklist, not a proof; the golden fixtures in `samples/` plus the
  injected-defect fixtures in `samples/negative/` are what actually pin the
  checker's behavior (`python3 scripts/selftest.py`).

## When something breaks

| Symptom | Where to look |
|---|---|
| Ingest transcript missing/empty | The orchestrator stops before planning. Check the `DEEPSEEK_API_KEY` and the ingest transcript for `[illegible]`/`[?]` flags. |
| Manifest rejected | `scripts/validate_manifest.py <manifest.json>` — it prints the offending JSON path and message (schema, referential integrity, or an anchor-id collision). Run `python3 scripts/normalize_manifest.py <manifest.json>` first: it repairs colliding gap/figure ids deterministically. |
| Planner wrote no/empty manifest | The `note-planner` call failed or returned empty; the orchestrator re-checks the file and re-invokes it up to three total attempts, then stops. Check the manifest file exists and is non-empty. |
| Section file malformed/empty | `scripts/check_section.py <manifest.json> <section-id> <section.md>` — prints the missing heading, `^item-id`/`^gap-id` anchor, or `% figure: <id>` block. The writer self-checks and repairs once; the orchestrator re-runs the same check as ground truth. |
| Figure snippet missing/empty | The `note-figure` call for that id failed; the section check reports `figure '<id>' has no fenced latex block...`. Re-invoke `note-figure` for that id. |
| Layout defects in the PDF | `note-visual`'s findings in the run summary; while it runs, the page renders are under `<build>/.build/<stem>-visual/`. |
| Gap missing / link broken / meta-commentary | `scripts/verify_output.py <manifest.json> <chapter.md>` — reports the section and the offending `^<gap-id>` anchor, link, or phrase. |
| PDF compile failed | `<build>/<stem>.log` (kept in the build folder). The compile is `scripts/compile_pdf.sh`, the filters are `scripts/md2tex.lua` and `scripts/tex/preamble.tex`. |
| Manifest JSON malformed | `scripts/validate_manifest.py <manifest.json>` prints the offending JSON path and message. If a raw JSON reply was captured, `python3 scripts/parse_planner_output.py <raw> <manifest.json>` can recover the balanced object. |

## Deterministic test oracles

`samples/` contains the fixtures used by the no-LLM tests:

- `example_raw_notes.md` — a representative messy source fragment.
- `example_raw_notes.manifest.golden.json` — the authoritative valid manifest.
- `example_raw_notes.golden.md` — the golden chapter (gaps filled and anchored,
  links resolved, figure generated and marked `% figure: <id>`).
- `design_smoke.md` — a small chapter exercising the report styling (title
  page, numbered boxes, an xref hyperlink, a tagged equation, and the
  prereq/lookahead boxes); compiled under `--with-compile`.
- `hazards.md` — a compile-hazard fixture (a pipe table, `\(...\)` delimiters,
  and raw Unicode math in prose and a callout); compiled under `--with-compile`
  to pin the pre-pass and preamble fixes.

`samples/negative/` holds the injected-defect fixtures that must be rejected:
a manifest with a dangling internal link, a proof with a dangling `proves`
target, a manifest with a forward `requires` reference, a section that declares
a `requires` target but never cites it, sections missing a gap anchor or a
required figure block, sections carrying meta-commentary, an anchor collision
(a gap id equal to an item id, and a gap id equal to a figure id), and the
rigor/illustration smells (a definition asserting a provable consequence, a
theorem stated without hypotheses, an exercise with no following solution, a
section with no example).

`samples/normalize/` holds a fixture whose gap/figure ids collide with item ids
and with each other; the self-test runs `normalize_manifest.py` on a copy,
checks the repaired manifest now validates, and checks a second run is a no-op.

Run the checks yourself (none of these call any LLM API):

```bash
python3 scripts/selftest.py --with-compile    # golden fixtures + injected defects
```

`selftest.py` runs the golden fixtures through every checker (they must pass)
and the fixtures under `samples/negative/` (a dangling link, a dangling
`proves` target, a forward `requires` reference, an uncited `requires` target,
a missing gap anchor, a missing figure block, a meta-commentary leak, an
item↔gap and a gap↔figure anchor collision, plus the
atomicity/rigor/illustration warnings; each must be rejected, and the new
warnings must also fail under `--strict`). It also checks that a correctly
cited `requires` target is accepted, that `normalize_manifest.py` repairs a
colliding fixture so it then validates (and is idempotent), that
`section_prompt.py` emits the
dependency index, and that the golden manifest's `requires` edges validate and
are cited. With
`--with-compile` it also
exercises `check_figure.py` (compile + render + `--against` QA composite) and
the `python` engine path (`build_figure.py` normalizing a matplotlib script to
a compilable pgf snippet). It also covers the continuity
path derivation: the preceding completed chapter is found, an incomplete
predecessor yields an empty `PRIOR_CHAPTER`, and a legacy `Notes/output/`
chapter is discovered. `--with-compile` also
compiles the golden chapter in a temp dir and checks the public-stem naming;
it is skipped automatically when `latexmk` is absent. The individual checks:

```bash
python3 scripts/validate_manifest.py samples/example_raw_notes.manifest.golden.json
python3 scripts/verify_output.py samples/example_raw_notes.manifest.golden.json samples/example_raw_notes.golden.md
bash scripts/compile_pdf.sh samples/example_raw_notes.golden.md     # -> samples/*.pdf + samples/*.tex
python3 scripts/note_paths.py ../Notes/LA/LA02.pdf                  # -> Output/ + Exposition/ + PRIOR_STEM/PRIOR_CHAPTER
```

The render step is also testable without any LLM by rasterizing any small PDF:

```bash
bash scripts/render_pdf.sh some.pdf /tmp/png-out      # prints pages=N + ordered image paths (300 DPI)
bash scripts/render_pdf.sh some.pdf /tmp/png-out 150  # same at 150 DPI (layout QA)
bash scripts/render_pdf.sh --clean /tmp/png-out
```

## File layout

```
opencode.json                # DeepSeek provider, 2 primaries (note-completion, practice) + 9 permission-locked subagents
.env.example                 # DEEPSEEK_API_KEY=
prompts/                     # orchestrator.txt + practice-orchestrator.txt (primaries); planner.txt/writer.txt/ingest.txt/figure.txt/pdf-notes.txt/visual.txt/practice.txt/paper-scout.txt/practice-pdf.txt (subagents)
schemas/manifest.schema.json # JSON Schema for the manifest (optional arrays default to [])
scripts/_nc_common.py        # shared block-id / figure-marker / placeholder / meta helpers
scripts/_nc_text.py          # Unicode/TeX math -> pdflatex-safe LaTeX (compile pre-pass + metadata)
scripts/parse_planner_output.py # strip think/fences/prose, extract balanced JSON, reject truncation
scripts/section_prompt.py    # emit the deterministic per-section writing brief (slice + index + figures)
scripts/validate_manifest.py # schema + referential-integrity + anchor-namespace validator (exit 1 on violation)
scripts/normalize_manifest.py # canonicalize legacy/rough shape, migrate diagrams, rename collisions; idempotent
scripts/repair_manifest.py   # deterministic id/link repair only; never semantic edits
scripts/check_section.py     # per-section pre-check: heading, item/gap anchors, figure blocks, no meta
scripts/assemble_chapter.py  # deterministic section files -> chapter (idempotent)
scripts/verify_output.py     # gap anchors + block-link resolution + meta-commentary sniff
scripts/selftest.py          # no-LLM positive (golden) + negative (injected) self-test
scripts/note_paths.py        # Output/<subject>/<stem>/ + Exposition/... + prior-chapter detection
scripts/build_expositions.py # batch runner: build every unbuilt chapter, with per-chapter retries
scripts/build_practice.py    # assemble/compile one subject's practice set
scripts/check_practice.py    # validate one practice fragment (or a directory of them)
scripts/render_pdf.sh        # PDF -> ordered page PNGs, 300 DPI by default (+ --clean mode)
scripts/compile_pdf.sh       # markdown -> PDF (pandoc + Lua filter + latexmk); --pdf-dir/--tex-dir, keeps the .tex
scripts/compile_cramsheet.sh # generic standalone .tex -> PDF compiler (latexmk -pdf); used by build_practice.py
scripts/figure_resolve.py    # materialize exact-library/template/fuzzy figures, report free-form ids
scripts/figure_router.py     # conservative template inference + fuzzy reuse decision
scripts/figure_library.py    # content-addressed reusable figure snippets
scripts/figure_audit.py      # read-only figure workload/coverage audit
scripts/figure_templates/    # registered deterministic archetypes
scripts/build_figure.py      # run a `python`-engine figure script, normalize its output into <id>.tex
scripts/check_figure.py      # compile-check (+ --render / --against) note-figure LaTeX snippets
scripts/pick_title_figure.py # seeded-random figure snippet for the title page, with a generic fallback
scripts/figstyle.py          # shared matplotlib palette/style used by `python`-engine figures
scripts/md2tex.lua           # callouts -> numbered theorem boxes, xref spans -> hyperlinks, ```latex -> figures
scripts/tex/preamble.tex     # LaTeX packages / palette / theorem-box styles (included after tex/figstyle.tex)
scripts/tex/figstyle.tex     # shared tikz/tikz-cd/pgfplots/quantikz packages + figure palette/styles
scripts/tex/titlepage.tex    # report title page template (note-id kicker + %%NC_TITLE_FIGURE%% placeholder)
.opencode/commands/          # the commands opencode actually loads (/complete-notes, /practice)
samples/                     # raw-notes fixture + golden manifest + golden chapter
samples/negative/            # injected-defect fixtures consumed by scripts/selftest.py
samples/normalize/           # colliding-id fixtures repaired by scripts/normalize_manifest.py in the self-test
```

Note: OpenCode only auto-discovers custom commands from `.opencode/commands/`.
There is no separate bare `commands/` copy.
