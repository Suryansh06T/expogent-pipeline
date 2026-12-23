#!/usr/bin/env python3
"""Validate a practice fragment: a LaTeX body written by the note-practice agent.

A practice fragment is the body-level content produced from one completed
chapter: exactly one ``\\practiceexposition{stem}{title}`` header, then ALL of
the chapter's questions, then a single ``practicesolutions`` block holding one
``practicesolution`` per question (each opening with a ``\\problem{...}``
restatement). Every question and solution also carries a difficulty key
(``foundational``/``standard``/``challenging``) and an importance level
(``1``/``2``/``3``) that drive the colour and star coding. This checker enforces
that grammar, the 3-10 question budget, the difficulty/importance vocabularies
and the question/solution correspondence, and rejects anything that would make
the assembled practice set unsafe or uncompilable (nested files, arbitrary macro
definitions, an unbalanced document, ...).

Usage:
    python3 scripts/check_practice.py <file.practice.tex | dir> [--strict]

With a directory argument every ``*.practice.tex`` it contains is checked.
Exit status: 0 if every fragment passes, 1 if any fails, 2 on bad arguments
(missing path, nothing to check). With ``--strict`` warnings are promoted to
failures.
"""
import argparse
import re
import sys
from pathlib import Path

PRAC_EXP_RE = re.compile(
    r"\\practiceexposition\s*\{([^{}]*)\}\s*\{([^{}]*)\}"
)
QUESTION_BEGIN_RE = re.compile(
    r"\\begin\{practicequestion\}\s*\{([^{}]*)\}\s*\{([^{}]*)\}\s*\{([^{}]*)\}"
)
QUESTION_END_RE = re.compile(r"\\end\{practicequestion\}")
SOLUTIONS_BEGIN_RE = re.compile(r"\\begin\{practicesolutions\}")
SOLUTIONS_END_RE = re.compile(r"\\end\{practicesolutions\}")
SOLUTION_BEGIN_RE = re.compile(
    r"\\begin\{practicesolution\}\s*\{([^{}]*)\}\s*\{([^{}]*)\}\s*\{([^{}]*)\}"
)
SOLUTION_END_RE = re.compile(r"\\end\{practicesolution\}")
PROBLEM_RE = re.compile(r"\\problem\b")

# A fragment may not pull in files, redefine the world, or end the document.
FORBIDDEN_RE = re.compile(
    r"\\(?:input|include|includeonly|usepackage|RequirePackage|documentclass"
    r"|write|write18|read|openout|closeout|immediate|catcode|csname|def|gdef"
    r"|edef|xdef|newcommand|renewcommand|providecommand|newwrite|loop|repeat"
    r"|tag|end\s*\{document\}|begin\s*\{document\})\b"
)

_ESC_BRACE_RE = re.compile(r"\\[{}]")

MIN_QUESTIONS = 3
MAX_QUESTIONS = 10

DIFFICULTIES = ("foundational", "standard", "challenging")
IMPORTANCE = ("1", "2", "3")


def _without_escaped_braces(text):
    return _ESC_BRACE_RE.sub("", text)


def brace_balance(text):
    """Net brace surplus after removing escaped braces ``\\{`` / ``\\}``."""
    stripped = _without_escaped_braces(text)
    return stripped.count("{") - stripped.count("}")


def _code(match):
    """Return (topic, difficulty, importance) from a begin-environment match."""
    return tuple(part.strip() for part in match.groups()[:3])


def _markers(text):
    """Return the structural markers in source order.

    Each element is ``(position, kind, payload)`` where kind is one of ``exp``,
    ``qb`` (question begin), ``qe``, ``sb`` (solutions block begin), ``se``,
    ``solb`` (solution begin), ``sole``.
    """
    markers = []
    for match in PRAC_EXP_RE.finditer(text):
        markers.append((match.start(), "exp", match.group(1).strip()))
    for match in QUESTION_BEGIN_RE.finditer(text):
        markers.append((match.start(), "qb", _code(match)))
    for match in QUESTION_END_RE.finditer(text):
        markers.append((match.start(), "qe", ""))
    for match in SOLUTIONS_BEGIN_RE.finditer(text):
        markers.append((match.start(), "sb", ""))
    for match in SOLUTIONS_END_RE.finditer(text):
        markers.append((match.start(), "se", ""))
    for match in SOLUTION_BEGIN_RE.finditer(text):
        markers.append((match.start(), "solb", _code(match)))
    for match in SOLUTION_END_RE.finditer(text):
        markers.append((match.start(), "sole", ""))
    markers.sort(key=lambda item: item[0])
    return markers


def _parse_structure(markers, errors, warnings):
    """Walk the markers; return (question_topics, solution_topics)."""
    questions = []
    solutions = []
    n = len(markers)
    i = 0

    if n and markers[0][1] != "exp":
        errors.append("the fragment must start with \\practiceexposition")

    exp_count = 0
    while i < n and markers[i][1] == "exp":
        exp_count += 1
        i += 1
    if exp_count == 0:
        errors.append("no \\practiceexposition{stem}{title} header before the content")
    elif exp_count > 1:
        warnings.append(
            f"{exp_count} \\practiceexposition headers (normally one per "
            f"chapter fragment)"
        )

    while i < n and markers[i][1] in ("qb", "qe"):
        if markers[i][1] != "qb":
            errors.append(
                "\\end{practicequestion} without a matching "
                "\\begin{practicequestion}"
            )
            i += 1
            continue
        code = markers[i][2]
        i += 1
        if i < n and markers[i][1] == "qe":
            i += 1
        else:
            errors.append(
                f"practicequestion {code[0]!r} is not closed before the next "
                f"environment"
            )
        questions.append(code)

    if i < n and markers[i][1] == "sb":
        i += 1
        while i < n and markers[i][1] in ("solb", "sole"):
            if markers[i][1] != "solb":
                errors.append(
                    "\\end{practicesolution} without a matching "
                    "\\begin{practicesolution}"
                )
                i += 1
                continue
            code = markers[i][2]
            i += 1
            if i < n and markers[i][1] == "sole":
                i += 1
            else:
                errors.append(
                    f"practicesolution {code[0]!r} is not closed before the next "
                    f"environment"
                )
            solutions.append(code)
        if i < n and markers[i][1] == "se":
            i += 1
        else:
            errors.append("\\begin{practicesolutions} is not closed")
    else:
        errors.append(
            "missing \\begin{practicesolutions} block after the questions"
        )

    if i < n:
        kinds = ", ".join(sorted({marker[1] for marker in markers[i:]}))
        errors.append(
            f"unexpected structural content after the solutions block: {kinds}"
        )

    if questions and solutions and len(questions) == len(solutions):
        if questions != solutions:
            warnings.append(
                "question and solution markers (topic/difficulty/importance) "
                "differ in order or wording"
            )
    return questions, solutions


def _check_codes(codes, env, errors, warnings):
    """Validate a list of (topic, difficulty, importance) triples."""
    for topic, difficulty, importance in codes:
        if not topic:
            warnings.append(f"{env} with an empty topic title")
        if difficulty not in DIFFICULTIES:
            errors.append(
                f"{env} {topic!r}: difficulty {difficulty!r} is not one of "
                f"{'/'.join(DIFFICULTIES)}"
            )
        if importance not in IMPORTANCE:
            errors.append(
                f"{env} {topic!r}: importance {importance!r} is not one of "
                f"{'/'.join(IMPORTANCE)}"
            )


def check_fragment_text(text, max_questions=MAX_QUESTIONS):
    """Return (errors, warnings) for one fragment's text.

    ``max_questions`` relaxes the per-fragment question cap for curated
    multi-chapter sets (e.g. a 20-question end-semester paper).
    """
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

    for stem, title in PRAC_EXP_RE.findall(text):
        if not stem.strip():
            errors.append("\\practiceexposition with an empty stem")
        if not title.strip():
            errors.append(f"\\practiceexposition {stem!r} with an empty title")

    questions, solutions = _parse_structure(_markers(text), errors, warnings)

    if not questions:
        errors.append("no practicequestion environment")
    elif len(questions) != len(solutions):
        errors.append(
            f"{len(questions)} question(s) but {len(solutions)} solution(s): "
            f"every question needs exactly one solution"
        )

    _check_codes(questions, "practicequestion", errors, warnings)
    _check_codes(solutions, "practicesolution", errors, warnings)

    problem_count = len(PROBLEM_RE.findall(text))
    if solutions and problem_count < len(solutions):
        errors.append(
            f"{len(solutions)} solution(s) but only {problem_count} "
            f"\\problem{{...}} restatement(s): every solution must restate its "
            f"problem"
        )

    if questions:
        if len(questions) < MIN_QUESTIONS:
            warnings.append(
                f"only {len(questions)} question(s); the guide asks for "
                f"{MIN_QUESTIONS}-{MAX_QUESTIONS} per exposition"
            )
        elif len(questions) > max_questions:
            warnings.append(
                f"{len(questions)} questions; the guide asks for at most "
                f"{max_questions} per exposition"
            )

    return errors, warnings


def check_file(path, strict=False, max_questions=MAX_QUESTIONS):
    """Return (ok, messages) for one fragment file."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        return False, [f"cannot read: {exc}"]
    errors, warnings = check_fragment_text(text, max_questions=max_questions)
    if strict:
        errors, warnings = errors + warnings, []
    messages = [f"ERROR: {e}" for e in errors] + [f"WARNING: {w}" for w in warnings]
    return not errors, messages


def _targets(path):
    p = Path(path)
    if p.is_dir():
        return sorted(p.rglob("*.practice.tex"))
    return [p]


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", help="a .practice.tex fragment or a directory of them")
    ap.add_argument("--strict", action="store_true",
                    help="treat warnings as failures")
    ap.add_argument("--max-questions", type=int, default=MAX_QUESTIONS,
                    help=f"per-fragment question cap (default {MAX_QUESTIONS})")
    args = ap.parse_args(argv)

    p = Path(args.path)
    if not p.exists():
        print(f"FAIL: {p} does not exist", file=sys.stderr)
        return 2
    targets = _targets(p)
    if not targets:
        print(f"FAIL: no .practice.tex fragments under {p}", file=sys.stderr)
        return 2

    failures = 0
    for target in targets:
        ok, messages = check_file(target, strict=args.strict,
                                  max_questions=args.max_questions)
        if ok and not messages:
            print(f"PASS {target.name}")
            continue
        for message in messages:
            print(f"{target.name}: {message}")
        if ok:
            print(f"PASS {target.name} (with warnings)")
        else:
            print(f"FAIL {target.name}")
            failures += 1

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
