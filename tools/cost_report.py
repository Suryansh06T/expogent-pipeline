#!/usr/bin/env python3
"""Report per-stage token/cost totals for a note-completion pipeline run.

Reads the authoritative opencode SQLite database (read-only) and walks the
`session_v2` session tree of one pipeline run, aggregating tokens and cost per
agent. This
is the measurement half of the cost-reduction harness: run it before and after
a change to see exactly which stage got cheaper (or more expensive).

Usage:
    python3 tools/cost_report.py --session <id>
    python3 tools/cost_report.py --match ED05          # newest run mentioning ED05
    python3 tools/cost_report.py --match ED05 --all    # every matching run
    python3 tools/cost_report.py --list --limit 20     # recent pipeline roots
    python3 tools/cost_report.py --match ED05 --json

Options:
    --db PATH        opencode database (default: $HOME/.local/share/opencode/opencode.db)
    --match TEXT     find a run by substring of any session title in its tree
    --session ID     analyze the tree rooted at this session id
    --all            with --match, report every matching root (not just newest)
    --list           list recent pipeline-root sessions and exit
    --limit N        rows for --list (default 15)
    --json           emit one JSON object instead of a text table
    --top N          keep only the N most expensive agents (0 = all)

A "pipeline root" is a session with no parent that has at least one descendant
whose agent starts with `note-`. Sub-sessions are matched on their title, which
lets us find a chapter run even when the root title does not name the chapter
(the QC run, for example, is titled after its directory).

Costs come from the `cost` column opencode writes per session; the token
breakdown is informational and is priced with the catalog rates passed via
--in-price/--out-price/--cache-read-price (USD per 1M tokens).
"""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

DEFAULT_DB = Path.home() / ".local" / "share" / "opencode" / "opencode.db"

# deepseek/deepseek-flash catalog rates, USD per 1M tokens.
DEFAULT_PRICES = {"input": 0.15, "output": 0.60, "cache_read": 0.003,
                  "cache_write": 0.0}

ROOT_CTE = """
WITH RECURSIVE tree(id) AS (
    SELECT :root
    UNION ALL
    SELECT s.id FROM session_v2 s JOIN tree t ON s.parent_id = t.id
)
"""


def connect(db_path):
    if not Path(db_path).is_file():
        sys.exit(f"ERROR: database not found: {db_path}")
    uri = f"file:{db_path}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def top_ancestor(conn, session_id):
    row = conn.execute(
        "WITH RECURSIVE up(id, parent_id) AS ("
        "  SELECT id, parent_id FROM session_v2 WHERE id = ?"
        "  UNION ALL"
        "  SELECT s.id, s.parent_id FROM session_v2 s JOIN up ON s.id = up.parent_id"
        ") SELECT id FROM up WHERE parent_id IS NULL OR parent_id = '' LIMIT 1",
        (session_id,),
    ).fetchone()
    return row["id"] if row else session_id


def run_roots(conn, match, kind):
    """Roots of every run whose tree contains a session title with `match`.

    A chapter run and a cramsheet run can both mention the same stem (the cram
    subagent is titled "Extract <STEM> cramsheet"), so `kind` disambiguates:
    `chapter` drops cramsheet roots, `cram` keeps only them, `all` keeps both.
    """
    rows = conn.execute(
        "SELECT id FROM session_v2 WHERE title LIKE ?", (f"%{match}%",)
    ).fetchall()
    roots = {}
    for row in rows:
        root = top_ancestor(conn, row["id"])
        roots[root] = roots.get(root, 0) + 1
    if kind == "all":
        return roots
    out = {}
    for root in roots:
        agent = conn.execute(
            "SELECT agent FROM session_v2 WHERE id = ?", (root,)
        ).fetchone()["agent"]
        is_cram = agent == "cramsheet" or agent == "cramsheet-orchestrator"
        if (kind == "cram") == is_cram:
            out[root] = roots[root]
    return out


def roots_in_dir(conn, directory, kind="chapter"):
    """Newest roots of runs whose working directory is `directory`.

    Scratch A/B runs are launched with cwd set to an isolated root, so this is
    the reliable way to find exactly the run that just happened.
    """
    rows = conn.execute(
        "SELECT id, agent FROM session_v2"
        " WHERE directory = ? AND (parent_id IS NULL OR parent_id = '')",
        (str(directory),),
    ).fetchall()
    out = {}
    for row in rows:
        is_cram = row["agent"] in ("cramsheet", "cramsheet-orchestrator")
        if kind != "all" and (kind == "cram") != is_cram:
            continue
        out[row["id"]] = 1
    return out


def list_roots(conn, limit):
    rows = conn.execute(
        "SELECT s.id, s.agent, s.title, s.cost, s.time_created"
        " FROM session_v2 s"
        " WHERE (s.parent_id IS NULL OR s.parent_id = '')"
        " AND EXISTS (SELECT 1 FROM session_v2 c WHERE c.parent_id = s.id"
        "             AND c.agent LIKE 'note-%')"
        " ORDER BY s.time_created DESC LIMIT ?",
        (limit,),
    ).fetchall()
    return [dict(r) for r in rows]


def analyze(conn, root):
    rows = conn.execute(
        ROOT_CTE
        + "SELECT s.agent AS agent, COUNT(*) AS sessions,"
        " SUM(s.tokens_reasoning) AS reasoning,"
        " SUM(s.tokens_input) AS input,"
        " SUM(s.tokens_output) AS output,"
        " SUM(s.tokens_cache_read) AS cache_read,"
        " SUM(s.tokens_cache_write) AS cache_write,"
        " SUM(s.cost) AS cost"
        " FROM tree t JOIN session_v2 s ON s.id = t.id"
        " GROUP BY s.agent ORDER BY cost DESC",
        {"root": root},
    ).fetchall()
    stages = [dict(r) for r in rows]
    for s in stages:
        for k in ("reasoning", "input", "output", "cache_read",
                  "cache_write"):
            s[k] = s[k] or 0
        s["cost"] = s["cost"] or 0.0
    total = sum(s["cost"] for s in stages)
    tokens = {k: sum(s[k] for s in stages)
              for k in ("reasoning", "input", "output", "cache_read",
                        "cache_write")}
    meta = conn.execute(
        "SELECT id, agent, title, time_created FROM session_v2 WHERE id = ?",
        (root,),
    ).fetchone()
    return {
        "root": root,
        "agent": meta["agent"],
        "title": meta["title"],
        "created": meta["time_created"],
        "total_cost": total,
        "tokens": tokens,
        "stages": stages,
    }


def enrich(report, prices):
    priced = {
        "input": report["tokens"]["input"] / 1e6 * prices["input"],
        "output": (report["tokens"]["output"]
                   + report["tokens"]["reasoning"]) / 1e6 * prices["output"],
        "cache_read": (report["tokens"]["cache_read"] / 1e6
                       * prices["cache_read"]),
        "cache_write": (report["tokens"]["cache_write"] / 1e6
                        * prices["cache_write"]),
    }
    report["priced"] = priced
    return report


def fmt_tokens(n):
    return f"{n:,}" if n < 1e6 else f"{n/1e6:.2f}M"


def print_report(report, top):
    stages = report["stages"]
    if top:
        stages = stages[:top]
    print(f"run:    {report['root']}")
    print(f"agent:  {report['agent']}   title: {report['title']}")
    print(f"{'stage':<18}{'sess':>5}{'reason':>10}{'input':>10}"
          f"{'output':>9}{'cache_r':>10}{'cost$':>10}{'%':>7}")
    print("-" * 79)
    total = report["total_cost"] or 1.0
    for s in stages:
        print(f"{s['agent']:<18}{s['sessions']:>5}"
              f"{fmt_tokens(s['reasoning']):>10}"
              f"{fmt_tokens(s['input']):>10}"
              f"{fmt_tokens(s['output']):>9}"
              f"{fmt_tokens(s['cache_read']):>10}"
              f"{s['cost']:>10.4f}{100*s['cost']/total:>6.1f}%")
    print("-" * 79)
    t = report["tokens"]
    print(f"{'TOTAL':<18}{sum(s['sessions'] for s in report['stages']):>5}"
          f"{fmt_tokens(t['reasoning']):>10}{fmt_tokens(t['input']):>10}"
          f"{fmt_tokens(t['output']):>9}{fmt_tokens(t['cache_read']):>10}"
          f"{report['total_cost']:>10.4f}{100:>6.0f}%")
    p = report.get("priced")
    if p:
        print(f"priced:  input ${p['input']:.4f}  output+reason "
              f"${p['output']:.4f}  cache_read ${p['cache_read']:.4f}"
              f"  => ${sum(p.values()):.4f}")


def main(argv):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default=str(DEFAULT_DB))
    ap.add_argument("--session")
    ap.add_argument("--match")
    ap.add_argument("--dir", help="working directory of a scratch A/B run")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--kind", choices=("chapter", "cram", "all"),
                    default="chapter",
                    help="which run kind --match searches (default: chapter)")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--limit", type=int, default=15)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--top", type=int, default=0)
    ap.add_argument("--in-price", type=float, default=DEFAULT_PRICES["input"])
    ap.add_argument("--out-price", type=float, default=DEFAULT_PRICES["output"])
    ap.add_argument("--cache-read-price", type=float,
                    default=DEFAULT_PRICES["cache_read"])
    args = ap.parse_args(argv)

    prices = {"input": args.in_price, "output": args.out_price,
              "cache_read": args.cache_read_price, "cache_write": 0.0}
    conn = connect(args.db)

    if args.list:
        for r in list_roots(conn, args.limit):
            print(f"{r['id']}  ${r['cost']:.4f}  {r['agent']:<16} "
                  f"{r['title'][:50]}")
        return 0

    if args.session:
        roots = {args.session: 1}
    elif args.match:
        roots = run_roots(conn, args.match, args.kind)
    elif args.dir:
        roots = roots_in_dir(conn, args.dir, args.kind)
    else:
        ap.error("one of --session, --match, --dir, or --list is required")

    if not roots:
        print("no matching pipeline run found", file=sys.stderr)
        return 1

    ordered = sorted(
        roots,
        key=lambda rid: conn.execute(
            "SELECT time_created FROM session_v2 WHERE id = ?", (rid,)
        ).fetchone()["time_created"],
        reverse=True,
    )
    if not args.all:
        ordered = ordered[:1]

    reports = []
    for root in ordered:
        rep = enrich(analyze(conn, root), prices)
        reports.append(rep)
        if not args.json:
            print_report(rep, args.top)
            if root != ordered[-1]:
                print()

    if args.json:
        print(json.dumps(reports, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
