---
subject: 40tan-yut50
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/40tan-yut50.jsonl; use aw show 40tan-yut50; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 40tan-yut50

## Round 1

Reviewed `.aw/records/plans/pending/20261229-execrecord-02-40tan-yut50-emit-op-finalize-in-aw-ipd-finalize-with-git-changed-paths-i.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0), and `aw check citations` reported 0 unresolved citations across 34 checks. All five findings (`PR-001` through `PR-005`) were fixed in place with zero remaining open questions and no `scope_paths`, `item_dependencies`, or `E-*`/`V-*` count changes.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal`, `E-01`, `E-02`, `E-05` | Used `CLI`, `JSONL`, and bare `OQ-29` without first-use expansion or spec qualification, and omitted the exit code for invalid Python-level verification flags | Expanded `Command-Line Interface (CLI)` and `JSON Lines (JSONL)`, qualified `34yef-mak44 OQ-29`, and stated `EXIT_CANNOT_RUN` (exit 2) before mutation on invalid verification flag values | Technical writing Requirements 1, 5, 6, and `PR-005` |
| `E-01`, `## Proposed changes` item 1 | Described attaching `verification` directly onto `extract_plan_items_from_text` rows without projecting closed keys, omitted `original_bytes` vs `HEAD` source and `evidence["finalize_scope_fields"]` preservation, proposed `artifact_meta.history` inside `_finalize_transaction`, and omitted `-c diff.renames=true` / `C*` handling / `is_own_meta_log_path` exclusion | Specified exact closed-key projection matching `42buh-dik66`, reading `original_bytes` at both `_finalize_transaction` call sites, preserving `evidence["finalize_scope_fields"]`, reading `<records_root>/meta/<plan_id>.jsonl` directly for `turns[]`, passing `-c core.quotepath=false -c diff.renames=true` (with `C*` fallback), and excluding plan/meta paths via `is_own_meta_log_path` on both `path` and `from_path` | Technical writing Requirements 5, 6, and `PR-001`/`PR-003` |
| `E-01`..`E-05`, `V-01`..`V-05` | Omitted qualified `34yef-mak44 R-*` and `34yef-mak44 AC-*` citations (`E-05` used unqualified `AC-01`, `AC-02`, `AC-09`) | Added qualified `34yef-mak44 R-*` citations across `E-01`..`E-05` and qualified `34yef-mak44 AC-*` citations across `V-01`..`V-05` per `SPEC-PLAN-TRACE` | Post-cutover spec trace (`72wad-nit19` Section 6.2b) and `PR-002` |
| `## Required tests / validation`, `V-02`, `V-04`, `V-05`, `## Approval and execution gate` | Omitted `tests/test_command_surface_declarations.py`, `tests/test_ipd_lifecycle_cli.py`, `tests/test_writers_scope_fields.py`, `cli.py`/`command_surface.py` mypy targets, explicit human approval line, `--scope-ack`, and conditional `AW_EXECUTION_ROLE=worker` finalize ownership | Added missing targeted test suites and `mypy` modules across `V-02`/`V-04`/`V-05` and hardened `## Approval and execution gate` to match the repository execution contract | Technical writing Requirements 6, 7, `steps/s7-finalize.md`, and `PR-004` |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. Yes: adds public CLI flags (`--verifier-verdict`, `--decided-by`, `--decision`) on `aw ipd finalize` (`agent_workflows/cli.py`, `agent_workflows/command_surface.py`) and switches the tracked metadata-log finalize contract in `.aw/records/meta/<id6>.jsonl` from `op: set` to `op: finalize` (spec `34yef-mak44`).
2. Yes: modifies finalize transaction and lifecycle commit logic (`agent_workflows/ipd_lifecycle.py`) and the local pre-commit gate (`agent_workflows/hooks/executed_transition_gate.py`).
3. Moderate-large: 5 execution items across 6 `scope_paths`, Order 02 of 6-child Set `execrecord` (`54muw-kan51`), linked to post-cutover approved specification `34yef-mak44` (`from_spec: 34yef-mak44`).
4. Yes: `scope_paths` explicitly lists all 6 modified files (`agent_workflows/ipd_lifecycle.py`, `agent_workflows/hooks/executed_transition_gate.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `tests/test_writers_obligations.py`, `tests/test_ipd_finalize_record.py`).
5. Yes: an invalid `op: finalize` item schema, cross-worktree cache corruption, or broken pre-commit hook acceptance would break every `aw ipd finalize` commit across the repository.

AW-TIER: complex

### Step R1

- Checked: `aw check citations` on `40tan-yut50` (0 unresolved across 34 citations pre-edit), approved post-cutover spec `34yef-mak44` (`.aw/records/specs/approved/20261101-specexecrec-01-34yef-mak44-execution-record.spec.md`, Sections 0-10 including `OQ-18`, `OQ-29`, `OQ-31`, `R-01`..`R-12`, `AC-01`..`AC-10`), `agent_workflows/ipd_lifecycle.py` (`_build_finalize_transition_inputs`, `_changed_path_sources`, `_is_implicitly_allowed`, `is_own_meta_log_path`, `derive_baseline`, `finalize_precheck`, `retire_orchestrator`, `finalize`, `_finalize_transaction`, `run_finalize`), `agent_workflows/hooks/executed_transition_gate.py` (`_log_executed_append_verdict`, `check`), `agent_workflows/cli.py` (`p_ipd_finalize`), `agent_workflows/command_surface.py` (`ipd finalize`), `agent_workflows/status_set.py` (`apply_status_change`, `_delegate_plan_executed_to_finalize`), `agent_workflows/artifact_meta.py` (`history`, `read`, `read_at`), `tests/test_writers_obligations.py`, `tests/test_writers_scope_fields.py`, `tests/test_scope_exceeded.py`, `tests/test_cutover_log_lifecycle_and_hooks.py`, `tests/test_command_surface_declarations.py`, `tests/test_companion_doctor_and_carriers.py`, `tests/test_readers_read_at_gates.py`, orchestrator `54muw-kan51`, reviewed predecessor `42buh-dik66`, and siblings `78han-nah62` and `34piy-cog36`.
- Verified `42buh-dik66` exports `extract_plan_items_from_text` returning flat cache-row dicts (with `ordinal` and `None` cross-kind keys) while `_validate_finalize_event` rejects extra keys (`PR-001`), verified `artifact_meta.history` opens `.aw/state/index.db` and calls `_maybe_check_freshness` (`PR-003`), verified `tests/test_writers_scope_fields.py` asserts `f_res.evidence["finalize_scope_fields"]` (`PR-001`), and verified `tests/test_writers_obligations.py` is the only existing test inspecting `op: set` on the raw log after `aw ipd finalize`.

### Step R2

- Checked: `E-01`..`E-05` and `V-01`..`V-05` 1:1 bijection, `scope_paths` (6 files), `item_dependencies` (`executed:42buh-dik66`), post-cutover `from_spec: 34yef-mak44` qualified citation rules (`SPEC-PLAN-TRACE`), `## Deferred / out of scope` carriers (`78han-nah62`, `34piy-cog36`, `40nex-vig96`, `87fux-now67`, all live pending plans in Set `execrecord`), `## Approval and execution gate` execution contract, runtime-demonstration reachability, and disguised human preconditions (`IPD-Q502`, none found).
- Fixed missing qualified `34yef-mak44 R-*`/`AC-*` citations (`PR-002`), missing targeted test suites and `mypy` targets (`PR-004`), and incomplete execution contract wording in `## Approval and execution gate` (`PR-004`).

### Step R3

- Checked: security, privacy, leak-sanitizer, and path-safety boundaries across `aw ipd finalize` and `executed_transition_gate.py`.
- Confirmed `op: finalize` never writes `Observed evidence` prose into `.jsonl`, validates `--verifier-verdict`/`--decided-by`/`--decision` against closed enums before any mutation, passes tainted `--scope-reason` and `changed_paths` through `42buh-dik66`'s `R-12` writer/replay leak-sanitizer and path-safety checks, fails closed when begin receipt or `base_head` commit is missing/invalid rather than fabricating `changed_paths = []`, and keeps `executed_transition_gate.py` accepting only `op: finalize` appends that replay cleanly through `artifact_meta.read_at` alongside the temporary legacy branch removed in child `34piy-cog36`.

### Step R4

- Checked: correctness, data integrity, architecture reuse (`artifact_meta.extract_plan_items_from_text`, `artifact_meta.FINALIZE_*`, `ipd_lifecycle.is_own_meta_log_path`, `status_set.apply_status_change`), anti-regression coverage (`test_writers_obligations.py`, `test_writers_scope_fields.py`, `test_scope_exceeded.py`, `test_ipd_lifecycle_cli.py`, `test_command_surface_declarations.py`, `test_cutover_log_lifecycle_and_hooks.py`, `test_executed_transition_gate_e2e.py`), KISS, right-sizing (5 focused E-items across 6 files), and `## Spec / documentation sync` truthfulness (`aw ipd finalize --help` updated here; full guide/records docs owned by child `87fux-now67`).
- Fixed the closed-key `items[]` contract mismatch with `42buh-dik66` and `original_bytes` / `finalize_scope_fields` handling (`PR-001`), fixed `_collect_prior_turn_seqs` cross-worktree cache pollution, and hardened `_compute_finalize_changed_paths` against global `diff.renames=copies` and plan-file renames (`PR-003`).

### Step R5

- Checked: all eight reviewer personas against `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas` (QA/QC, testing/regression, UI/UX, architect, software engineer, power user, novice, stakeholder).
- Confirmed both `_finalize_transaction` call sites (non-git/companion-lane-staged and coordinator-worktree) receive `original_bytes` and verification flags, hand-finalized orchestrators (`34yef-mak44 OQ-29`) and `retire_orchestrator` rollup retirement preserve distinct contracts, CLI flags expose clean defaults and `--help` text, and `tests/test_writers_scope_fields.py` / `tests/test_command_surface_declarations.py` remain green.

### Step R6

- Checked: scope cohesion and right-sizing across `E-01`..`E-05` and the 6 declared `scope_paths` within 6-child Set `execrecord` (`54muw-kan51`).
- Split-Recommended: no

### Step R7

- Checked: Set `execrecord` orchestrator `54muw-kan51`, reviewed predecessor `42buh-dik66` (`executed:42buh-dik66`), downstream children `78han-nah62` (Order 03) and `34piy-cog36` (Order 04), and parallel child `40nex-vig96` (Order 05).
- Confirmed strict `scope_paths` disjointness with parallel `40nex-vig96`, exact CLI flag name/choice alignment with `78han-nah62`, exact closed-key `items[]` alignment with `42buh-dik66` after `PR-001` fix, and clean staging of `executed_transition_gate.py` acceptance before `34piy-cog36` removes the legacy `_SCOPE_FIELDS` branch.

### Step S5

- Checked: `## Open questions`, `## Goal`, `E-01`..`E-05`, `## Approval and execution gate`, and spec `34yef-mak44` Sections 4, 8, and 10.
- Confirmed zero open questions, zero disguised human preconditions (`IPD-Q502`), zero unfixed findings (all 5 findings `PR-001` through `PR-005` are `FIXED`), and zero `attended: required` needs.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | R7/Cross-Plan & R4/Correctness | `.aw/records/plans/pending/20261229-execrecord-02-40tan-yut50-emit-op-finalize-in-aw-ipd-finalize-with-git-changed-paths-i.ipd.md` `E-01` and `Proposed changes` item 1; `.aw/records/plans/pending/20261229-execrecord-01-42buh-dik66-register-op-finalize-schema-validation-replay-and-sqlite-cac.ipd.md` `Proposed changes` items 1-2; `agent_workflows/ipd_lifecycle.py::_finalize_transaction`; `tests/test_writers_scope_fields.py::test_phase_b_finalize_and_log_replay_widened` | `42buh-dik66`'s `extract_plan_items_from_text` returns flat cache-row dicts carrying `ordinal` and cross-kind `None` keys, whereas `42buh-dik66`'s `_validate_finalize_event` enforces exact closed keys on `op: finalize`'s `items[]` (rejecting `ordinal` and extra keys); `E-01` also omitted specifying `original_bytes` (current working-tree bytes, not `HEAD`) across both `_finalize_transaction` call sites, legacy `None` state/result fallback, and preserving `evidence["finalize_scope_fields"]`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified exact closed-key `items[]` projection (`execution`: `{"item_id", "item_kind", "execution_state"}`; `validation`: `{"item_id", "item_kind", "validates", "result", "verification"}`), passing `original_bytes` at both `_finalize_transaction` call sites, legacy `None` -> `"pending"` fallback, and preserving `evidence["finalize_scope_fields"]`. Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R2/Executability | `.aw/records/meta/40tan-yut50.jsonl` (`from_spec: 34yef-mak44`); `.aw/records/specs/approved/20261101-specexecrec-01-34yef-mak44-execution-record.spec.md`; `.aw/records/plans/pending/20261229-execrecord-02-40tan-yut50-emit-op-finalize-in-aw-ipd-finalize-with-git-changed-paths-i.ipd.md` `E-01`..`E-05`, `V-01`..`V-05` | Post-cutover spec `34yef-mak44` (date `20261101 >= 20261001`) requires qualified `34yef-mak44 R-*` citations in `E-*` items and qualified `34yef-mak44 AC-*` citations in `V-*` items (`SPEC-PLAN-TRACE`, spec `72wad-nit19` Section 6.2b); `E-01`..`E-04` and `V-01`..`V-05` lacked them and `E-05` used unqualified `AC-01`, `AC-02`, `AC-09`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added qualified `34yef-mak44 R-01`, `34yef-mak44 R-02`, `34yef-mak44 R-09`, `34yef-mak44 R-11`, and `34yef-mak44 R-12` citations across `E-01`..`E-05` and qualified `34yef-mak44 AC-01`, `34yef-mak44 AC-02`, `34yef-mak44 AC-09`, and `34yef-mak44 AC-10` citations across `V-01`..`V-05`. Recommendation strength: very strong. |
| PR-003 | HIGH | IN-SCOPE | R4/Correctness & R3/Security | `.aw/records/plans/pending/20261229-execrecord-02-40tan-yut50-emit-op-finalize-in-aw-ipd-finalize-with-git-changed-paths-i.ipd.md` `E-01` and `Proposed changes` item 1; `agent_workflows/artifact_meta.py::history`; `agent_workflows/ipd_lifecycle.py::_finalize_transaction`; `agent_workflows/ipd_lifecycle.py::is_own_meta_log_path` | Calling `artifact_meta.history` inside `_finalize_transaction`'s coordinator worktree (`wt_meta_ctx`) triggers `_maybe_check_freshness` against the shared `.aw/state/index.db`; running `git diff --name-status -M -z` without `-c diff.renames=true` (or `C*` two-path parsing) risks NUL token desynchronization under global `diff.renames=copies`; and exclusion did not cover renames touching the plan `.md` or companion meta logs via `is_own_meta_log_path`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `_collect_prior_turn_seqs` to read `<records_root>/meta/<plan_id>.jsonl` directly with zero SQLite cache access, added `-c diff.renames=true` and defensive `C*` two-path handling to `_compute_finalize_changed_paths`, and excluded plan/meta paths across both `path` and `from_path` using `is_own_meta_log_path`. Recommendation strength: strong. |
| PR-004 | MEDIUM | IN-SCOPE | R2/Executability & S7/Execution Contract | `.aw/records/plans/pending/20261229-execrecord-02-40tan-yut50-emit-op-finalize-in-aw-ipd-finalize-with-git-changed-paths-i.ipd.md` `## Required tests / validation`, `V-02`, `V-04`, `V-05`, `## Approval and execution gate`; `tests/test_command_surface_declarations.py`; `tests/test_writers_scope_fields.py` | `## Approval and execution gate` omitted the explicit human-approval line, `--scope-ack`, and the conditional `AW_EXECUTION_ROLE=worker` prohibition; `V-02` omitted `tests/test_command_surface_declarations.py` and `tests/test_ipd_lifecycle_cli.py`; `V-04` omitted `tests/test_writers_scope_fields.py`; and `V-05` omitted `cli.py` and `command_surface.py` from `mypy`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Hardened `## Approval and execution gate` with explicit human approval, `--scope-ack`, and conditional `AW_EXECUTION_ROLE=worker` / standalone finalize wording; added the missing test suites to `V-02`/`V-04` and expanded `mypy` in `## Required tests / validation` and `V-05` to all four edited production modules. Recommendation strength: strong. |
| PR-005 | LOW | IN-SCOPE | P/Proofread | `.aw/records/plans/pending/20261229-execrecord-02-40tan-yut50-emit-op-finalize-in-aw-ipd-finalize-with-git-changed-paths-i.ipd.md` `## Goal`, `E-01`, `E-02`, `E-05` | Left `CLI` and `JSONL` unexpanded on first use, cited bare `OQ-29` without qualifying `34yef-mak44 OQ-29`, and did not state `EXIT_CANNOT_RUN` (exit 2) before mutation for invalid Python-level verification flags in `finalize(...)`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded `Command-Line Interface (CLI)` and `JSON Lines (JSONL)` on first use, qualified `34yef-mak44 OQ-29`, and specified `EXIT_CANNOT_RUN` (exit 2) pre-mutation validation in `E-02` and `Proposed changes` item 1. Recommendation strength: medium. |
