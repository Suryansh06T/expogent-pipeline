# Figures

Figures are the most expensive content unit in the chapter pipeline: a
free-form figure can require a model call, a LaTeX compile, a render, and a
vision inspection. The figure system therefore resolves every planned figure
through a cheap-first ladder before asking the model to design anything.

## Figure contract

Each figure is declared inside a manifest item:

```json
{
  "id": "potential-well",
  "engine": "tikz",
  "description": "A finite square well of width a and depth V0, with the first two bound-state wavefunctions overlaid; label the walls and the energy axis.",
  "reason": "Shows why the spectrum is discrete and how the wavefunction penetrates the walls.",
  "template": "potential_curve",
  "params": { "...": "template-specific" }
}
```

| Field | Required | Meaning |
| --- | --- | --- |
| `id` | yes | Stable, unique slug; becomes the snippet filename and the chapter's figure reference |
| `engine` | yes | `tikz`, `tikz-cd`, `pgfplots`, `quantikz`, or `python` |
| `description` | yes | Constructive spec: what the figure must convey, labels, relationships, layout |
| `reason` | no | One-line pedagogical justification |
| `template` | no | Registered archetype name; renders deterministically from `params` |
| `params` | no | Template parameters; validated against the template's required keys |

A template with missing required parameters is rejected. A free-form figure
without a template is designed by `note-figure` from the description.

## Engines

| Engine | Best for | Output |
| --- | --- | --- |
| `tikz` | Schematics, geometry, fields, apparatus, energy diagrams | Pure LaTeX |
| `tikz-cd` | Commutative diagrams, category-theory diagrams | Pure LaTeX |
| `pgfplots` | Function plots, data plots, dispersion curves | Pure LaTeX |
| `quantikz` | Quantum circuits | Pure LaTeX |
| `python` | Matplotlib/networkx plots or layouts that are awkward in TikZ | PGF (preferred) or PDF/PNG fallback via `build_figure.py` |

The LaTeX engines are compiled with the shared `tex/figstyle.tex` so all
figures share fonts, line weights, and colors. A Python figure is normalized to
a `.tex` snippet, so the rest of the pipeline treats it like any other figure.

## Resolution ladder

`figure_resolve.py` processes figures in deterministic priority order:

1. **Library (exact).** The library has an asset for the same
   `(engine, normalized description, figstyle version)` key. Copy it in.
2. **Template.** The figure names a registered template with valid params, or
   the router infers a template whose required params are present, or a small
   auto-safe whitelist can render a faithful generic schematic.
3. **Fuzzy library.** A near-duplicate library asset exists. Reuse it only when
   the token Jaccard similarity is at least `0.82` **and** the description has
   at least 6 tokens. This threshold is deliberately high: a wrong reused
   figure is worse than a paid call.
4. **Free-form.** Nothing above applies. `note-figure` designs and compiles the
   figure with a model + vision loop.

Only tier 4 costs a model call. `figure_resolve.py` materializes tiers 1–3 as
`<figures_dir>/<id>.tex` and reports the remaining free-form ids so the
orchestrator can invoke `note-figure` on just those.

The classifier lives in `figure_audit.py` and is imported by
`figure_router.py`, so the audit's coverage estimate and the resolver's routing
cannot drift.

## Templates

Templates are fixed, compile-checked LaTeX shapes parameterized by the planner.
They are the cheapest non-library tier: no model, no vision loop, no render
repair at build time. There are roughly fifty registered archetypes covering
areas such as:

- linear algebra: basis images, block matrices, linear maps, subspace Venn
  diagrams, coset partitions, plane arrangements;
- quantum mechanics: energy ladders, potential curves, wavefronts, Stern–Gerlach,
  spin precession, time evolution, degenerate subspaces;
- thermodynamics/stat mech: reservoirs, mixing chambers, control volumes,
  phase portraits, particle exchange;
- electromagnetism/optics: coordinate axes, Gaussian curves, interface fields,
  boundary regions, sphere/cylinder geometry;
- chemistry: periodic table, Lewis structures, MO diagrams, reaction schemes,
  functional groups, Fischer/Newman projections, resonance structures,
  mechanism steps;
- general schematics: flowcharts, composition rows, measurement schematics,
  spacetime light cones, Brillouin zones.

Browse the live catalog:

```bash
cd note-completion-agent
python3 scripts/render_template.py --catalog
python3 scripts/render_template.py --catalog --json
```

Render one template to inspect it:

```bash
python3 scripts/render_template.py periodic_table params.json --out /tmp/periodic.tex
python3 scripts/check_figure.py /tmp --id periodic
```

The registry is `scripts/figure_templates/__init__.py`. Each module exposes
`NAME`, `SUMMARY`, `ENGINES`, `REQUIRED`, `DEFAULTS`, and `render(params,
engine)`.

### Conservative auto-routing

The router only infers a template when the parameters are already inferable.
The auto-safe path is intentionally narrow: for example, a periodic-table
schematic is routed only for explicit highlight/shading prose without trend,
plot, arrow, value, radius, electronegativity, ionization, or graph requests.
If the prose is ambiguous, the figure stays free-form. This avoids silently
rendering the wrong archetype.

## Library

The library lives at `Output/.figure-library/` and is ignored by Git. Each
entry is stored under a reuse key that folds in the engine, the figstyle
version, and the normalized description signature. A style change invalidates
entries rather than serving a stale look.

```bash
cd note-completion-agent

# Create/initialize
python3 scripts/figure_library.py init ../Output/.figure-library

# Inspect and verify
python3 scripts/figure_library.py list ../Output/.figure-library --json
python3 scripts/figure_library.py verify ../Output/.figure-library

# Look up a manifest's reusable figures
python3 scripts/figure_library.py lookup \
  ../Output/.figure-library \
  ../Output/LA/LA02/LA02.manifest.json

# Promote free-form figures after a successful chapter run
python3 scripts/figure_library.py promote \
  ../Output/.figure-library \
  ../Output/LA/LA02/LA02.figures \
  ../Output/LA/LA02/LA02.manifest.json
```

`promote` copies only files that already exist, so it cannot invent a figure.
By default it caches only free-form figures (`--source freeform`), because
template figures are parameterized and must re-render per instantiation.
`verify` reports missing assets and entries built against a different figstyle
version.

## Audit

`figure_audit.py` is read-only and dependency-free. It walks a corpus of
manifests and reports:

- manifest/figure counts, engines, figures per manifest;
- the estimated `note-figure` call count;
- exact and near-duplicate reuse clusters;
- archetype coverage and the unclassified remainder.

```bash
cd note-completion-agent
python3 scripts/figure_audit.py ../Output --top 20
python3 scripts/figure_audit.py ../Output --json
```

Use it to size a library/template investment before implementing it. It makes
no model or network calls.

## Checking a figure

```bash
cd note-completion-agent
python3 scripts/check_figure.py ../Output/LA/LA02/LA02.figures
python3 scripts/check_figure.py ../Output/LA/LA02/LA02.figures --render
python3 scripts/check_figure.py ../Output/LA/LA02/LA02.figures \
  --id potential-well --render
```

`check_figure.py` wraps each snippet in a standalone document with the shared
figure style, compiles with `pdflatex`, and optionally renders to PNG for
inspection. `--against PAGE.png` builds a labeled side-by-side QA image when
Pillow is available.

For Python-engine figures:

```bash
python3 scripts/build_figure.py ../Output/LA/LA02/LA02.figures --id my-plot
python3 scripts/check_figure.py ../Output/LA/LA02/LA02.figures --id my-plot --render
```

## Adding a template

1. Create `scripts/figure_templates/<name>.py` following an existing module.
2. Define `NAME`, `SUMMARY`, `ENGINES`, `REQUIRED`, `DEFAULTS`, and `render`.
3. Add the module name to `_MODULES` in `figure_templates/__init__.py`.
4. Add the template to the planner's catalog expectations (the catalog is
   injected live; `selftest.py` checks that the orchestrator lists every
   template).
5. Add a regression case in `selftest.py`: valid params render, missing params
   fail, and the output compiles when TeX is available.
6. Run `make check`.

## Cost guidance

- Prefer a template when the figure is a standard archetype.
- Promote genuinely reusable free-form figures after a successful run.
- Raise the fuzzy threshold only with evidence; lower it only if you can accept
  the risk of a wrong figure.
- Do not add a render/repair loop to a template path. Templates should be
  compile-checked once and parameterized, not iterated per run.

See [Cost and quality](cost-and-quality.md) for the A/B methodology and
[Development](development.md) for the test workflow.
