#!/usr/bin/env python3
"""Shared helpers for the note-completion deterministic checks.

Kept dependency-free and import-safe so that `check_section.py` and
`verify_output.py` share exactly one definition of the block-id grammar,
the placeholder tokens, and the meta-commentary heuristics. Divergence
between those two checkers was itself a source of false confidence, so the
single source of truth lives here.
"""

import json
import re

# Kebab-case block id: lowercase alphanumerics, single hyphens between runs.
SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"

# A block-id marker is a line that is *only* `^<slug>` (optionally inside a
# blockquote, i.e. preceded by `> `). Anchored at end-of-line so ordinary math
# such as `$x^2$` cannot be mistaken for a marker.
MARKER_RE = re.compile(r"(?:^|\s)\^(" + SLUG + r")\s*$")

# Obsidian callout header, e.g. `> [!definition] Foo`.
CALL_HEAD_RE = re.compile(
    r"^>\s*\[!(?P<type>axiom|definition|theorem|lemma|proof|example"
    r"|counterexample|exercise|solution|remark|prereq|lookahead)"
)

# Internal wikilink, e.g. `[[#^id|alias]]` or `[[chapter#^id|alias]]`.
WIKI_RE = re.compile(
    r"\[\[(?P<chapter>[^\]\[|#]+)?#\^(?P<id>" + SLUG + r")(?:\|(?P<alias>[^\]]*))?\]\]"
)

# Callout types that state something and must stay proof-free and atomic. A
# theorem/lemma in particular must never carry its own proof -- that belongs in
# a sibling `proof` callout.
STATEMENT_TYPES = {"axiom", "definition", "theorem", "lemma"}

# Lines that betray a proof living inside a statement callout. Matched against
# a line of the callout body after blockquote markers are stripped. A line that
# merely *starts* with the marker is flagged even if prose follows it.
PROOF_MARKER_RE = re.compile(
    r"^\s*(?:\*\*|\*|_)?\s*(?:Proof|Derivation|Justification|Q\.?E\.?D\.?)\b"
    r"|\\(?:blacksquare|square|qed)\b"
    r"|[\u25a0\u25a1\u220e]",
    re.IGNORECASE,
)

# Internal structural mini-headings that signal two ideas were bundled into one
# callout (a definition + a theorem, a statement + a proof, ...).
BUNDLING_HEADING_RE = re.compile(
    r"^\s*\*\*\s*(?:Definition|Statement|Theorem|Lemma|Proof|Derivation|"
    r"Justification|Configuration|Solution|Example|Counterexample|Remark|"
    r"Localization\s+"
    r"assumption|Setup|Result|Claim|Corollary|Convention|Interpretation|"
    r"Assumption|Notation|Construction)\b[^*]*\*\*",
    re.IGNORECASE,
)

# A definition names a notion; it must not also assert a provable consequence
# of that definition. A sentence opening with one of these connectives (or a
# bare "is indeed / is necessarily" claim) inside a definition betrays a
# theorem inlined into it. Warning-level smell, not a hard error.
DEFINITION_CONSEQUENCE_START_RE = re.compile(
    r"^(?:Then|Thus|Hence|Therefore|Consequently|"
    r"So\b(?!\s+(?:that|as)\b)|"
    r"It follows|"
    r"It (?:is|can be) (?:easily )?(?:shown|seen|verified|proved)|"
    r"One can (?:show|verify|check))\b",
    re.IGNORECASE,
)

DEFINITION_INDEED_RE = re.compile(
    r"\b(?:is|are) (?:indeed|necessarily|automatically|always)\b",
    re.IGNORECASE,
)

# A rigorous theorem/lemma states its hypotheses explicitly. A statement whose
# opening sentence has none of these shapes (and carries no iff/equivalence)
# cannot stand alone as "Let ... . Then ...". Warning-level smell.
HYPOTHESIS_START_RE = re.compile(
    r"^(?:Let|Suppose|Assume|Given|When(?:ever)?|If|For|Under|Consider|"
    r"There (?:is|exists)|Every|Each|Any)\b",
    re.IGNORECASE,
)

EQUIVALENCE_RE = re.compile(
    r"\b(?:if and only if|iff|is equivalent to|are equivalent to|"
    r"whenever|for every|for each|for all)\b",
    re.IGNORECASE,
)

# Strings that mean a gap was never actually filled.
PLACEHOLDER_TOKENS = [
    "todo", "tbd", "xxx", "placeholder", "to be added", "to be completed",
    "fill me in", "insert content", "ellipsis", "lorem ipsum",
    "figure missing", "diagram missing",
]

# Meta-commentary about the source notes. Regexes (word-bounded) rather than
# bare substrings, so e.g. "the raw data" does not trip a phrase meant for
# "the raw notes". Still a heuristic, not a proof -- see README.
META_PHRASES = [
    r"\boriginal note(?:s)?\b",
    r"\braw note(?:s)?\b",
    r"\braw (?:file|input|source|transcript)s?\b",
    r"\bin the transcription\b",
    r"\billegible\b",
    r"\bthe hand-?drawn\b",
    r"\bas written in the original\b",
    r"\bcorrected from\b",
    r"\bgap in the transcription\b",
    r"\bwas an error in\b",
    r"\bhad an error\b",
]

# Tokens the ingest scribe emits that must never survive into the reader-facing
# chapter: their presence means the writer echoed the raw transcript.
INGEST_LEAK_TOKENS = ["[illegible]", "[?]", "[boxed]", "[/boxed]", "[diagram:"]

# A figure marker: the first line inside a fenced ```latex block, e.g.
# `% figure: completion-unique-iso`. It ties the rendered picture to the
# manifest figure id that produced it (the orchestrator supplies the LaTeX).
# The legacy `% diagram:` spelling is still accepted so already-written
# chapters keep parsing.
FIGURE_MARKER_RE = re.compile(r"^%\s*(?:diagram|figure)\s*:\s*(" + SLUG + r")\s*$")


def _dequote(line):
    """Strip any blockquote markers (`> `) so callout-wrapped lines parse."""
    s = line.lstrip()
    while s.startswith(">"):
        s = s[1:].lstrip()
    return s


def wiki_targets(text):
    """List of (chapter, id) for every internal/external wikilink in `text`.

    `chapter` is None for a same-file `[[#^id|...]]` link and the raw chapter
    name for `[[chapter#^id|...]]`.
    """
    return [
        (m.group("chapter"), m.group("id")) for m in WIKI_RE.finditer(text)
    ]


def cites_target(text, target_id, target_chapter=""):
    """True when `text` links to `^target_id` as required.

    An empty `target_chapter` means a same-chapter `[[#^id|...]]` link;
    otherwise `[[target_chapter#^id|...]]`.
    """
    want_chapter = (target_chapter or "").strip()
    for chapter, tid in wiki_targets(text):
        if tid != target_id:
            continue
        if want_chapter:
            if chapter is not None and chapter.strip() == want_chapter:
                return True
        elif chapter is None or chapter.strip() in ("", "#"):
            return True
    return False


def missing_requires(body, requires):
    """Return [(target_id, target_chapter)] entries not cited in `body`."""
    missing = []
    for req in requires or []:
        tid = (req.get("target_id") or "").strip()
        if not tid:
            continue
        chapter = (req.get("target_chapter") or "").strip()
        if not cites_target(body, tid, chapter):
            missing.append((tid, chapter))
    return missing


def figure_marker_ids(text):
    """Set of figure ids marked by `% figure: <id>` inside ```latex fences.

    The legacy `% diagram: <id>` marker is accepted too. Handles
    fences/content wrapped in Obsidian callout blockquotes (`> ```).
    """
    ids = set()
    in_latex = False
    for raw in text.splitlines():
        line = _dequote(raw)
        if line.startswith("```"):
            lang = line[3:].strip().lower()
            in_latex = (lang == "latex") if not in_latex else False
            continue
        if in_latex:
            m = FIGURE_MARKER_RE.match(line)
            if m:
                ids.add(m.group(1))
    return ids


def load_manifest(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def iter_items(manifest):
    for section in manifest.get("sections", []):
        for item in section.get("items", []):
            yield section, item


def find_markers(lines):
    """Map block-id -> list of line indices (0-based)."""
    markers = {}
    for i, line in enumerate(lines):
        m = MARKER_RE.search(line.rstrip("\n"))
        if m:
            markers.setdefault(m.group(1), []).append(i)
    return markers


def callout_body_for(lines, header_idx, marker_idx):
    """Text of the callout lines strictly between header and marker."""
    body = []
    for line in lines[header_idx + 1:marker_idx]:
        stripped = line.lstrip()
        if stripped.startswith(">"):
            body.append(stripped[1:].strip())
        elif not stripped.strip():
            body.append("")
        else:
            body.append(stripped.strip())
    return "\n".join(body)


def find_callout_header(lines, marker_idx):
    """Index of the callout header owning the marker, or None."""
    for j in range(marker_idx - 1, -1, -1):
        if not lines[j].lstrip().startswith(">"):
            break
        if CALL_HEAD_RE.search(lines[j]):
            return j
    return None


def callout_type(lines, header_idx):
    """Lowercased callout type of the header line, or None."""
    m = CALL_HEAD_RE.search(lines[header_idx])
    return m.group("type").lower() if m else None


def has_explicit_hypothesis(body):
    """True when a theorem/lemma statement opens with explicit hypotheses.

    Looks at the opening sentence only: a statement that begins with a
    hypothesis ("Let ...", "Suppose ...", "For ...", "If ...") or carries an
    iff/equivalence is self-contained; one that just asserts a bare property
    ("The space X is complete.") is not.
    """
    text = " ".join(body.split())
    if not text:
        return True
    first = text[:200]
    if HYPOTHESIS_START_RE.match(first):
        return True
    return EQUIVALENCE_RE.search(first) is not None


def statement_callout_problems(body, ctype=None):
    """Return human-readable reasons a statement callout is not atomic/clean.

    A statement (axiom/definition/theorem/lemma) must not embed a proof and
    must not carry a second boxed notion. In addition, a definition must only
    define (no provable consequence) and a theorem/lemma must state its
    hypotheses explicitly ("Let ... . Then ..."). All are warning-level smells,
    not hard errors -- the planner is supposed to prevent them, this catches
    drift.
    """
    problems = []
    for raw in body.splitlines():
        line = raw.strip()
        if not line:
            continue
        if PROOF_MARKER_RE.search(line):
            problems.append(f"embedded proof marker: {line[:60]!r}")
        elif BUNDLING_HEADING_RE.search(line):
            problems.append(f"bundled sub-heading: {line[:60]!r}")
        elif ctype == "definition" and (
            DEFINITION_CONSEQUENCE_START_RE.search(line)
            or DEFINITION_INDEED_RE.search(line)
        ):
            problems.append(
                f"definition asserts a consequence (move it to a "
                f"theorem/lemma): {line[:60]!r}"
            )
    if ctype in ("theorem", "lemma") and not has_explicit_hypothesis(body):
        problems.append(
            "statement has no explicit hypothesis; state it self-contained as "
            "'Let ... . Then ...'"
        )
    return problems


def has_meta_commentary(text):
    """Return the first offending phrase/token, or None if the text is clean."""
    lowered = text.lower()
    for pat in META_PHRASES:
        if re.search(pat, lowered):
            return pat
    for tok in INGEST_LEAK_TOKENS:
        if tok in lowered:
            return tok
    return None
