# Architecture

expogent is a small agentic system wrapped around a deterministic document
pipeline. The agents do the work that needs judgement — reading notes, planning
a chapter, writing prose, designing a figure — while scripts own everything
that can be checked mechanically: paths, manifests, ids, links, compilation,
page rendering, figure reuse, and validation. The design goal is a correct,
reproducible exposition at the lowest practical model cost.

## System context

```mermaid
flowchart LR
    subgraph Inputs
        N["Notes/&lt;SUBJECT&gt;/&lt;STEM&gt;.md or .pdf"]
        Q["Questions/&lt;SUBJECT&gt;/*.pdf"]
    end

    subgraph Chapter["Chapter pipeline (note-completion-agent)"]
        I[Ingest] --> P[Plan manifest]
        P --> F[Resolve figures]
        F --> W[Write sections]
        W --> A[Assemble chapter]
        A --> C[Compile PDF]
        C --> V[Visual QA]
    end

    subgraph Derived["Derived study material"]
        CS[Cramsheet pipeline]
        PR[Practice pipeline]
    end

    N --> I
    A --> O["Output/&lt;SUBJECT&gt;/&lt;STEM&gt;/"]
    C --> E["Exposition/&lt;SUBJECT&gt;/&lt;STEM&gt;.pdf"]
    O --> CS
    O --> PR
    Q -. advisory style .-> PR
    CS --> E2["Exposition/&lt;SUBJECT&gt;/&lt;SUBJECT&gt;00.pdf"]
    PR --> E3["Exposition/&lt;SUBJECT&gt;/&lt;SUBJECT&gt;01.pdf"]
```

The repository contains two OpenCode projects:

| Project | Responsibility |
| --- | --- |
| `note-completion-agent/` | Raw notes/PDF → chapter `.completed.md` + `.tex` + PDF; practice-set pipeline |
| `note-cramsheet-agent/` | Completed chapters → subject cramsheet PDF |

They are separate because cramsheets are rebuilt and re-scoped independently of
the chapter pipeline. The cramsheet project is the canonical home of the
cramsheet builder, validator, and LaTeX templates.

## The three pipelines

### 1. Chapter pipeline

Turns one source chapter into a self-contained, textbook-quality exposition and
a compiled PDF. It runs in six conceptual stages:

| Stage | Owner | Input | Output |
| --- | --- | --- | --- |
| Ingest (PDF only) | `note-ingest` + `render_pdf.sh` | `<STEM>.pdf` | `<STEM>.ingested.md` |
| Plan | `note-planner` + manifest scripts | source notes, prior digest | `<STEM>.manifest.json` |
| Figures | `figure_resolve.py`, `note-figure` | manifest figure specs | `<STEM>.figures/*.tex` |
| Write | `note-writer` + `section_prompt.py` | manifest section + figure LaTeX | section markdown |
| Assemble/compile | `assemble_chapter.py`, `compile_pdf.sh` | section files | `<STEM>.completed.md`, `<STEM>.tex`, PDF |
| Visual QA | `note-visual` + `render_pdf.sh` | compiled PDF | pass or one minimal layout repair |

A deterministic resume probe runs before the sequence so a retry skips work
that is already complete and valid. The orchestrator never reads the raw notes
and never plans; it schedules, checks, and performs narrow repairs.

### 2. Cramsheet pipeline

Reads only completed chapters. For each chapter it extracts exam-worthy results
into a strict raw-LaTeX fragment, then performs one subject-level curation pass
to deduplicate and re-chunk the fragments, then assembles and compiles:

```
<STEM>.completed.md → <STEM>.cram.tex → <SUBJECT>-curated.cram.tex
                    → <SUBJECT>-cramsheet.tex → Exposition/<SUBJECT>/<SUBJECT>00.pdf
```

The pipeline is best-effort: a chapter whose fragment cannot be produced is
reported and skipped, not fatal. See [Cramsheet pipeline](cramsheet-pipeline.md).

### 3. Practice pipeline

Reads completed chapters and optionally distils past papers into an advisory
style hint. It writes a question-and-worked-solution fragment per chapter,
assembles one subject-wide practice set, compiles it, and allows a single
compile-repair pass:

```
<STEM>.completed.md → <STEM>.practice.tex → <SUBJECT>-practice.tex
                    → Exposition/<SUBJECT>/<SUBJECT>01.pdf
```

See [Practice pipeline](practice-pipeline.md).

## Agent roles

The primary agents schedule and verify; subagents do bounded content work and
return short status messages.

| Agent | Role | Expensive work |
| --- | --- | --- |
| `note-completion` | Primary orchestration for one chapter; runs checkers, performs targeted repairs | No |
| `practice` | Primary orchestration for one subject's practice set | No |
| `note-ingest` | Multimodal transcription of rendered PDF pages into markdown | Yes |
| `note-planner` | Reads source + prior digest; emits the manifest | Yes |
| `note-figure` | Designs, compiles, and visually checks one free-form figure | Yes |
| `note-writer` | Writes one manifest section from an isolated prompt | Yes |
| `note-pdf` | Repairs one LaTeX compile failure | Yes, only on failure |
| `note-visual` | Inspects rendered PDF pages for layout/visual defects | Yes, once |
| `note-practice` | Writes questions and worked solutions for one chapter | Yes |
| `note-paper-scout` | Distils past-paper style into an advisory hint | Yes, optional |
| `note-practice-pdf` | Repairs one practice-set compile failure | Yes, only on failure |
| `cramsheet` | Primary orchestration for one subject's cramsheet | No |
| `note-cram` | Extracts one chapter's exam-worthy results | Yes |
| `note-cram-curator` | Deduplicates and re-chunks fragments for the subject | Yes, once |

## Context discipline

The pipeline deliberately keeps the orchestrator context small. The source
notes, prior chapter, manifest JSON, per-section drafts, and figure code are
never all loaded into one conversation.

Rules enforced by the prompts:

- The orchestrator delegates by naming the subagent in plain text; it never
  uses the `@` prefix.
- The writer receives only one section's manifest slice, the relevant figure
  snippets, and the minimum continuity context.
- The planner returns a one-line status, not the manifest body.
- The figure agent returns the rendered artifact and a short verdict, not the
  full design transcript.
- The visual agent may apply one minimal layout patch and recompile once; the
  orchestrator then re-runs the deterministic checks on the result.
- Checkers are deterministic and re-run by the orchestrator, so a subagent's
  self-report is never taken on faith.

## Deterministic core

These scripts contain no model calls and no network access:

| Script | Purpose |
| --- | --- |
| `note_paths.py` | Derive the workspace root, subject, stem, build dir, and prior chapter |
| `render_pdf.sh` | Rasterize PDFs to page PNGs with `pdftoppm` |
| `preprocess_pages.py` | Optional contrast/normalization pass for scanned pages |
| `prior_digest.py` | Condense the previous chapter for continuity |
| `parse_planner_output.py` | Strip fences/thinking and validate planner output |
| `validate_manifest.py` | Schema + referential-integrity validation |
| `normalize_manifest.py` | Canonicalize legacy/rough manifest shape without changing meaning |
| `repair_manifest.py` | Deterministic id/link repairs; never semantic edits |
| `section_prompt.py` | Build one writer prompt from the manifest + figure files |
| `assemble_chapter.py` | Join section drafts into the completed chapter |
| `check_section.py` | Per-section quality checks; warnings vs hard errors |
| `figure_resolve.py` | Route figures to library/template/fuzzy/free-form tiers |
| `figure_router.py` | Decide template inference and fuzzy reuse |
| `figure_audit.py` | Classify figure coverage and estimate cost |
| `figure_library.py` | Content-addressed figure library |
| `check_figure.py` | Compile a figure and render a QA image |
| `compile_pdf.sh` | Markdown → LaTeX → PDF |
| `verify_output.py` | Final structural and link checks |
| `resume_probe.py` | Report which stages can be skipped |
| `build_expositions.py` | Batch-run every unbuilt chapter |
| `build_practice.py` | Assemble and compile a practice set |
| `compile_cramsheet.sh` | Compile a standalone assembled `.tex` |

The only external binaries in the deterministic path are `pandoc`, `latexmk` /
`pdflatex`, `pdftoppm`, and optionally ImageMagick. If a binary is missing, the
self-tests skip the dependent checks rather than silently passing them.

## Manifest as contract

The manifest is the boundary between planning and writing. It is a JSON object
with a `chapter_title`, optional `course`/`subtitle`/`prerequisites`, and a list
of sections. Each section has a stable id, title, summary, optional intro and
looking-ahead text, and a list of items. Each item has:

- a stable content-derived id (which becomes the Obsidian `^block-id`);
- a type (`axiom`, `definition`, `theorem`, `lemma`, `proof`, `example`,
  `counterexample`, `exercise`, `solution`, `remark`);
- a `source_reference`;
- optional `proves`, `resolved_links`, `requires`, `gaps`, and `figures`.

`validate_manifest.py` checks schema shape and referential integrity: ids are
unique, every internal link names an existing item, external links carry a
`target_chapter`, proofs name an earlier theorem/lemma, and `requires` targets
are established earlier. The full field reference is in [Manifest](manifest.md).

## Figure resolution

Figures are the most expensive content unit, so they use a cheap-first ladder:

1. **Library** — an exact reusable asset exists. Copy it in.
2. **Template** — a registered archetype with valid parameters renders
   deterministically. This includes explicit templates, safe inferred
   templates, and a small auto-safe whitelist.
3. **Fuzzy library** — a near-duplicate library asset exists, guarded by a high
   token-Jaccard threshold.
4. **Free-form** — nothing above applies; `note-figure` runs the model + vision
   loop.

Only tier 4 costs a model call. The router is conservative: a wrong reused
figure is worse than a paid figure call. See [Figures](figures.md).

## Validation and repair boundaries

The pipeline distinguishes hard errors from advisory warnings:

- **Hard errors** invalidate the artifact and trigger a bounded repair: a
  malformed item, a missing gap, a dangling link, a manifest schema violation,
  a compile failure, or a broken figure.
- **Warnings** are recorded but do not trigger a model call: stylistic notes,
  soft density observations, and non-blocking layout suggestions.

Repairs are surgical. The orchestrator edits only the named block/item/figure
and then re-runs the deterministic checkers. A repair never rewrites the whole
chapter to fix one anchor.

`normalize_manifest.py` is used for legacy shape migration; it must not rewrite
a file when the JSON is semantically identical after normalization.
`repair_manifest.py` is used only for mechanical id/link defects; it must not
materialize absent optional fields.

## Resumability and idempotence

Every stage writes a durable artifact under `Output/<SUBJECT>/<STEM>/`. The
resume probe uses those artifacts plus validator verdicts to decide what to
skip. Re-running a completed chapter is cheap; re-running a partially completed
chapter resumes at the first invalid or missing stage. Batch runs are also
idempotent: `build_expositions.py` skips chapters whose final PDF already
exists and retries transient failures.

## Failure model

| Failure | Handling |
| --- | --- |
| Transient model/API failure | Batch runner retries the chapter; resume skips completed stages |
| Empty planner turn | Treated as a failed attempt; retried |
| Manifest schema error | Normalize, repair mechanically where possible, then re-plan if needed |
| Section check hard error | Writer repair for the named item only |
| Figure compile failure | Figure agent repair; fall back to a simpler engine if needed |
| PDF compile failure | `note-pdf` gets one bounded repair pass |
| Visual defect | `note-visual` applies one minimal layout patch, recompiles once, and reports it |
| Cramsheet/practice fragment failure | Report and skip that chapter; do not fail the subject |

## Design tradeoffs

- **Deterministic over agentic where possible.** A script is cheaper, faster,
  and auditable; the model is reserved for judgement.
- **Isolation over a single mega-prompt.** Context isolation costs a few
  orchestration steps but prevents the quality collapse that comes from
  cramming a chapter, manifest, prior notes, and figure code into one context.
- **Conservative reuse over aggressive caching.** A near-duplicate figure is
  only reused above a high similarity threshold. Incorrect reuse is more
  expensive than a fresh call because it silently damages the exposition.
- **Warnings over repair loops.** Only hard errors trigger repairs. Repair
  loops are the main source of cost blow-ups.
- **Separate derived pipelines.** Cramsheets and practice sets read completed
  chapters, so they can be rebuilt without re-running the chapter pipeline.

## Extensibility points

- Add a figure archetype in `note-completion-agent/scripts/figure_templates/`
  and register it in `figure_templates/__init__.py`.
- Add a writer/checker rule in `check_section.py` and cover it in `selftest.py`.
- Add a manifest field in `schemas/manifest.schema.json`, `validate_manifest.py`,
  the planner prompt, and the writer prompt.
- Add a new primary or subagent in `opencode.json`, a prompt in `prompts/`, and
  a command in `.opencode/commands/`.
- Add a new derived pipeline as a separate OpenCode project only if it has a
  genuinely different input contract; otherwise extend the existing one.

See [Development](development.md) for the concrete steps and tests.
