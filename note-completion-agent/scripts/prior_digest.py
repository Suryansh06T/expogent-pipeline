#!/usr/bin/env python3
"""Condense a prior chapter into a continuity digest for the planner.

The planner needs the *established content* of the preceding chapter -- its
definitions, theorems, notation and the ids it can link to -- but not the bulk
of its proofs and worked examples. Reading the whole chapter on every run is
the single largest repeated input of the planner stage. This script keeps the
statement-style callouts verbatim (nothing established is lost) and reduces
every other callout to a one-line `^id [type] title` index, so cross-chapter
`[[PRIOR#^id]]` links still resolve.

A short "Notation (quick reference)" block is appended: the id/title index of
the definitions and axioms established above, plus the distinct inline-math
symbols they use (deduplicated, capped). This gives the planner and writer a
compact consistency check -- which symbols are already bound and to what --
without re-reading the whole chapter; it is omitted when the prior chapter
binds nothing.

Output is deterministic markdown, written to stdout (or `--out PATH`). It makes
no model or network calls.

Usage:
    python3 scripts/prior_digest.py <prior-chapter.md> [--out PATH]
        [--only-statement-bodies]

Exit 0 on success, 1 on a read error, 2 on bad arguments.
"""

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _nc_common as nc  # noqa: E402

# Callout bodies kept verbatim: the statement-style callouts carry the
# established results and notation a later chapter must stay consistent with.
VERBATIM_TYPES = ("axiom", "definition", "theorem", "lemma", "remark", "prereq")

# Types whose id/title pair the notation index lists; their bodies are also the
# only place the symbol list is drawn from (definitions/axioms bind notation).
BINDING_TYPES = ("axiom", "definition")
MAX_SYMBOLS = 30

_INLINE_MATH_RE = re.compile(r"\$([^$]+)\$")


def _truncate(text, limit=80):
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def _looks_like_math(token):
    """High-precision filter: a real math span either carries a LaTeX signal or
    is a one/two-character identifier. This deliberately under-collects (some
    plain multi-letter macros are skipped) to keep prose that unbalanced `$`s
    bracketed out of the notation list."""
    if not token or len(token) > 80:
        return False
    if any(ch in token for ch in "\\^_{}"):
        return True
    compact = token.replace(" ", "")
    return compact.isalnum() and len(compact) <= 2


def _symbols(blocks):
    """Distinct inline-math spans in binding bodies, first-seen order."""
    seen = []
    for block in blocks:
        if block.get("kind") != "callout":
            continue
        if block.get("type") not in BINDING_TYPES:
            continue
        for span in _INLINE_MATH_RE.findall(block.get("body") or ""):
            token = span.strip()
            if _looks_like_math(token) and token not in seen:
                seen.append(token)
            if len(seen) >= MAX_SYMBOLS:
                return seen
    return seen


def render_notation(blocks):
    """Return a compact Notation block, or "" when nothing is bound above."""
    bindings = [b for b in blocks
                if b.get("kind") == "callout"
                and b.get("type") in BINDING_TYPES and b.get("id")]
    if not bindings:
        return ""
    lines = ["## Notation (quick reference)", "",
             "Definitions and axioms established above:"]
    for b in bindings:
        label = b.get("type") or "?"
        title = _truncate(b.get("title") or "")
        lines.append(f"- ^{b['id']} [{label}] {title}".rstrip())
    symbols = _symbols(blocks)
    if symbols:
        lines.append("")
        lines.append("Symbols used: " + ", ".join(f"${s}$" for s in symbols)
                     + ".")
    lines.append("")
    return "\n".join(lines)


def _dequote(line):
    s = line.lstrip()
    while s.startswith(">"):
        s = s[1:].lstrip()
    return s


def _callout_title(header):
    m = nc.CALL_HEAD_RE.match(header)
    if not m:
        return ""
    return header[m.end():].lstrip("] ").strip()


def parse_blocks(text):
    """Return an ordered list of blocks: headings and callouts.

    A callout block is the contiguous `>` run beginning at its header; its id
    is the closing `^slug` marker (the last marker in the run), and its body is
    the dequoted text between the header and that marker.
    """
    lines = text.splitlines()
    blocks = []
    i = 0
    while i < len(lines):
        raw = lines[i]
        if nc.CALL_HEAD_RE.match(raw):
            run = []
            j = i
            while j < len(lines) and lines[j].lstrip().startswith(">"):
                if j > i and nc.CALL_HEAD_RE.match(lines[j]):
                    break
                run.append(lines[j])
                j += 1
            ctype = (nc.CALL_HEAD_RE.match(raw).group("type") or "").lower()
            title = _callout_title(raw)
            marker_idx = None
            cid = None
            for k, ln in enumerate(run):
                mm = nc.MARKER_RE.search(_dequote(ln).rstrip())
                if mm:
                    marker_idx = k
                    cid = mm.group(1)
            body_lines = run[1:marker_idx] if marker_idx is not None else run[1:]
            body = "\n".join(_dequote(b).rstrip() for b in body_lines).strip("\n")
            blocks.append({"kind": "callout", "type": ctype, "title": title,
                           "id": cid, "body": body})
            i = j
            continue
        deq = _dequote(raw)
        if deq.startswith("#"):
            level = len(deq) - len(deq.lstrip("#"))
            blocks.append({"kind": "heading", "level": level,
                           "title": deq[level:].strip()})
        i += 1
    return blocks


def render_digest(text, stem="", only_statements=False):
    blocks = parse_blocks(text)
    h1 = next((b["title"] for b in blocks
               if b["kind"] == "heading" and b["level"] == 1), stem)
    lines = [f"# Continuity digest: {h1}" + (f" ({stem})" if stem else ""), ""]
    lines.append("Statement-style callouts are reproduced verbatim; proofs, "
                 "examples and other derived material appear as id-only entries.")
    lines.append("")
    for b in blocks:
        if b["kind"] == "heading":
            if b["level"] >= 2:
                lines.append(f"## {b['title']}")
                lines.append("")
            continue
        ident = f"^{b['id']}" if b["id"] else "-"
        label = f"{b['type'] or '?'}"
        title = b["title"]
        if b["type"] in VERBATIM_TYPES and (not only_statements
                                            or b["type"] in nc.STATEMENT_TYPES):
            lines.append(f"> [!{label}] {title}".rstrip())
            if b["body"]:
                for body_line in b["body"].splitlines():
                    lines.append(f"> {body_line}" if body_line else ">")
            if b["id"]:
                lines.append(f"> {ident}")
            lines.append("")
        else:
            suffix = f" -- {title}" if title else ""
            lines.append(f"- {ident} [{label}]{suffix}")
    notation = render_notation(blocks)
    if notation:
        lines.append("")
        lines.append(notation.rstrip())
    return "\n".join(lines).rstrip() + "\n"


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("chapter", help="path to the prior completed chapter")
    parser.add_argument("--out", help="write the digest here instead of stdout")
    parser.add_argument("--only-statement-bodies", action="store_true",
                        help="keep bodies only for axiom/definition/theorem/lemma "
                             "(drop remark/prereq bodies too)")
    args = parser.parse_args(argv)

    path = Path(args.chapter)
    if not path.is_file():
        # No prior chapter -> empty digest; the orchestrator treats this as
        # "no continuity material" exactly like an empty PRIOR_CHAPTER.
        digest = ""
    else:
        digest = render_digest(path.read_text(encoding="utf-8"), path.stem,
                               only_statements=args.only_statement_bodies)

    if args.out:
        Path(args.out).write_text(digest, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        sys.stdout.write(digest)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
