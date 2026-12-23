# Cost and quality

This page explains how to measure the pipeline's cost, what the current
cost-control policy is, and how quality is gated when a cheaper configuration is
proposed. It is deliberately concrete: the numbers below come from OpenCode's
session store, not from estimates.

## TL;DR

- Cost is dominated by reasoning tokens, not input context.
- The biggest safe levers are: disable thinking where judgement is bounded, use
  `variant: low` for mechanical subagents, keep the planner at `high`, resolve
  figures cheaply before calling the model, and avoid warning-driven repair
  loops.
- A cheaper run is only accepted if `tools/compare_chapters.py` and the
  deterministic validators still pass. Prose may differ; the skeleton and
  verdicts may not.
- The current production configuration is in
  `note-completion-agent/opencode.json` and `note-cramsheet-agent/opencode.json`.
  Measure it directly rather than assuming a historical row still applies.

## 1. Where the data lives

OpenCode persists every session and message in a SQLite database:

```text
${XDG_DATA_HOME:-$HOME/.local/share}/opencode/opencode.db
```

`~/.local/share/opencode/opencode.db` by default. Recent writes may still be in
the sidecar files `opencode.db-wal` and `opencode.db-shm`.

Relevant tables:

- **`session_v2`** — one row per session (orchestrator and every subagent).
  Carries the already-aggregated accounting:
  - `cost` — provider cost in USD (float);
  - `tokens_input`, `tokens_output`, `tokens_reasoning`,
    `tokens_cache_read`, `tokens_cache_write`;
  - `parent_id` — the parent session id; `NULL` for the orchestrator;
  - `agent`, `title`, `directory`, `time_created`, `time_updated`.
- **`message`** — one row per message; `data` is JSON with the same fields
  (`$.cost`, `$.tokens.input`, `$.tokens.output`, `$.tokens.reasoning`,
  `$.tokens.cache.read`, `$.tokens.cache.write`, `$.modelID`). Use it for
  per-message detail; `session_v2` is the convenient per-session rollup.

A subagent spawns a child session via the Task tool, so the whole task forms a
tree rooted at the orchestrator session. Walking `parent_id` gives every
subagent exactly once.

## 2. Read-only access

Open the database read-only so queries never mutate it:

```bash
DB="file:$HOME/.local/share/opencode/opencode.db?mode=ro"
sqlite3 -header -column "$DB" "SELECT COUNT(*) FROM session_v2;"
```

If a `?mode=ro` read looks stale or missing (the writer may hold the WAL), take
a consistent snapshot first:

```bash
tmp=$(mktemp -d)
cp "$HOME/.local/share/opencode/opencode.db" "$tmp/"
cp "$HOME/.local/share/opencode/opencode.db-wal" "$tmp/" 2>/dev/null || true
cp "$HOME/.local/share/opencode/opencode.db-shm" "$tmp/" 2>/dev/null || true
DB="file:$tmp/opencode.db?mode=ro"
```

## 3. Find the orchestrator (root) session

Pick the `parent_id IS NULL` session for the project directory, or the newest
one. Replace `<REPO>` with the absolute project path:

```bash
sqlite3 -header -column "$DB" "
SELECT id, agent, title, time_created
FROM session_v2
WHERE directory = '<REPO>'
  AND parent_id IS NULL
ORDER BY time_created DESC
LIMIT 5;"
```

The orchestrator session id also appears in
`~/.local/share/opencode/log/opencode.log` on the `message=created` line as
`parentID=ses_<ROOT>`. That creation line reports `cost=0` and zero tokens; it is
not a usage record. Use the database for costs.

```bash
ROOT=ses_<orchestrator-session-id>
```

## 4. The core query: every session under a root

A recursive CTE walks the `parent_id` tree and lists each session with its
rolled-up cost and tokens:

```bash
sqlite3 -header -column "$DB" "
WITH RECURSIVE tree(id) AS (
  SELECT '$ROOT'
  UNION ALL
  SELECT s.id FROM session_v2 s JOIN tree t ON s.parent_id = t.id
)
SELECT
  t.id,
  COALESCE(s.agent, '(main)') AS agent,
  substr(s.title, 1, 50)     AS title,
  ROUND(s.cost, 6)           AS cost_usd,
  s.tokens_input             AS tin,
  s.tokens_output            AS tout,
  s.tokens_reasoning         AS trea,
  s.tokens_cache_read        AS tcr,
  s.tokens_cache_write       AS tcw
FROM tree t
LEFT JOIN session_v2 s ON s.id = t.id
ORDER BY s.time_created;"
```

## 5. Aggregation queries

### Grand total

```bash
sqlite3 -header -column "$DB" "
WITH RECURSIVE tree(id) AS (
  SELECT '$ROOT' UNION ALL
  SELECT s.id FROM session_v2 s JOIN tree t ON s.parent_id = t.id
)
SELECT
  ROUND(SUM(s.cost), 6)     AS total_cost_usd,
  SUM(s.tokens_input)       AS tin,
  SUM(s.tokens_output)      AS tout,
  SUM(s.tokens_reasoning)   AS trea,
  SUM(s.tokens_cache_read)  AS tcr,
  SUM(s.tokens_cache_write) AS tcw
FROM tree t JOIN session_v2 s ON s.id = t.id;"
```

### By role/agent

```sql
WITH RECURSIVE tree(id) AS (
  SELECT '$ROOT' UNION ALL
  SELECT s.id FROM session_v2 s JOIN tree t ON s.parent_id = t.id
)
SELECT COALESCE(s.agent, '(main)') AS agent,
       COUNT(*) AS sessions,
       ROUND(SUM(s.cost), 6) AS cost_usd,
       SUM(s.tokens_input) AS tin,
       SUM(s.tokens_output) AS tout,
       SUM(s.tokens_reasoning) AS trea,
       SUM(s.tokens_cache_read) AS tcr,
       SUM(s.tokens_cache_write) AS tcw
FROM tree t JOIN session_v2 s ON s.id = t.id
GROUP BY 1
ORDER BY cost_usd DESC;
```

### By chapter

Derive the chapter from the title and adapt the `LIKE` patterns:

```sql
WITH RECURSIVE tree(id) AS (
  SELECT '$ROOT' UNION ALL
  SELECT s.id FROM session_v2 s JOIN tree t ON s.parent_id = t.id
)
SELECT
  CASE
    WHEN s.parent_id IS NULL THEN 'orchestrator'
    WHEN s.title LIKE '%QC01%' THEN 'QC01'
    WHEN s.title LIKE '%QC02%' THEN 'QC02'
    WHEN s.title LIKE '%QC03%' THEN 'QC03'
    ELSE 'other'
  END AS chapter,
  COUNT(*) AS sessions,
  ROUND(SUM(s.cost), 6) AS cost_usd,
  SUM(s.tokens_input) AS tin,
  SUM(s.tokens_output) AS tout,
  SUM(s.tokens_reasoning) AS trea,
  SUM(s.tokens_cache_read) AS tcr
FROM tree t JOIN session_v2 s ON s.id = t.id
GROUP BY 1
ORDER BY cost_usd DESC;
```

Add `s.agent` to `GROUP BY 1, 2` for chapter × role. A single chapter total:

```sql
WITH RECURSIVE tree(id) AS (
  SELECT '$ROOT' UNION ALL
  SELECT s.id FROM session_v2 s JOIN tree t ON s.parent_id = t.id
)
SELECT ROUND(SUM(s.cost), 6)
FROM tree t JOIN session_v2 s ON s.id = t.id
WHERE s.title LIKE '%QC02%';
```

## 6. Interpretation notes

- `cost` is what the provider charges, in USD, for the `provider/model` recorded
  per message. It is not token count × a local price table.
- `tokens_cache_read` is normally billed far below fresh input. Large cache-read
  counts are expected and cheap.
- `tokens_reasoning` is reported separately from `tokens_output`; for reasoning
  models it can exceed output.
- `tokens_cache_write` is often `0` (this provider does not bill it).
- Total `cost` is live while any session in the tree is running. Two queries
  minutes apart differ. Capture a snapshot while idle for a reproducible figure.
- A subagent retried N times appears as N child sessions, so retry overhead is
  directly visible.
- Cost alone is not a result. Pair every measurement with the structural and
  validator gate described below.

## 7. Historical snapshot: `Vam/VamInput/QC/*`

Root session `ses_ef7f4d160ffegNxIChFFkDr31I`, directory
`<REPO>`, title "Expositions of
Vam/VamInput/QC/*". Model `deepseek/deepseek-flash`. 46 sessions: 1
orchestrator + 45 subagents. Values were captured live and are approximate.

### Grand total

| Metric | Value |
| --- | --- |
| Cost | **$0.681514** |
| Input tokens | 973,332 |
| Output tokens | 212,380 |
| Reasoning tokens | 621,026 |
| Cache read | 11,823,616 |
| Cache write | 0 |

### By role

| Agent | Sessions | Cost | Input | Output | Reasoning | Cache read |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| note-writer | 23 | $0.261251 | 121,209 | 84,924 | 303,204 | 3,397,632 |
| note-planner | 5 | $0.119099 | 252,528 | 33,132 | 98,088 | 829,312 |
| note-figure | 9 | $0.103146 | 127,964 | 19,019 | 112,075 | 1,764,992 |
| orchestrator | 1 | $0.084463 | 250,799 | 35,832 | 22,220 | 4,003,840 |
| note-ingest | 3 | $0.056621 | 42,764 | 21,816 | 61,247 | 122,752 |
| note-visual | 3 | $0.038467 | 108,363 | 9,294 | 20,542 | 1,436,928 |
| note-cram | 3 | $0.018468 | 69,705 | 8,363 | 3,650 | 268,160 |

### By chapter

| Chapter | Sessions | Cost | Input | Output | Reasoning | Cache read |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| QC02 | 19 | $0.254283 | 253,576 | 65,032 | 282,033 | 2,669,056 |
| QC01 | 15 | $0.222360 | 239,472 | 73,642 | 216,284 | 4,161,280 |
| QC03 | 12 | $0.120409 | 229,485 | 37,874 | 100,489 | 989,440 |
| orchestrator | 1 | $0.084463 | 250,799 | 35,832 | 22,220 | 4,003,840 |

### Chapter × role

| Chapter | Role | Sessions | Cost |
| --- | --- | ---: | ---: |
| orchestrator | — | 1 | $0.084463 |
| QC01 | note-writer | 7 | $0.089610 |
| QC01 | note-figure | 4 | $0.060769 |
| QC01 | note-ingest | 1 | $0.022531 |
| QC01 | note-visual | 1 | $0.022479 |
| QC01 | note-planner | 1 | $0.020613 |
| QC01 | note-cram | 1 | $0.006359 |
| QC02 | note-writer | 10 | $0.136029 |
| QC02 | note-planner | 2 | $0.042185 |
| QC02 | note-figure | 4 | $0.038485 |
| QC02 | note-ingest | 1 | $0.019564 |
| QC02 | note-visual | 1 | $0.011147 |
| QC02 | note-cram | 1 | $0.006873 |
| QC03 | note-planner | 2 | $0.056302 |
| QC03 | note-writer | 6 | $0.035612 |
| QC03 | note-ingest | 1 | $0.014527 |
| QC03 | note-cram | 1 | $0.005235 |
| QC03 | note-visual | 1 | $0.004841 |
| QC03 | note-figure | 1 | $0.003892 |

### Observations

- `note-writer` was the largest subagent line item (23 of 45 sessions, roughly
  38% of subagent spend).
- QC02's writer cost was inflated by a section retried twice after returning
  without calling the `write` tool: two failed sessions
  ($0.019705 + $0.019723 = $0.039428) were pure waste.
- QC02 was the most expensive chapter, due to that retry plus a planner repair
  ($0.018541) and a deliberate rewrite ($0.020246).
- QC03 was cheapest despite the single priciest planner call ($0.044014): only
  one figure and six writers.
- Cache reads dominated token counts but were heavily discounted; reasoning
  tokens exceeded output tokens.

## 8. Historical ED05 A/B experiment

Harness:

- `tools/scratch_run.py` stages an isolated root under
  `/tmp/opencode/ab/<STEM>-<label>` with the input, prior chapter, and a pristine
  figure library;
- `tools/cost_report.py` prints the per-stage table from `opencode.db`;
- `tools/compare_chapters.py --soft` gates the deterministic validators and page
  delta.

Each candidate is an independent stochastic run, so the skeleton differs
run-to-run; only the validators are hard gates.

| Run | Configuration | Cost | vs base | Pages | Items | Gaps | Links | Warnings |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | unmodified | **$0.1572** | — | 12 | 32 | 8/8 | 58 | 0 |
| t2 | thinking off: orchestrator/figure/cram | $0.0868 | −44.8% | 12 | 34 | 10/10 | 66 | 0 |
| t1t2 | t2 + Tier-1 checker/self-heal | $0.0897 | −42.9% | 14 | 41 | 8/8 | 95 | 0 |
| efflow | t1t2 + `variant: low` on planner/writer/ingest/visual | **$0.0823** | **−47.6%** | 12 | 31 | 6/6 | 58 | 0 |

Baseline waste removed by the changes:

- a figure agent that reasoned ~32k tokens into the output cap and wrote
  nothing (retried once, $0.046);
- a planner repair pass ($0.016);
- writer repairs ($0.018).

`efflow` cut per-writer reasoning from ~7.1k to ~3.1k tokens/session and
eliminated the writer figure failures. A page-3 prose spot-check (baseline vs
`efflow`) was equivalent.

> **Current policy note.** The planner was subsequently returned to `high`
> effort for quality. Treat the `efflow` row as a measured lower bound, not as
> the current configuration. Measure the current config directly before quoting
> a cost.

### How reasoning is controlled in OpenCode

Two independent levers were verified by intercepting the actual HTTP request
body sent to the provider:

- **On/off:** agent `"options": { "thinking": { "type": "disabled" } }` makes
  the request carry `thinking:{type:"disabled"}` and
  `tokens_reasoning = 0`. `budget_tokens` is ignored; only `type` matters.
- **Effort level:** define model `variants` (name → request-body overrides) and
  select one per agent with `"variant": "<name>"`. OpenCode emits a top-level
  `reasoning_effort` (for example `low`). `options: { "reasoning_effort": ... }`
  is silently dropped by the `@ai-sdk/openai-compatible` adapter; only
  `thinking` passes through `options`.

```jsonc
"provider": { "deepseek": { "models": { "deepseek-flash": {
  "interleaved": { "field": "reasoning_content" },
  "limit": { "context": 131072, "output": 65536 },
  "variants": {
    "low":    { "reasoningEffort": "low" },
    "medium": { "reasoningEffort": "medium" },
    "high":   { "reasoningEffort": "high" },
    "max":    { "reasoningEffort": "max" }
  }
}}}}
// agent: { "variant": "low" }  or  { "options": { "thinking": { "type": "disabled" } } }
```

`GET https://api.deepseek.com/models` reported `deepseek-flash` as DeepSeek
V4.1-Flash with a 1,048,576-token context and 393,216-token max output. The
local `limit.context`/`limit.output` values intentionally clamp below the
model's real limits; the old 32,768 output cap let a high-effort figure agent
truncate.

## 9. Current cost and quality policy

### Effort assignments

Current `note-completion-agent/opencode.json`:

| Agent | Setting | Rationale |
| --- | --- | --- |
| `note-completion` | thinking disabled | Scheduling and deterministic checks |
| `note-planner` | `variant: high` | The manifest is the highest-leverage artifact; a bad plan is expensive downstream |
| `note-writer` | `variant: low` | Bounded, well-specified section prose |
| `note-ingest` | `variant: low` | Mechanical multimodal transcription |
| `note-figure` | thinking disabled | Iterative compile/check loop provides the feedback |
| `note-visual` | `variant: low` | Bounded layout inspection |
| `note-practice` | thinking disabled | Bounded by the completed chapter |
| `note-paper-scout` | `variant: low` | Advisory style digest only |
| `note-pdf` / `note-practice-pdf` | default | Only run on a compile failure |

Current `note-cramsheet-agent/opencode.json` disables thinking for `note-cram`
and `note-cram-curator`; their work is bounded by the fragments.

### Figure cost

Only free-form figures cost a model call. The resolver tries, in order:

1. exact library reuse;
2. a parameterized template (explicit, safely inferred, or auto-safe);
3. fuzzy library reuse at token Jaccard ≥ `0.82` with at least 6 tokens;
4. free-form design.

The fuzzy threshold is deliberately high: a wrong reused figure is worse than a
paid call because it silently damages the exposition. See [Figures](figures.md).

### Repair policy

Warnings are advisory. Only hard errors trigger a repair, and repairs edit only
the named block/item/figure. This avoids the earlier failure mode where a
warning-driven rewrite loop increased cost and churned prose. `check_section.py
--json` separates `errors` from `warnings` precisely so the orchestrator can
make that distinction.

### Output cap

The local output cap is 65,536 tokens. The previous 32,768 cap caused a
high-effort figure agent to truncate. Keep the cap high enough that a bounded
generation cannot run into it, but do not confuse a larger cap with a reason to
generate more.

### Context limit

Track E asked whether `limit.context: 131072` is too tight. It is not, and the
question is closed as a no-op:

- The largest raw transcript in the corpus was
  `Output/CM/CM06/CM06.ingested.md` at 24,528 bytes, roughly 7k tokens.
- The model supports 1,048,576 tokens; the local clamp is 131,072, roughly 18×
  the biggest input the pipeline sees.
- Agents receive bounded briefs and digests, not full documents.

Context is not a cost or quality driver here; spend is dominated by reasoning
tokens.

## 10. Quality gates

A cost change is accepted only if all of these hold:

| Gate | Command | Requirement |
| --- | --- | --- |
| Deterministic self-tests | `python3 note-completion-agent/scripts/selftest.py` | 69/69 pass |
| Lint | `ruff check .` | Clean |
| Byte-compilation | `python3 -m compileall ...` | Clean |
| Manifest validation | `python3 tools/migrate_manifests.py Output Vam/Output --json` | Every live manifest valid, no unexpected changes |
| Structural parity | `python3 tools/compare_chapters.py --soft --stem <STEM> --a <base> --b <candidate>` | Validators pass and page delta is within tolerance; skeleton differences are reported for review |
| Manual inspection | Render the PDF | No new overflow, collision, or unreadable figure |

`compare_chapters.py` always allows prose to differ. In `--soft` mode it gates
the deterministic validators and page delta, and reports skeleton differences
rather than failing: independent stochastic runs can legitimately plan a
different number of items. In strict mode it also requires an identical section
order, anchor multiset, callout counts, link set, and figure set. Use soft for
model/variant A/B; use strict when the change is deterministic, and review every
reported skeleton difference rather than ignoring it.

The chapter checkers (`validate_manifest.py`, `check_section.py`,
`verify_output.py`) are the same gates the pipeline uses, so a candidate that
passes A/B is not being held to a weaker standard.

## 11. Reproducing an A/B

```bash
# Stage and run the baseline
python3 tools/scratch_run.py ED05 --label baseline --run --timeout 3600
python3 tools/cost_report.py --match ED05

# Apply a candidate change, then run the treatment
python3 tools/scratch_run.py ED05 --label candidate --run --timeout 3600
python3 tools/cost_report.py --match ED05 --all

# Compare structure and validators
python3 tools/compare_chapters.py --stem ED05 \
  --a /tmp/opencode/ab/ED05-baseline \
  --b /tmp/opencode/ab/ED05-candidate --soft
```

The scratch root is isolated; the real `Output/` and `Exposition/` are not
touched. `cost_report.py --dir` can read a specific scratch run directory.

## 12. Preprocessing A/B (opt-in, default off)

`preprocess_pages.py` is a conservative ImageMagick pass over ingest renders:
`auto-orient`, a 1% contrast stretch, and a small-fuzz blank-margin trim with a
blank-page guard; colour is kept. It is wired into the orchestrator as a
best-effort step and is **opt-in**: it is a no-op
(`PREPROCESSED= 0 skipped=disabled`) unless `EXPOGENT_PREPROCESS=1`.

Measured full-pipeline, two chapters, control vs treatment, isolated scratch
roots:

| Chapter | Arm | End-to-end | note-ingest | Illegible / `[?]` | Gate |
| --- | --- | ---: | ---: | --- | --- |
| QM08 | control | $0.0899 | $0.0052 | 1 / 7 | PASS |
| QM08 | preprocess | $0.0867 | $0.0032 | 0 / 9 | PASS |
| LA15 | control | $0.0819 | $0.0030 | 0 / 3 | PASS |
| LA15 | preprocess | $0.0643 | $0.0029 | 1 / 6 | PASS |

- Combined ingest: **−26%** (almost entirely QM08).
- Combined end-to-end: **−12%**, but confounded: the LA15 control needed a
  $0.0105 `note-pdf` repair the treatment did not, and figure/planner spend
  wandered between independent runs. Ingest-only LA15 was flat (−3%).
- Quality parity held (`compare_chapters.py --soft`: PASS both chapters), but
  transcription fidelity was mixed: fewer illegibles on QM08, more `[?]` on
  both, fewer `[diagram:]` blocks on both (2→1).
- The margin trim was a no-op on these full-bleed renders
  (`2481x3482 → 2481x3482`); the only active op was the contrast stretch.

**Conclusion:** no reliable cost win and a possible small fidelity cost at this
sample size, so production keeps the untouched renders. The tool, its
blank-page guard, and its three self-tests remain available behind
`EXPOGENT_PREPROCESS=1` for a larger ingest-only A/B before any default change.

## 13. Cost checklist for a change

- [ ] I measured the current baseline, not a historical row.
- [ ] I changed one lever at a time where possible.
- [ ] The change does not add a model call to a deterministic path.
- [ ] Warnings still do not trigger repairs.
- [ ] Figure reuse stays conservative.
- [ ] `compare_chapters.py --soft` passes.
- [ ] All deterministic validators pass.
- [ ] I inspected at least one rendered PDF page.
- [ ] I recorded the before/after cost and the quality gate results.

## 14. Caveats

- Provider prices and model capabilities change; re-measure before making a
  budget claim.
- A/B runs are stochastic. One run is evidence, not proof; repeat when the
  decision is expensive.
- Cost is not quality. A cheaper run that loses a proof step or reuses the
  wrong figure is a regression.
- The historical tables above are snapshots, not current guarantees.
