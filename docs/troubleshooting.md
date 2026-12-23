# Troubleshooting

Start with the deterministic probes. They usually identify the failed stage
before you need to read a model transcript.

```bash
cd note-completion-agent
python3 scripts/resume_probe.py ../Notes/<SUBJECT>/<STEM>.pdf --json
python3 scripts/validate_manifest.py ../Output/<SUBJECT>/<STEM>/<STEM>.manifest.json
python3 scripts/verify_output.py \
  ../Output/<SUBJECT>/<STEM>/<STEM>.manifest.json \
  ../Output/<SUBJECT>/<STEM>/<STEM>.completed.md
```

For a batch run, read the newest log under `Output/.build-logs/`. For a compile
failure, read the log named in the error and the generated `.tex`.

## Quick triage

| Symptom | First check | Typical fix |
| --- | --- | --- |
| `opencode: command not found` | `command -v opencode` | Install OpenCode and put it on `PATH` |
| `DEEPSEEK_API_KEY` missing/401 | subproject `.env` | Copy `.env.example` to `.env`, set the key |
| No PDF after a run | Batch log + `resume_probe.py` | Re-run; resume skips completed stages |
| Planner returns an empty/truncated turn | Log; manifest validity | Re-run the chapter; the batch runner retries |
| Manifest fails validation | `validate_manifest.py` | Fix the named path or re-plan |
| Section check fails | `check_section.py --json` | Repair only the named item/block |
| Figure compile fails | `check_figure.py --id <id>` | Fix the snippet or fall back to a simpler engine |
| PDF compile fails | `.log` + `.tex` | Fix the named LaTeX error; `note-pdf` gets one repair pass |
| Visual defect | Rendered pages | Apply the named layout repair, recompile |
| Cramsheet/practice chapter skipped | Fragment checker | Fix the fragment or accept best-effort |
| Publish does nothing | `rclone listremotes` | Configure/start the `att@drive` remote |

## Environment and configuration

### `opencode` starts in the wrong project

Run from the subproject directory:

```bash
cd note-completion-agent     # or note-cramsheet-agent
opencode
```

The root symlinks are a convenience for deterministic scripts, not a substitute
for the subproject working directory.

### API key not found

The config references `{env:DEEPSEEK_API_KEY}`. Check:

```bash
cd note-completion-agent
test -f .env && grep -c '^DEEPSEEK_API_KEY=.' .env
```

If the file exists but the key is empty, fill it. Do not paste the key into
`opencode.json`.

### Permission denied for a script

The primary/subagent `bash` permissions are allow-lists. If a legitimate new
script is denied, add a narrow entry in the agent's `permission.bash` block and
document why. Do not open `bash: "*"`.

### MCP tools appear in the session

The GPD MCP servers should be disabled in both `opencode.json` files. Check that
the project you launched is the one you edited.

### Root inference is wrong

`note_paths.py` defaults to three levels above the input. If the input is not in
`<ROOT>/Notes/<SUBJECT>/`, pass `--root`:

```bash
python3 scripts/note_paths.py /path/to/notes/LA02.pdf --root /path/to/workspace --json
```

The pipeline refuses to infer the filesystem root; this is intentional.

## Chapter pipeline

### PDF input produces an empty or tiny transcript

- Confirm `pdftoppm` is installed and the PDF is readable.
- Run the render manually:

  ```bash
  bash scripts/render_pdf.sh ../Notes/<SUBJECT>/<STEM>.pdf /tmp/render-test 300
  ```

  The first stdout line must be `pages=N`; the rest are page images in reading
  order.
- If the pages are low-contrast scans, try `EXPOGENT_PREPROCESS=1` (requires
  ImageMagick). Inspect a page before and after; aggressive normalization can
  erase faint pencil.
- If handwriting is genuinely illegible, the ingest stage should mark it rather
  than invent text. Check the transcript for `[illegible]`; the planner/writer
  may need a gap.

### Planner returns an empty turn or a truncated manifest

The batch runner treats "no PDF" as a failed attempt and retries up to
`--attempts`. For a manual run, re-invoke the planner. If it repeats, check:

- the source is present and non-empty;
- the prior digest path exists and is readable;
- the model/provider is responding;
- the manifest path is writable.

A truncated JSON reply is detected by `parse_planner_output.py`; do not try to
salvage it by hand unless you have inspected the schema.

### Manifest validation fails

```bash
python3 scripts/validate_manifest.py ../Output/<SUBJECT>/<STEM>/<STEM>.manifest.json
```

The error names the JSON path. Common causes:

- a duplicate item/figure/gap id;
- a `proves` target that is not an earlier theorem/lemma;
- an internal link to a removed item;
- an external link without `target_chapter`;
- a `requires` target that is not established earlier;
- an unknown field or a null where a default is expected.

Run `normalize_manifest.py` first for legacy shape. Use `repair_manifest.py`
only for mechanical id/link defects. If the plan is semantically wrong,
re-plan rather than patching prose into the manifest.

### Section check fails

```bash
python3 scripts/check_section.py \
  ../Output/<SUBJECT>/<STEM>/<STEM>.manifest.json <section-id> \
  ../Output/<SUBJECT>/<STEM>/sections/<NN>-<section-id>.md --json
```

The JSON names `errors` and `warnings`. Hard errors usually mean:

- the section does not open with the exact `## <title>` heading;
- an item/gap anchor is missing;
- a declared figure is missing its marked LaTeX block;
- a placeholder, ingest-leak token, or meta-commentary survived.

Warnings are advisory and do not change the exit status. Repair only the named
item/block, then re-run. Do not rewrite the whole section to fix one anchor.

### Figure fails to compile

```bash
python3 scripts/check_figure.py ../Output/<SUBJECT>/<STEM>/<STEM>.figures \
  --id <figure-id> --render
```

- Read the `pdflatex` error in the snippet's compile log.
- Check that the engine matches the content (`tikz-cd` for commutative
  diagrams, `pgfplots` for functions, `quantikz` for circuits).
- For `python` figures, run `build_figure.py` first; a missing `figstyle` import
  or a non-Agg backend will fail the build.
- If a template was used, verify the params satisfy `REQUIRED`; re-render with
  `render_template.py`.
- As a last resort, simplify the figure or switch engines; do not add an
  unbounded render/repair loop.

### PDF compile fails

The generated `.tex`, the compiler log, and the build scratch are the source of
truth.

```bash
cd note-completion-agent
bash scripts/compile_pdf.sh ../Output/<SUBJECT>/<STEM>/<STEM>.completed.md
```

Common causes:

| Log message | Cause | Fix |
| --- | --- | --- |
| `File ... not found` | Missing package/font or figure file | Install the TeX package or fix the path |
| `Undefined control sequence` | Unsupported macro in a callout/figure | Fix the block or add the package to the preamble |
| `Runaway argument` | Unbalanced braces/environment | Find the named block and balance it |
| `Too many unprocessed floats` | Too many figures in one section | Split the section or reduce figures |
| `TeX capacity exceeded` | Runaway recursion/definition | Remove the offending construct |
| `Emergency stop` | Fatal error earlier in the log | Fix the first error, not the last |

`note-pdf` gets one bounded repair pass on a compile failure. If it still fails,
fix the named block manually and recompile.

### Visual QA reports a defect

`note-visual` names the page and defect (overflow, collision, unreadable figure,
bad page break). Apply the smallest fix:

- shorten or split the paragraph;
- reduce a figure's width or move it;
- avoid forced page breaks; they usually move the whitespace rather than remove it;
- fix the figure labels rather than deleting the figure.

Then recompile and re-render. Visual QA is one pass with at most one minimal
patch and recompile, not an unbounded repair loop.

### Continuity link is dangling

`verify_output.py` reports a missing external target. Check:

- the prior chapter's completed markdown exists;
- the `target_chapter` matches the prior stem;
- the target id exists in the prior chapter;
- the prior chapter was not regenerated with different ids.

If the predecessor is incomplete, the run should have warned and proceeded
without continuity. Rebuild the predecessor first if the link is important.

## Cramsheet and practice

### A chapter is skipped

Both derived pipelines are best-effort by default. Inspect the fragment:

```bash
cd note-cramsheet-agent
python3 scripts/check_cramsheet.py <fragment.cram.tex>

cd ../note-completion-agent
python3 scripts/check_practice.py <fragment.practice.tex>
```

Fix the named error or accept the skip. Pass `--strict` to the builder when a partial
document is unacceptable.

### No completed chapters found

The derived pipelines read `Output/<SUBJECT>/<stem>/<stem>.completed.md`. Build
at least one chapter first, and check the workspace root argument (the second
command argument, or `--root` for direct builder calls).

### Cramsheet is too dense/sparse

Extraction is the main lever. Regenerate with `force`, adjust `--importance`,
or use a revision sheet with `--only`/`--front`/`--extra`. Do not solve a content
selection problem by shrinking the template font.

### Practice set compile fails

Inspect `Output/<SUBJECT>/<SUBJECT>-practice.log` and the named fragment. Run
the builder with `--no-compile` to inspect the assembled `.tex`, then
`check_practice.py` on the fragment. `note-practice-pdf` gets one repair pass;
after that, fix the fragment manually.

## Publishing

### Drive sync does nothing

```bash
rclone listremotes
rclone lsd att@drive:
```

The default destinations are `att@drive:Expositions` and
`att@drive:VamExpositions`. Override them for testing:

```bash
EXPOSITIONS_REMOTE="att@drive:Expositions-Test" \
VAM_EXPOSITIONS_REMOTE="att@drive:VamExpositions-Test" \
tools/publish_expositions.sh
```

Check `Output/.publish.log` and remove a stale lock only if no publisher is
running.

### GitHub push asks for a passphrase

The SSH key is passphrase-protected. Start an agent and add the key:

```bash
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/id_ed25519
git push origin main
```

Stop the agent when done if the key should not remain loaded.

## Collecting diagnostics

When a failure is not obvious, collect:

```bash
git status --short
git log --oneline -5
python3 --version
opencode --version
pandoc --version | head -1
latexmk -v | head -2
pdftoppm -v 2>&1 | head -1

cd note-completion-agent
python3 scripts/resume_probe.py ../Notes/<SUBJECT>/<STEM>.pdf --json
python3 scripts/validate_manifest.py ../Output/<SUBJECT>/<STEM>/<STEM>.manifest.json
```

Include the failing command, the exact error, the relevant log excerpt, and
whether the failure is reproducible. Do not include API keys or full source
PDFs in a public report.

## Further help

- [Chapter pipeline](chapter-pipeline.md)
- [Cramsheet pipeline](cramsheet-pipeline.md)
- [Practice pipeline](practice-pipeline.md)
- [Figures](figures.md)
- [Manifest](manifest.md)
- [Configuration](configuration.md)
