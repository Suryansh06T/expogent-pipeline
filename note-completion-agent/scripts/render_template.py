#!/usr/bin/env python3
"""Render a parameterized figure archetype to LaTeX.

Usage:
  python3 scripts/render_template.py --catalog [--json]
  python3 scripts/render_template.py <template> <params.json>
      [--engine ENGINE] [--out PATH]

`params.json` is a JSON object of template parameters. With no --out the
snippet is written to stdout. Exit 0 on success, 1 on a template/parameter
error, 2 on a usage error.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from figure_templates import catalog, catalog_text, render  # noqa: E402
from figure_templates._util import TemplateError  # noqa: E402


def render_figure(fig, engine=None):
    """Render one manifest figure dict; raises TemplateError/KeyError."""
    name = fig.get("template", "")
    if not name:
        raise TemplateError("figure has no 'template'")
    return render(name, fig.get("params", {}), engine or fig.get("engine"))


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("template", nargs="?")
    parser.add_argument("params", nargs="?")
    parser.add_argument("--engine")
    parser.add_argument("--out")
    parser.add_argument("--catalog", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if args.catalog:
        data = catalog()
        if args.json:
            print(json.dumps(data, indent=2))
        else:
            print(catalog_text())
        return 0

    if not args.template or not args.params:
        print("ERROR: need <template> <params.json> or --catalog",
              file=sys.stderr)
        return 2
    try:
        params = json.loads(Path(args.params).read_text(encoding="utf-8"))
        if not isinstance(params, dict):
            raise TemplateError("params.json must hold a JSON object")
        snippet = render(args.template, params, args.engine)
    except KeyError:
        print(f"ERROR: unknown template {args.template!r}", file=sys.stderr)
        return 1
    except TemplateError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.out:
        Path(args.out).write_text(snippet, encoding="utf-8")
    else:
        sys.stdout.write(snippet)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
