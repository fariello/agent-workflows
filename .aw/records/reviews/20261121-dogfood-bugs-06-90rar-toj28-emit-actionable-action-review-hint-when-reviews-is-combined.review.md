---
subject: 90rar-toj28
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/90rar-toj28.jsonl; use aw show 90rar-toj28; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 90rar-toj28

## Round 1

This review ran at HEAD `34792ea0bcce89b5d82dbf628e0ada14c0e1ea77` plus local commit `ad7d776c9` (the `98xev-jot55` review, which touches no file this plan cites), in an isolated runner review-sweep lane worktree. The target plan `.aw/records/plans/pending/20261121-dogfood-bugs-06-90rar-toj28-emit-actionable-action-review-hint-when-reviews-is-combined.ipd.md` was committed and clean at turn start (last changed in `6efa5700e`), so no pre-review snapshot commit was needed. It is Order 6 of Set `dogfood-bugs` (orchestrator `54vap-ran14`), graduated from backlog `88xoh-dug39`, and carries `- Blocks-Release: next`. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings).

The central result: the plan put its fix in `describe_unresolved_plan_selector`, which the reported input does not reach in any repository whose plan filenames contain the token. The fix moves to one guard at the top of `runner_shared.expand_selectors`, which both hosts call.

AW-TIER: standard

### Step T

1. Yes, minor: a selector list that today resolves (by filename substring) or fails with a different message will now be refused with exit 2. No flag, schema, or spec text changes; spec `76hik-sih74` 2.1 already says a new run takes exactly one selector.
2. No: the selector resolver guards no private data, commit, worktree, merge, or sandbox path. The guard refuses before any of those run.
3. No: four E-items, one function, one new test module, one changelog line.
4. Yes: `- Scope-Paths:` is present. Review added `CHANGELOG.md`.
5. Low: the guard only adds a refusal for inputs that are wrong today; single status selectors, named-only lists, and a Set literally named after a token are pinned unchanged by cases (f) to (h).

`AW-TIER: standard`

### Step R1

- Checked: `agent_workflows/runner_shared.py::expand_selectors` (18194; single-token `reviews` branch 18223, `all` branch 18250, per-name loop 18311, exact-Set step 18367, prefix step 18371, filename-substring step 18385-18399), `describe_unresolved_plan_selector` (18607), `STATUS_SELECTOR_TOKENS` (18756), `REVIEW_SELECTOR_TOKENS` (18760), `is_status_selector` (18763), `HostLabels` (37850; `command` and `review_command`), `OC_HOST_LABELS` / `AGY_HOST_LABELS` (37977, 37996), `enforce_requested_action` (39070), `initialize_run` selector expansion (40400); `agent_workflows/oc_runipd.py:1742` and `agent_workflows/agy_runipd.py:2050` (thin wrappers); `agent_workflows/cli.py::expand_host_review_argv` (21023); spec `76hik-sih74` 2.1, 2.3, 2.4a; `tests/test_unresolved_selector_near_match.py`; `tests/test_reviews_type_noun_surface.py:184-220`; `tests/test_agy_runipd_cli.py:1964-1982`; `tests/test_runner_shared.py:58`; `CHANGELOG.md` `## 2.0.0 (pending)`. Every citation resolved.
- Found F1: the chosen fix site is reached only after filename-substring matching finds zero plans (18397). Measured at `34792ea0b`: `reviews` is a substring of 9 plan filenames, `review` of 89, `to-review` of 4, `all` of 141. Both hosts' `expand_selectors(manifest, ["reviews", "dogfood-bugs"], repo)` raised `Ambiguous filename selector: reviews matches multiple plans: ['15vom-fum68', '90rar-toj28', ...]`, as did `aw oc run --prepare-only reviews dogfood-bugs` and `aw agy run --prepare-only reviews dogfood-bugs` (exit 2 on both). The plan's E-01 would not have changed what an operator sees here. Fixed: the guard moves to the top of `expand_selectors`.
- Found F2: when exactly one plan filename contains the token, the run silently queues it. Probe on an in-memory manifest: `oc_runipd.expand_selectors(m, ["to-review", "perfopt"])` returned `['bbb222', 'aaa111']`, where `bbb222` is an unrelated plan named `...-to-review-cleanup.ipd.md`. The plan neither named nor tested this case. Fixed: E-02 case (b).

### Step R2

- Checked: the E/V bijection after revision (E-01..E-04 to V-01..V-04, `Highest E allocated: 04`), `Depends on` order, Scope-Paths completeness, and V-item evidence specificity.
- Found F3: the message text was unspecified ("clearly explains"), and the suggested `--action review <selector>` omitted the verb, which differs per host. The `HostLabels` descriptor already carries `command` and `review_command` for this, and `aw <host> review <selector>` is the spec 2.1 alias. Fixed: E-01 gives the exact message for each case and reads both fields from `labels`.
- Found F5: V-01 demanded a diff of the old function; V-02 lumped typecheck, sanitizer, and tests together; the test command had no `-o addopts=""` and so hid per-test lines; the new test module had no `core` marker, so the bare routine gate would skip it. Fixed: V-01..V-04 each name their units and fail conditions; Required tests uses precise commands; E-02 sets `pytestmark = pytest.mark.core`.
- Found F7: the plan did not say what happens when the status token is not first (`perfopt reviews`), when the case differs (`REVIEWS`), or when every selector is a status token (`reviews all`). Fixed: E-01 matches case-insensitively and position-independently and defines the all-status message; E-02 cases (a), (d), (e).

### Step R3

- Checked (short form): the guard compares strings from argv against a fixed token set and a manifest key set, then raises. It adds no I/O, subprocess, network, or credential handling, and it echoes only the operator's own selector strings. It refuses before any run directory, lease, or session exists.
- No security finding.

### Step R4

- Checked: correctness against spec `76hik-sih74` 2.3 precedence (exact Set id before exact status token); the exit path (`DriverError` exits 2 with no run directory, observed; `EmptyStatusSelection` would exit 0 and must not be used); behavior of unchanged inputs (probes at HEAD: `["reviews"]` and `["all"]` return `['aaa111', 'bbb222']`, `["perfopt", "docs"]` returns `['aaa111', 'bbb222']` on both hosts, and with a Set named `reviews` holding `ccc333`, `["reviews", "perfopt"]` returns `['ccc333', 'aaa111']`); `expand_selectors` mutating the manifest (tests must pass a fresh copy); test cost (in-memory manifests plus two `--prepare-only` CLI calls).
- Found F4: a guard that refuses every status-token spelling in a list would break a Set literally named `reviews`, which spec 2.3 resolves as the Set. Fixed: the guard exempts exact `sets` keys, and case (h) pins it.
- Found F6: the change is user-visible (a different refusal, and a previously accepted wrong-plan input now refused), but the plan had no user-facing note. Fixed: E-04 adds one `- Fixed:` CHANGELOG bullet, and `CHANGELOG.md` joins Scope-Paths.
- Found F8: orchestrator `54vap-ran14` names `describe_unresolved_plan_selector` as this child's fix site (E-06 expected outcome, child table row 06) and cites this plan's `V-02` for typecheck (now `V-04`). Outside this plan's Scope-Paths. Deferred to `54vap-ran14` with a `Carrier:` line.

### Proofreading

Checked the plan against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md`.

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| Title, Short-Description | Emit a hint in the not-found message | Refuse the combination and name the correct command | F1 |
| Concern, Scope, Scope-Paths | One symptom; fix in `describe_unresolved_plan_selector`; no changelog | Three observed symptoms; guard in `expand_selectors`; `CHANGELOG.md` added | F1, F2, F6 |
| Goal and diagram | One sentence, no diagram | Outcome, definition of a status selector, spec rule, and a flowchart of the guard and today's fall-through | F1; requirement 12 |
| E-01 | Branch in the not-found function; unspecified text | Guard placement, exemption, error class, and exact messages from `labels` | F1, F3, F4, F7 |
| E-02 | Five selector lists | Cases (a) to (h) over both hosts, with expected return values | F2, F4, F7 |
| New E-03, E-04 | Absent | CLI test per host; CHANGELOG bullet | F5, F6 |
| Step 0 | Two bullets, one of them leading to the wrong site | Measured resolution order, alias definition, spec precedence, exit path | F1, F3, F4 |
| Deferred | One declined carrier | Three declined items and the `54vap-ran14` carrier | F8 |
| Scope check, Required tests, Spec sync | "none" claims; imprecise commands; "N/A" | Accurate scope; precise commands; spec 2.1 rationale and changelog note | F5, F6 |
| V-01..V-04 | Diff of the wrong function; lumped evidence | Per-item units and fail conditions | F5 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step S5

- Checked: the plan has no open questions. The judgement calls are recorded in Decisions D1 to D4 and are reversible. The mechanism (a membership test before the existing branches) is simple; its outcome on concrete inputs is what E-02 cases (a) to (h) check, and the unchanged-input half of those cases was demonstrated by probe at HEAD. Nothing needs a human answer before approval.

### Pass 2

- Re-read the revised plan end to end. The guard rule (more than one selector, a status token by case-insensitive match, not an exact Set id) reads the same in the diagram, E-01, Step 0, and V-01. The case letters match between E-02 and V-02. `aw ipd lint --phase review-finalize --agent` returned `clean` (exit 0, 0 findings).
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | HIGH | IN-SCOPE | R1 / Wrong fix site | agent_workflows/runner_shared.py:18385-18399; `aw oc run --prepare-only reviews dogfood-bugs` printed `Ambiguous filename selector: reviews matches multiple plans` (exit 2) | `describe_unresolved_plan_selector` is not reached when any plan filename contains the token, so the planned fix would not change what the operator sees. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | Guard at the top of `expand_selectors`. |
| F2 | HIGH | UNDER-SCOPE | R1 / Silent wrong result | probe: `expand_selectors(m, ["to-review", "perfopt"])` returned `['bbb222', 'aaa111']` | One substring match queues an unrelated plan without any error. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | Guard refuses it; E-02 case (b). |
| F3 | MEDIUM | IN-SCOPE | R2 / Message contract | agent_workflows/runner_shared.py:37850 `HostLabels.review_command`; agent_workflows/cli.py:21023 | The message was unspecified and the suggested command had no host verb. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | Exact messages from `labels.command` and `labels.review_command`. |
| F4 | MEDIUM | IN-SCOPE | R4 / Spec precedence | spec 76hik-sih74 2.3 step 3; probe with Set `reviews` returned `['ccc333', 'aaa111']` | A blanket guard would break a Set literally named after a token. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | Exempt exact Set ids; case (h). |
| F5 | LOW | IN-SCOPE | R2 / Evidence and tier | plan V-01, V-02, Required tests; tests/test_runner_shared.py:58 | V-items demanded a diff of the wrong function and lumped evidence; the new module would be skipped by the bare gate. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | Per-item V-evidence, precise commands, `core` marker. |
| F6 | LOW | UNDER-SCOPE | R4 / Docs | CHANGELOG.md `## 2.0.0 (pending)` | A user-visible change had no user-facing note. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | E-04 bullet; `CHANGELOG.md` in Scope-Paths. |
| F7 | LOW | IN-SCOPE | R2 / Edge cases | plan E-01, E-02 | Token position, letter case, and all-status lists were unspecified. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | E-01 rules; cases (a), (d), (e). |
| F8 | LOW | OUT-OF-SCOPE | R4 / Cross-plan consistency | 54vap-ran14 E-06 expected outcome, child table row 06, line 104 | The orchestrator names the old fix site and V-item. | C:Low;U:Low;S:Low;F:Low;Overall:Low | DEFERRED | Carrier `54vap-ran14` recorded in the plan's Deferred section. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D1 | Where does the fix go? | One guard at the top of `runner_shared.expand_selectors` | Branch in `describe_unresolved_plan_selector` (original plan); a check in each host's argv parsing | Only the top of the shared function sees every list before substring matching, and it already receives `labels` | yes |
| D2 | What about a Set literally named `reviews`? | Exempt exact `sets` keys | Refuse it too | Spec 76hik-sih74 2.3 puts exact Set id before exact status token | yes |
| D3 | Which error and exit code? | `DriverError`, exit 2, before any run directory | `EmptyStatusSelection` (exit 0) | Spec 2.3: zero or invalid matches exit 2; exit 0 is reserved for an empty lone `reviews` | yes |
| D4 | Enforce spec 2.1's one-selector rule for named selectors too? | No; status tokens only | Refuse every multi-selector run | Multi-name runs work and are used; changing that is a contract decision outside this bug | yes |


## Round 2

This re-review ran at HEAD `be53ffb4f63e7717986d8e8838ca8495a624dc56` in an isolated runner review-sweep lane worktree after `90rar-toj28` was demoted from `approved` to `to-review` (`stale-review`). The target plan `.aw/records/plans/pending/20261121-dogfood-bugs-06-90rar-toj28-emit-actionable-action-review-hint-when-reviews-is-combined.ipd.md` was committed and clean at turn start, so no pre-review snapshot commit was needed. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings).

AW-TIER: standard

### Step T

1. Yes, minor: a multi-selector list combining a status token (`reviews`, `review`, `to-review`, `all`) with another selector will now be refused with exit 2 and a host-specific hint instead of failing with a misleading message or matching a filename substring. No CLI flag, JSON schema, or spec contract changes (spec `76hik-sih74` 2.1 already states a new run accepts one selector).
2. No: the guard operates on selector strings in `agent_workflows/runner_shared.py::expand_selectors` before any run directory, commit, worktree, merge, or sandbox step runs.
3. No: 4 E-items across 2 task groups and 4 `scope_paths` (one shared function, one new test file, one `CHANGELOG.md` bullet, and the plan file itself).
4. Yes: `scope_paths` in `.aw/records/meta/90rar-toj28.jsonl` (inspected with `aw show 90rar-toj28`) explicitly lists all 4 files.
5. No: single status selectors (`["reviews"]`, `["all"]`), named-only lists, and a Set literally named after a status token remain unchanged and pinned by E-02 cases (f)-(h).

`AW-TIER: standard`

### Step R1

- Checked: `agent_workflows/runner_shared.py` (`DriverError` 276, `EmptyStatusSelection` 309, `build_dynamic_manifest` 17531, `expand_selectors` 18555 with `selectors_list` at 18582 and single-token `reviews` branch at 18584, `describe_unresolved_plan_selector` 18968, `STATUS_SELECTOR_TOKENS` 19117, `REVIEW_SELECTOR_TOKENS` 19121, `is_status_selector` 19124, `is_review_selector` 19138, `HostLabels` 39821, `OC_HOST_LABELS` 39946, `AGY_HOST_LABELS` 39965); `agent_workflows/oc_runipd.py::expand_selectors` (1743); `agent_workflows/agy_runipd.py::expand_selectors` (2051); `agent_workflows/cli.py::expand_host_review_argv` (22492); `agent_workflows/result_types.py::CommandResult.to_agent_record` (356-381); `tests/repo_template.py::copy_template_repo` (63); `tests/test_runner_shared.py:58` (`pytestmark = pytest.mark.core`); `tests/test_agy_runipd_cli.py` (`test_main_exit_codes_for_empty_sweep_and_missing_id6` 1956-1975); `tests/test_unresolved_selector_near_match.py`; `CHANGELOG.md` line 7; orchestrator `54vap-ran14` (E-06 expected outcome line 65, child table row 06 line 77, Cross-IPD validation line 91 already updated); backlog `88xoh-dug39`. Ran one read-only in-tempdir CLI probe at `be53ffb4f` confirming `oc_runipd.main(["reviews", "perfopt", "--repo", str(repo), "--prepare-only"])` and `agy_runipd.main` both reach `expand_selectors` and exit 2 with no `runs/` directory created.
- Found PR-002: `V-04` required `aw sanitize --agent` result record with `status` not `fail`, whereas `aw.agent/v1` emits `"outcome"` (not `"status"`) alongside `"exit"`. Fixed (and added `0 errors` alongside `0 failed` for pytest).
- Found PR-004: Orchestrator `54vap-ran14` has already been updated to reference `runner_shared.py::expand_selectors` and `V-04`, making Deferred item 4 stale; Step 0 and E-02/E-03 carried drifted line numbers (`runner_shared.py` shifted ~360 lines, `cli.py` shifted ~1470 lines, `test_agy_runipd_cli.py` shifted 10 lines); `CHANGELOG.md` heading was shortened. Fixed with symbol-anchored citations and exact heading text.

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` <-> `V-01`..`V-04`), `scope_paths` (4 files in `.aw/records/meta/90rar-toj28.jsonl`), `item_dependencies` (`[]`), concrete evidence in every `V-*`, live-artifact/test-count re-derivation (no collected test count or test function name bar), runtime-demonstration reachability (all `V-*` items demand diffs, pytest output, asserted source lines, `make typecheck`, and `aw sanitize --agent`, all reachable by construction), and the execution contract in `## Approval and execution gate`.
- Found PR-001: `## Approval and execution gate` (line 145) unconditionally instructed `and finalize via aw ipd finalize 90rar-toj28` (prohibited by R2/S7; must specify conditional runner/executor finalize ownership and forbid hand-rolled `git mv`), omitted resolved-open-questions and never-push clauses, and lacked scope-fence declaration wording (`--scope-reason`/`--scope-ack`). Fixed in place.
- Found PR-003: `E-01` defined `{others}` as "the remaining selectors" while also saying `{others}` is empty when every selector is a status token (for example `reviews all`), leaving an ambiguity if an executor excluded only `{tok}` instead of all misused status tokens, and hardcoded `'all'` instead of `'{tok}'` for the `all` branch. Fixed by explicitly defining `non_status` as tokens not matching the misused predicate, ordering the empty-`non_status` branch first, and using `REVIEW_SELECTOR_TOKENS` and `'{tok}'` consistently.

### Step R3

- Checked (full form): the guard checks strings from argv against `STATUS_SELECTOR_TOKENS` and `sets` keys, then raises `DriverError` before any filesystem write, run directory, worktree, subprocess, or network call occurs. Echoes only the caller's own selector strings and `HostLabels` command templates.
- No security finding.

### Step R4

- Checked: correctness against spec `76hik-sih74` 2.1 and 2.3 (exact Set id exempted before status token; `DriverError` exits 2 rather than `EmptyStatusSelection` exit 0), edge cases (uppercase tokens like `REVIEWS`, status token in non-first position, multiple status tokens like `["reviews", "all"]`, Set literally named `reviews`), KISS and right-sizing (4 single-concern E-items across 4 `scope_paths`, one shared guard covering both hosts via `HostLabels`), test tier (`pytestmark = pytest.mark.core`), and spec/doc sync (`CHANGELOG.md` bullet in E-04; no spec edit needed).
- All R4 issues covered under PR-003 and PR-004 above.

### Proofreading

Checked the plan against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md` and `steps/p-proofread.md` Sections 6.1 and 11.1.

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| Goal, E-02, E-03, Step 0, Deferred | Bare module refs and drifted line-number citations (`runner_shared.py:18194/18607/18756`, `cli.py:21023`, `test_agy_runipd_cli.py:1964-1982`) | Durable `path::Symbol` citations throughout | PR-004; Section 11.1 |
| E-01 | `{others}` ambiguously described as "remaining selectors"; hardcoded `'all'` | Explicitly defines `non_status` (excluding all misused status tokens), orders empty-`non_status` branch first, uses `REVIEW_SELECTOR_TOKENS` and `'{tok}'` | PR-003; technical-writing req 5 |
| E-04 and V-04 | Shortened `## 2.0.0 (pending)` heading; `V-04` checked `status` not `fail` on `aw sanitize --agent` and `0 failed` only | Exact `CHANGELOG.md` heading; `V-04` checks `"exit": 0` and `"outcome"` not `"fail"` or `"error"`, and `0 failed and 0 errors` | PR-002, PR-004 |
| Deferred and Scope check | Deferred `54vap-ran14` rewording (`Carrier: 54vap-ran14`) | Removed stale deferral; noted `54vap-ran14` already aligns with guard site and `V-04` | PR-004 |
| Approval and execution gate | Single sentence with unconditional `aw ipd finalize 90rar-toj28`, missing resolved-OQ, never-push, and scope-fence declaration clauses | Complete 5-bullet execution contract with conditional runner/executor finalize ownership, no hand-rolled `git mv`, scope-fence declaration wording, honesty rule, and never-push | PR-001; R2/S7 execution contract |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step S5

- Checked: the plan has no pre-existing open questions (`None.`). All four review findings (`PR-001`..`PR-004`) had Low remediation risk and were fixed in place from repository evidence. Reversible review decisions are recorded in `### Decisions` below (`D-1`..`D-2`). No human decision is required before approval.

### Step S6

- Re-read the full revised plan after edits. No `E-*`/`V-*` IDs, `scope_paths`, or `item_dependencies` were added or removed, and all cross-references agree. `aw ipd lint --phase review-finalize --agent` exited 0 (`outcome: clean`, 0 findings).
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | R2 / S7 Execution contract | `.aw/records/plans/pending/20261121-dogfood-bugs-06-90rar-toj28-emit-actionable-action-review-hint-when-reviews-is-combined.ipd.md:145` `## Approval and execution gate` | Gate unconditionally instructed `aw ipd finalize 90rar-toj28` (prohibited by R2/S7), omitted resolved-open-questions and never-push clauses, and lacked scope-fence declaration wording (`--scope-reason`/`--scope-ack`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced gate prose with a complete 5-bullet execution contract including conditional runner/executor finalize ownership and no hand-rolled `git mv` (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | R2 Evidence | `agent_workflows/result_types.py:356` `CommandResult.to_agent_record`; plan `V-04:136` | `V-04` required `aw sanitize --agent` field `status` not `fail`, whereas `aw.agent/v1` emits `"outcome"` (and `"exit"`), not `"status"`; also omitted `0 errors` on neighboring pytest check. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `V-04` to check `"exit": 0` and `"outcome"` not `"fail"` or `"error"`, and `0 failed and 0 errors` (recommendation strength: very strong). |
| PR-003 | MEDIUM | IN-SCOPE | R2 / R4 Guard specification | Plan `E-01:40-43` | `E-01` defined `{others}` as "the remaining selectors" while also expecting `{others}` to be empty for `["reviews", "all"]`, risking an implementation that excludes only `{tok}` and suggests `aw oc review all`, and hardcoded `'all'` instead of `'{tok}'`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Explicitly defined `non_status` as tokens not matching the misused predicate, ordered the empty-`non_status` branch first, and used `REVIEW_SELECTOR_TOKENS` and `'{tok}'` consistently (recommendation strength: very strong). |
| PR-004 | MEDIUM | IN-SCOPE | R1 / R4 Stale deferral & citations | `54vap-ran14:65,77,91`; `agent_workflows/runner_shared.py:18555,18968,19117`; `agent_workflows/cli.py:22492`; `CHANGELOG.md:7`; plan `E-02:50`, `E-03:55`, `E-04:60`, `Step 0:67-70`, `Deferred:94-95` | Deferred item 4 claimed `54vap-ran14` still named `describe_unresolved_plan_selector` and `V-02` (already updated); multiple line numbers drifted by 10-1470 lines; `CHANGELOG.md` heading was shortened. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed stale `54vap-ran14` deferral, noted alignment in `## Scope check`, replaced drifted line numbers with `path::Symbol` anchors, and used exact `CHANGELOG.md` heading text (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `E-01` compute `{others}` when multiple misused status tokens are passed (for example `["reviews", "all"]` or `["reviews", "to-review", "perfopt"]`)? | Exclude all misused status tokens (`non_status = [s for s in selectors_list if not (s.lower() in STATUS_SELECTOR_TOKENS and s not in sets)]`) | Exclude only the first token `tok` | Excluding only `tok` would leave `"all"` in `{others}` for `["reviews", "all"]`, contradicting `E-01`'s empty-`{others}` rule and suggesting invalid `aw oc review all` | yes |
| D-2 | Remove the `54vap-ran14` rewording entry from `## Deferred / out of scope` now that `54vap-ran14` has been updated? | Remove the stale deferred entry and note alignment in `## Scope check` | Keep as `Carrier-Declined` | Verified in `54vap-ran14` lines 65, 77, and 91: the orchestrator already names `agent_workflows/runner_shared.py::expand_selectors` and `90rar-toj28` (`V-04`) | yes |
