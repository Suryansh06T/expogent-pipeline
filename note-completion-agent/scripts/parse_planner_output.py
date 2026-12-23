#!/usr/bin/env python3
"""Recover a manifest JSON object from a raw planner reply.

Usage:
    python3 scripts/parse_planner_output.py <raw_reply.txt> <manifest.json>

A reasoning model's reply may carry leaked ``<think>...</think>`` reasoning,
markdown code fences, or surrounding prose, and may be *truncated* mid-object
when the output budget runs out. This helper strips the noise, extracts the
outermost balanced ``{...}`` object (string-aware, so braces inside JSON
strings do not confuse it), and reports a truncated reply as a clear failure
rather than letting a half-manifest through. The planner subagent writes the
manifest straight to its file, so this is a recovery utility rather than a
pipeline step.

On success it writes the minified JSON to the manifest path and exits 0. On
failure it prints the reason to stderr and exits 1. No LLM, no network.
"""

import json
import re
import sys
from pathlib import Path

_THINK = re.compile(r"<think\b[^>]*>.*?</think\s*>", re.DOTALL | re.IGNORECASE)
_FENCE = re.compile(r"^\s*```.*?$", re.MULTILINE)


def strip_noise(text):
    text = _THINK.sub("", text)
    text = _FENCE.sub("", text)
    return text


def extract_object(text):
    """Return the outermost balanced ``{...}`` substring, or raise ValueError."""
    start = text.find("{")
    if start < 0:
        raise ValueError("no '{' found in planner reply")
    depth = 0
    in_str = False
    escaped = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    raise ValueError("planner reply is truncated: no balanced closing '}'")


def main(argv):
    if len(argv) != 2:
        print("usage: python3 scripts/parse_planner_output.py "
              "<raw_reply.txt> <manifest.json>", file=sys.stderr)
        return 2
    raw_path, out_path = argv

    try:
        raw = Path(raw_path).read_text(encoding="utf-8")
    except OSError as exc:
        print(f"ERROR: cannot read planner reply: {exc}", file=sys.stderr)
        return 1

    try:
        obj_text = extract_object(strip_noise(raw))
        data = json.loads(obj_text)
    except (ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: planner reply is not usable JSON: {exc}", file=sys.stderr)
        return 1

    if not isinstance(data, dict):
        print("ERROR: planner reply is not a JSON object", file=sys.stderr)
        return 1

    Path(out_path).write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    sections = data.get("sections", [])
    items = sum(len(s.get("items", [])) for s in sections)
    print(f"OK: parsed manifest '{data.get('chapter_title', '')}' "
          f"({len(sections)} sections, {items} items) -> {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
