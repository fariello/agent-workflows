---
id: 74fes-qeh57
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/74fes-qeh57.jsonl; use `aw show 74fes-qeh57`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Re-measure HEAD reach for the 319 budget-exhausted keys and build the probe queue

## Concern

Backlog `38fow-qok99` carries 319 production keys whose final verdict in `73zom-mat56` `## Rollup mutation results` is `budget-exhausted`: Order 05 `90hiw-yim46` of Set `trimcarry` stopped starting probes once cumulative wall time reached its 10,800s cap (10833.66s, `73zom-mat56` `## Rollup mutation totals`). Their reach classes were measured at HEAD `86f0d88d` (`73zom-mat56` `## Key reach`), and HEAD has moved: `git diff --stat 86f0d88d 476c7b7bd -- agent_workflows` reports 25 production files changed, and 79 of the 319 keys live in those files, so the old reach is stale for a quarter of the queue. The old probe also used whole surviving test FILES as the selection, which is what exhausted the budget: the 292 `reached` keys' file selections total 104,864 collected tests, while the contexts that actually reach them total 25,601 (`73zom-mat56` `## All Candidate Production Keys` `Surviving Contexts`).

## Scope

IN: create the Set `trimprobe` findings doc; run one full `tests/` coverage baseline at HEAD; for each of the 319 keys record its reach class, a valid mutation operator, its reaching test node ids count, its surviving test files, an estimated probe cost, and its assigned partition (Order 02, Order 03, Order 04, or a no-probe final verdict); commit the doc. OUT: any mutation probe (Orders 02 to 04); filing (Order 05); any code or test edit.

## Goal

A committed, HEAD-current probe queue for all 319 keys, partitioned so `P2`'s estimated survivor cost is at most 7,200s (leaving headroom under Order 02's 10,800s cap for fallbacks and controls) and `P3`'s estimated cost is measured and reported against Order 03's cap, so no key ends `budget-exhausted` for lack of planning a second time, and any residual overflow risk is visible in the doc before Orders 02 and 03 run.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Inputs and baseline

- [x] E-01 Create the doc with `aw research new --kind findings --set trimprobe --order 1 --slug budget-probe --summary "HEAD reach, probe queue and mutation verdicts for the 319 38fow-qok99 budget-exhausted keys" --apply`. Write `## Inputs`: `git rev-parse HEAD`; the key list extracted from `73zom-mat56` `## Rollup mutation results` as every row whose `Final verdict` cell is `budget-exhausted` (count MUST be 319), with each row's `Operator` cell; the distinct module count of those keys (measured at authoring as 79 modules, not the 54 the backlog body states; record the measured value and the discrepancy); and paste `git diff --stat 86f0d88d HEAD -- agent_workflows tests | tail -1`. Save the extracted key list as `.aw/state/trimprobe-74fes-qeh57/keys.tsv` (gitignored scratch).
  - Depends on: none
  - Expected outcome: the doc exists with `## Inputs`; the extracted count is 319.
  - Execution state: performed

- [x] E-02 Run `python3 tools/replay_coverage_diff.py baseline --out .aw/state/trimprobe-74fes-qeh57/base -- tests/` and paste its full stdout (`head`, `xdist`, `functions`, `subprocess_only`, `wall_s`) under `## Baseline`. Confirm its `head` equals the E-01 HEAD. Then run `python3 -m pytest -o addopts= -q --collect-only -p no:randomly -m "not slow and not livecorpus" tests/ > .aw/state/trimprobe-74fes-qeh57/collect.txt` and paste its final summary line; this one collection maps each reaching test function to its collected item count (parametrized instances included).
  - Depends on: E-01
  - Expected outcome: `baseline.json` and `collect.txt` exist under `.aw/state/trimprobe-74fes-qeh57/`; heads match.
  - Execution state: performed

### Task group 2: Classification and partition

- [x] E-03 With a scratch script under `.aw/state/trimprobe-74fes-qeh57/` (paste its source under `## Method`), classify every key in this order: `key-gone` when the module file is absent at HEAD or `tools.replay_coverage_diff.extract_functions` finds no span for the qualname in the HEAD module (final verdict, no probe); OPERATOR CHECK: when `tools.mutation_probe.apply_operator(<HEAD source>, <qualname>, <operator>)` returns `None`, replace the operator with the first entry of `tools.mutation_probe.OPERATORS` it accepts and record both, and if none is accepted the key is final `unprovable` with reason `no applicable operator`; `unguarded-unreached` when the key is absent from `baseline.json` (final verdict; Reason cell "unreached by the non-slow selection at <E-01 HEAD>", since `slow`/`livecorpus` are excluded, `31peb-zix81` `## Method`); `subprocess-only` when `subprocess_only` is true (partition `P4`); otherwise `reached`. For every key record its CONTROL FILE as below. For each `reached` key derive its NODE-ID selection by mapping every context (`tests.<module>[.<Class>].<test>`) to `tests/<module>.py[::<Class>]::<test>` with the longest-existing-file-prefix rule of `tools.mutation_probe._node_id_to_selector` (pass `"<module part>::<test>"` and the repo root, splitting the context at its last dot), its collected item count `N` (the number of `collect.txt` lines equal to a selector or equal to it followed by a `[...]` parametrize suffix, summed over its selectors; count and list any context that matches zero collected lines as UNMAPPED), its surviving test files (the distinct file parts of its selectors), its CONTROL FILE (the deleted file with the most exclusive lines in the key's `66sat-soq82` `## Derived properties` `Reaching Test Files` cell, ties broken by path ascending, read with `git show 19313eed^:<path>` to confirm it exists there; `none` when no row or no such blob), and `est_s = 10 + 0.48 * N` (calibration at authoring HEAD `476c7b7bd`, `-n 6`: a 60-test selection probed in 24.92s and a 963-test selection in 459.68s, Findings F-03). Sort `reached` keys by `(N, key)` ascending and assign `P2` while the cumulative `est_s` is at most 7,200s; the first key that would push it past 7,200s and every key after it is `P3`. Then sum `P3`'s `est_s`: when it exceeds 7,200s (the same fallback headroom `P2` keeps), write a `### Capacity warning` under `## Probe queue` naming the summed value and, as a bullet list (not table rows), the `P3` keys past the 7,200s mark in queue order, since those are the keys Order 03 is most likely to leave `budget-exhausted`; do not repartition (a further probe plan is a human scope decision). At authoring, from the `86f0d88d` contexts, this rule gave `P2` 259 keys at 7,106s and `P3` 33 keys at 8,103s (review measurement; re-derive at HEAD).
  - Depends on: E-02
  - Expected outcome: every key has exactly one of `key-gone`, `unprovable`, `unguarded-unreached`, `P2`, `P3`, `P4`.
  - Execution state: performed

- [x] E-04 Write `## Probe queue`: one row per key with columns `Key`, `Operator`, `Operator note`, `Reach class`, `N`, `est_s`, `Surviving test files`, `Control file`, `Partition or final verdict`, in partition order then queue order, then the E-03 `### Capacity warning` when one applies, plus a summary table of counts per partition and per final verdict that sums to 319 and the summed `est_s` of `P2` and `P3`. The node-id selections are NOT committed (they are re-derived by Orders 02 and 03 at their own HEAD); the surviving files and control files ARE committed because Orders 02 to 04 need them in an isolated worktree (the file-level fallback and the positive control). Run `aw research index`, then commit only the doc with `aw commit <this plan> -- <doc path>`.
  - Depends on: E-03
  - Expected outcome: the table has 319 rows; counts sum to 319; one path-scoped commit.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Research docs are created and indexed only through `aw research new` / `aw research index` (`AGENTS.md` "Durable reference and walkthroughs documentation"); a records artifact whose final name is minted at execution is declared in Scope-Paths by glob (`.aw/records/plans/README.md` "Declaring records in Scope-Paths"), as executed `31peb-zix81` and `90hiw-yim46` did.
- `.aw/state/` is gitignored and NOT shared between isolated lane worktrees (`90hiw-yim46` E-01), so anything a later child needs must be committed in the doc or re-derived in that child's own turn.
- The reach and mutation tooling is `tools/replay_coverage_diff.py` (`baseline` subcommand; coverage `dynamic_context = test_function`, `patch = subprocess`) and `tools/mutation_probe.py` (`apply_operator`, `OPERATORS`, `probe`).
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (spec `ipd-structure-and-linting` Section 10.2; advisory `IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `73zom-mat56` `## Rollup mutation results`, rows with `Final verdict` `budget-exhausted`, parsed at authoring | 319 rows; reach classes 292 `reached`, 25 `subprocess-only`, 2 `unreached` (`render_stream.py::_status_glyph_char`, `render_stream.py::Palette.status`); operators 278 `return-none`, 29 `raise`, 8 `negate-return`, 4 `return-false`; 79 distinct modules. |
| F-02 | `git diff --name-only 86f0d88d 476c7b7bd -- agent_workflows` | 25 production files changed; 79 of the 319 keys are in them, so their `86f0d88d` reach is stale. 21 test files were added in the same range (e.g. `tests/test_core_module_coverage.py`). |
| F-03 | Authoring calibration at HEAD `476c7b7bd` (scratch, nothing committed): `python3 tools/mutation_probe.py agent_workflows/comms.py::validate_ack --op return-none --format json -- -m "not slow and not livecorpus" <3 files>` and the same for `agent_workflows/ipd_schema.py::_parse_item_dependency_edge` with `-n 6` and its 29 surviving files | `killed`, 5 newly failing, `wall_s` 24.92 (60 collected tests); `killed`, 118 newly failing, `wall_s` 459.68 (963 collected tests). Both reported `checkout_status_changed: []`. |
| F-04 | Same key passed as `-- -n 6 -m ... @<argfile>` | `survived`, `wall_s` 5.77: an argfile selection silently ran almost nothing and yielded a FALSE `survived`. Selections must be passed as explicit arguments and preflighted for their collected count (Orders 02 to 04). |
| F-05 | One `--collect-only` over the union of the 292 reached keys' 427 surviving files | `8125/8149 tests collected (24 deselected) in 40.41s`; summed per-key file selections are 104,864 items, versus 25,601 reaching contexts in `73zom-mat56`. At `0.48 s/item` the file-level plan costs about 50,000s and the node-id plan about 15,000s, so narrowing to reaching node ids is what makes the queue fit two capped plans. |

## Proposed changes (ordered, validatable)

1. E-01 creates the doc and pins the 319-key input.
2. E-02 records a HEAD baseline and one collection.
3. E-03 classifies, fixes operators and partitions.
4. E-04 writes and commits the queue.

## Deferred / out of scope (with reason)

- Mutation probing of `P2`, `P3`, `P4`: Orders 02 (`48kup-jag22`), 03 (`46dot-miz53`), 04 (`14kac-roq32`).
  - Carrier: 48kup-jag22, 46dot-miz53, 14kac-roq32
- Filing restore items and reconciling the 319: Order 05 (`78jog-hoz87`).
  - Carrier: 78jog-hoz87

## Scope check

- Over-scope: none. One records doc; scratch data stays under gitignored `.aw/state/`.
- Under-scope: none. Every one of the 319 keys receives a partition or a final verdict in E-03.

## Required tests / validation

- The E-01 extraction count equals 319 and the E-04 summary counts sum to 319.
- The E-02 baseline `head` equals `git rev-parse HEAD`.
- `git status --short` after the commit shows no tracked change outside the doc.

## Spec / documentation sync

N/A: a measurement record only; no behavior, CLI surface or spec-described contract changes, and no `.spec.md` is declared in Scope-Paths.

## Open questions

### OQ-01: Probe at file level as `90hiw-yim46` did, or narrow to reaching node ids?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: narrow to reaching node ids (F-05): file level is about 50,000s, more than four capped plans. Narrowing can miss a test that reaches the key only through a subprocess (coverage records no context for those, `tools.replay_coverage_diff._function_coverage` sets `subprocess_only` from empty contexts), so Orders 02 and 03 re-run any narrowed `survived` at file level before concluding.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `aw research new` output naming the created path; paste the extraction command and its printed count `319`; paste the measured module count and the `git diff --stat` tail line.
  - Observed evidence:
    `aw research new` output:
    ```
    aw: invoked in checkout /mnt/md1/VC/agent-workflows/.aw/worktrees/74fes-qeh57 but imported agent_workflows from /mnt/md1/VC/agent-workflows; re-running with /mnt/md1/VC/agent-workflows/.aw/worktrees/74fes-qeh57's package (set AW_NO_REEXEC=1 to disable)
    wrote /mnt/md1/VC/agent-workflows/.aw/worktrees/74fes-qeh57/.aw/records/research/20261017-trimprobe-01-30kar-dus97-budget-probe.findings.md
    next step (informational): run `aw research index` to refresh the manifest
    ```
    Extraction command and count:
    ```sh
    python3 .aw/state/trimprobe-74fes-qeh57/extract_keys.py
    ```
    Output:
    ```
    Total budget-exhausted keys extracted: 319
    Distinct modules: 79
    ```
    Measured module count: 79 modules (discrepancy with backlog `38fow-qok99` body stating 54).
    `git diff --stat 86f0d88d HEAD -- agent_workflows tests | tail -1`:
    ```
     179 files changed, 27211 insertions(+), 1882 deletions(-)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the full `replay_coverage_diff.py baseline` stdout and `git rev-parse HEAD` showing equal heads; paste the `--collect-only` summary line.
  - Observed evidence:
    `tools/replay_coverage_diff.py baseline` stdout:
    ```
    Baseline recorded to .aw/state/trimprobe-74fes-qeh57/base/baseline.json
    head: f3afece925f521dd5a6e930e02b584a2c08cf950
    xdist: True
    functions: 4583
    subprocess_only: 100
    wall_s: 1199.10
    ```
    `git rev-parse HEAD`:
    ```
    f3afece925f521dd5a6e930e02b584a2c08cf950
    ```
    Heads match.
    `--collect-only` summary line:
    ```
    8261/8666 tests collected (405 deselected) in 18.79s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the classification script's printed counts per class and partition (summing to 319), the list of keys whose operator was replaced (or `none`), the UNMAPPED context count (and list, or `none`), the cumulative `est_s` at the `P2`/`P3` boundary showing `P2` at most 7,200s, the summed `P3` `est_s`, and either the `### Capacity warning` text or a statement that `P3` is at most 7,200s.
  - Observed evidence:
    Classification script printed counts:
    ```
    === CLASSIFICATION SUMMARY ===
    Total keys: 319
    P2 count: 263, sum est_s: 7111.28s
    P3 count: 37, sum est_s: 9732.40s
    P4 count: 17
      P2: 263
      P3: 37
      P4: 17
      unguarded-unreached: 2
    Sum: 319
    ```
    Operator replacements: none (0 replaced, all 319 original operators valid and applicable at HEAD).
    UNMAPPED contexts: 0 (none; all reaching contexts mapped to collected test node IDs).
    Cumulative `est_s` at P2/P3 boundary:
    P2 263rd key: `agent_workflows/run_analytics_telemetry.py::TelemetryCollector._observe_accelerators` (cumulative P2 est_s: 7111.28s <= 7200.00s).
    P3 1st key: `agent_workflows/run_analytics_telemetry.py::TelemetryCollector._observe_resources` (est_s: 137.68s; adding to P2 would yield 7248.96s > 7200s).
    Summed P3 `est_s`: 9732.40s.
    Capacity warning text:
    ```markdown
    ### Capacity warning

    Partition `P3` estimated survivor cost totals **9732.40s**, which exceeds the 7,200s planning headroom by **2532.40s**.
    Order 03 (`46dot-miz53`) has a 10,800s hard cap, but fallbacks and positive control runs may cause trailing keys past the 7,200s mark to risk `budget-exhausted`.
    The 3 `P3` keys past the 7,200s cumulative mark in queue order are:
    - `agent_workflows/cli.py::_dispatch` (est_s: 688.72s, cumulative P3 cost: 7310.48s)
    - `agent_workflows/result_types.py::select_output` (est_s: 770.32s, cumulative P3 cost: 8080.80s)
    - `agent_workflows/project_context.py::_resolve_effective_aw_home` (est_s: 1651.60s, cumulative P3 cost: 9732.40s)
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `sed -n '/^## Probe queue/,/^## [^P]/p' <doc> | rg -c '^\| \`agent_workflows/'` showing 319 (the doc has no other `## ` section after `## Probe queue` at this Order, so the range is that section); paste the summary table; paste the `aw commit` output and `git show --stat HEAD` listing only the doc.
  - Observed evidence:
    `sed -n '/^## Probe queue/,/^## [^P]/p' .aw/records/research/20261017-trimprobe-01-30kar-dus97-budget-probe.findings.md | rg -c '^\| \`agent_workflows/'`:
    `319`
    Summary table:
    ```markdown
    | Partition or final verdict | Count | Estimated survivor time (s) | Description |
    |---|---|---|---|
    | `P2` | 263 | 7111.28 | Cheapest reached keys (probed by Order 02 `48kup-jag22`) |
    | `P3` | 37 | 9732.40 | Remaining reached keys (probed by Order 03 `46dot-miz53`) |
    | `P4` | 17 | n/a | Subprocess-only keys (probed by Order 04 `14kac-roq32`) |
    | `unguarded-unreached` | 2 | n/a | Unreached by non-slow test selection at HEAD (final verdict) |
    | `key-gone` | 0 | n/a | Key absent or qualname span not found at HEAD (final verdict) |
    | `unprovable` | 0 | n/a | No applicable mutation operator (final verdict) |
    | **Total** | **319** | **16843.68** | All 319 budget-exhausted candidate keys partitioned or decided |
    ```
    `aw commit` output:
    ```
    aw: invoked in checkout /mnt/md1/VC/agent-workflows/.aw/worktrees/74fes-qeh57 but imported agent_workflows from /mnt/md1/VC/agent-workflows; re-running with /mnt/md1/VC/agent-workflows/.aw/worktrees/74fes-qeh57's package (set AW_NO_REEXEC=1 to disable)
    aw commit: committed 1 path(s): d416e8d8f38a1253a09b8e4266ce34c9c784115c
    ```
    `git show --stat HEAD`:
    ```
    commit d416e8d8f38a1253a09b8e4266ce34c9c784115c (HEAD -> aw/lane/74fes-qeh57)
    Author: Gabriele Fariello <gabriele.fariello@gmail.com>
    Date:   Sat Oct 17 18:40:21 2026 -0400

        work(74fes-qeh57): Re-measure HEAD reach for the 319 budget-exhausted keys and build the probe queue

        AW-Run: run-20261017T220251Z-1893841
        AW-Item: 74fes-qeh57
        AW-Runner: aw agy run

     ...17-trimprobe-01-30kar-dus97-budget-probe.findings.md | 1047 ++++++++++++++++++++
     1 file changed, 1047 insertions(+)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`Status: approved`). EXECUTION CONTRACT: all open questions are resolved. Scope fence: `- Scope-Paths:` declares only this Set's order-01 findings doc; scratch data lives under the gitignored `.aw/state/trimprobe-74fes-qeh57/`; do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and JUSTIFY it in the two-way scope reconciliation at finalize. No code or test edits. Paste the ACTUAL output of every command whose numbers enter the doc; never record a number you did not measure. Commit only the doc through `aw commit <plan> -- <doc path>`, never `git add -A`, never push. After every `V-*` is `pass` and `aw ipd lint --phase pre-transition` conforms, finalize through `aw ipd finalize` (under a runner, the runner finalizes).
