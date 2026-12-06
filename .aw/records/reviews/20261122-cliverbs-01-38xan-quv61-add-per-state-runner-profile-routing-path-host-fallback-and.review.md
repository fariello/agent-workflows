---
subject: 38xan-quv61
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/38xan-quv61.jsonl; use aw show 38xan-quv61; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 38xan-quv61

## Round 1

This review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261124T195133Z-1320375`). The target plan `.aw/records/plans/pending/20261122-cliverbs-01-38xan-quv61-add-per-state-runner-profile-routing-path-host-fallback-and.ipd.md` was committed and clean, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0). The review read spec `12com-duv52` (R-07, R-08, AC-04), backlog item `73zeb-gar31`, orchestrator `17vin-nan46`, sibling `28fod-toq58`, `agent_workflows/runner_profiles.py`, `agent_workflows/run_dispatch.py`, `agent_workflows/agy_runipd.py`, the `aw oc profile` / `aw agy profile` parsers and handlers in `agent_workflows/cli.py`, `agent_workflows/runner_profile_wizard.py`, `agent_workflows/command_surface.py`, `tests/conformance_matrix.py`, `tests/test_runner_profiles.py`, `tests/test_completion.py`, `tests/test_cli.py`, and `docs/runner-profiles.md`.

### Step T

1. Yes; the plan adds public library APIs (`resolve_for_state`, `run_dispatch.dispatch_for_state`) that Order 03 (`28fod-toq58`) wires into every verb-first command, and a new top-level CLI command (`aw profile`).
2. Partly; it changes which host a runner launches (host-selection precedence, a new `AW_HOST` environment override, `PATH` detection), but touches no commit, worktree-isolation, merge, or sandbox code.
3. Moderate; `6` E-items in `4` task groups across `4` production files, `1` document, and `3` test files after review.
4. Yes after review; `- Scope-Paths:` now lists `tests/test_runner_profiles.py`, `agent_workflows/command_surface.py`, `tests/conformance_matrix.py`, and `docs/runner-profiles.md`.
5. Moderate; `runner_profiles.py` is read by both host runners and `aw run`, and its store fails closed on any unknown key, so a schema mistake refuses every run for the user.

AW-TIER: standard

### Step R1

- Checked: every symbol and path the plan cites: `SCHEMA_VERSION` (line 232), `SUPPORTED_SCHEMA_VERSIONS` (254) and the comment above it naming the bump the "REQUIRED COMPANION of the first plan that makes the key consumable", `ALLOWED_DOCUMENT_KEYS` (279), `PROVENANCE_VALUES` (717), `from_document` (1186), `_replace` (1349), `remove_profile` (1393), `resolve` (1516); `run_dispatch.RUNNER_ADAPTERS` (112, `oc` only), `adapter_for` (123), `dispatch` (302); no top-level `profile` parser in `cli.py`; `AW_HOST` absent from `agent_workflows/`.
- Measured: `set_default_profile` on a version 1 config returns a version 1 config, so mutators preserve the loaded schema version.
- Found the missing schema storage and version bump (`PR-001`), nonexistent test globs and the `slow` marker on `tests/test_cli.py` (`PR-011`), and the stale documentation (`PR-016`).

### Step R2

- Checked: E/V bijection (`6/6` after `aw ipd sync --apply` assigned E-05 and E-06), dependency order, `- Item-Dependencies: none` (correct for Order 01), V-item evidence demands, and the approval gate.
- Found missing parser-leaf declarations (`PR-014`), unqualified `AC-04` and an incomplete gate (`PR-012`), and unstated exit-code ownership (`PR-013`).

### Step R3

- Checked: `AW_HOST` is a user-controlled value that selects a host; the plan now canonicalizes it through `canonical_runner` and refuses an unknown value instead of ignoring it, so a typo cannot silently route work to a different host. `PATH` detection only checks for two fixed binary names through `shutil.which`; no value from the environment reaches a subprocess argv.

### Step R4

- Checked: correctness of the precedence against host capability, the existing docstring contracts, and store compatibility.
- Found the undispatchable `agy` host (`PR-002`), duplicated field resolution in dispatch (`PR-003`), the docstring contradictions (`PR-004`), undefined `AW_HOST` semantics (`PR-005`), dangling state references on profile removal (`PR-006`), missing provenance values (`PR-007`), no CLI for `default_runner` (`PR-008`), unstated runner choice in host-neutral leaves (`PR-009`), and the `aw-profile` name collision (`PR-010`).

### Step R7

- Checked: `28fod-toq58` consumes `dispatch_for_state` and owns its own verbs, completions, `command_surface` entries, and `docs/cli-output-contract.md`, but not `aw profile` leaves or `docs/runner-profiles.md`; `15vom-fum68` does not touch runner profiles. Completion tables in `tests/test_completion.py` pin `aw oc profile <TAB>`, which the plan now leaves unchanged (`PR-015`).

### Step S5

- Checked: `## Open questions`. OQ-01 (Antigravity dispatch adapter) is resolved for this plan's behavior from repository evidence; the Set-scope question is carried by `28fod-toq58` in `## Deferred` and raised to the maintainer as a non-gating question. No blocking question remains.

### Pass 2

- Re-checked the complete revised plan: front matter, `## Goal` and its Mermaid flowchart, `E-01..E-06`, `## Project conventions discovered (Step 0)`, `## Findings`, `## Proposed changes`, `## Deferred`, `## Scope check`, `## Required tests / validation`, `## Spec / documentation sync`, `## Open questions`, `V-01..V-06`, and `## Approval and execution gate`.
- Replaced the `E-NEW` placeholders and cross-references with the assigned ids, filled V-05 and V-06, and added the module docstring example update to E-01.
- `aw ipd lint --phase author --agent` returned `clean` with one `IPD-Z603` info advisory (6 E-items against guidance of about 5). Accepted: E-05 and E-06 are small single-file steps, and a further split would add a dependency edge without reducing risk.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | UNDER-SCOPE | R1 / Schema storage and version | agent_workflows/runner_profiles.py:232, 240-254, 279; tests/test_runner_profiles.py:3576, 3976 | The store refuses unknown top-level keys and its own comment requires a version bump with the first consumed new key; the plan named neither where per-state bindings live nor the bump, and the tests pinning the constants were outside Scope-Paths. | C:Low; U:Low; S:Medium; F:Low; Overall:Low | FIXED | E-01 adds a top-level `states` key, `SCHEMA_VERSION = 3`, a write-version-3-only-with-a-binding rule (mutators preserve version), omission when empty (digest stable), and the constant-test updates; `tests/test_runner_profiles.py` joins Scope-Paths. |
| PR-002 | HIGH | IN-SCOPE | R4 / Undispatchable host | agent_workflows/run_dispatch.py:112-130; agent_workflows/agy_runipd.py:2207-2211 | `RUNNER_ADAPTERS` registers only `oc` and `agy_runipd` has no `as <profile>` clause, so an `agy` host chosen by `AW_HOST`, a state profile, or `PATH` resolves but cannot launch. | C:Low; U:Medium; S:Low; F:Low; Overall:Low | FIXED | E-05 routes a resolved `agy` to the existing `adapter_for` refusal (exit 2, before any host starts); OQ-01 resolved; a Deferred row carries the adapter work to `28fod-toq58`. |
| PR-003 | MEDIUM | IN-SCOPE | R4 / Duplicated resolution | agent_workflows/run_dispatch.py:1-40 ("RESOLUTION IS NOT DUPLICATED HERE") | `dispatch_for_state` as drafted resolved model and variant, which the host driver resolves again. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-05 resolves only runner and profile name and forwards `as <profile>`; V-05 checks no `--model`/`--variant` is injected. |
| PR-004 | MEDIUM | IN-SCOPE | R4 / Contradicted contracts | agent_workflows/runner_profiles.py `resolve` docstring and refusal text; agent_workflows/run_dispatch.py docstring ("FAIL CLOSED, NEVER FALL BACK"); spec 12com-duv52 R-07 | The `PATH` fallback contradicts two shipped contracts. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 keeps `resolve(generic=True)` and `aw run ipd` unchanged and updates the `resolve` text; E-05 updates the `run_dispatch.py` paragraph. |
| PR-005 | MEDIUM | IN-SCOPE | R3 / AW_HOST semantics | `grep -rn AW_HOST agent_workflows/` (no match); runner_profiles.py RunnerSpec aliases `opencode`, `antigravity` | The plan gave no validation rule for `AW_HOST` and no rule for a state profile on another host or an explicit `--as`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 canonicalizes through `canonical_runner`, refuses unknown values, treats empty as unset, applies a state profile only on a matching host, and lets `--as` decide its host. |
| PR-006 | MEDIUM | UNDER-SCOPE | R4 / Dangling state references | agent_workflows/runner_profiles.py:1393 (`remove_profile`), 1078 (`_validate_referential_integrity`) | `remove_profile` handles only per-runner default references, so removing a state-bound profile would leave a store that load refuses. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 extends the explicit-decision rule (`clear_default`/`replacement`) to state bindings; E-04 (a) and V-01 test it. |
| PR-007 | MEDIUM | UNDER-SCOPE | R4 / Closed provenance set | agent_workflows/runner_profiles.py:717; tests/test_runner_profiles.py:2184, 2300 | New tiers had no provenance values, and tests fail any value outside the closed set. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 adds `env-host`, `state-profile`, `path-detected`. |
| PR-008 | MEDIUM | UNDER-SCOPE | R4 / No CLI for default_runner | agent_workflows/runner_profile_wizard.py:627 (only setter) | The R-07 refusal must name a working fix, but no command sets `default_runner`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 adds `aw profile default-runner HOST` and `--clear`. |
| PR-009 | MEDIUM | IN-SCOPE | R4 / Runner choice in host-neutral leaves | agent_workflows/cli.py:20303 (`_guard_profile_runner`), 20321 (`_run_oc_profile`), 20472 (`profile_runner`) | Shared handlers read `profile_runner` and refuse cross-host operations; the plan did not say how each `aw profile` leaf picks a runner. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 states the rule per leaf and the `profile <verb>` result `command`. |
| PR-010 | LOW | IN-SCOPE | R4 / Name collision | agent_workflows/aw_profile.py (`aw-profile` console script) | `aw profile` and the run-trace `aw-profile` script share a name. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-06 adds a disambiguation sentence to `docs/runner-profiles.md`. |
| PR-011 | MEDIUM | IN-SCOPE | R1 / Test commands | `ls tests/test_run_dispatch*.py` (no match); tests/test_cli.py:930 (`RunDispatchHelpSurfaceTests`, module `pytestmark = pytest.mark.slow`) | Test globs named nonexistent files, the new test file had no core marker, and validation lacked the bare core tier and the sanitizer. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Required tests lists real files, `-o addopts=""` for `tests/test_cli.py`, bare `python3 -m pytest`, mypy, and `aw sanitize --agent`; E-04 requires `pytest.mark.core`. |
| PR-012 | LOW | IN-SCOPE | R2 / Qualified ids and gate | plan `## Spec / documentation sync`; .aw/system/workflows/plan-review/steps/s7-finalize.md (gate contract) | `AC-04` was unqualified, the gate was incomplete, and spec `12com-duv52` is still `to-review`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Cited as `12com-duv52 AC-04`; full gate added; Spec sync notes the spec status. |
| PR-013 | LOW | IN-SCOPE | R2 / Exit-code ownership | spec 12com-duv52 R-07 (exit 2); agent_workflows/run_dispatch.py `EXIT_CANNOT_RUN`, `dispatch()` | The plan did not say who maps a resolution error to exit 2. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-05 maps `RunnerProfileError`/`RunDispatchError` to `EXIT_CANNOT_RUN` (2), as `dispatch()` does. |
| PR-014 | HIGH | UNDER-SCOPE | R2 / Parser-leaf declarations | tests/test_command_surface_declarations.py (`test_zero_undeclared_parser_leaves`); agent_workflows/command_surface.py:2271-2345; tests/conformance_matrix.py:190-191, 466-475 | New `aw profile` leaves fail the declaration test unless declared, and positional leaves need conformance exemptions; neither path was in scope. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 adds the declarations and exemptions; both paths join Scope-Paths; V-03 runs the conformance tests. |
| PR-015 | MEDIUM | IN-SCOPE | R7 / Completion tables | tests/test_completion.py:443-461 (`aw oc profile <TAB>`) | Adding leaves to `aw oc profile` would break pinned completion expectations. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 keeps `set-state`/`clear-state` only under `aw profile`; V-03 runs `tests/test_completion.py`. |
| PR-016 | MEDIUM | UNDER-SCOPE | R1 / Stale user docs | docs/runner-profiles.md:25 (`schema_version: 2` example), 265 (version paragraph); 28fod-toq58 Scope-Paths (only `docs/cli-output-contract.md`) | A version 3 store makes the user docs stale, and no sibling owns `docs/runner-profiles.md`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | New E-06 updates `docs/runner-profiles.md`; path joins Scope-Paths; V-06 checks the diff. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Where do per-state bindings live in the store? | A new top-level `states` map (state name to profile name), mirroring `roles`. | Nested under `defaults` (rejected: `defaults` holds per-field values, and a state binding may cross runners like `roles`). | runner_profiles.py `roles` precedent (DECISION 01-20jej-fom75-D2); unknown-key refusal at line 279; reversible before any store is written at version 3. | Yes |
| D-2 | How is `plan` stored? | An input alias for `graduate` only; the stored document holds canonical names and refuses a stored `plan` key. | Store both names (rejected: one state could carry two bindings). | Spec 12com-duv52 R-07 lists `graduate`/`plan` as one state. | Yes. |
| D-3 | Where does `PATH` host detection apply? | Only in `resolve_for_state` (verb-first commands); `resolve(generic=True)` and `aw run ipd` keep requiring `default_runner`. | Apply everywhere (rejected: changes shipped `aw run ipd` behavior that R-07 does not ask to change). | Spec 12com-duv52 R-07 scope; run_dispatch.py "FAIL CLOSED, NEVER FALL BACK". | Yes. |
| D-4 | What happens when the resolved host is `agy`? | Refuse through the existing `adapter_for` message, exit 2, before any host starts; adapter work deferred and carried by `28fod-toq58`. | Build an Antigravity adapter here (rejected: needs `agy_runipd.py` changes outside the Set's declared scope and changes `aw run ipd` for `default_runner: agy`). | run_dispatch.py:112-130; agy_runipd.py:2207-2211 ("the deferred dispatch-adapter work"); a later adapter turns the refusal into a launch. | Yes |

## Round 2

This re-review ran at HEAD `a7018ce2d5fbae728aef0b7746bb244b9fa21146` in an isolated review-sweep lane worktree after `38xan-quv61` was demoted `approved -> to-review` following `metadata-v2` and subsequent commits (including `0bac20376`). The target plan `.aw/records/plans/pending/20261122-cliverbs-01-38xan-quv61-add-per-state-runner-profile-routing-path-host-fallback-and.ipd.md` was committed and clean at turn start, so no pre-review snapshot commit was needed. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0; 0 errors, 0 warnings, 1 info: `IPD-Z603`).

AW-TIER: complex

### Step T

1. Yes: the plan bumps the user-local profile store to `SCHEMA_VERSION = 3`, adds a top-level `states` key and three `PROVENANCE_VALUES`, introduces `resolve_for_state` and `run_dispatch.dispatch_for_state` (consumed by `28fod-toq58`), and adds a new top-level `aw profile` CLI family with 8 leaves.
2. No: it changes user-local runner profile routing (`AW_HOST`, `PATH` detection), not repository commits, worktree isolation, merge locks, private-data sanitizers, or sandbox policies.
3. Yes: 6 E-items across 4 task groups touching 9 work Scope-Paths (4 production modules, 4 test files, and `docs/runner-profiles.md`), plus Set `cliverbs` cross-plan coordination with `17vin-nan46`, `15vom-fum68`, and `28fod-toq58`.
4. No: prior `scope_paths` omitted `tests/test_usage_refusal_agent_record.py`, whose `REQUIRED_LEAVES` count assertion fails when new required-positional `aw profile` leaves are added; added via `artifact_meta.append` during this review.
5. Yes: `runner_profiles.py` fails closed on unknown keys, `run_dispatch.py` now ships `_dispatch_agy` and `DEFAULT_RUN_RUNNER = "agy"`, and a broken `REQUIRED_LEAVES` count or stale `"no dispatch adapter"` test fails the core merge gate.

AW-TIER: complex

### Step R1

- Checked: `agent_workflows/run_dispatch.py` (`_dispatch_agy` lines 98-126, `RUNNER_ADAPTERS` lines 130-133 registering both `"agy"` and `"oc"`, `adapter_for` lines 142-167, `DEFAULT_RUN_RUNNER = "agy"` line 206, `resolve_default_runner` lines 209-225; verified commit `0bac20376`); `tests/test_review_perf_and_agy_defaults.py:252-273` (`test_run_dispatch_defaults_to_agy_and_routes_agy_adapter`); `agent_workflows/runner_profiles.py` (`SCHEMA_VERSION` 232, `SUPPORTED_SCHEMA_VERSIONS` 254, `ALLOWED_DOCUMENT_KEYS` 278, `ROLE_NAMES` 300, `ProfileConfig.schema_version` 570, `PROVENANCE_VALUES` 717, `parse_roles` 988, `_validate_referential_integrity` 1078, `from_document` 1125, `_replace` 1349, `remove_profile` 1393-1442, `resolve` 1560-1615); `agent_workflows/cli.py` (`p_oc_profile` 6558-6675, `p_agy_profile` 6878, `_oc_profile_result` 21739, `_guard_profile_runner` 21772, `_run_oc_profile` 21790, `_oc_profile_add` 21819, `_oc_profile_list` 21950, `_oc_profile_show` 22000-22026, `_oc_profile_default` 22101); `agent_workflows/command_surface.py:2287-2430`; `tests/conformance_matrix.py:190-191, 376-381, 471-480`; `tests/test_usage_refusal_agent_record.py:37-95` (`_discover_required_arg_leaves`, `assert len(REQUIRED_LEAVES) == 72`); `tests/test_runner_profiles.py:3576-3657, 3974-3988`; `docs/runner-profiles.md`; spec `12com-duv52` (status `to-review`, R-07, R-08, AC-04); orchestrator `17vin-nan46` and sibling `28fod-toq58`.
- Found `PR-201` (BLOCKER), `PR-202` (HIGH), `PR-203` (MEDIUM), `PR-204` (MEDIUM), and `PR-205` (LOW); all fixed in place.

### Step R2

- Checked: E/V 1:1 bijection (`E-01..E-06` <-> `V-01..V-06`, unchanged IDs and checkboxes), dependency order (`E-01 -> E-02 -> E-03`/`E-05` -> `E-04`/`E-06`), updated `scope_paths` (10 total / 9 work paths, all existing paths verified present on disk), `item_dependencies` (`none`), post-cutover `SPEC-PLAN-TRACE` qualified citations (`12com-duv52 R-07`, `12com-duv52 R-08` in `E-01`, `E-02`, `E-03`, `E-05`; `12com-duv52 AC-04` in `V-01`, `V-02`, `V-03`, `V-05`), satisfiable evidence in every `V-*` (replaced the broken `"no dispatch adapter"` assertion for live `"agy"` with both-host dispatch + patched-registry refusal), and post-cutover execution contract in the gate.

### Step R3

- Checked (full form): `AW_HOST` validation (canonicalized via `canonical_runner`, refusing unknown values rather than silently falling back), `PATH` detection (restricted to two fixed binary names `"opencode"` and `"agy"` via `shutil.which`; no environment value reaches subprocess argv), closed `ALLOWED_DOCUMENT_KEYS` and `STATE_NAMES` vocabulary (storing profile names only, never inline shell commands or models), and safe fail-closed schema version bump to 3 when a state binding is added so older `aw` binaries emit the upgrade error rather than silently dropping `states`.

### Step R4

- Checked: correctness against live `run_dispatch.py` (`_dispatch_agy` and `DEFAULT_RUN_RUNNER = "agy"`), `tests/test_usage_refusal_agent_record.py` core-gate parity (`REQUIRED_LEAVES`), `resolve_for_state` provenance rules across all 5 tiers (including `state-profile` field relabeling under tier 2 when `--host`/`AW_HOST` matches a state profile), `ProfileConfig()` default version vs loaded v1/v2 store version preservation, host-neutral `aw profile` edge cases (`profile_runner=None` in `_guard_profile_runner`, `_oc_profile_result`, `_oc_profile_show`, `_oc_profile_add`), right-sizing (6 focused single-concern E-items), and user docs (`docs/runner-profiles.md` with zero em or en dashes).

### Step R5

- Checked through all eight personas (QA/QC, testing/regression, UI/UX, architect, software engineer, power user, novice, stakeholder): caught the two execution-blocking failures that would have hit the executor immediately (testing `agy` as undispatchable when `_dispatch_agy` is already registered, and failing `test_usage_refusal_agent_record.py::test_exclusion_set_size_and_members` in the bare core tier).

### Step R6

- Checked: decomposition assessment at 6 E-items across 4 task groups and 9 work Scope-Paths (10 total). No split is recommended: `38xan-quv61` is already Order 01 of Set `cliverbs`, every E-item builds directly on E-01's schema/vocabulary and stays focused on one concern, and splitting further would add Set coordination overhead without reducing risk. Cohesion rationale updated in the gate.

### Step R7

- Checked: Set `cliverbs` orchestrator `17vin-nan46` (`item_dependencies: executed:38xan-quv61, executed:15vom-fum68, executed:28fod-toq58`) and siblings `15vom-fum68` (Order 02, `aw show` views, no overlap with runner profiles) and `28fod-toq58` (Order 03, consumes `run_dispatch.dispatch_for_state` from `38xan-quv61` E-05 and owns full native `agy_runipd.py` `as <profile>` / `validate` resolution in E-06). `38xan-quv61`'s updated `dispatch_for_state` contract aligns cleanly with `28fod-toq58` and live `run_dispatch.py`. (Note for downstream review of `28fod-toq58`: `28fod-toq58` E-06 still assumes `_dispatch_agy` does not exist yet in `run_dispatch.py`; `28fod-toq58` will be reconciled during its own review.)

### Proofreading

Checked the complete revised plan against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md` and Section 11.1 code-citation rules.

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `Scope`, `E-05`, `E-04(d)`, `V-05`, `Project conventions`, `Findings`, `Deferred`, `OQ-01` | Claimed `RUNNER_ADAPTERS` is OpenCode-only and demanded `dispatch_for_state` refuse resolved `agy` with exit 2 `"no dispatch adapter"` | Aligned with shipped `_dispatch_agy` in `RUNNER_ADAPTERS` (commit `0bac20376`): `dispatch_for_state` routes both `oc` and `agy`; `"no dispatch adapter"` tested via patched `RUNNER_ADAPTERS`; deferred full native `agy_runipd.py` `as <profile>` / `validate` resolution to `28fod-toq58` E-06 | `PR-201` |
| `E-02`, `E-06`, `V-02`, `V-06` | Claimed `aw run ipd` still refuses without `default_runner` | Distinguished `runner_profiles.resolve(cfg, generic=True)` (still refuses without `default_runner`) from `aw run ipd` (`run_dispatch.resolve_default_runner`, defaults to `DEFAULT_RUN_RUNNER = "agy"`); added `tests/test_review_perf_and_agy_defaults.py` to validation | `PR-201` |
| `Scope`, `E-03`, `V-03`, `Required tests / validation`, `Scope check` | Omitted `tests/test_usage_refusal_agent_record.py` (`REQUIRED_LEAVES == 72`) | Added `tests/test_usage_refusal_agent_record.py` to `scope_paths`, `E-03`, `Required tests`, and `V-03`; specified handler-validated `--host` on `profile add` and updating `REQUIRED_LEAVES` for the 4 new required-positional `profile` leaves | `PR-202` |
| `E-01`, `E-02`, `E-03`, `E-05`, `V-01`, `V-02`, `V-03`, `V-05` | Missing or unqualified `12com-duv52` spec citations (`spec R-07`, no `12com-duv52 AC-04`) | Qualified `12com-duv52 R-07` / `12com-duv52 R-08` in E-items and `12com-duv52 AC-04` in V-items for `SPEC-PLAN-TRACE` | `PR-203` |
| `E-01`, `E-02`, `E-03` | Unspecified fresh vs loaded `schema_version`, tier-2 `state-profile` field relabeling, and `profile_runner=None` edge cases in `_oc_profile_show`/`_guard_profile_runner` | Made all three rules explicit | `PR-204` |
| `E-01..E-06`, `Gate` | Bare drifted line numbers (`around line 20321`, `2271`, etc.) and legacy `- Status: approved` / `- Scope-Paths:` | Replaced with `path::Symbol` citations and metadata-v2 `aw show 38xan-quv61` wording; updated cohesion rationale for 9 work Scope-Paths | `PR-205` |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step S5

- Checked: `OQ-01` (`Blocking: no`, `Status: resolved`) preserved with a Round 2 update recording that `_dispatch_agy` is already registered in `run_dispatch.RUNNER_ADAPTERS` while full native `agy_runipd.py` `as <profile>` / `validate` resolution stays carried by `28fod-toq58`. All deferred rows carry valid `Carrier` (`28fod-toq58`, `15vom-fum68`). Round 2 decisions `D-1..D-3` are grounded in repository code and `Reversible: yes`. Zero findings remain OPEN or DEFERRED, and zero human-owned questions remain.

### Pass 2

- Re-read the complete revised plan after updating `scope_paths` via `artifact_meta.append`. Swept for superseded tokens (`RUNNER_ADAPTERS` OpenCode-only, `aw run ipd` refusing without `default_runner`, bare `around line`, legacy `- Status: approved` / `- Scope-Paths:`, unqualified `spec R-07`) with zero matches. Re-ran `aw ipd lint --phase review-finalize --agent`: `outcome: clean`, `exit: 0`, 0 errors, 0 warnings, 2 info (`IPD-Z603` x2, answered in the cohesion rationale).
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-201 | BLOCKER | IN-SCOPE | R1 / R4 / Shipped `run_dispatch` behavior | agent_workflows/run_dispatch.py:98-134 `_dispatch_agy` and `RUNNER_ADAPTERS`; agent_workflows/run_dispatch.py:206-225 `DEFAULT_RUN_RUNNER = "agy"` and `resolve_default_runner`; tests/test_review_perf_and_agy_defaults.py:252-273 `test_run_dispatch_defaults_to_agy_and_routes_agy_adapter`; plan E-02, E-05, E-04(d), E-06, V-05 | Commit `0bac20376` registered `"agy": _dispatch_agy` in `RUNNER_ADAPTERS` and defaulted `aw run ipd` to `"agy"` when `default_runner` is unset. The plan still claimed `RUNNER_ADAPTERS` is OpenCode-only, required E-04(d) and V-05 to assert exit 2 `"no dispatch adapter"` for a resolved `agy` (guaranteed test failure), and claimed `aw run ipd` refuses without `default_runner`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `Scope`, `E-02`, `E-05`, `E-04(d)`, `E-06`, `Project conventions`, `Findings`, `Deferred`, `OQ-01` rationale, `V-02`, `V-05`, and `V-06` so `dispatch_for_state` routes both `oc` and `agy`, `"no dispatch adapter"` is tested via patched `RUNNER_ADAPTERS`, `resolve(generic=True)` vs `aw run ipd` are stated accurately, and `tests/test_review_perf_and_agy_defaults.py` is in validation. |
| PR-202 | HIGH | UNDER-SCOPE | R2 / Core merge gate (`REQUIRED_LEAVES`) | tests/test_usage_refusal_agent_record.py:37-95 `_discover_required_arg_leaves`, `assert len(REQUIRED_LEAVES) == 72`; `aw show 38xan-quv61` `scope_paths`; plan E-03, V-03 | `test_exclusion_set_size_and_members` pins the exact count of CLI leaves with required arguments (`72`). Adding top-level `aw profile` leaves with required positional arguments (`profile show`, `profile remove`, `profile set-state`, `profile clear-state`) breaks the bare core tier unless `tests/test_usage_refusal_agent_record.py` is updated and scoped. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `tests/test_usage_refusal_agent_record.py` to `scope_paths` (via `artifact_meta.append`), `Scope`, `E-03`, `Required tests / validation`, and `V-03`; specified handler-validated `--host` on `profile add` and updating `REQUIRED_LEAVES` (+4 leaves, re-derived at execution time). |
| PR-203 | MEDIUM | IN-SCOPE | R2 / Post-cutover `SPEC-PLAN-TRACE` | `aw show 38xan-quv61` (`from_spec=12com-duv52`, filename date `20261122 >= 20261001`); `.aw/system/workflows/plan-review/steps/r2-executability.md`; plan E-01, E-02, E-03, E-05, V-01..V-06 | `38xan-quv61` links post-cutover spec `12com-duv52` but omitted `12com-duv52 R-08` in E-01/E-03, used unqualified `spec R-07` in E-02/E-05, and omitted `12com-duv52 AC-04` across all V-items. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added qualified `12com-duv52 R-07` / `12com-duv52 R-08` citations to E-01, E-02, E-03, E-05 and qualified `12com-duv52 AC-04` citations to V-01, V-02, V-03, V-05. |
| PR-204 | MEDIUM | IN-SCOPE | R4 / Edge-case clarity | agent_workflows/runner_profiles.py:570 `ProfileConfig.schema_version`, 1577-1597 `resolve`; agent_workflows/cli.py:21739-22120 `_oc_profile_result`, `_guard_profile_runner`, `_oc_profile_show` | E-01 conflated existing loaded v1/v2 version preservation with fresh `ProfileConfig()` defaulting to `SCHEMA_VERSION` 3; E-02 omitted tier-2 `state-profile` field relabeling and tier-1 `PROVENANCE_PROFILE` vs `PROVENANCE_EXPLICIT`; E-03 omitted `profile_runner=None` handling in `_guard_profile_runner` and `_oc_profile_show`'s `is_default` lookup. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Made fresh-vs-loaded `schema_version`, tier-1/tier-2 provenance mapping, and `profile_runner=None` handler behavior explicit in E-01, E-02, and E-03. |
| PR-205 | LOW | IN-SCOPE | P / R1 / Citations and metadata-v2 gate | plan E-01..E-06 (`cli.py` `20321` -> `21790`, `command_surface.py` `2271` -> `2287`); plan `Approval and execution gate` lines 214, 216 (`- Status: approved`, `- Scope-Paths:`) | Bare line-number hints drifted and the gate cited legacy `- Status:` and `- Scope-Paths:` bullets instead of metadata-v2 `aw show 38xan-quv61`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced bare line numbers with `path::Symbol` citations, updated gate wording for metadata-v2, and added a cohesion rationale for 6 E-items / 9 work Scope-Paths. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `38xan-quv61` E-05 handle `agy` now that `_dispatch_agy` is already registered in `run_dispatch.RUNNER_ADAPTERS`? | Dispatch cleanly to both `oc` and `agy` via `adapter_for(runner)` and test `"no dispatch adapter"` by monkeypatching `RUNNER_ADAPTERS` | Force `dispatch_for_state` to special-case refuse `agy` | `agent_workflows/run_dispatch.py:98-134`, `tests/test_review_perf_and_agy_defaults.py:252-273`; refusing an already-registered adapter would regress live functionality | yes |
| D-2 | Should `aw profile add` enforce `--host` via argparse `required=True` or inside `_oc_profile_add`? | Validate `--host` inside `_oc_profile_add` when `profile_runner is None`, emitting exit 2 via `_oc_profile_error` | Mark `--host` `required=True` in argparse | `agent_workflows/cli.py:6589-6597, 21845-21883`; matches `aw oc profile add` / `aw agy profile add` (where `--model` is handler-validated and needs no `conformance_matrix.py` exemption) | yes |
| D-3 | Should `38xan-quv61` be split because adding `tests/test_usage_refusal_agent_record.py` brings it to 9 work Scope-Paths? | Keep as one cohesive Order 01 child plan | Split into multiple children | 6 E-items / 9 work Scope-Paths is well below the 18/5 thresholds, every step builds directly on E-01, and `17vin-nan46`/`28fod-toq58` already depend on `executed:38xan-quv61` | yes |
