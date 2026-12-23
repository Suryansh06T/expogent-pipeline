# Manifest

The manifest is the contract between the planner and the writer. It is a JSON
document that describes the chapter's sections, atomic items, gaps, figures,
dependencies, and links. The writer never sees the raw notes; it sees one
section's slice of this contract.

- **Schema:** [`note-completion-agent/schemas/manifest.schema.json`](../note-completion-agent/schemas/manifest.schema.json)
- **Validator:** `scripts/validate_manifest.py`
- **Normalizer:** `scripts/normalize_manifest.py`
- **Mechanical repair:** `scripts/repair_manifest.py`

## Top level

```json
{
  "chapter_title": "The Finite Square Well",
  "course": "Quantum Mechanics I",
  "subtitle": "Bound states and scattering states",
  "prerequisites": "Time-independent Schrödinger equation; piecewise-constant potentials.",
  "sections": []
}
```

| Field | Required | Type | Meaning |
| --- | --- | --- | --- |
| `chapter_title` | yes | string | Chapter title used by the writer and title page |
| `course` | no | string | Course name on the PDF title page; empty omits it |
| `subtitle` | no | string | One-line subtitle; empty omits it |
| `prerequisites` | no | string | Chapter-level prerequisites box before the first section; empty omits it |
| `sections` | yes | array | Ordered chapter sections |

## Section

```json
{
  "id": "bound-states",
  "title": "Bound States",
  "summary": "Quantization from boundary conditions.",
  "intro": "Optional 1-3 sentence through-line.",
  "looking_ahead": "Optional forward-looking note.",
  "items": []
}
```

| Field | Required | Meaning |
| --- | --- | --- |
| `id` | yes | Stable lowercase-hyphen slug, unique across the manifest |
| `title` | yes | Section heading |
| `summary` | yes | One-line summary used in the writer's cross-section index |
| `intro` | no | Short unboxed opening paragraph under the heading |
| `looking_ahead` | no | Forward-looking box at the end of the section |
| `items` | yes | Ordered atomic items |

Section ids become part of the section filename (`<NN>-<id>.md`) and help the
orchestrator attribute repair errors.

## Item

An item is one atomic idea: one definition, one theorem/lemma, one proof, one
worked example, one exercise/solution pair, or one remark. Do not bundle two
definitions into one item.

```json
{
  "id": "finite-well-definition",
  "type": "definition",
  "source_reference": "item 4",
  "proves": "",
  "resolved_links": [],
  "requires": [],
  "gaps": [
    {
      "id": "well-conventions",
      "fill_instruction": "State the sign convention for V0 and the origin."
    }
  ],
  "figures": [
    {
      "id": "finite-well",
      "engine": "tikz",
      "description": "A finite square well of width a and depth V0, with the first two bound-state wavefunctions overlaid; label the walls and the energy axis.",
      "reason": "Shows why the spectrum is discrete and how the wavefunction penetrates the walls."
    }
  ]
}
```

| Field | Required | Meaning |
| --- | --- | --- |
| `id` | yes | Stable slug; becomes the Obsidian `^block-id` |
| `type` | yes | `axiom`, `definition`, `theorem`, `lemma`, `proof`, `example`, `counterexample`, `exercise`, `solution`, `remark` |
| `source_reference` | yes | The raw-notes fragment/item this corresponds to |
| `proves` | for `proof` | Id of the earlier theorem/lemma proved; must be empty for other types |
| `resolved_links` | no | Source backreferences resolved to target ids |
| `requires` | no | Logical dependencies that must be established earlier |
| `resolution_notes` | no | How an ambiguous backreference was resolved |
| `gaps` | no | Small missing pieces to supply from domain knowledge |
| `figures` | no | Figures that materially clarify the item |
| `illegible_marks` | no | Source marks that could not be read (used by the writer) |

### `resolved_links`

A resolved source backreference:

```json
{
  "target_id": "normalization-condition",
  "scope": "internal",
  "target_chapter": "",
  "context": "The 'item 3' reference in the source."
}
```

- `internal` links stay in the same chapter and become `[[#^id|...]]`.
- `external` links need `target_chapter` and become
  `[[chapter#^id|...]]`.
- The target must exist in the manifest or a known prior chapter.

### `requires`

A logical dependency used by the item's own prose:

```json
{
  "target_id": "schrodinger-equation",
  "target_chapter": "QM04",
  "use": "Substitute the piecewise potential into the time-independent equation."
}
```

`requires` is stricter than `resolved_links`: the target must be established
strictly earlier in the chapter (or in a prior chapter). The writer must cite it
with a wikilink at the point of use. `verify_output.py` treats a missing
citation as a hard error and attributes it to the owning section.

### `gaps`

A gap is a *small* missing piece of the item's own single notion — one
definition clause, one proof step, or one justification. It is not a place to
put a second definition, theorem, example, or remark; those need their own item.

```json
{ "id": "well-conventions", "fill_instruction": "State the sign convention for V0 and the origin." }
```

- The gap id gets its own `^<gap-id>` anchor inside the owning item's callout.
- `verify_output.py` checks that every manifest gap has a non-empty anchor.
- A statement item should carry at most one gap; proof gaps belong on the
  sibling `proof` item.

## Figures

See [Figures](figures.md) for the full contract, engines, templates, and
resolution ladder. The short version:

```json
{
  "id": "finite-well",
  "engine": "tikz",
  "description": "...",
  "reason": "...",
  "template": "potential_curve",
  "params": { "...": "template-specific" }
}
```

`id`, `engine`, and `description` are required. `template` + `params` are
optional and route the figure to a deterministic archetype. The figure id is
unique across the manifest and becomes the snippet filename.

## Validation

```bash
python3 scripts/validate_manifest.py path/to/manifest.json
```

The validator is dependency-free and checks:

- JSON shape against the schema subset;
- required fields and allowed enum values;
- unique section/item/gap/figure ids;
- `proves` targets existing earlier theorem/lemma items;
- internal link targets existing items;
- external links carrying `target_chapter`;
- `requires` targets established earlier;
- no null where an optional field has a default.

It prints a short summary on success and the offending JSON path on failure.

## Normalization

```bash
python3 scripts/normalize_manifest.py path/to/manifest.json
```

Normalization canonicalizes legacy or rough shape without changing meaning:

- migrates the legacy item `diagrams` field (`kind`/`description`/`page`) to
  the current `figures` shape (`engine`/`description`/`page`);
- drops an empty legacy `diagrams` field;
- renames colliding or duplicate gap/figure ids to unique `<base>-gap` /
  `<base>-fig` variants;
- if the file is wrapped in a leaked `<think>` block, markdown fence, or prose,
  extracts the outermost balanced JSON object as a recovery step;
- preserves section/item ids and all prose, and does not materialize absent
  optional arrays (`requires`, `resolved_links`).

It is idempotent and must not rewrite a file when the normalized JSON is
semantically identical. Historical `prev/` snapshots are not migrated.

## Mechanical repair

```bash
python3 scripts/repair_manifest.py path/to/manifest.json
```

`repair_manifest.py` handles only mechanical structural defects: duplicate or
colliding section/item ids, misplaced `proves` links, and invalid or forward
`requires`/`resolved_links` edges that have a safe deterministic target. It
never materializes absent `requires`/`resolved_links`, changes prose, or invents
content. Use it only for these mechanical defects; if a manifest needs semantic
repair, regenerate or edit it deliberately, then re-validate.

## Section and output checks

After writing:

```bash
python3 scripts/check_section.py <manifest> <section-id> <section.md> --json
python3 scripts/verify_output.py <manifest> <chapter.md>
```

`check_section.py` validates one section before assembly:

- exact `## <title>` heading;
- every item has a unique `^<item-id>` anchor;
- every gap has a `^<gap-id>` anchor;
- every declared figure has a marked fenced LaTeX block;
- no placeholders, ingest-leak tokens, or meta-commentary.

Warnings are advisory and do not change the exit status. `--json` emits
`{section, ok, errors, warnings}` so the orchestrator can repair only the named
blocks.

`verify_output.py` is the final chapter gate:

- gap coverage inside the owning callout;
- internal link resolution and unique block ids;
- `requires` citation at the point of use;
- no meta-commentary or raw-ingest tokens.

## Common failure modes

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `unknown field` / schema error | Planner emitted a field outside the schema | Correct the manifest or re-plan; do not add fields to the validator casually |
| Duplicate id | Two items or figures share a slug | Make ids content-specific; run `repair_manifest.py` only for mechanical collisions |
| `proves` target missing | Proof points forward or at a non-theorem | Move the proof after its theorem/lemma or fix the id |
| Dangling internal link | Target item was removed/renamed | Fix the link or restore the item |
| Missing gap anchor | Writer dropped a planned gap | Repair the named item; re-run `verify_output.py` |
| Uncited `requires` | Writer used a dependency without a wikilink | Repair the named item; the error identifies the section |
| Meta-commentary | Writer described the source's flaws | Rewrite only that block; the checker names it |

See [Chapter pipeline](chapter-pipeline.md) for where these checks run and
[Troubleshooting](troubleshooting.md) for recovery.
