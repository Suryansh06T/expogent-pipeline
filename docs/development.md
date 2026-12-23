# Development

This page is for changing the pipeline itself: adding a figure archetype, a
manifest field, an agent, or a deterministic checker, and verifying that the
change does not damage quality or cost.

## Setup

Prerequisites:

- Python 3.11+
- `opencode` on `PATH`
- `pandoc`
- `latexmk` and `pdflatex`
- `pdftoppm` (poppler-utils)
- optional: ImageMagick (`magick`/`convert`) for the ingest normalization tests
- optional: `rclone` for publishing

Install the development tooling:

```bash
python3 -m pip install -r requirements-dev.txt
```

Create a provider key for manual runs:

```bash
cd note-completion-agent
cp .env.example .env
$EDITOR .env
```

## Quality gate

```bash
make check
```

This runs:

| Target | Command | What it proves |
| --- | --- | --- |
| `make lint` | `ruff check .` | Python style and obvious errors |
| `make compile` | `python -m compileall ...` | Every script parses |
| `make test` | `note-completion-agent/scripts/selftest.py` | Deterministic pipeline behavior |
| `make manifests` | `tools/migrate_manifests.py Output Vam/Output --json` | Every live manifest validates after normalization (skipped when `Output/` is absent) |

The self-test suite currently runs 69 checks. It covers path derivation,
manifest validation/normalization/repair, section and output checkers, figure
routing and templates, the figure library, prior digests, resume probes, page
preprocessing, and the cramsheet/practice assemblers. Tests that need TeX,
`pdftoppm`, or ImageMagick skip automatically when the binary is absent; CI
runs the non-TeX subset.

Run the suite directly for a readable per-check report:

```bash
cd note-completion-agent
python3 scripts/selftest.py
```

CI (`.github/workflows/ci.yml`) runs lint, byte-compilation, self-tests,
manifest validation when `Output/` trees are present, and the cramsheet
golden/negative fixtures on every push and pull request to `main`.

## Adding a figure template

1. Read an existing module in `note-completion-agent/scripts/figure_templates/`
   (for example `potential_curve.py` or `periodic_table.py`).
2. Create `<name>.py` with:
   - `NAME` — the registry key;
   - `SUMMARY` — one line for the planner catalog;
   - `ENGINES` — supported engines, first is default;
   - `REQUIRED` — required parameter names;
   - `DEFAULTS` — optional parameter defaults;
   - `render(params, engine)` — returns a complete LaTeX snippet.
3. Add the module name to `_MODULES` in `figure_templates/__init__.py`.
4. Add regression coverage in `selftest.py`:
   - valid params render;
   - missing required params fail;
   - the snippet compiles when TeX is available;
   - the orchestrator catalog lists the template.
5. Run `make check` and, if TeX is available, inspect the rendered figure with
   `check_figure.py --render`.

Do not add a render/repair loop to a template. Templates are authored once and
parameterized; per-run iteration belongs to the free-form figure agent.

## Adding a manifest field

Touch all of these together:

1. `note-completion-agent/schemas/manifest.schema.json` — shape, type, default,
   description.
2. `scripts/validate_manifest.py` — any cross-field or referential rule the
   schema subset cannot express.
3. `prompts/planner.txt` — instruct the planner when and how to emit it.
4. `prompts/writer.txt` and/or `scripts/section_prompt.py` — how the writer
   consumes it.
5. `scripts/normalize_manifest.py` — defaulting/legacy behavior if applicable.
6. `scripts/verify_output.py` or `check_section.py` — a deterministic check if
   the field has an output obligation.
7. `samples/` — a positive fixture and, if there is a failure mode, a negative
   fixture.
8. `scripts/selftest.py` — regression coverage.
9. `docs/manifest.md` — the field reference.

A field that is not consumed by the writer or checked by a script is probably
noise; do not add it speculatively.

## Adding an agent

1. Add the agent block to the relevant `opencode.json`:
   - `mode`: `primary` or `subagent`;
   - `model` and optional `variant`;
   - `prompt`: `{file:./prompts/<name>.txt}`;
   - `permission`: narrow `bash`/`task` allow-lists;
   - `hidden: true` for subagents.
2. Add `prompts/<name>.txt` with a bounded job, explicit inputs/outputs, and a
   one-line final response.
3. Allow the agent in the primary's `task` permission block.
4. Add or update a command in `.opencode/commands/` if it is user-invoked.
5. Update the agent table in [Architecture](architecture.md) and the relevant
   pipeline guide.
6. Add a regression test if the agent has deterministic behavior; otherwise
   document the manual verification you performed.

Agents should not receive broad shell access. Add the specific script they
need.

## Changing prompts safely

Prompts are part of the contract, not prose. When editing:

- preserve the hard-error/warning split;
- keep repairs surgical and name the exact block/item/figure;
- keep the orchestrator context small; do not inline the whole manifest or
  chapter into a prompt;
- never let a subagent's self-report replace a deterministic checker;
- do not add a model call where a script can answer the question;
- re-read the context-discipline and failure sections in
  [Architecture](architecture.md).

If a prompt change affects cost, measure it with the A/B harness before
committing.

## Changing a checker

Checkers are the quality gate. A new check should be:

- deterministic (no model, no network);
- fast enough to run on every chapter and in CI;
- explicit about whether a failure is a hard error or a warning;
- attributed to the owning section/item where possible, so repair is surgical;
- covered by a positive and (where relevant) a negative fixture.

`check_section.py --json` and `verify_output.py` are the models to follow.

## A/B and cost work

The cost/quality harness lives in `tools/`:

```bash
# Stage a chapter in an isolated scratch root, then run it
python3 tools/scratch_run.py ED05 --label baseline
python3 tools/scratch_run.py ED05 --label baseline --run --timeout 3600

# Compare two runs: validators + page delta are hard gates; skeleton differences
# are reported. Omit --soft for an exact structural match.
python3 tools/compare_chapters.py --soft --stem ED05 \
  --a /tmp/opencode/ab/ED05-baseline \
  --b /tmp/opencode/ab/ED05-t1-writer

# Report per-agent cost for a run
python3 tools/cost_report.py --match ED05
python3 tools/cost_report.py --match ED05 --json
```

`scratch_run.py` copies the input, continuity inputs, and a pristine figure
library into a throwaway root; the real `Output/` and `Exposition/` are never
touched. `compare_chapters.py` always checks the deterministic validators; in
strict mode it also requires identical section order, anchors, figure ids, and
link sets. `--soft` reports skeleton differences without failing, which is
appropriate when model sampling can legitimately change the plan. Prose is
always allowed to differ.

See [Cost and quality](cost-and-quality.md) for the full methodology and the
current cost levers.

## Debugging

Useful deterministic probes:

```bash
cd note-completion-agent
python3 scripts/note_paths.py ../Notes/LA/LA02.pdf --json
python3 scripts/resume_probe.py ../Notes/LA/LA02.pdf --json
python3 scripts/validate_manifest.py ../Output/LA/LA02/LA02.manifest.json
python3 scripts/check_section.py \
  ../Output/LA/LA02/LA02.manifest.json intro \
  ../Output/LA/LA02/sections/01-intro.md --json
python3 scripts/verify_output.py \
  ../Output/LA/LA02/LA02.manifest.json \
  ../Output/LA/LA02/LA02.completed.md
python3 scripts/figure_audit.py ../Output/LA/LA02 --json
```

For a compile failure, inspect:

- `Output/<SUBJECT>/<STEM>/.build/` and `<STEM>.log`;
- `Output/<SUBJECT>/<STEM>/<STEM>.tex`;
- `Output/<SUBJECT>/<STEM>/<STEM>.manifest.json`;
- the last batch log under `Output/.build-logs/`.

Do not delete artifacts before inspecting them; they are what makes the run
resumable.

## Code style

- Python 3.11+, standard library preferred.
- Ruff defaults, 88-column target configured in `pyproject.toml`.
- Deterministic scripts print machine-readable `KEY=value` lines or JSON.
- Shell scripts use `set -euo pipefail`, quote paths, and validate arguments.
- Keep new scripts dependency-free unless there is a strong reason.
- Prefer small, composable scripts over one large orchestrator script.

## Commit and PR checklist

- [ ] `make check` passes.
- [ ] New behavior is documented in `docs/` or a subproject README.
- [ ] Tests cover the change (or the reason they cannot is explained).
- [ ] No secrets, `.env`, generated caches, or build debris.
- [ ] Commit message is scoped and imperative.
- [ ] For cost/quality changes, include the before/after measurement.

See [CONTRIBUTING.md](../CONTRIBUTING.md) for the workflow.
