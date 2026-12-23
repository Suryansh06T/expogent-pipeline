# Configuration

The pipelines are configured at three levels: environment variables, OpenCode
project config, and command-line arguments. Defaults are intentionally
conservative; change them only with a measured reason.

## Environment variables

| Variable | Default | Used by | Purpose |
| --- | --- | --- | --- |
| `DEEPSEEK_API_KEY` | none | both projects | Provider credential referenced by `opencode.json` as `{env:DEEPSEEK_API_KEY}` |
| `EXPOGENT_PREPROCESS` | unset/off | chapter ingest | Set to `1`, `on`, or `true` to enable scanned-page contrast/normalization |
| `EXPOGENT_RENDER_CACHE` | `${XDG_CACHE_HOME:-$HOME/.cache}/expogent/render` | `render_pdf.sh` | Content-hash cache for rendered PDF pages |
| `EXPOSITIONS_REMOTE` | `att@drive:Expositions` | `tools/publish_expositions.sh` | rclone destination for the main `Exposition/` tree |
| `VAM_EXPOSITIONS_REMOTE` | `att@drive:VamExpositions` | `tools/publish_expositions.sh` | rclone destination for `Vam/Exposition/` |
| `XDG_CACHE_HOME` | `$HOME/.cache` | `render_pdf.sh` | Base for the default render cache |
| `XDG_DATA_HOME` | `$HOME/.local/share` | cost queries | Base for the OpenCode SQLite session store |

### API key setup

Each OpenCode project has its own `.env.example`. Create the ignored `.env`
beside the project's `opencode.json`:

```bash
cd note-completion-agent
cp .env.example .env
$EDITOR .env          # DEEPSEEK_API_KEY=...

cd ../note-cramsheet-agent
cp .env.example .env
$EDITOR .env
```

`opencode.json` never contains the literal key:

```json
"options": {
  "baseURL": "https://api.deepseek.com",
  "apiKey": "{env:DEEPSEEK_API_KEY}"
}
```

The root `.env` is not used; run from the subproject or set the variable in the
environment. Never commit `.env`, keys, or provider tokens.

## OpenCode project config

Each subproject has an `opencode.json` that defines:

- the DeepSeek provider (`@ai-sdk/openai-compatible`, base URL
  `https://api.deepseek.com`);
- the models (`deepseek-v4-pro`, `deepseek-flash`);
- per-agent model, reasoning variant, prompt, and permissions;
- the default agent;
- disabled MCP servers.

In a full local workspace, the root `opencode.json`, `.opencode/`, `prompts/`,
`scripts/`, `schemas/`, and `samples/` can be convenience symlinks into
`note-completion-agent/`. They are not committed in this source-only
repository; create them locally if needed. For reliability, run commands from
the subproject directory rather than relying on the symlinks.

### Models and variants

Both projects default to `deepseek/deepseek-flash` for the primary and
subagents. `deepseek-flash` exposes reasoning variants `low`, `medium`, `high`,
and `max`.

Current assignments in `note-completion-agent/opencode.json`:

| Agent | Variant / option | Why |
| --- | --- | --- |
| `note-completion` | thinking disabled | Scheduling and deterministic checks; no deep reasoning needed |
| `note-planner` | `high` | The manifest is the highest-leverage artifact |
| `note-writer` | `low` | Bounded, well-specified section prose |
| `note-ingest` | `low` | Transcription is mechanical but multimodal |
| `note-figure` | thinking disabled | Figure design is iterative and compile-checked |
| `note-visual` | `low` | Layout inspection is bounded |
| `note-practice` | thinking disabled | Question generation is bounded by the chapter |
| `note-paper-scout` | `low` | Advisory style digest only |
| `note-pdf`, `note-practice-pdf` | default | Only run on a compile failure |

The cramsheet project uses the default for its primary and disables thinking for
`note-cram` and `note-cram-curator`; extraction and curation are bounded by the
fragments.

To change a variant, edit the agent block:

```json
"note-writer": {
  "variant": "low",
  ...
}
```

Validate expensive changes with the A/B harness in
[Cost and quality](cost-and-quality.md) before making them permanent.

### Permissions

The primary agents are schedulers. Their shell access is allow-listed to the
pipeline's own scripts and compiler commands; arbitrary `bash` is denied.

- `note-completion` may edit files, but the prompt limits edits to targeted
  repairs.
- `practice` and `cramsheet` have `edit: deny`; they delegate content work and
  run deterministic builders.
- Subagents have only the commands they need (`section_prompt.py`,
  `check_section.py`, `check_figure.py`, and so on).
- `webfetch`/`websearch` are denied for content subagents and allowed only for
  the chapter orchestrator's research needs.

When adding a script to a workflow, add a narrow permission entry rather than
opening `bash: "*"`.

### MCP servers

The GPD MCP servers are explicitly disabled in both projects. They are not part
of the pipeline and would add tool-definition overhead and distraction to every
agent turn. Re-enable only if you are actively using them.

## Paths and roots

`<ROOT>` is the folder containing `Output/`, `Exposition/`, and `Questions/`.
For the repository layout, `<ROOT>` is the repository root.

By default `note_paths.py` infers `<ROOT>` as three levels above the input:

```
<ROOT>/Notes/<SUBJECT>/<STEM>.pdf
  parent        = <ROOT>/Notes/<SUBJECT>
  parent.parent = <ROOT>/Notes
  parent.parent.parent = <ROOT>
```

Override it with `--root DIR` or the command's second argument. The pipeline
refuses to infer the filesystem root.

The batch runners and builders accept `--root`; when omitted they use the
current working directory, so run them from the workspace root or pass `--root`.

## Caches and libraries

| Path | Contents | Safe to delete? |
| --- | --- | --- |
| `Output/.figure-library/` | Content-addressed reusable figure snippets and `index.json` | Yes; it rebuilds as figures are promoted |
| `~/.cache/expogent/render/` | PDF page renders keyed by PDF hash + DPI + stem | Yes; it is a pure cache |
| `Output/<SUBJECT>/<STEM>/.build/` | Per-chapter scratch: ingest renders, compile files, temp images | Yes, after the chapter is complete |
| `Output/.build-logs/` | Batch-run stdout/stderr logs | Yes |
| `Output/<SUBJECT>/.build/papers/` | Temporary past-paper renders for the practice scout | Yes; the orchestrator cleans it |

The figure library is shared across chapters and subjects in a workspace. The
render cache is global per user. Neither is tracked by Git.

## Publishing configuration

`tools/publish_expositions.sh` uses rclone remotes named `att@drive` by default.
Override the destinations for a test:

```bash
EXPOSITIONS_REMOTE="att@drive:Expositions-Test" \
VAM_EXPOSITIONS_REMOTE="att@drive:VamExpositions-Test" \
tools/publish_expositions.sh
```

See [Publishing](publishing.md) for the rclone setup and timer example.

## Secrets and repository policy

The root and subproject `.gitignore` files exclude `.env`, `*.log`, build
directories, render caches, and generated manifest dumps. Before committing:

```bash
git status --short
git diff --cached
```

If a key is ever committed, rotate it first, then remove it from history. See
[SECURITY.md](../SECURITY.md).

## Configuration checklist

- [ ] `DEEPSEEK_API_KEY` is set in the subproject `.env` or environment.
- [ ] `pandoc`, `latexmk`/`pdflatex`, and `pdftoppm` are on `PATH`.
- [ ] The workspace `--root` is correct.
- [ ] The chosen model variant matches the task's cost/quality target.
- [ ] No MCP server or web tool is enabled accidentally.
- [ ] No secret or generated cache is staged for commit.
