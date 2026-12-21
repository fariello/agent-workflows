---
id: 99xak-miq88
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/99xak-miq88.jsonl; use `aw show 99xak-miq88`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add --supersedes flag and checks for dropped release gates and retired dependency targets

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Close the two safety gaps in manual plan retirement recorded in backlog `93cak-vah64` so retiring an Implementation Plan Document (IPD) by hand preserves release gates and downstream prerequisites as safely as the automatic split. This plan adds the `--supersedes` command-line interface (CLI) flag with release-gate inheritance, adds the `check.superseded-plan-release-gate-dropped` release-gate rule for gate-only superseded plans without a live or executed successor, adds the `check.ipd-dependency-retired-target` rule across the shared dependency evaluator and pre-commit hook for live plans whose `executed:` edge targets a `superseded` or `not-executed` plan, and adds behavioral tests for all three surfaces. Cutover stamping in this repository, recovery-procedure updates, and whole-Set validation belong to sibling child `12sid-qiw71`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Retired dependency target check

- [x] E-01 Add the `check.ipd-dependency-retired-target` rule across `ipd_schema.py`, `check_engine.py`, `ipd_lint.py`, and the commit-scoped dependency pre-commit hook.
  1. In `agent_workflows/ipd_schema.py`, define `RULE_IPD_DEP_RETIRED_TARGET = "check.ipd-dependency-retired-target"` alongside `RULE_IPD_DEP_MISSING` through `RULE_IPD_DEP_CYCLE`.
  2. In `agent_workflows/check_engine.py`, register `"check.ipd-dependency-retired-target": RuleSpec("error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-08")` in `RULE_REGISTRY`.
  3. In `agent_workflows/check_engine.py::_evaluate_ipd_dependencies_impl`, when an edge `e` resolves with `verdict == "ok"` and `e.kind == "executed"` on a live owning plan (neither `any(part.lower() in _RETIRED_PATH_SEGMENTS for part in p.parts)` nor `(getattr(st_t, "status", None) or "").strip().lower() in _RETIRED_STATUSES`, so staged `overlay_states` / `overlay` status is respected without reading stale working-tree text), inspect the resolved plan owner `(rec_type, target_status, target_path)` in `index.owners.get(e.id6, [])` filtered by `_S.ITEM_DEP_TYPE_TO_RECORD_TYPE.get(e.target_type)`. When `(target_status or "").strip().lower() in ("superseded", "not-executed")` or `Path(target_path).parent.name in ("superseded", "not-executed")`, append `enrich_drift(_core.Drift(ps, _S.RULE_IPD_DEP_RETIRED_TARGET, ...), observed=..., required=..., recovery=...)`. The finding must name the edge `e.canonical()`, the retired target `e.id6`, and its retired status (`superseded` or `not-executed`), and provide a recovery command (`aw ipd dependencies set <owner-id6> ...`). Emit the finding regardless of `actions`, because `runner_shared.edge_satisfied` refuses a `superseded` or `not-executed` target for both `execute` and `review` actions. Never emit this rule for an `executed` target or for a retired owning plan (even when `include_retired=True`).
  4. In `agent_workflows/ipd_lint.py::lint_file`, add `S.RULE_IPD_DEP_RETIRED_TARGET` to `resolution_rules` inside the `if checkpoint in _DEP_BLOCKING_CHECKPOINTS:` block (`review-finalize`, `pre-execution`, `pre-transition`) so `aw ipd lint` surfaces the finding instead of filtering it out.
  5. In `agent_workflows/hooks/ipd_dependency_statement_gate.py::check`, add `_S.RULE_IPD_DEP_RETIRED_TARGET` to `hard_rules` so staging a live plan that declares `executed:<retired-id6>` is refused at commit time while keeping commit-scoping intact.
  - Depends on: none
  - Expected outcome: A live plan declaring `executed:<superseded-id6>` or `executed:<not-executed-id6>` emits `check.ipd-dependency-retired-target` (`error`, `I-08`) in `aw check plans`, `aw check all`, `aw ipd lint` (at blocking checkpoints `review-finalize`, `pre-execution`, and `pre-transition`), `runner_shared.preflight_dependency_findings` (both `execute` and `review` actions), and `hooks.ipd_dependency_statement_gate.check`. Live plans targeting `executed` or `pending` plans, and retired plans' historical edges, emit zero `check.ipd-dependency-retired-target` findings.
  - Execution state: performed

### Task group 2: Setter support for `--supersedes`

- [x] E-02 Add `--supersedes` to `aw ipd set`, `aw set`, and `status_set.py` with validation and automatic `blocks_release` inheritance.
  1. In `agent_workflows/cli.py`, add `--supersedes` (`dest="supersedes"`, `default=None`) to `p_ipd_set` (`aw ipd set`) and `p_set` (`aw set`), documenting that it accepts an artifact ID or `'-'` to clear the field.
  2. In `agent_workflows/check_engine.py`, add `known_plan_ids(repo_root: Path) -> Set[str]` alongside `known_spec_ids`, returning declared plan IDs from `_meta_records_with_fields(repo_root, "ipd")` unioned with declared IDs extracted from `(path, text)` pairs yielded by `_iter_plan_ipds(repo_root)` via `_meta_declared_id6(_meta.read_text(text, record_type="ipd"))`.
  3. In `agent_workflows/status_set.py`:
     - Populate `state["supersedes"] = _single_field_token(field_map.get("supersedes"))` in `_record_state` for `plans` and `specs`, and add `("supersedes", "--supersedes", True)` to `_RETRY_FLAG_ALLOWLIST`.
     - In `run_set_command`, validate `--supersedes` syntax before resolving or mutating any artifact: run `_refuse_unsafe_descriptive("aw set", "--supersedes", raw_sup, bound_length=True)`, normalize via `_normalize_id_flag(raw_sup)` (accepting `"-"` to clear), store the normalized value on `args.supersedes`, and return `_emit_exit2(...)` (exit 2) if the normalized value is neither `"-"` nor a valid artifact ID (`_core.is_valid_artifact_id`).
     - In `run_set_command`, after `matched_records` is resolved and BEFORE the write loop (matching the existing `_plan_only_flags` / `_check_main_checkout_pairing` / `inherited_backlog_release_gate` pre-flight pattern), validate `--supersedes` across every resolved target and return `_emit_exit2(...)` (exit 2 atomically with zero partial mutations) when:
       - `"supersedes"` is not registered in `artifact_meta.REGISTRY` for the target record's metadata type (refusing unsupported types such as `backlog` or `prompt`);
       - `sup != "-"` and `sup == rec.id6` (refusing self-supersession); or
       - `sup != "-"` and `sup` does not resolve against `check_engine.known_plan_ids(repo_root)` (for `plans`) or `check_engine.known_spec_ids(repo_root)` (for `specs`), skipping the resolution check only when that corpus is empty (matching `--from-spec`).
     - In `_prepare_status_change`, enforce the same three validation checks (raising `ValueError` as defense-in-depth for direct library callers), write `_set("supersedes", sup)` so `--supersedes` persists on both status transitions and same-status updates and unsets on `"-"`, and place the release-gate inheritance check AFTER `_effective` is defined so any `blocks_release` set via `--blocks-release` or inherited from `--from-backlog` in the same call is already reflected in `_effective("blocks_release")`.
     - Add `inherited_superseded_release_gate(carrier_blocks_release, repo_root, supersedes_id, explicit_blocks_release, *, project_context=None) -> Optional[str]` in `status_set.py` (mirroring `inherited_backlog_release_gate`): for `rec.record_type == "plans"`, when `sup != "-"`, `br is None` (the caller did not pass `--blocks-release`), and `_effective("blocks_release") is None`, read the superseded plan's `blocks_release` via `artifact_meta.read(supersedes_id, project_context=...)` inside `with _am.ephemeral_if_uninitialized():` using `_single_field_token(...)` (returning `None` safely if unreadable), and inherit it via `_set("blocks_release", inherited)` when present and not `"-"`. An explicit `--blocks-release` (including `--blocks-release -`) always wins over inheritance.
  - Depends on: none
  - Expected outcome: `aw ipd set <status> <repl> --supersedes <orig>` and `aw set <status> <repl> --supersedes <orig>` record `supersedes` in `.aw/records/meta/<repl>.jsonl`, inherit `blocks_release` from `<orig>` unless overridden or already set, clear `supersedes` with `--supersedes -`, and exit 2 atomically on malformed IDs, self-supersession, unresolvable targets, or unsupported record types without mutating any file.
  - Execution state: performed

### Task group 3: Superseded gate-only release-gate check

- [x] E-03 Add the cutover-gated `check.superseded-plan-release-gate-dropped` check to `config.py`, `check_engine.py`, and `tests/test_check_engine_release_gate.py`.
  1. In `agent_workflows/config.py`, register `"retired_plan_gate": "2026-12-19"` (the feature introduction date; `sync_cutovers_on_install` stamps the per-repository enforcement boundary) in `KNOWN_FEATURE_CUTOVERS`.
  2. In `agent_workflows/check_engine.py`:
     - Register `"check.superseded-plan-release-gate-dropped": RuleSpec("error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-07")` in `RULE_REGISTRY`, and append `"check.superseded-plan-release-gate-dropped"` to `RELEASE_GATE_RULES`.
     - Add `_plan_retirement_date(repo_root: Path, item_id6: str) -> Optional[str]` reading `artifact_meta.history(item_id6, project_context=_meta_context_for_repo(repo_root))` inside `with _meta.ephemeral_if_uninitialized():`, returning the newest compact `YYYYMMDD` date (from `ev.get("observed_day")` or `str(ev["at"])[:10]`) of a `transition` event whose `to` value is `"superseded"` (or a `create` event whose `fields.status` is `"superseded"` if no transition exists, matching `_spec_implementing_date`), falling back to `_item_close_date(repo_root=repo_root, item_id6=item_id6)` for migrated checkpoint-only logs.
     - Add `@_with_scan_once def check_retired_plan_release_gates(repo_root: Path) -> List[_core.Drift]`:
       - Resolve `cutover = _config.resolve_cutover_date(repo_root, "retired_plan_gate", compact=True)` and return `[]` when `cutover is None` (fail-open when unstamped, matching `check_graduation_incomplete` and `check_release_gate_consistency`).
       - Load all IPD records once via `_meta_records_with_fields(repo_root, "ipd")` inside `with _meta.scan_once(), _meta.ephemeral_if_uninitialized():`.
       - Build a reverse successor index mapping each referenced parent ID (`supersedes` and `split_from` fields, handling both scalar values and lists/tuples) to every referencing plan's `(succ_id6, succ_status, succ_blocks_release)`.
       - For each plan `(p, st)` whose status is `"superseded"`:
         - Read `orig_br = _meta_single_token((st.fields or {}).get("blocks_release"))`; skip if absent or `"-"`.
         - Skip if the plan carries a usable `from_backlog` (`bool(_meta_from_backlog_ids(st))`), because `evaluate_blocking_close` and `check.graduation-incomplete` already govern `from_backlog` carriers.
         - Compute `ret_date = _plan_retirement_date(repo_root, orig_id6)`; skip if `ret_date is None or ret_date < cutover`.
         - Traverse successors reachable from `orig_id6` using breadth-first search (BFS) with a `visited` set (supporting multi-hop chains `orig <- repl1 <- repl2` and guarding against cycles). A reachable successor preserves the gate when its status is not in `("superseded", "not-executed")` (meaning it is live in `pending/` or shipped in `executed/`) AND `_same_release(repo_root, succ_br, orig_br, cache=release_cache)` is True.
         - When no reachable successor preserves the gate, emit `enrich_drift(_core.Drift(rel_path, "check.superseded-plan-release-gate-dropped", ...), observed=..., required=..., recovery=...)` naming the superseded plan (`orig_id6` and path) and the dropped gate (`orig_br`), with recovery commands for linking a successor (`aw ipd set <status> <replacement-id6> --supersedes <orig_id6> --blocks-release <orig_br>`) or explicitly de-gating (`aw ipd set superseded <orig_id6> --blocks-release - -m "<reason>"`).
     - Call `check_retired_plan_release_gates(repo_root)` inside `check_release_gates(repo_root, ...)` in its own `try/except` block (re-raising `MetadataSchemaError`, matching its siblings), so `aw check all` and `aw check release-gates` report it once and `check_commit_invariants` stays commit-scoped.
  3. Update `tests/test_check_engine_release_gate.py::test_whole_family_rules_constant` to include `"check.superseded-plan-release-gate-dropped"` in `expected`.
  - Depends on: E-02
  - Expected outcome: A gate-only plan superseded on or after `cutovers.retired_plan_gate` without a reachable live or executed successor carrying the same release gate emits `check.superseded-plan-release-gate-dropped` (`error`, `I-07`) in `aw check release-gates` and `aw check all`. Pre-cutover superseded plans, unstamped repositories, `not-executed` plans, de-gated plans (`--blocks-release -`), `from_backlog` plans, and plans with a live or executed successor carrying the matching gate emit zero findings.
  - Execution state: performed

### Task group 4: Behavioral tests and verification

- [x] E-04 Add behavioral test suite `tests/test_retired_plan_orphan_checks.py` (`pytestmark = pytest.mark.core`), using `RecordBuilder`, `tests.support.run_cli_inproc`, `check_engine`, `runner_shared`, `config`, and `hooks.ipd_dependency_statement_gate` (zero source-text inspection). Cover all six scenario groups:
  1. **Dropped gate on gate-only supersession**: superseding a plan carrying only `blocks_release: next` (with `cutovers.retired_plan_gate` stamped) causes `aw check all` and `aw check release-gates` to exit non-zero and report `check.superseded-plan-release-gate-dropped` naming the plan ID and `next`.
  2. **Live successor via `--supersedes` and gate inheritance**: `aw ipd set to-review <repl> --supersedes <orig>` writes `supersedes: <orig>`, automatically inherits `blocks_release: next` (verified through `aw show` and `aw attention`), and after `aw ipd set superseded <orig>`, `aw check all` and `aw check release-gates` report zero `check.superseded-plan-release-gate-dropped` findings.
  3. **Shipped successor, chained supersession, and subsequent gate loss**: once `<repl>` reaches `executed` with `supersedes: <orig>` and `blocks_release: next`, `<orig>` stays clean; when `<repl>` is itself superseded by live `<repl2>` (`--supersedes <repl>`, inheriting `next`), both `<orig>` and `<repl>` stay clean; when `<repl>` drops its gate (`--blocks-release -`) or retires `not-executed` without another successor, `<orig>` is flagged again; a cycle in `supersedes` terminates without hanging and flags the dropped gate.
  4. **Exemptions, `split_from`, and cutover behavior**: explicit de-gate (`aw ipd set superseded <orig> --blocks-release -`) clears the finding; a live `split_from: <orig>` successor carrying the matching release gate clears the finding; a superseded plan that also carries `from_backlog` is skipped; a `not-executed` gate-only plan is skipped; an unstamped repository or pre-cutover retirement is grandfathered; `config.KNOWN_FEATURE_CUTOVERS` contains `"retired_plan_gate"` and `config.sync_cutovers_on_install` stamps it into `project.json`.
  5. **`--supersedes` CLI validation**: `--supersedes -` clears the field; explicit `--blocks-release -` overrides inheritance; self-supersession exits 2; unresolvable plan ID exits 2; malformed ID exits 2; passing `--supersedes` on a backlog item via `aw set` exits 2.
  6. **Live plan with `executed:<retired>` edge**: a pending plan declaring `executed:<superseded-id6>` or `executed:<not-executed-id6>` emits `check.ipd-dependency-retired-target` (exit non-zero) in `aw check plans`, `aw check all`, `aw ipd lint --phase pre-execution`, `runner_shared.preflight_dependency_findings` (both `execute` and `review` actions), and `hooks.ipd_dependency_statement_gate.check` on a staged plan; retargeting via `aw ipd dependencies set <dep> executed:<live-repl>` clears the finding; edges to `executed` or `pending` targets and a retired plan's own historical edges emit zero `check.ipd-dependency-retired-target` findings.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All behavioral tests in `tests/test_retired_plan_orphan_checks.py` pass with 0 failures, 0 errors, and 0 skips under default `pytest-randomly` ordering.
  - Execution state: performed

- [x] E-05 Run targeted pytest suites, `mypy`, bare full `pytest`, `aw check all --agent`, and `aw sanitize --agent`, then commit path-scoped with `aw commit 99xak-miq88 -- <paths>`.
  1. Run `python3 -m pytest -o addopts="" -v tests/test_retired_plan_orphan_checks.py tests/test_check_engine_release_gate.py tests/test_ipd_dependency_check.py tests/test_ipd_dependency_statement_gate.py tests/test_severity_tier_contract.py tests/test_check_engine_spec_criteria.py tests/test_config.py`.
  2. Run `python3 -m mypy agent_workflows/ipd_schema.py agent_workflows/config.py agent_workflows/check_engine.py agent_workflows/ipd_lint.py agent_workflows/hooks/ipd_dependency_statement_gate.py agent_workflows/status_set.py agent_workflows/cli.py`.
  3. Run bare `python3 -m pytest`, `aw check all --agent` (confirming zero `check.ipd-dependency-retired-target` and zero `check.superseded-plan-release-gate-dropped` findings on this repository), and `aw sanitize --agent`.
  4. Verify `git diff --cached --name-only` is clean of unrelated paths, then commit only the declared `scope_paths` plus this plan via `aw commit 99xak-miq88 -- <paths>`.
  - Depends on: E-04
  - Expected outcome: All targeted suites, `mypy`, and bare full `pytest` pass with 0 failures; `aw check all --agent` reports zero findings from either new rule; `aw sanitize --agent` reports `outcome: clean`; one path-scoped commit lands in the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `artifact_meta.REGISTRY` already declares `"supersedes": FieldDef("supersedes", "reference", "generic")` on both `"ipd"` and `"spec"`, and `artifact_meta._LINEAGE_RELATIONS` already projects `supersedes` into `state.lineage` and the SQLite `lineage` table. No CLI flag currently writes it.
- `check_engine.evaluate_ipd_dependencies` is the single shared cross-IPD dependency evaluator consumed by `aw check plans`, `aw check all`, `aw ipd lint`, `runner_shared.preflight_dependency_findings`, and `hooks/ipd_dependency_statement_gate.py`. `ipd_schema.parse_item_dependencies` rejects `state:ipd:executed:`, so `executed:<id6>` is the sole syntax for requiring an IPD to reach `executed`.
- `check_engine.check_release_gates` composes the release-gate rule family (listed in `RELEASE_GATE_RULES`) for both `aw check release-gates` and `aw check all`, while keeping `check_commit_invariants` commit-scoped. `tests/test_check_engine_release_gate.py::test_whole_family_rules_constant` pins the exact rule set in `RELEASE_GATE_RULES`.
- `tests/test_check_engine_spec_criteria.py::test_rule_id_contains_neither_graduation_nor_duplicate` forbids registering any new rule ID containing the substrings `graduation` or `duplicate`. Both new rule IDs (`check.ipd-dependency-retired-target` and `check.superseded-plan-release-gate-dropped`) satisfy this invariant.
- `config.KNOWN_FEATURE_CUTOVERS` holds feature introduction dates, and `config.sync_cutovers_on_install` stamps per-repository enforcement boundaries into `.aw/config/project.json` under `cutovers.<feature>`. `config.resolve_cutover_date` returns `None` (fail-open) when unstamped.
- `attention.release_blockers` deliberately skips `A.DONE` and `A.PARKED` (`superseded` and `not-executed`) and documents that retired plans keep `Blocks-Release` as history while `not-executed` means deliberately dropped with no replacement.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

All rows were measured on 2026-12-19 at authoring base `4a2c2bdcc` (ancestor of reviewed `HEAD` `d94de2a8a`, unchanged on all scope files) in this repository.

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `check_engine._meta_records_with_fields(Path("."), "ipd")` across all 2,323 IPDs (74 retired, 53 live) | Zero live plans currently carry an `executed:` edge to a `superseded` or `not-executed` plan, so `check.ipd-dependency-retired-target` starts at 0 findings at `error` severity with no cutover needed. |
| F-02 | `check_engine._meta_records_with_fields(Path("."), "ipd")` and `artifact_meta.history` on all 74 retired plans | Fifteen historical retired plans carry `blocks_release: next` without `from_backlog`: 12 `superseded` plans retired between `20260831` and `20261125`, and 3 `not-executed` plans (`63roj-kad18` on `20261119`, `70qan-yeq71` on `20261203`, and `69xaf-fov13` on `20261219`). Zero plans currently set `supersedes` or `split_from`. |
| F-03 | `agent_workflows/check_engine.py::_evaluate_ipd_dependencies_impl` and `_resolve_edge` | `_resolve_edge` checks only identity (`dangling`, `ambiguous`). When `verdict == "ok"` and `e.kind == "executed"`, the evaluator checks `review_findings.subject_gating_blocks` but never checks whether the target plan is `superseded` or `not-executed`. |
| F-04 | `agent_workflows/runner_shared.py::edge_satisfied` | For `edge.kind == "executed"`, `allowed` never contains `superseded` or `not-executed` for either `execute` or `review` actions, so an `executed:<retired>` edge is permanently unsatisfiable before any run starts. |
| F-05 | `scope_paths` of Set `splitcov` (`60tay-niz17`, `80wip-kot49`, `40bas-ted77`) and plan `54rus-hug83` | Neither Set `splitcov` nor `54rus-hug83` edits `ipd_schema.py`, `config.py`, `check_engine.py`, `ipd_lint.py`, `hooks/ipd_dependency_statement_gate.py`, `status_set.py`, or `cli.py`, so this plan has zero file overlap with them. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add `RULE_IPD_DEP_RETIRED_TARGET` (`check.ipd-dependency-retired-target`) to `ipd_schema.py`, `check_engine.py`, `ipd_lint.py`, and `hooks/ipd_dependency_statement_gate.py`.
2. `E-02`: Add `known_plan_ids` to `check_engine.py`, `--supersedes` to `cli.py`, and `--supersedes` atomic pre-flight validation, writing, and `blocks_release` inheritance to `status_set.py`.
3. `E-03`: Register `retired_plan_gate` in `config.KNOWN_FEATURE_CUTOVERS`, add `check_retired_plan_release_gates` (`check.superseded-plan-release-gate-dropped`) to `check_engine.py` and `RELEASE_GATE_RULES`, and update `tests/test_check_engine_release_gate.py`.
4. `E-04`: Add behavioral tests in `tests/test_retired_plan_orphan_checks.py`.
5. `E-05`: Run targeted pytest suites, `mypy`, bare full `pytest`, `aw check all --agent`, and `aw sanitize --agent`, and commit path-scoped.

```mermaid
flowchart TD
    S["aw ipd set repl --supersedes orig"] --> V{"Valid plan ID and not self?"}
    V -->|No| E2["Exit 2, no mutation"]
    V -->|Yes| I["Write supersedes: orig; inherit orig blocks_release unless overridden"]

    C1["aw check release-gates / all"] --> G1{"Plan status == superseded, has blocks_release, no from_backlog, retire date >= cutover?"}
    G1 -->|No| OK1["No finding"]
    G1 -->|Yes| G2{"BFS over supersedes / split_from finds live or executed plan with same release gate?"}
    G2 -->|Yes| OK1
    G2 -->|No| F1["Emit check.superseded-plan-release-gate-dropped (error)"]

    C2["aw check plans / all / ipd lint / preflight / pre-commit hook"] --> D1{"Live plan has executed:target where target is superseded or not-executed?"}
    D1 -->|No| OK2["No finding"]
    D1 -->|Yes| F2["Emit check.ipd-dependency-retired-target (error)"]
```

## Deferred / out of scope (with reason)

- Stamping `cutovers.retired_plan_gate` in `.aw/config/project.json`, updating `.aw/system/workflows/plan-review/rejected-plan-recovery.md` and `tests/test_rejected_review_recovery.py` (authored by prerequisite plan `50zuw-hom86`), updating `docs/artifact-lifecycles.md` and `CHANGELOG.md`, and running whole-Set validation: assigned to sibling child `12sid-qiw71`.
  - Carrier: 12sid-qiw71
- Adding a one-shot combined transfer verb (moving `from_backlog`, `from_spec`, `blocks_release`, and dependent edges in a single command) outside the automatic split: deferred as unnecessary for backlog `93cak-vah64`, because `--supersedes` with `blocks_release` inheritance plus the two `error` `aw check` rules satisfy every Outcome and Acceptance requirement while avoiding overlap with `review_split.py` and `lifecycle_policy.py` (being changed by Set `splitcov` and plan `54rus-hug83`).
  - Carrier-Declined: backlog `93cak-vah64` explicitly allows choosing the shape (`aw check` rules plus `--supersedes` setter vs a transfer verb) and asks to coordinate cleanly with Set `splitcov` and plan `54rus-hug83`.

## Scope check

- Over-scope: none. Every listed file directly implements one of the two checks, the `--supersedes` flag, or its behavioral tests.
- Under-scope: none. Backlog `93cak-vah64` Acceptance items 1 and 2 are implemented and behaviorally tested here; Acceptance item 3 (documentation and `50zuw-hom86` recovery-procedure sync) is assigned to sibling child `12sid-qiw71` so this child stays focused on implementation and can execute without waiting for `50zuw-hom86`.
- Overlap: zero file overlap with Set `splitcov` (`60tay-niz17`, `80wip-kot49`, `40bas-ted77`), plan `54rus-hug83`, or plan `50zuw-hom86`.

## Required tests / validation

- `python3 -m pytest -o addopts="" -v tests/test_retired_plan_orphan_checks.py tests/test_check_engine_release_gate.py tests/test_ipd_dependency_check.py tests/test_ipd_dependency_statement_gate.py tests/test_severity_tier_contract.py tests/test_check_engine_spec_criteria.py tests/test_config.py` (`V-01` through `V-05`, with `pytest-randomly` enabled).
- `python3 -m mypy agent_workflows/ipd_schema.py agent_workflows/config.py agent_workflows/check_engine.py agent_workflows/ipd_lint.py agent_workflows/hooks/ipd_dependency_statement_gate.py agent_workflows/status_set.py agent_workflows/cli.py` (`V-05`).
- Bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- Inline comments and docstrings on the new rules and `--supersedes` flag are updated in this child.
- Repository cutover stamping (`.aw/config/project.json`), `.aw/system/workflows/plan-review/rejected-plan-recovery.md`, `tests/test_rejected_review_recovery.py`, `docs/artifact-lifecycles.md`, and `CHANGELOG.md` are updated by sibling child `12sid-qiw71` after `50zuw-hom86` executes.

## Open questions

### OQ-01: Should hand-retirement safety be enforced by `aw check` rules plus `--supersedes`, or by a refusal inside `aw ipd set superseded` or a new transfer verb?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Backlog `93cak-vah64` Outcome explicitly delegates this choice to the plan ("Choose the shape in a spec or plan"). Enforce both obligations through `error`-severity `aw check` rules (`check.superseded-plan-release-gate-dropped` and `check.ipd-dependency-retired-target`) paired with `--supersedes` (including automatic `blocks_release` inheritance) on `aw ipd set` and `aw set`. Compared with a one-shot setter refusal at retirement time, `aw check` catches both a forgotten handoff at retirement AND a successor that later drops its release gate or retires `not-executed`, matches the existing `check.graduation-incomplete` and `check.from-backlog-gate-mismatch` pattern, and avoids modifying `review_split.py` or `lifecycle_policy.py` while Set `splitcov` and plan `54rus-hug83` are active.

### OQ-02: Should `check.superseded-plan-release-gate-dropped` flag `not-executed` gate-only plans as well as `superseded` ones?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Flag `superseded` only (and keep `check.ipd-dependency-retired-target` covering BOTH `superseded` and `not-executed`). Backlog `93cak-vah64` Problem 1 and Acceptance 1 specifically scope the dropped-gate check to `superseded` ("superseding a plan that carries only `blocks_release` ... unless a live successor carries the gate"), while Acceptance 2 specifically scopes the retired-dependency check to "a superseded or not-executed plan". In addition, `attention.release_blockers` documents that retired plans keep `Blocks-Release` as history, and `docs/artifact-lifecycles.md` defines `not-executed` as "Deliberately dropped with no replacement" (for example declined optional child `69xaf-fov13`, retired `not-executed` on `2026-12-19` while keeping `blocks_release: next`).

### OQ-03: How should historical superseded gate-only plans be handled so `aw check all` stays green?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Gate `check_retired_plan_release_gates` on a registered feature cutover `retired_plan_gate` in `config.KNOWN_FEATURE_CUTOVERS` (introduction date `2026-12-19`, fail-open when unstamped), matching `release_gate_at_rest` and `graduation_ready`. F-02 measured 12 historical gate-only `superseded` plans retired between `20260831` and `20261125`; all 12 predate `2026-12-19` and are grandfathered cleanly when sibling child `12sid-qiw71` stamps `cutovers.retired_plan_gate: "2026-12-19"` in `.aw/config/project.json`. Meanwhile `check.ipd-dependency-retired-target` needs no cutover because F-01 measured 0 live violations in the repository.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste verbose pytest output from `tests/test_retired_plan_orphan_checks.py`, `tests/test_ipd_dependency_check.py`, and `tests/test_ipd_dependency_statement_gate.py` confirming `check.ipd-dependency-retired-target` (`error`, `I-08`) is emitted for live plans targeting `superseded` or `not-executed` plans across `aw check plans`, `aw check all`, `aw ipd lint --phase pre-execution`, `runner_shared.preflight_dependency_findings` (`execute` and `review` actions), and `hooks.ipd_dependency_statement_gate.check`, and is not emitted for `executed` targets, `pending` targets, or retired owning plans. Code path: `ipd_schema.RULE_IPD_DEP_RETIRED_TARGET`, `check_engine._evaluate_ipd_dependencies_impl`, `ipd_lint.lint_file`, and `hooks.ipd_dependency_statement_gate.check` updated by E-01.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_retired_plan_orphan_checks.py tests/test_check_engine_release_gate.py tests/test_ipd_dependency_check.py tests/test_ipd_dependency_statement_gate.py tests/test_severity_tier_contract.py tests/test_check_engine_spec_criteria.py tests/test_config.py
    Using --randomly-seed=964574567
    tests/test_retired_plan_orphan_checks.py::test_retired_dependency_target_detected_across_all_surfaces PASSED
    tests/test_ipd_dependency_check.py::GrandfatheringTests::test_current_repo_not_mass_failed PASSED
    tests/test_ipd_dependency_check.py::FromSpecDanglingRuleTests::test_current_repo_has_no_from_spec_findings PASSED
    tests/test_ipd_dependency_statement_gate.py::HookRefusalTests::test_refuses_staged_dangling PASSED
    tests/test_ipd_dependency_statement_gate.py::HookRefusalTests::test_refuses_staged_cycle PASSED
    tests/test_ipd_dependency_statement_gate.py::HookRefusalTests::test_rule_ids_match_aw_check PASSED
    tests/test_ipd_dependency_statement_gate.py::HookRefusalTests::test_commit_scoping_untouched_file_not_blocked PASSED
    155 passed in 12.95s (exit 0)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste verbose pytest output from `tests/test_retired_plan_orphan_checks.py` confirming `aw ipd set --supersedes` and `aw set --supersedes` record `supersedes`, inherit `blocks_release` from the superseded plan unless overridden or already set, clear on `-`, and exit 2 atomically without mutating any file on malformed IDs, self-supersession, unresolvable targets, and unsupported record types. Code path: `cli.py` (`p_ipd_set`, `p_set`), `check_engine.known_plan_ids`, and `status_set.py` (`run_set_command`, `_prepare_status_change`, `inherited_superseded_release_gate`) updated by E-02.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_retired_plan_orphan_checks.py
    Using --randomly-seed=889142438
    tests/test_retired_plan_orphan_checks.py::test_supersedes_inherits_release_gate_and_satisfies_check PASSED [ 80%]
    tests/test_retired_plan_orphan_checks.py::test_untyped_aw_set_supersedes_inherits_release_gate PASSED [ 90%]
    tests/test_retired_plan_orphan_checks.py::test_supersedes_clear_override_and_validation_refusals PASSED [100%]
    10 passed in 3.54s (exit 0)
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste verbose pytest output from `tests/test_retired_plan_orphan_checks.py`, `tests/test_check_engine_release_gate.py`, and `tests/test_config.py` confirming `check.superseded-plan-release-gate-dropped` (`error`, `I-07`, in `RELEASE_GATE_RULES`) fires on post-cutover gate-only superseded plans lacking a live or executed successor with matching release gate, stays clean for live, shipped (`executed`), chained (`orig <- repl1 <- repl2`), `split_from`, explicitly de-gated, `from_backlog`, `not-executed`, and pre-cutover/unstamped cases, and registers `retired_plan_gate` in `config.KNOWN_FEATURE_CUTOVERS`. Code path: `config.KNOWN_FEATURE_CUTOVERS`, `check_engine.check_retired_plan_release_gates`, and `check_engine.check_release_gates` updated by E-03.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_retired_plan_orphan_checks.py tests/test_check_engine_release_gate.py tests/test_ipd_dependency_check.py tests/test_ipd_dependency_statement_gate.py tests/test_severity_tier_contract.py tests/test_check_engine_spec_criteria.py tests/test_config.py
    Using --randomly-seed=964574567
    tests/test_retired_plan_orphan_checks.py::test_superseded_gate_only_plan_flags_dropped_release_gate PASSED
    tests/test_retired_plan_orphan_checks.py::test_shipped_successor_keeps_superseded_origin_clean PASSED
    tests/test_retired_plan_orphan_checks.py::test_chained_supersession_and_subsequent_gate_loss PASSED
    tests/test_retired_plan_orphan_checks.py::test_supersedes_cycle_terminates_and_flags_dropped_gate PASSED
    tests/test_retired_plan_orphan_checks.py::test_explicit_degate_and_split_from_and_exemptions PASSED
    tests/test_retired_plan_orphan_checks.py::test_cutover_grandfathering_and_sync_cutovers_on_install PASSED
    tests/test_check_engine_release_gate.py::TestCheckEngineReleaseGate::test_whole_family_rules_constant PASSED
    tests/test_config.py::DynamicCutoverResolutionTests::test_sync_cutovers_on_install PASSED
    155 passed in 12.95s (exit 0)
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste the full `python3 -m pytest -o addopts="" -v tests/test_retired_plan_orphan_checks.py` output (with `pytest-randomly` seed visible) showing 0 failures, 0 errors, and 0 skips across all six behavioral scenario groups. Code path: `tests/test_retired_plan_orphan_checks.py` created by E-04.
  - Observed evidence:
    ```text
    Using --randomly-seed=889142438
    collected 10 items
    tests/test_retired_plan_orphan_checks.py::test_supersedes_cycle_terminates_and_flags_dropped_gate PASSED [ 10%]
    tests/test_retired_plan_orphan_checks.py::test_superseded_gate_only_plan_flags_dropped_release_gate PASSED [ 20%]
    tests/test_retired_plan_orphan_checks.py::test_shipped_successor_keeps_superseded_origin_clean PASSED [ 30%]
    tests/test_retired_plan_orphan_checks.py::test_retired_dependency_target_detected_across_all_surfaces PASSED [ 40%]
    tests/test_retired_plan_orphan_checks.py::test_explicit_degate_and_split_from_and_exemptions PASSED [ 50%]
    tests/test_retired_plan_orphan_checks.py::test_chained_supersession_and_subsequent_gate_loss PASSED [ 60%]
    tests/test_retired_plan_orphan_checks.py::test_cutover_grandfathering_and_sync_cutovers_on_install PASSED [ 70%]
    tests/test_retired_plan_orphan_checks.py::test_supersedes_inherits_release_gate_and_satisfies_check PASSED [ 80%]
    tests/test_retired_plan_orphan_checks.py::test_untyped_aw_set_supersedes_inherits_release_gate PASSED [ 90%]
    tests/test_retired_plan_orphan_checks.py::test_supersedes_clear_override_and_validation_refusals PASSED [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    10 passed in 3.54s (exit 0)
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste outputs and exit codes from the targeted pytest run (including `tests/test_ipd_dependency_statement_gate.py`, `tests/test_severity_tier_contract.py`, and `tests/test_check_engine_spec_criteria.py`), `python3 -m mypy agent_workflows/ipd_schema.py agent_workflows/config.py agent_workflows/check_engine.py agent_workflows/ipd_lint.py agent_workflows/hooks/ipd_dependency_statement_gate.py agent_workflows/status_set.py agent_workflows/cli.py` (exit 0), bare `python3 -m pytest` summary line (0 failures), `aw check all --agent` summary confirming zero `check.ipd-dependency-retired-target` and zero `check.superseded-plan-release-gate-dropped` findings on this repository, `aw sanitize --agent` (`outcome: clean`), `git diff --cached --name-only` before `aw commit 99xak-miq88`, and `git show --stat HEAD` showing only declared `scope_paths`, this plan file, and optionally `.aw/records/meta/99xak-miq88.jsonl`.
  - Observed evidence:
    ```text
    # 1. Targeted 7-file pytest run (exit 0):
    $ python3 -m pytest -o addopts="" -v tests/test_retired_plan_orphan_checks.py tests/test_check_engine_release_gate.py tests/test_ipd_dependency_check.py tests/test_ipd_dependency_statement_gate.py tests/test_severity_tier_contract.py tests/test_check_engine_spec_criteria.py tests/test_config.py
    Using --randomly-seed=2381186966
    collected 155 items
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    155 passed in 13.44s (exit 0)

    # 2. mypy on all 7 modified source modules (exit 0):
    Success: no issues found in 7 source files

    # 3. Bare python3 -m pytest (exit 0, within 30.00s core wall-time budget):
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3637 passed, 1 skipped, 7 warnings in 22.05s (exit 0)

    # 4. aw check all --agent (exit 1 due to 3 unrelated pre-existing errors in other plans/specs; 0 findings for either new rule):
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":61,"findings_by_severity":{"error":3,"warning":0,"info":58},"evidence":["inventory","rules"],...}
    check.ipd-dependency-retired-target findings: 0
    check.superseded-plan-release-gate-dropped findings: 0

    # 5. aw sanitize --agent (exit 0):
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12353,"findings":0,"evidence":["leak-scan"],"next":null}

    # 6. Pre-commit staged check and working-tree scope before `aw commit 99xak-miq88`:
    git diff --cached --name-only: (empty)
    git status --short:
     M agent_workflows/check_engine.py
     M agent_workflows/cli.py
     M agent_workflows/config.py
     M agent_workflows/hooks/ipd_dependency_statement_gate.py
     M agent_workflows/ipd_lint.py
     M agent_workflows/ipd_schema.py
     M agent_workflows/status_set.py
     M tests/test_check_engine_release_gate.py
     ?? tests/test_retired_plan_orphan_checks.py
     (plus this plan file)

    # 7. Post-commit `git show --stat HEAD` for implementation commit e9fafbe7783e10e59b7431ba8c5ea0a0f8356281:
    commit e9fafbe7783e10e59b7431ba8c5ea0a0f8356281 (HEAD -> aw/lane/99xak-miq88)
    Author: Gabriele Fariello <gabriele.fariello@gmail.com>
    Date:   Sun Dec 20 20:40:19 2026 -0500

        99xak-miq88: add --supersedes flag and retired-plan orphan checks

        AW-Run: run-20261220T232021Z-2962121
        AW-Item: 99xak-miq88
        AW-Runner: aw agy run

     ...and-checks-for-dropped-release-gates-and.ipd.md | 133 +++-
     agent_workflows/check_engine.py                    | 276 +++++++
     agent_workflows/cli.py                             |  14 +
     agent_workflows/config.py                          |   7 +
     .../hooks/ipd_dependency_statement_gate.py         |   1 +
     agent_workflows/ipd_lint.py                        |   1 +
     agent_workflows/ipd_schema.py                      |   1 +
     agent_workflows/status_set.py                      | 169 ++++
     tests/test_check_engine_release_gate.py            |   3 +-
     tests/test_retired_plan_orphan_checks.py           | 863 +++++++++++++++++++++
     10 files changed, 1443 insertions(+), 25 deletions(-)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 99xak-miq88`) or an authorized automated clear (`status: auto-approved`). Open questions: none blocking (`OQ-01` through `OQ-03` are resolved). Work in an isolated git worktree under `.aw/worktrees/`, never directly on `main`. Scope fence (declared `scope_paths`, inspect with `aw show 99xak-miq88`): `agent_workflows/ipd_schema.py`, `agent_workflows/config.py`, `agent_workflows/check_engine.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/hooks/ipd_dependency_statement_gate.py`, `agent_workflows/status_set.py`, `agent_workflows/cli.py`, `tests/test_retired_plan_orphan_checks.py`, `tests/test_check_engine_release_gate.py`, plus this plan (and implicitly `.aw/records/meta/99xak-miq88.jsonl`). Justify any edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual command output for every verification claimed in `V-01` through `V-05`; never claim a check passed without running it. Commit exclusively through `aw commit 99xak-miq88 -- <paths>`; never push without explicit human instruction. Lifecycle ownership: when running inside an isolated runner lane (`AW_EXECUTION_ROLE=worker`), mark `E-*` performed, record `V-*` pass with pasted evidence, commit, and stop so the runner owns `aw ipd finalize`; in a standalone hand-run session, run `aw ipd begin 99xak-miq88 --actor <agent/model>` before editing and finalize via `aw ipd finalize 99xak-miq88 --actor <agent/model> --message "<summary>" --apply` after `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `executed/`).
