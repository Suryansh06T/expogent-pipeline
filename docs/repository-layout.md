# Repository layout

expogent is one Git repository in its full local workspace. Inputs, pipeline
code, authored build artifacts, and published PDFs live together so a chapter
can be traced from source to final document.

> The public repository (`expogent-pipeline`) is a source-only distribution. It
> ships the pipeline trees: `note-completion-agent/`, `note-cramsheet-agent/`,
> `docs/`, `tools/`, root configuration, and sample fixtures. The course/content
> trees (`Notes/`, `Questions/`, `Output/`, `Exposition/`, `Vam/`) and the
> optional root symlinks are absent; create them in your own checkout as needed.

## Top-level tree

```text
expogent/
├── README.md                  Project overview and quick start
├── LICENSE                    MIT for code; content excluded
├── CONTRIBUTING.md            Contribution workflow and checklist
├── SECURITY.md                Secret handling and vulnerability reporting
├── Makefile                   make check / test / lint / compile / manifests
├── requirements-dev.txt       Development-only tooling (ruff)
├── pyproject.toml             Ruff configuration
├── .editorconfig              Text conventions
├── .gitattributes             Binary PDFs, text normalization
├── .gitignore                 Secrets, build debris, caches
├── .github/
│   ├── workflows/ci.yml       Lint, compile, self-tests, manifest validation
│   └── PULL_REQUEST_TEMPLATE.md
├── docs/                      Architecture, pipeline guides, reference, ops
├── note-completion-agent/     Chapter + practice pipeline (OpenCode project)
├── note-cramsheet-agent/      Cramsheet pipeline (OpenCode project)
├── Notes/                     Raw chapter inputs, by subject (local only)
├── Questions/                 Past question papers, by subject (local only)
├── Output/                    Authored build artifacts and caches (local only)
├── Exposition/                Published chapter/cramsheet/practice PDFs (local only)
├── Vam/                       Second collection (chemistry slides/articles; local only)
├── tools/                     Cost, A/B comparison, manifest migration, publish
├── opencode.json -> note-completion-agent/opencode.json   (optional local symlink)
├── .opencode/     -> note-completion-agent/.opencode/     (optional local symlink)
├── prompts/       -> note-completion-agent/prompts/       (optional local symlink)
├── scripts/       -> note-completion-agent/scripts/       (optional local symlink)
├── schemas/       -> note-completion-agent/schemas/       (optional local symlink)
└── samples/       -> note-completion-agent/samples/       (optional local symlink)
```

In the full workspace, root symlinks let deterministic scripts be invoked from
the repository root (the prompts use `scripts/...` paths). They are not
committed in this source-only repository; create them locally if you want
root-level tooling. On Windows, use WSL or run from the subproject directories.

## Input trees

### `Notes/<SUBJECT>/`

The main chapter inputs. A source may be markdown or a scanned/handwritten PDF:

```text
Notes/
├── CM/CM02.pdf ...
├── ED/ED02.pdf ... ED17.pdf
├── LA/LA02.pdf ...
├── MM/MM02.pdf ...
├── QM/QM02.pdf ...
└── SM/SM02.pdf ...
```

### `Questions/<SUBJECT>/`

Past question papers used only as an advisory style hint by the practice
pipeline:

```text
Questions/
├── ED/
├── MM/
├── QM/
└── SM/
```

If a subject has no `Questions/` folder, practice generation still works; the
paper-scout stage is skipped.

### `Vam/`

A second, self-contained collection. It mirrors the top-level structure but
uses `VamInput/` instead of `Notes/`:

```text
Vam/
├── VamInput/<SUBJECT>/    raw chemistry slides/articles
├── Output/<SUBJECT>/      build artifacts
├── Exposition/<SUBJECT>/  published PDFs
└── Questions/QC/          past papers for QC
```

Because the inputs live under `Vam/VamInput/`, the default root inference
places outputs under `Vam/Output/` and PDFs under `Vam/Exposition/`.

## Output tree

`Output/` is the authored build tree. A chapter directory looks like:

```text
Output/<SUBJECT>/<STEM>/
├── <STEM>.ingested.md          PDF transcript (PDF inputs only)
├── <STEM>.prior-digest.md      continuity digest from the previous chapter
├── <STEM>.manifest.json        planned chapter contract
├── <STEM>.manifest.debug.txt   human-readable dump (ignored)
├── <STEM>.figures/             resolved figure snippets
├── sections/                   per-section writer output
├── <STEM>.completed.md         final Obsidian chapter
├── <STEM>.tex                  generated LaTeX
├── <STEM>.pdf                  build copy of the compiled PDF (ignored)
├── prev/                       optional historical snapshot (tracked)
└── .build/                     scratch renders, compile files (ignored)
```

Subject-level files:

```text
Output/<SUBJECT>/
├── <SUBJECT>-practice.tex      assembled practice set
├── <SUBJECT>-practice.log      compile log on failure (ignored)
├── <SUBJECT>-paper-hints.md    advisory past-paper digest
├── <SUBJECT>-cramsheet.tex     assembled cramsheet
├── <STEM>/...                  chapter directories
└── .build/                     subject-level scratch (ignored)
```

Workspace-level caches and logs:

```text
Output/
├── .figure-library/            shared reusable figure snippets (ignored)
└── .build-logs/                batch-run logs (ignored)
```

## Published tree

`Exposition/` contains only published PDFs:

```text
Exposition/
├── <SUBJECT>/<STEM>.pdf        one chapter
├── <SUBJECT>/<SUBJECT>00.pdf   cramsheet
├── <SUBJECT>/<SUBJECT>01.pdf   practice set
└── <SUBJECT>/<NAME>.pdf        optional revision sheet (--out)
```

`Vam/Exposition/` mirrors this structure for the second collection.

## Project trees

### `note-completion-agent/`

```text
note-completion-agent/
├── opencode.json               Provider, agents, permissions, default agent
├── README.md                   Exhaustive pipeline/checker reference
├── .env.example                DEEPSEEK_API_KEY template
├── .opencode/commands/         /complete-notes and /practice
├── prompts/                    Orchestrator, planner, writer, figure, ...
├── schemas/manifest.schema.json
├── samples/                    Golden/negative fixtures and design smoke notes
└── scripts/
    ├── build_expositions.py    Batch runner
    ├── build_practice.py       Practice assembler/compiler
    ├── compile_pdf.sh          Markdown -> LaTeX -> PDF
    ├── compile_cramsheet.sh    Standalone .tex -> PDF (shared copy)
    ├── figure_*.py             Figure router, resolver, library, audit
    ├── figure_templates/       Registered archetype renderers
    ├── tex/                    Preamble, figure style, templates
    └── ...                     Validators, assemblers, path/digest helpers
```

### `note-cramsheet-agent/`

```text
note-cramsheet-agent/
├── opencode.json               Provider, cramsheet agents, permissions
├── README.md                   Cramsheet format and checker reference
├── .env.example
├── .opencode/commands/         /cramsheet
├── prompts/                    Orchestrator, cram, cram-curator
├── samples/cram/               Golden and injected-defect fixtures
└── scripts/
    ├── build_cramsheet.py      Planner/assembler/compiler
    ├── check_cramsheet.py      Fragment validator
    ├── compile_cramsheet.sh    Canonical standalone compiler
    └── tex/                    Cramsheet template and preamble
```

## Tools

| Tool | Purpose |
| --- | --- |
| `tools/compare_chapters.py` | A/B compare two runs for structural parity and validator verdicts |
| `tools/cost_report.py` | Query OpenCode's SQLite session store for per-agent cost/tokens |
| `tools/migrate_manifests.py` | Validate/normalize legacy manifests across a workspace |
| `tools/scratch_run.py` | Run a chapter into a scratch workspace for experiments |
| `tools/publish_expositions.sh` | One-way rclone mirror of `Exposition/` and `Vam/Exposition/` |

## What is tracked

Tracked in this public repository:

- pipeline code, prompts, schemas, templates, tests, and docs;
- `tools/`, root configuration, and sample/fixture files.

Tracked in a full local workspace (not in this repository):

- source notes and past papers (`Notes/`, `Questions/`, `Vam/VamInput/`,
  `Vam/Questions/`);
- authored artifacts: `*.completed.md`, `*.manifest.json`, `*.ingested.md`,
  `*.prior-digest.md`, `*.tex`, `*.cram.tex`, `*.practice.tex`,
  `*.paper-hints.md`;
- published PDFs under `Exposition/` and `Vam/Exposition/`;
- historical `prev/` snapshots.

Ignored:

- `.env`, keys, and provider tokens;
- Python caches (`__pycache__`, `.ruff_cache`, ...);
- LaTeX build litter (`.build/`, `.aux`, `.log`, `.toc`, ...);
- `.figure-library/`, `.build-logs/`, `.publish.lock`, `.publish.log`;
- generated manifest dumps (`*.manifest.debug.txt`, `*.manifest.pretty.json`);
- generated PDFs/PNGs under `Output/`;
- OpenCode `node_modules` and generated lock/package files.

## Naming conventions

- Subject folders are uppercase short codes (`ED`, `LA`, `QM`, `CM`, `SM`,
  `MM`, `QC`, `MGC`, `MOS`).
- Chapter stems are zero-padded where the source uses it (`ED05`, `LA12`);
  natural ordering handles both `CM2` and `CM02`.
- Cramsheet: `<SUBJECT>00.pdf`; practice set: `<SUBJECT>01.pdf`.
- Revision sheets should use a descriptive `--out` name that does not collide
  with the canonical PDFs.
- Keep manifest section/item ids stable. They become Obsidian block ids and
  cross-chapter links.

## Legacy manifests and `prev/`

Older manifests may use the legacy `diagrams` field. `normalize_manifest.py`
migrates it to the current `figures` shape on the live manifest only. Historical
copies under `prev/` are intentionally left untouched; they are snapshots, not
current contracts.

`repair_manifest.py` is only for mechanical id/link defects. It must not
materialize absent `requires` or `resolved_links` fields or alter prose.

## Large files and backups

The full local workspace contains PDFs, so its Git pack can be large. There is
no Git LFS requirement; `.gitattributes` marks PDFs as binary. This public
repository contains no PDFs. Before deleting a local backup or archive in a full
workspace, confirm the published PDFs and manifests are present in the
repository and on the remote.
