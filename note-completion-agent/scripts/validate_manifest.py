#!/usr/bin/env python3
"""Validate a note-completion manifest against schemas/manifest.schema.json.

Standalone and dependency-free: a small recursive validator over the subset
of JSON Schema the manifest uses (type, required, properties,
additionalProperties, items, enum, pattern, minLength, $defs/$ref, default).
No LLM calls, no network.

Usage:
    python3 scripts/validate_manifest.py <manifest.json>

Exits 0 on success (printing a short summary) and 1 on any violation,
printing the offending JSON path and a clear message. Absent optional
arrays/objects are normalized to their schema "default" before validation,
so a null left by a model is caught while a merely-missing optional passes.

Beyond shape, this also checks referential integrity: section/item/gap/figure
ids must be unique across the manifest, every internal `resolved_links` target
must name an existing item, and every external link must carry a
`target_chapter`. Those failures are cheap to detect here and would otherwise
surface only late in scripts/verify_output.py.
"""

import argparse
import copy
import json
import re
import sys
from pathlib import Path

TYPES = {"string", "array", "object", "integer", "number", "boolean"}

# A gap on a statement item that asks for a proof/derivation means the planner
# failed to split the proof into its own item -- the content then gets inlined
# inside the statement box by the writer. Warning-level, not fatal.
PROOF_GAP_RE = re.compile(
    r"\b(?:prove|proves|proven|proof|derive|derives|derived|derivation|"
    r"derivations|justify|justifies|justification|missing\s+steps?|"
    r"show\s+that|showing\s+how)\b",
    re.IGNORECASE,
)

# Statement types that must remain atomic (one notion, no embedded proof).
STATEMENT_TYPES = {"axiom", "definition", "theorem", "lemma"}

# A worked illustration of the material. A section that introduces notions or
# results but carries none of these is likely under-illustrated.
EXAMPLE_TYPES = {"example", "counterexample"}
EXEMPLIFIABLE_TYPES = {"definition", "theorem", "lemma"}

# Atomicity proxies: more than one gap on a statement, or more than one
# figure on any non-example item, is a strong signal that several notions
# were bundled into a single box.
MAX_STATEMENT_GAPS = 1
MAX_FIGURES_PER_ITEM = 1


class SchemaError(Exception):
    pass


def resolve_ref(schema, root):
    ref = schema.get("$ref", "")
    if not ref.startswith("#/"):
        raise SchemaError(f"unsupported $ref: {ref!r}")
    node = root
    for part in ref[2:].split("/"):
        node = node[part]
    return node


def apply_defaults(instance, schema, root):
    """Return instance with missing properties filled from schema defaults."""
    schema = resolve_ref(schema, root) if "$ref" in schema else schema
    if instance is None:
        return instance
    if schema.get("type") == "object":
        props = schema.get("properties", {})
        out = dict(instance) if isinstance(instance, dict) else instance
        if isinstance(out, dict):
            for key, subschema in props.items():
                if key not in out:
                    sub = resolve_ref(subschema, root) if "$ref" in subschema else subschema
                    if "default" in sub:
                        out[key] = copy.deepcopy(sub["default"])
        return out
    if schema.get("type") == "array" and isinstance(instance, list):
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            return [apply_defaults(it, item_schema, root) for it in instance]
    return instance


def type_name(instance):
    if instance is None:
        return "null"
    if isinstance(instance, bool):
        return "boolean"
    if isinstance(instance, list):
        return "array"
    if isinstance(instance, dict):
        return "object"
    if isinstance(instance, str):
        return "string"
    if isinstance(instance, int):
        return "integer"
    return type(instance).__name__


def validate(instance, schema, root, path, errors):
    if "$ref" in schema:
        schema = resolve_ref(schema, root)
    if "$ref" in schema:  # nested ref after resolution
        schema = resolve_ref(schema, root)

    schema_type = schema.get("type")
    if schema_type is not None:
        actual = type_name(instance)
        if schema_type == "number" and actual == "integer":
            pass
        elif actual != schema_type:
            errors.append(f"{path}: expected type '{schema_type}', got '{actual}'")
            return

    # Enforce enum before the type-specific branches: the string/number branches
    # return early, so checking it only in the fall-through silently ignored
    # every typed enum (engine, source, confidence, ...).
    enum = schema.get("enum")
    if isinstance(enum, list) and not any(instance == e for e in enum):
        errors.append(f"{path}: value {instance!r} not in enum {enum}")
        return

    if schema_type == "string":
        if isinstance(instance, str):
            if schema.get("minLength", 0) and len(instance) < schema["minLength"]:
                errors.append(f"{path}: string shorter than minLength {schema['minLength']}")
            pat = schema.get("pattern")
            if pat and re.match(pat, instance) is None:
                errors.append(f"{path}: string does not match pattern /{pat}/")
        return

    if schema_type == "object":
        if not isinstance(instance, dict):
            return
        props = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(f"{path}: missing required property '{key}'")
        for key, value in instance.items():
            if key not in props:
                if schema.get("additionalProperties") is False:
                    errors.append(f"{path}: unexpected property '{key}'")
                continue
            validate(value, props[key], root, f"{path}.{key}", errors)
        return

    if schema_type == "array":
        if not isinstance(instance, list):
            return
        item_schema = schema.get("items")
        for i, value in enumerate(instance):
            if isinstance(item_schema, dict):
                validate(value, item_schema, root, f"{path}[{i}]", errors)
        return

    if schema_type in ("integer", "number"):
        return

    # No type constraint (e.g. a bare enum resolved via $defs): enums are
    # enforced above, so any remaining shape is accepted.


def _duplicates(values):
    seen = set()
    dupes = []
    for value in values:
        if value in seen:
            dupes.append(value)
        seen.add(value)
    return dupes


def check_integrity(manifest, errors):
    """Cross-reference checks the JSON Schema cannot express."""
    section_ids = []
    item_ids = []
    gap_ids = []
    figure_ids = []
    items = []
    item_by_id = {}
    # (section_id, position) for each item id, so a proof can be required to
    # follow the statement it proves within the same section.
    item_position = {}
    # (section_index, item_index) global reading order, used to ban forward
    # `requires` references (a dependency must be established earlier).
    global_pos = {}
    for section_index, section in enumerate(manifest.get("sections", [])):
        section_ids.append(section.get("id"))
        for pos, item in enumerate(section.get("items", [])):
            item_ids.append(item.get("id"))
            items.append(item)
            item_by_id[item.get("id")] = item
            item_position[item.get("id")] = (section.get("id"), pos)
            global_pos[item.get("id")] = (section_index, pos)
            for gap in item.get("gaps", []):
                gap_ids.append(gap.get("id"))
            for figure in item.get("figures", []):
                figure_ids.append(figure.get("id"))

    for label, values in (
        ("sections[].id", section_ids),
        ("items[].id", item_ids),
        ("gaps[].id", gap_ids),
        ("figures[].id", figure_ids),
    ):
        for dupe in _duplicates(values):
            errors.append(f"$.{label}: duplicate id '{dupe}'")

    item_id_set = set(item_ids)
    # Anchors share one namespace in the rendered chapter: a section, item,
    # gap, or figure id equal to another makes `^<id>` ambiguous (and a gap
    # whose anchor is really the item's anchor must never count as filled).
    # Check every cross-kind pair up front instead of at output-check time.
    kinds = (
        ("gap", "gaps[].id", gap_ids),
        ("figure", "figures[].id", figure_ids),
        ("item", "items[].id", item_ids),
        ("section", "sections[].id", section_ids),
    )
    for index, (kind, label, ids) in enumerate(kinds):
        for other_kind, _other_label, other_ids in kinds[index + 1:]:
            other_set = set(other_ids)
            article = "an" if other_kind in ("item",) else "a"
            for aid in ids:
                if aid in other_set:
                    errors.append(
                        f"$.{label}: {kind} id '{aid}' collides with {article} "
                        f"{other_kind} id (anchors share one namespace)"
                    )
    for item in items:
        iid = item.get("id")
        for link in item.get("resolved_links", []):
            target = link.get("target_id")
            scope = link.get("scope", "internal")
            if scope == "internal" and target not in item_id_set:
                errors.append(
                    f"$.items['{iid}'].resolved_links: internal target_id "
                    f"'{target}' does not match any item id"
                )
            if scope == "external" and not link.get("target_chapter"):
                errors.append(
                    f"$.items['{iid}'].resolved_links: external target_id "
                    f"'{target}' requires a non-empty target_chapter"
                )

    # Dependency closure: every `requires` target must be established earlier.
    # An internal target must exist and appear strictly before the requiring
    # item in global reading order (no forward references); an external target
    # must name a prior chapter. A proof/solution is not a citable result --
    # cite the statement it establishes instead. This is what keeps the
    # exposition sequential: a claim may only lean on material already built.
    for item in items:
        iid = item.get("id")
        itype = item.get("type")
        for req in item.get("requires", []):
            target = (req.get("target_id") or "").strip()
            chapter = (req.get("target_chapter") or "").strip()
            if not target:
                continue
            if chapter:
                continue  # external dependency; existence is checked at output
            titem = item_by_id.get(target)
            if titem is None:
                errors.append(
                    f"$.items['{iid}'].requires: internal target_id '{target}' "
                    f"does not match any item id"
                )
                continue
            if titem.get("type") in ("proof", "solution"):
                errors.append(
                    f"$.items['{iid}'].requires: target '{target}' has type "
                    f"'{titem.get('type')}'; cite the statement it establishes, "
                    f"not the proof/solution"
                )
            if global_pos.get(target, (0, 0)) >= global_pos.get(iid, (0, 0)):
                errors.append(
                    f"$.items['{iid}'].requires: target '{target}' is not "
                    f"established earlier (forward reference); an item may only "
                    f"depend on material that precedes it -- move/derive the "
                    f"target earlier or supply the derivation in place"
                )

    # Proof links: a 'proof' item must name the theorem/lemma it proves, that
    # statement must exist and be a theorem/lemma, and the proof must follow it
    # in the same section. No other type may carry 'proves'.
    for item in items:
        iid = item.get("id")
        itype = item.get("type")
        target = (item.get("proves") or "").strip()
        if itype != "proof":
            if target:
                errors.append(
                    f"$.items['{iid}'].proves: only type 'proof' may set "
                    f"'proves' (got type '{itype}')"
                )
            continue
        if not target:
            errors.append(
                f"$.items['{iid}'].proves: type 'proof' requires a non-empty "
                f"'proves' naming the theorem/lemma it proves"
            )
            continue
        proved = item_by_id.get(target)
        if proved is None:
            errors.append(
                f"$.items['{iid}'].proves: target '{target}' does not match any "
                f"item id"
            )
            continue
        if proved.get("type") not in ("theorem", "lemma"):
            errors.append(
                f"$.items['{iid}'].proves: target '{target}' has type "
                f"'{proved.get('type')}', expected 'theorem' or 'lemma'"
            )
        if item_position.get(iid, (None, -1))[0] != item_position.get(target, (None, -1))[0]:
            errors.append(
                f"$.items['{iid}'].proves: target '{target}' is in a different "
                f"section; a proof must live in the section of the statement it "
                f"proves"
            )
        elif item_position.get(iid, (None, -1))[1] <= item_position.get(target, (None, -1))[1]:
            errors.append(
                f"$.items['{iid}'].proves: proof must appear after its target "
                f"'{target}' in the same section"
            )


def check_warnings(manifest):
    """Non-fatal atomicity / proof-separation / flow smells.

    These are the failure modes that produced overstuffed statement boxes in
    real runs. They are surfaced as WARNINGs (not validation failures) so a
    slightly imperfect manifest still flows to the writer; `--strict` promotes
    them to a non-zero exit for CI use.
    """
    warnings = []
    item_position = {}
    item_by_id = {}
    for section in manifest.get("sections", []):
        sid = section.get("id")
        for pos, item in enumerate(section.get("items", [])):
            iid = item.get("id")
            item_by_id[iid] = item
            item_position[iid] = (sid, pos)

    for section in manifest.get("sections", []):
        sid = section.get("id")
        items = section.get("items", [])

        def warn(message, _sid=sid):
            warnings.append((_sid, message))

        for pos, item in enumerate(items):
            iid = item.get("id")
            itype = item.get("type")

            # (a) Proof/derivation smuggled into a statement via a gap.
            if itype in STATEMENT_TYPES:
                for gap in item.get("gaps", []):
                    instr = gap.get("fill_instruction", "")
                    if PROOF_GAP_RE.search(instr):
                        warn(
                            f"$.items['{iid}'] ({itype}): gap "
                            f"'{gap.get('id')}' asks for a proof/derivation; "
                            f"split it into its own 'proof' item"
                        )
                if len(item.get("gaps", [])) > MAX_STATEMENT_GAPS:
                    warn(
                        f"$.items['{iid}'] ({itype}): has "
                        f"{len(item.get('gaps', []))} gaps (> "
                        f"{MAX_STATEMENT_GAPS}); likely bundles several ideas "
                        f"into one box"
                    )

            # (b) Multiple figures on one item usually means several objects.
            nfig = len(item.get("figures", []))
            if itype != "example" and nfig > MAX_FIGURES_PER_ITEM:
                warn(
                    f"$.items['{iid}'] ({itype}): has {nfig} figures "
                    f"(> {MAX_FIGURES_PER_ITEM}); split into separate items"
                )

            # (b2) A figure without a pedagogical reason undercuts the whole
            # "figures are reasoned, not copied" mandate.
            for figure in item.get("figures", []):
                if not (figure.get("reason") or "").strip():
                    warn(
                        f"$.items['{iid}'].figures['{figure.get('id')}']: missing "
                        f"a non-empty 'reason' (why the figure helps the reader)"
                    )

            # (c) Every theorem/lemma gets its own immediately-following proof.
            if itype in ("theorem", "lemma"):
                nxt = items[pos + 1] if pos + 1 < len(items) else None
                if nxt is None or nxt.get("type") != "proof" or \
                        (nxt.get("proves") or "").strip() != iid:
                    warn(
                        f"$.items['{iid}'] ({itype}): not immediately followed "
                        f"by a 'proof' item with proves='{iid}'"
                    )

            # (c2) Every exercise is solved: a 'solution' item must immediately
            # follow the 'exercise' it solves (and a solution must belong to a
            # preceding exercise).
            if itype == "exercise":
                nxt = items[pos + 1] if pos + 1 < len(items) else None
                if nxt is None or nxt.get("type") != "solution":
                    warn(
                        f"$.items['{iid}'] (exercise): not immediately followed "
                        f"by a 'solution' item; every exercise should be solved"
                    )
            elif itype == "solution":
                prev = items[pos - 1] if pos > 0 else None
                if prev is None or prev.get("type") != "exercise":
                    warn(
                        f"$.items['{iid}'] (solution): not immediately preceded "
                        f"by the 'exercise' item it solves"
                    )

            # (c3) An item that asserts or works something out should be
            # anchored to established material: either a `requires` dependency
            # or a resolved source backreference. Nothing at all is a smell
            # that its claims may rest on nothing the reader has seen.
            if itype in ("theorem", "lemma", "proof", "example",
                         "counterexample", "exercise", "solution", "remark"):
                if (not item.get("requires")
                        and not item.get("resolved_links")
                        and not item.get("gaps")):
                    warn(
                        f"$.items['{iid}'] ({itype}): no requires/resolved_links/"
                        f"gaps -- ensure every assertion is grounded in an "
                        f"earlier definition or result (or derived in place)"
                    )

            # (d) Definitions must precede their first use in the section.
            for link in item.get("resolved_links", []):
                if link.get("scope", "internal") != "internal":
                    continue
                target = link.get("target_id")
                titem = item_by_id.get(target)
                if titem is None or titem.get("type") != "definition":
                    continue
                tsid, tpos = item_position.get(target, (None, -1))
                if tsid == sid and tpos > pos:
                    warn(
                        f"$.items['{iid}'] ({itype}): references definition "
                        f"'{target}' which appears later in the section; move "
                        f"the definition before its first use"
                    )

        # (e) A section that introduces definitions/results should illustrate
        # them with at least one worked example or counterexample.
        if any(it.get("type") in EXEMPLIFIABLE_TYPES for it in items) and \
                not any(it.get("type") in EXAMPLE_TYPES for it in items):
            warn(
                f"section '{sid}' defines or proves results but has no "
                f"example/counterexample; add at least one minimal worked "
                f"example or counterexample"
            )
    return warnings


def warnings_by_section(manifest):
    """Group check_warnings output by owning section id."""
    grouped = {}
    for sid, message in check_warnings(manifest):
        grouped.setdefault(sid, []).append(message)
    return grouped


def _fmt(value):
    return "-" if value in (None, "") else str(value)


def print_digest(manifest):
    """Print a deterministic, line-oriented digest of the manifest.

    The orchestrator reads this instead of the (single-line, minified)
    manifest JSON, so its context stays small and it never trips the read
    tool's per-line truncation.
    """
    print("MANIFEST DIGEST:")
    counts = {}
    gap_count = 0
    for index, section in enumerate(manifest.get("sections", []), 1):
        sid = _fmt(section.get("id"))
        print(f"SECTION {index:02d} id={sid} title={_fmt(section.get('title'))}")
        for item in section.get("items", []):
            iid = _fmt(item.get("id"))
            itype = _fmt(item.get("type"))
            counts[itype] = counts.get(itype, 0) + 1
            gap_count += len(item.get("gaps", []))
            for figure in item.get("figures", []):
                desc = " ".join((figure.get("description") or "").split())
                if len(desc) > 500:
                    desc = desc[:497] + "..."
                reason = " ".join((figure.get("reason") or "").split())
                if len(reason) > 200:
                    reason = reason[:197] + "..."
                print(
                    f"FIGURE id={_fmt(figure.get('id'))} "
                    f"engine={_fmt(figure.get('engine'))} "
                    f"page={_fmt(figure.get('page'))} item={iid}"
                    + (f" reason={reason}" if reason else "")
                    + (f" spec={desc}" if desc else "")
                )
            note = (item.get("resolution_notes") or "").strip()
            if note:
                print(f"RESOLUTION_NOTE section={sid} item={iid}: {note}")
            for mark in item.get("illegible_marks", []):
                print(
                    f"ILLEGIBLE section={sid} item={iid} "
                    f"location={_fmt(mark.get('location'))} "
                    f"guess={_fmt(mark.get('best_guess'))} "
                    f"confidence={_fmt(mark.get('confidence'))}"
                )
    print("ITEM_COUNTS " + " ".join(
        f"{k}={v}" for k, v in sorted(counts.items())))
    print(f"GAPS {gap_count}")
    print("END MANIFEST DIGEST")


def write_debug(manifest, debug_path):
    """Best-effort pretty-printed copy of the manifest for human debugging."""
    try:
        Path(debug_path).write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"DEBUG: pretty manifest -> {debug_path}", file=sys.stderr)
    except OSError as exc:
        print(f"WARNING: could not write debug manifest: {exc}", file=sys.stderr)


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", help="path to the manifest JSON to validate")
    parser.add_argument(
        "--schema",
        default=str(Path(__file__).resolve().parent.parent / "schemas" / "manifest.schema.json"),
        help="path to the JSON Schema (default: schemas/manifest.schema.json)",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="treat atomicity/proof-separation warnings as failures (exit 1)",
    )
    parser.add_argument(
        "--debug-out",
        default=None,
        help="also write a pretty-printed copy of the manifest to this path",
    )
    args = parser.parse_args(argv)

    manifest_path = Path(args.manifest)
    if not manifest_path.is_file():
        print(f"ERROR: manifest file not found: {manifest_path}", file=sys.stderr)
        return 1

    try:
        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"ERROR: manifest is not valid JSON: {exc}", file=sys.stderr)
        return 1

    try:
        schema = json.loads(Path(args.schema).read_text(encoding="utf-8"))
    except OSError as exc:
        print(f"ERROR: cannot read schema: {exc}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as exc:
        print(f"ERROR: schema file is not valid JSON: {exc}", file=sys.stderr)
        return 1

    normalized = apply_defaults(raw, schema, schema)
    errors = []
    validate(normalized, schema, schema, "$", errors)
    if not errors:
        check_integrity(normalized, errors)

    if errors:
        print("VALIDATION FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    warnings = check_warnings(normalized)
    for _sid, warning in warnings:
        print(f"WARNING: {warning}", file=sys.stderr)

    try:
        title = normalized.get("chapter_title", "(untitled)")
        sections = normalized.get("sections", [])
        counts = {}
        for section in sections:
            for item in section.get("items", []):
                t = item.get("type", "?")
                counts[t] = counts.get(t, 0) + 1
        total_items = sum(counts.values())
        gap_count = sum(
            len(item.get("gaps", []))
            for section in sections
            for item in section.get("items", [])
        )
        print(f"OK: '{title}' -- {len(sections)} sections, {total_items} items "
              f"({', '.join(f'{k}:{v}' for k, v in sorted(counts.items()))}), "
              f"{gap_count} gaps flagged, {len(warnings)} warnings")
    except Exception:  # summary is best-effort
        print(f"OK: manifest validates ({len(warnings)} warnings)")

    print_digest(normalized)
    if args.debug_out:
        write_debug(normalized, args.debug_out)

    if warnings and args.strict:
        print(f"STRICT: {len(warnings)} warning(s) treated as failure",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
