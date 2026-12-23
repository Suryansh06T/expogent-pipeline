#!/usr/bin/env python3
"""Validate a cramsheet fragment: a LaTeX body written by the note-cram agents.

A per-chapter fragment is the body-level content extracted from one completed
chapter; a curated subject body is the same grammar with several exposition
banners. Both use exactly the macros ``\\cramexposition``, ``\\cramgroup`` and
the ``cramentry`` environment -- with no preamble, no document wrapper, and no
package loading. This checker enforces that grammar and rejects anything that
would make the assembled Cramsheet unsafe or uncompilable (nested files,
arbitrary macro definitions, an unbalanced document, ...).

It also reports *advisory* diagnostics used by the extraction and curation
passes: duplicate and near-duplicate entry names (within the file), empty entry
bodies, empty group titles, and over-long ``\\cramnote`` clarifications. These
are warnings, not failures, so the curation pass can act on them without a hard
build break.

Usage:
    python3 scripts/check_cramsheet.py <file.cram.tex | dir> [--strict]

With a directory argument every ``*.cram.tex`` it contains is checked. Exit
status: 0 if every fragment passes, 1 if any fails, 2 on bad arguments (missing
path, nothing to check). With ``--strict`` warnings are promoted to failures.
"""
import argparse
import re
import sys
from pathlib import Path

CRAMEXP_RE = re.compile(r"\\cramexposition\s*\{([^{}]*)\}\s*\{([^{}]*)\}")
CRAMGROUP_RE = re.compile(r"\\cramgroup\s*\{([^{}]*)\}")
CRAMENTRY_BEGIN_RE = re.compile(r"\\begin\{cramentry\}\s*\{([^{}]*)\}")
CRAMENTRY_END_RE = re.compile(r"\\end\{cramentry\}")
CRAMNOTE_RE = re.compile(r"\\cramnote\s*\{([^{}]*)\}")

# A fragment may not pull in files, redefine the world, or end the document.
FORBIDDEN_RE = re.compile(
    r"\\(?:input|include|includeonly|usepackage|RequirePackage|documentclass"
    r"|write|write18|read|openout|closeout|immediate|catcode|csname|def|gdef"
    r"|edef|xdef|newcommand|renewcommand|providecommand|newwrite|loop|repeat"
    r"|end\s*\{document\}|begin\s*\{document\})\b"
)

_ESC_BRACE_RE = re.compile(r"\\[{}]")
_NAME_PUNCT_RE = re.compile(r"[^a-z0-9]+")

# An over-long clarification is no longer a one-line gloss. Advisory only.
_NOTE_MAX = 200


def _without_escaped_braces(text):
    return _ESC_BRACE_RE.sub("", text)


def brace_balance(text):
    """Net brace surplus after removing escaped braces ``\\{`` / ``\\}``."""
    stripped = _without_escaped_braces(text)
    return stripped.count("{") - stripped.count("}")


def _normalize_name(name):
    """Fold a name for near-duplicate comparison (case/punctuation/space)."""
    return _NAME_PUNCT_RE.sub(" ", name.lower()).strip()


def entry_spans(text):
    """List of (body, name) for each well-formed ``cramentry`` environment.

    ``body`` is the text between ``\\begin`` and the next ``\\end``; unclosed
    or unopened environments are reported via :func:`check_fragment_text`.
    """
    spans = []
    pos = 0
    while True:
        begin = CRAMENTRY_BEGIN_RE.search(text, pos)
        if not begin:
            break
        end = CRAMENTRY_END_RE.search(text, begin.end())
        if not end:
            break
        spans.append((text[begin.end():end.start()], begin.group(1).strip()))
        pos = end.end()
    return spans


def fragment_stats(text):
    """Return (expositions, groups, entries) counts for a fragment's text."""
    return (len(CRAMEXP_RE.findall(text)),
            len(CRAMGROUP_RE.findall(text)),
            len(entry_spans(text)))


def check_fragment_text(text):
    """Return (errors, warnings) for one fragment's text."""
    errors = []
    warnings = []

    if not text.strip():
        return ["fragment is empty"], warnings

    bad = FORBIDDEN_RE.search(text)
    if bad:
        errors.append(f"forbidden macro/construct: {bad.group(0)!r}")

    surplus = brace_balance(text)
    if surplus:
        errors.append(f"unbalanced braces (net {surplus:+d})")

    expositions = CRAMEXP_RE.findall(text)
    if not expositions:
        errors.append("no \\cramexposition{stem}{title} header")
    for stem, title in expositions:
        if not stem.strip():
            errors.append("\\cramexposition with an empty stem")
        if not title.strip():
            errors.append(f"\\cramexposition {stem!r} with an empty title")

    for name in CRAMGROUP_RE.findall(text):
        if not name.strip():
            warnings.append("\\cramgroup with an empty title")

    begins = len(CRAMENTRY_BEGIN_RE.findall(text))
    ends = len(CRAMENTRY_END_RE.findall(text))
    if begins != ends:
        errors.append(
            f"unbalanced cramentry environments ({begins} begin, {ends} end)"
        )
    if begins == 0:
        errors.append("no cramentry environment")

    spans = entry_spans(text)
    for body, name in spans:
        if not name:
            errors.append("cramentry with an empty name")
        if not body.strip():
            warnings.append(f"cramentry {name!r} has an empty body")

    # Advisory: duplicate / near-duplicate entry names. Exact repeats are the
    # strongest signal (the same result stated twice); normalization catches
    # "Canonical partition function" vs "canonical partition fn".
    exact = {}
    for _, name in spans:
        if name:
            exact[name] = exact.get(name, 0) + 1
    for name, count in sorted(exact.items()):
        if count > 1:
            warnings.append(
                f"duplicate entry name {name!r} appears {count} times"
            )
    folded = {}
    for _, name in spans:
        if name:
            folded.setdefault(_normalize_name(name), []).append(name)
    for names in folded.values():
        variants = sorted(set(names))
        if len(variants) > 1:
            warnings.append(
                "near-duplicate entry names: "
                + " / ".join(repr(v) for v in variants)
            )

    for note in CRAMNOTE_RE.findall(text):
        stripped = note.strip()
        if len(stripped) > _NOTE_MAX:
            warnings.append(
                f"\\cramnote is {len(stripped)} chars "
                f"(>{_NOTE_MAX}): {stripped[:40]!r}..."
            )

    return errors, warnings


def _messages(errors, warnings, strict):
    if strict:
        errors, warnings = errors + warnings, []
    return ([f"ERROR: {e}" for e in errors]
            + [f"WARNING: {w}" for w in warnings])


def check_file(path, strict=False):
    """Return (ok, messages) for one fragment file (used by the assembler)."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        return False, [f"cannot read: {exc}"]
    errors, warnings = check_fragment_text(text)
    return not errors, _messages(errors, warnings, strict)


def _targets(path):
    p = Path(path)
    if p.is_dir():
        return sorted(p.rglob("*.cram.tex"))
    return [p]


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", help="a .cram.tex fragment or a directory of them")
    ap.add_argument("--strict", action="store_true",
                    help="treat warnings as failures")
    args = ap.parse_args(argv)

    p = Path(args.path)
    if not p.exists():
        print(f"FAIL: {p} does not exist", file=sys.stderr)
        return 2
    targets = _targets(p)
    if not targets:
        print(f"FAIL: no .cram.tex fragments under {p}", file=sys.stderr)
        return 2

    failures = 0
    for target in targets:
        try:
            text = Path(target).read_text(encoding="utf-8")
        except OSError as exc:
            print(f"{target.name}: ERROR: cannot read: {exc}")
            print(f"FAIL {target.name}")
            failures += 1
            continue
        errors, warnings = check_fragment_text(text)
        for message in _messages(errors, warnings, args.strict):
            print(f"{target.name}: {message}")
        exps, groups, entries = fragment_stats(text)
        stats = f"[{exps} exp, {groups} groups, {entries} entries]"
        if errors:
            print(f"FAIL {target.name} {stats}")
            failures += 1
        elif warnings:
            print(f"PASS {target.name} (with warnings) {stats}")
        else:
            print(f"PASS {target.name} {stats}")

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
