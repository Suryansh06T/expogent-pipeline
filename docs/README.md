# expogent documentation

This directory is the reference documentation for the repository. The root
[README](../README.md) is the quick tour; the pages here explain how the
pipelines work, how to configure them, and how to keep changes safe.

## Start here

| Page | What it covers |
| --- | --- |
| [Architecture](architecture.md) | System design, agent roles, data flow, invariants, and design principles |
| [Repository layout](repository-layout.md) | Annotated directory tree, artifact contract, tracked vs ignored files |
| [Configuration](configuration.md) | Environment variables, OpenCode provider/agent config, paths, secrets |
| [Troubleshooting](troubleshooting.md) | Symptom-to-fix guide for the common failure modes |

## Pipeline guides

| Page | What it covers |
| --- | --- |
| [Chapter pipeline](chapter-pipeline.md) | Raw notes or scanned PDF to a completed chapter and compiled PDF |
| [Cramsheet pipeline](cramsheet-pipeline.md) | Finished chapters to a compact exam formula chart |
| [Practice pipeline](practice-pipeline.md) | Finished chapters to exam-style questions with worked solutions |
| [Figures](figures.md) | Figure contract, engines, templates, library reuse, routing, and auditing |

## Reference

| Page | What it covers |
| --- | --- |
| [Manifest](manifest.md) | The planner's JSON contract, validation rules, normalization, repairs |
| [Development](development.md) | Local setup, tests, lint, CI, adding templates/agents/checkers |
| [Cost and quality](cost-and-quality.md) | How to measure per-run cost and how quality is gated |
| [Publishing](publishing.md) | Mirroring PDFs to Google Drive and pushing the repository to GitHub |

## Reading paths

- **Running the pipeline:** [README](../README.md) → [Chapter pipeline](chapter-pipeline.md) → [Troubleshooting](troubleshooting.md)
- **Understanding the design:** [Architecture](architecture.md) → [Manifest](manifest.md) → [Figures](figures.md)
- **Changing the code:** [Development](development.md) → [Architecture](architecture.md) → [Cost and quality](cost-and-quality.md)
- **Publishing results:** [Publishing](publishing.md) → [Repository layout](repository-layout.md)

## Conventions used in these docs

- Commands run from the repository root unless a section says otherwise.
- `<ROOT>` is the workspace root containing `Output/`, `Exposition/`, and
  `Questions/`. Deterministic scripts infer it or accept `--root`; OpenCode
  commands accept it as their second positional argument.
- `<SUBJECT>` is a folder name such as `ED`, `LA`, `QM`, `CM`, `SM`, or `MM`.
- `<STEM>` is a chapter stem such as `ED05` or `LA12`.
- `Output/` holds authored build artifacts; `Exposition/` holds published PDFs.
- Paths use POSIX conventions. On Windows, use WSL or run from the subproject directories.

The two subproject READMEs remain the exhaustive references for checker and
script details:

- [`note-completion-agent/README.md`](../note-completion-agent/README.md)
- [`note-cramsheet-agent/README.md`](../note-cramsheet-agent/README.md)
