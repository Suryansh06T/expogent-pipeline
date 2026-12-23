# expogent

An agentic document pipeline that turns handwritten physics and chemistry notes
into polished, self-contained study material:

- **chapters** — a scanned note PDF is ingested, planned section by section,
  written, assembled, compiled, and visually checked;
- **cramsheets** — finished chapters are distilled into a compact two-column
  formula chart for exam revision;
- **practice sets** — finished chapters become exam-style questions with fully
  worked solutions, assembled into a subject-wide PDF.

The full local workspace is a monorepo: the agent projects, prompts,
deterministic scripts, source notes, authored build artifacts, and published
PDFs all live together. This public repository (`expogent-pipeline`) contains
the pipeline side of that workspace: agent projects, prompts, deterministic
scripts, docs, tools, and sample fixtures. Course inputs (`Notes/`,
`Questions/`, `Vam/`) and generated/published outputs (`Output/`,
`Exposition/`) are intentionally excluded.

> This is a personal study project. The pipeline code is MIT-licensed; study
> content is not part of this repository. See [License](#license).

## Contents

- [How it works](#how-it-works)
- [Quick start](#quick-start)
- [Running the pipelines](#running-the-pipelines)
- [Quality gates](#quality-gates)
- [Documentation](#documentation)
- [Repository map](#repository-map)
- [Requirements](#requirements)
- [Design principles](#design-principles)
- [Status and limitations](#status-and-limitations)
- [Contributing and security](#contributing-and-security)
- [License](#license)

## How it works

```mermaid
flowchart LR
    N["Notes/&lt;SUBJECT&gt;/&lt;STEM&gt;.md or .pdf"] --> I[Ingest]
    I --> P[Plan manifest]
    P --> F[Resolve figures]
    F --> W[Write sections]
    W --> A[Assemble chapter]
    A --> C[Compile PDF]
    C --> V[Visual QA]
    V --> E["Exposition/&lt;SUBJECT&gt;/&lt;STEM&gt;.pdf"]
    E --> CS[Cramsheet pipeline]
    E --> PR[Practice pipeline]
    Q["Questions/&lt;SUBJECT&gt;/*.pdf"] -. advisory style .-> PR
```

The agents do the work that needs judgement: reading handwriting, planning a
chapter, writing prose, designing a figure, or extracting exam-worthy results.
Scripts own everything that can be checked mechanically: paths, manifests, ids,
links, figure reuse, compilation, page rendering, and validation.

The most important cost decision is the figure ladder. A planned figure is
resolved, in order, from an exact library reuse, a parameterized template, a
near-duplicate library entry (token Jaccard ≥ 0.82 and at least 6 tokens), and
only then a free-form model-designed figure. Only the last tier costs a model
call. The router is deliberately conservative: a wrong reused figure is worse
than a paid figure call.

## Quick start

```bash
git clone https://github.com/Suryansh06T/expogent-pipeline.git
cd expogent-pipeline

# Development tooling (ruff); the pipeline itself uses the standard library.
python3 -m pip install -r requirements-dev.txt

# Lint, byte-compile, run 69 deterministic checks, validate local manifests
# (the manifest step is skipped when Output/ is absent).
make check
```

Create the ignored provider key in each OpenCode project:

```bash
cd note-completion-agent
cp .env.example .env
$EDITOR .env                      # DEEPSEEK_API_KEY=...

cd ../note-cramsheet-agent
cp .env.example .env
$EDITOR .env                      # DEEPSEEK_API_KEY=...
```

`opencode.json` references the key as `{env:DEEPSEEK_API_KEY}`; never paste a
literal key into a tracked file.

## Running the pipelines

Start OpenCode from the subproject directory so it loads that project's config,
commands, and `.env`. The examples below assume a full workspace with
`Notes/`, `Questions/`, `Output/`, and `Exposition/` directories at the
repository root; create them and add your own inputs before running the
pipelines. They are not included in this repository.

In the full workspace, root-level symlinks (`opencode.json`, `.opencode/`,
`prompts/`, `scripts/`, `schemas/`, `samples/`) are a convenience for
deterministic scripts, not a substitute for the correct working directory. To
recreate them in this checkout:

```bash
ln -s note-completion-agent/opencode.json opencode.json
for d in .opencode prompts scripts schemas samples; do
  ln -s "note-completion-agent/$d" "$d"
done
```

### Chapter

```text
cd note-completion-agent
opencode

/complete-notes ../Notes/<SUBJECT>/<STEM>.pdf
/complete-notes ../Notes/<SUBJECT>/<STEM>.md ..
```

The command drives `prompts/orchestrator.txt`: resume probe, ingest if needed,
plan, resolve figures, write each section, assemble, compile, visual QA. A
retry resumes at the first invalid or missing artifact.

### Cramsheet

```text
cd note-cramsheet-agent
opencode

/cramsheet <SUBJECT> ..
/cramsheet <SUBJECT> .. force
```

Reads only `Output/<SUBJECT>/<stem>/<stem>.completed.md` and publishes
`Exposition/<SUBJECT>/<SUBJECT>00.pdf`.

### Practice set

```text
cd note-completion-agent
opencode

/practice <SUBJECT> ..
/practice <SUBJECT> .. 01-08
```

Reads completed chapters and publishes `Exposition/<SUBJECT>/<SUBJECT>01.pdf`.
Past papers under `Questions/<SUBJECT>/` are used only as an advisory style
hint.

### Deterministic entry points

These do not call a model:

```bash
# Cramsheet: report staleness, assemble without compiling, or build.
cd note-cramsheet-agent
python3 scripts/build_cramsheet.py --subject <SUBJECT> --root .. --plan
python3 scripts/build_cramsheet.py --subject <SUBJECT> --root .. --no-compile

# Chapter batch runner: see what would run, then run it.
cd ../note-completion-agent
python3 scripts/build_expositions.py ../Notes --dry-run
python3 scripts/build_expositions.py ../Notes

# Deterministic self-tests.
python3 scripts/selftest.py
```

## Quality gates

```bash
make check          # lint + byte-compile + self-tests + manifest validation
make test           # 69 deterministic checks
make lint           # ruff check .
make compile        # python -m compileall ...
make manifests      # validate/normalize live manifests (if Output/ exists)
```

CI runs the same non-TeX subset on every push and pull request to `main`, plus
the cramsheet golden and negative fixtures. Tests that need `latexmk`,
`pdflatex`, `pdftoppm`, or ImageMagick skip automatically when the binary is
absent; they run locally when the full toolchain is installed.

A change that reduces cost is accepted only if the deterministic validators and
the structural A/B gate still pass. See
[`docs/cost-and-quality.md`](docs/cost-and-quality.md).

## Documentation

| Page | What it covers |
| --- | --- |
| [`docs/README.md`](docs/README.md) | Documentation index and reading paths |
| [`docs/architecture.md`](docs/architecture.md) | System design, agent roles, data flow, invariants |
| [`docs/repository-layout.md`](docs/repository-layout.md) | Annotated tree, artifact contract, tracked vs ignored |
| [`docs/chapter-pipeline.md`](docs/chapter-pipeline.md) | Notes/PDF → completed chapter → PDF |
| [`docs/cramsheet-pipeline.md`](docs/cramsheet-pipeline.md) | Completed chapters → cramsheet |
| [`docs/practice-pipeline.md`](docs/practice-pipeline.md) | Completed chapters → practice set |
| [`docs/figures.md`](docs/figures.md) | Figure engines, templates, library, routing, audit |
| [`docs/manifest.md`](docs/manifest.md) | Planner JSON contract, validation, normalization |
| [`docs/configuration.md`](docs/configuration.md) | Environment, provider config, models, paths, secrets |
| [`docs/development.md`](docs/development.md) | Setup, tests, CI, adding templates/agents/checkers |
| [`docs/troubleshooting.md`](docs/troubleshooting.md) | Symptom-to-fix guide |
| [`docs/publishing.md`](docs/publishing.md) | GitHub and Google Drive publishing |
| [`docs/cost-and-quality.md`](docs/cost-and-quality.md) | Cost measurement, A/B methodology, current policy |

The subproject READMEs remain the exhaustive references for checker and script
details:

- [`note-completion-agent/README.md`](note-completion-agent/README.md)
- [`note-cramsheet-agent/README.md`](note-cramsheet-agent/README.md)

## Repository map

| Path | What it is |
| --- | --- |
| `note-completion-agent/` | Chapter and practice pipeline: OpenCode agents, prompts, schemas, validators, TeX templates, self-tests. Also defines `opencode.json`, `.opencode/`, `prompts/`, `scripts/`, `schemas/`, and `samples/`; root-level symlinks to these are optional local conveniences and are not committed here |
| `note-cramsheet-agent/` | Standalone cramsheet pipeline; canonical home of the cramsheet builder, checker, and templates |
| `Notes/<SUBJECT>/` | Raw chapter inputs, markdown or scanned PDF (not included here; create locally) |
| `Questions/<SUBJECT>/` | Past papers, used only as an advisory style hint by the practice pipeline (not included here) |
| `Vam/VamInput/` | Second input collection, chemistry slides/articles (not included here) |
| `Output/` | Authored build artifacts: transcripts, manifests, figures, section drafts, completed chapters, `.tex`, cramsheet/practice fragments (not included here) |
| `Exposition/` | Published chapter, cramsheet (`<SUBJECT>00.pdf`), and practice (`<SUBJECT>01.pdf`) PDFs (not included here) |
| `Vam/Output/`, `Vam/Exposition/` | The same trees for the `Vam/` collection (not included here) |
| `tools/` | Cost/A-B harnesses, manifest migration, scratch runs, Drive publishing |
| `docs/` | Architecture, pipeline guides, reference, operations |

In this public repository only pipeline code, documentation, tools, and sample
fixtures are tracked. In the full local workspace, authored material (source
notes, manifests, completed chapters, cramsheet/practice fragments and
assembled `.tex`, digests, and published PDFs) is tracked separately; that
content is deliberately not published here. Regenerable debris is ignored in
either case: `.build/`, `.build-logs/`, `.figure-library/`, LaTeX aux/log/toc
files, debug manifest dumps, page renders, `__pycache__`, and `.env`. See
[`.gitignore`](.gitignore) and
[`docs/repository-layout.md`](docs/repository-layout.md).

## Requirements

- Python 3.11+
- [OpenCode](https://opencode.ai)
- A DeepSeek API key, or another provider configured in `opencode.json`
- `pandoc`
- TeX Live with `latexmk` and `pdflatex`
- `poppler-utils` (`pdftoppm`, `pdftotext`)
- Optional: ImageMagick (`magick`/`convert`) for the opt-in ingest
  normalization tests
- Optional: `rclone` for the Google Drive mirror

The shell steps assume a POSIX-like environment. On Windows, use WSL or run from
the subproject directories (the optional root-level symlinks are POSIX-only).

## Design principles

- **Deterministic over agentic where possible.** A script is cheaper, faster,
  and auditable; the model is reserved for judgement.
- **Context isolation.** The orchestrator never loads the raw notes, the full
  manifest, every section draft, and all figure code into one conversation.
  Subagents get bounded briefs and return short status messages.
- **Cheap-first figures.** Library, then template, then conservative fuzzy
  reuse, then free-form. Only free-form costs a model call.
- **Hard errors over warning loops.** Warnings are advisory; only hard errors
  trigger a repair, and repairs edit only the named block/item/figure.
- **Surgical repairs.** Never rewrite a whole chapter to fix one anchor.
- **Resumable by artifact.** Every stage writes a durable output; a retry skips
  completed, validated stages.
- **Measure before optimizing.** Cost changes must pass structural and
  validator gates; a cheaper run that loses a proof step is a regression.
- **Secrets stay out of Git.** Provider keys are referenced through
  `{env:VAR}`, never committed.

## Status and limitations

This is a personal study repository, not a general-purpose document converter.
It is tuned for physics/chemistry/mathematics exposition, expects a
chapter-at-a-time structure, and uses a single visual QA pass with at most one
minimal layout patch and recompile rather than an unbounded repair loop. Scanned handwriting can be incomplete or
illegible; the ingest stage marks those regions rather than inventing text.

This public repository contains no study content: source notes, past papers,
generated chapters, cramsheets, practice sets, and PDFs are excluded. The MIT
license does not grant rights to any study content you generate or add
separately.

## Contributing and security

See [`CONTRIBUTING.md`](CONTRIBUTING.md) for the workflow and quality checklist,
and [`SECURITY.md`](SECURITY.md) for secret handling and vulnerability
reporting.

## License

The pipeline code, scripts, prompts, schemas, templates, and configuration are
released under the MIT License. See [`LICENSE`](LICENSE).

The MIT license **does not** cover study content such as source notes, past
papers, generated chapters, cramsheets, practice sets, or PDFs that you place
in `Notes/`, `Questions/`, `Output/`, `Exposition/`, or `Vam/` (these trees are
not part of this repository). Any such content remains all rights reserved by
its respective authors and may be subject to third-party rights. Do not
redistribute it without permission.
