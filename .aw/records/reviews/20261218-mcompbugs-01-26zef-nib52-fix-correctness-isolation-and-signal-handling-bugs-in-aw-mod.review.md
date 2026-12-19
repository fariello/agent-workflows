---
subject: 26zef-nib52
subject_type: ipd
ref: .aw/records/reviews/20261218-mcompbugs-01-26zef-nib52-fix-correctness-isolation-and-signal-handling-bugs-in-aw-mod.review.md
---
<!-- aw-managed: review metadata lives in .aw/records/meta/26zef-nib52.jsonl; use `aw show 26zef-nib52`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 26zef-nib52

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal`, `E-01`..`E-05`, `## Findings`, `## Proposed changes` | Short module references (`model_compare.cmd_run`), unlabeled proposed helper `allocate_compare_dir`, conditional `tools/README.md` wording | Section 11.1 `path::Symbol` anchors (`agent_workflows/model_compare.py::cmd_run`), `allocate_compare_dir` marked proposed, concrete `tools/README.md` heading and updates | Citation conformance and unconditional doc sync (`PR-008`, `PR-009`) |
| `E-01`, `V-01`, diagram | `try...except` without `BaseException`, `--rev` checked only with dirty flags, `exclude_roots` without path resolution | `resolve()`-normalized exclusion prefixes, explicit `git fetch --no-tags -- <source_repo> <target_sha>`, `--rev` resolved before `--dry-run`, `except BaseException:` cleanup of `.work/` and `compare_dir` | Prevents orphaned directories on interrupt or invalid `--rev` and symlink bypass (`PR-005`) |
| `E-02`, `V-02`, diagram | `allocate_compare_dir` placement relative to `--dry-run` and `run_label` unspecified | `--dry-run` creates no directories; `allocate_compare_dir` runs after `--dry-run`; `run_label` and `commands_by_slug` use the allocated `compare_id` | Preserves `--dry-run` no-write contract and label parity on suffix collision (`PR-003`) |
| `E-03`, `V-03` | Subcommands other than `prompt` and `run`/`runipd`/`runagy`/`review` unspecified when `spec.agent` is set | Explicit fail-closed `CompareError` for unsupported subcommands (such as `resume`) when `spec.agent` is set | Prevents passing an invalid agent flag to `resume` (`PR-006`) |
| `E-04`, `V-04`, `## Proposed changes` | Per-chunk `decode`, potential `rc` unbound on lock race, unguarded `signal.signal`, duplicate `SIGTERM` during cleanup, hand-listed exclusions without symlink safety, ambiguous `has_dirty_diff` vs `dirty_untracked_files`, single-rewrite `saved_bytes` | Incremental UTF-8 decoder, guaranteed `rc` propagation, main-thread `SIGTERM` guard with single raise, reuse `_is_excluded_untracked` + symlink containment + `dirty_untracked_files` field on `ModelOutcome`, `used_names` parked-branch loop, fixed-point `saved_bytes` helper across all `result.json` writes | Security (symlink containment), concurrency/signal safety, schema clarity, and exact `saved_bytes` parity (`PR-002`, `PR-004`, `PR-007`, `PR-008`) |
| `E-05`, `V-05`, `## Required tests / validation`, `## Spec / documentation sync` | Hardcoded "existing 11 tests", no `OverflowError` handling on `--older-than`, conditional `tools/README.md` sync | Authoring-time context for `11`, `OverflowError` rejected with `CompareError` in `cmd_clean` and `_resolve_clean_targets`, required `git diff -- tools/README.md` evidence in `V-05`, validation-pass ordering noted | Re-derivation rule, complete input validation, and concrete doc verification (`PR-007`, `PR-008`, `PR-009`) |
| `## Approval and execution gate` | Instructed `aw ipd set executed 26zef-nib52`; omitted open-questions, scope-fence, honesty, and `aw commit`/never-push contract clauses | Full execution contract with conditional runner/executor ownership of `aw ipd begin` and `aw ipd finalize`, scope fence (`--scope-reason`/`--scope-ack`, no stop-on-scope), honesty rule, and `aw commit`/never-push | Mandatory R2/S7 execution contract (`PR-001`) |

#### Issues

(none)

### Step T

1. Yes. The plan changes `aw-model-compare run --json` stdout behavior, `clean --older-than` validation and target filtering, `result.json` (`dirty_untracked_files`) and bundle layout (`dirty-untracked/`, `dirty-untracked.json`), and per-host runner flag injection. No spec exists for `aw-model-compare`.
2. Yes. The plan touches `agent_workflows/model_compare.py::check_records_backend_safe` (guards live shared records), `create_point_in_time_snapshot` (source repo isolation), `harvest_model_artifacts` (copying untracked files out of untrusted clones), and `SIGTERM` cleanup of clones and worktrees.
3. No. Five E-items in five small task groups targeting one standalone CLI module (`agent_workflows/model_compare.py`), its test file (`tests/test_model_compare.py`), and one section of `tools/README.md`.
4. Yes. `scope_paths` lists `["agent_workflows/model_compare.py", "tests/test_model_compare.py", "tools/README.md"]` (`aw show 26zef-nib52`).
5. Yes. A bug in `check_records_backend_safe` can mutate live shared records, a bug in `clean` can delete active bundles, and a bug in `dirty-untracked/` harvesting can copy host files through symlinks.
- Selected tier: `standard` (matches the plan's size assessment).

AW-TIER: standard

### Step R1

- Checked: `agent_workflows/model_compare.py` (all 2,293 lines), `tests/test_model_compare.py` (all 804 lines; 11 test methods), `tools/README.md` lines 542-577 (`## \`aw-model-compare\` (side-by-side model comparison harness)`), `agent_workflows/project_context.py::resolve_project_context` and `_read_json_file`, `agent_workflows/runner_profiles.py::RUNNER_REGISTRY`, `agent_workflows/runner_shared.py::mint_run_dir`, and CLI argument parsers across `agent_workflows/runners/oc.py`, `agent_workflows/runners/kiro.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, and `agent_workflows/cli.py`.
- Verified every finding B-01 through B-10 against current code and ran targeted probes:
  - `project_context.resolve_project_context` raised `ValueError: Unsupported schema_version 99` on `schema_version: 99`, confirming `check_records_backend_safe` L379 (`except Exception: return "repository"`) fails open; on a plain repo without `project.json` or malformed JSON, `resolve_project_context` returns `records_backend: "home"`, which `check_records_backend_safe` already refuses.
  - `git --git-dir <snapshot_git> fetch --no-tags -- <source_repo> <target_sha>` succeeded (exit 0) for both a tagged non-branch commit and a reflog-only commit, confirming the E-01 item 3 mechanism works.
  - Verified host CLI flags: `oc prompt` uses `--oc-agent` (`runners/oc.py:5938`); `kiro prompt` uses `--kiro-agent` (`runners/kiro.py:3230`); `agy prompt` and `codex prompt` accept no agent flag; `oc start` accepts `--agent [NAME]` (`runners/oc.py:4808`); `kiro start` accepts `--kiro-agent` (`runners/kiro.py:2575`) and `--agent [NAME]` (`runners/kiro.py:2667`); `oc resume` uses `--agent` as `action="store_true"` (`runners/oc.py:5000`), not an agent name.
  - Verified `.aw/system/workflows/release-review/fix-decision-policy.md` exists and `.aw/records/specs/` contains zero references to `model_compare` or `aw-model-compare`.
- All existing code symbols cited in the plan resolve; citations were updated to Section 11.1 `path::Symbol` form (`PR-009`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` to `V-01`..`V-05`), `scope_paths` coverage, `item_dependencies: none`, concrete verification evidence in every `V-*`, reachability of every `V-*` demand, absence of disguised human preconditions (`IPD-Q502`), and execution contract in `## Approval and execution gate`.
- Found and fixed `PR-001` (incomplete execution contract and forbidden `aw ipd set executed 26zef-nib52` wording in the gate) and `PR-009` (hardcoded test count bar and citation formatting).
- Every `V-01`..`V-05` demand is reachable via pytest/mypy/git-diff against the code paths created by `E-01`..`E-05`.
- Structural preflight: `aw ipd lint --phase author --agent` returned `outcome: clean`, exit 0, 0 findings before edits. Finalize lint (`aw ipd lint --phase review-finalize --agent`) returned `outcome: clean`, exit 0, 0 findings after edits.

### Step R3

- Checked (full form): trust-boundary inputs (`project.json`, `--rev`, `--older-than`, runner args, untrusted model outputs inside `clone_dir`), isolation boundaries (source repo read-only invariant, records_backend fail-closed guard, remote removal/push poisoning, marker-gated `clean`), and error/logging safety.
- Found and fixed `PR-002`: copying untracked files out of an untrusted model clone into `dirty-untracked/` without a symlink containment check would allow a model-created symlink pointing outside `clone_dir` to exfiltrate host files into the comparison bundle. E-04 now requires `_is_excluded_untracked`, path containment, and non-dereferencing / external-symlink rejection, verified in V-04.
- `check_records_backend_safe` fail-closed fix (E-01 item 1) and `CONFLICTING_RUNNER_FLAGS` expansion (E-03 item 1) close trust-boundary gaps cleanly.

### Step R4

- Checked: correctness and data integrity (A), architecture and operability (C), anti-regression and invariants (D), testing and verification (E), KISS/principles/UX (F), right-sizing and conceptual density, and spec/documentation sync.
- Found and fixed:
  - `PR-003`: `--dry-run` no-write contract (`test_dry_run_prints_plan_without_writing`) vs `allocate_compare_dir` placement and `run_label` update on suffix collision.
  - `PR-004`: `_run_model_subprocess` `rc` unbound risk on lock race, main-thread guard for `signal.signal(SIGTERM, ...)`, and single-raise guard against duplicate `SIGTERM` aborting `finally` cleanup.
  - `PR-005`: `except BaseException:` cleanup around snapshotting, pre-allocation `--rev` resolution, and `resolve()`-normalized `exclude_roots`.
  - `PR-006`: fail-closed `CompareError` for unsupported subcommands (such as `resume`) when `spec.agent` is set.
  - `PR-007`: bounded fixed-point `saved_bytes` convergence across all `result.json` write paths, and `OverflowError` handling on huge finite `--older-than` values in `cmd_clean` and `_resolve_clean_targets`.
  - `PR-008`: incremental UTF-8 decoder for fallback console streaming, `used_names` set loop for parked-branch patch deduplication, and unconditional `tools/README.md` update.
- Right-sizing check: 5 focused E-items covering ~170 lines of localized bug fixes in one standalone module (`agent_workflows/model_compare.py`), its test file, and one doc section. Splitting into multiple child IPDs would create artificial churn across the same file; single `standard` IPD is appropriate.
- Spec/doc sync: verified `tools/README.md` line 573 enumerates saved bundle outputs and must be updated; no separate spec exists.

### Step S5

- Checked: zero pre-existing open questions; zero disguised prose preconditions (`IPD-Q502`); zero findings left `OPEN` or `DEFERRED` (all PR-001 through PR-009 are `FIXED` with Low Remediation Risk); all self-resolved clarifications are `Reversible: yes` and recorded in `### Decisions` below.

### Step S6

- Checked: no `E-*` or `V-*` items were added or removed, and `scope_paths` and `item_dependencies` did not change. Swept the entire revised plan (`Goal`, `E-01`..`E-05`, Mermaid diagram, `Findings`, `Proposed changes`, `Required tests / validation`, `Spec / documentation sync`, `V-01`..`V-05`, and `Approval and execution gate`) for consistency with every fix; zero stale references remain. One pass is sufficient.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | UNDER-SCOPE | R2 / S7 Execution contract | `.aw/records/plans/pending/20261218-mcompbugs-01-26zef-nib52-fix-correctness-isolation-and-signal-handling-bugs-in-aw-mod.ipd.md:172` (`## Approval and execution gate`) | Gate instructed `aw ipd set executed 26zef-nib52` (forbidden unconditional finalize call) and omitted open-questions status, scope fence (`--scope-reason`/`--scope-ack`), hard-MUST honesty rule, and `aw commit`/never-push requirements. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced gate prose with complete execution contract including conditional runner/executor ownership of `aw ipd begin` and `aw ipd finalize`. Recommendation strength: very strong. |
| PR-002 | HIGH | UNDER-SCOPE | R3 Security / R4 Correctness | Plan `E-04` item 4(a); `agent_workflows/model_compare.py::_is_excluded_untracked:876`, `agent_workflows/model_compare.py::harvest_model_artifacts:1173` | Copying untracked files from untrusted `clone_dir` into `dirty-untracked/` lacked symlink non-dereference and path-containment guards (risking host file exfiltration via symlinks), hand-listed exclusions omitting `.aw/workflow-artifacts/` and `.git/`, and left `has_dirty_diff` vs `dirty_untracked_files` ambiguous. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Required reusing `_is_excluded_untracked`, enforcing path containment and symlink non-exfiltration, recording `dirty_untracked_files` on `ModelOutcome` (keeping `has_dirty_diff` for `dirty.diff`), and testing symlink safety in `E-05`/`V-04`. Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | R4 Correctness | Plan `E-02` item 1; `agent_workflows/model_compare.py::cmd_run:1621`; `tests/test_model_compare.py::TestModelCompareEndToEnd.test_dry_run_prints_plan_without_writing:743` | Calling `allocate_compare_dir` before `--dry-run` would break `--dry-run`'s no-write contract, while calling it after `--dry-run` without rebuilding `run_label` and `commands_by_slug` would pass a stale colliding `compare_id` as `--label`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified in `E-02` and `V-02` that `--dry-run` creates no directories and that `run_label` and `commands_by_slug` use the final allocated `compare_id`. Recommendation strength: strong. |
| PR-004 | MEDIUM | IN-SCOPE | R4 Concurrency / Signal safety | Plan `E-04` items 2-3; `agent_workflows/model_compare.py::_run_model_subprocess:1319`, `agent_workflows/model_compare.py::cmd_run:1716` | Three signal hazards: (a) skipping `proc.wait()` in `except KeyboardInterrupt` when `_watch_stop` wins the lock leaves `rc` unbound; (b) `signal.signal(SIGTERM, ...)` raises `ValueError` outside the main thread; (c) a second `SIGTERM` during `finally` cleanup would abort harvesting/cleanup. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Required guaranteed `rc` propagation across the shared lock helper, a main-thread + `hasattr(signal, "SIGTERM")` guard, and single-raise `SIGTERM` handling so cleanup completes. Recommendation strength: strong. |
| PR-005 | MEDIUM | IN-SCOPE | R4 Correctness / Isolation | Plan `E-01` items 2, 4; `agent_workflows/model_compare.py::cmd_run:1641`, `agent_workflows/model_compare.py::create_point_in_time_snapshot:906` | `try...except` without `BaseException` leaves orphaned `status: "running"` bundles on interrupt during snapshotting; invalid `--rev` without dirty flags still created a directory first; `exclude_roots` needed `resolve()` normalization for symlinked `--out` paths. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `V-01`, and diagram to resolve `--rev` before `--dry-run`, normalize `exclude_roots` with `resolve()`, and clean up on `BaseException`. Recommendation strength: strong. |
| PR-006 | MEDIUM | IN-SCOPE | R4 Correctness | Plan `E-03` item 2; `agent_workflows/model_compare.py::build_model_command:811`; `agent_workflows/runners/oc.py:5000` | `build_model_command` behavior when `spec.agent` is set on subcommands outside `prompt` and `run`/`runipd`/`runagy`/`review` (such as `resume`, where `--agent` is a boolean JSONL flag on `oc`) was unspecified. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified fail-closed `CompareError` for any unsupported subcommand when `spec.agent` is set in `E-03` and `V-03`. Recommendation strength: strong. |
| PR-007 | MEDIUM | IN-SCOPE | R4 Correctness | Plan `E-04` item 4(c), `V-04` (e), `E-05` item 1; `agent_workflows/model_compare.py::harvest_model_artifacts:1244`, `agent_workflows/model_compare.py::_execute_one_model:1471`, `agent_workflows/model_compare.py::_resolve_clean_targets:1583` | Single rewrite of `result.json` can leave `saved_bytes` off by 1-4 bytes when integer width grows (e.g. `0` -> `650`) and missed two `_execute_one_model` write paths; huge finite `--older-than` values (e.g. `1e308`) raise unhandled `OverflowError` in `timedelta`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Required a bounded fixed-point helper (up to 3 writes) for all `result.json` writes in `E-04`/`V-04` and `OverflowError` rejection with `CompareError` in `cmd_clean` and `_resolve_clean_targets` in `E-05`/`V-05`. Recommendation strength: strong. |
| PR-008 | LOW | IN-SCOPE | R4 Correctness / Docs sync | Plan `E-04` items 1, 4(b), `E-05` item 4, `## Spec / documentation sync`; `tools/README.md:573` | Independent per-chunk `decode()` corrupts multi-byte UTF-8 across 4096-byte boundaries; parked-branch dedup needed a `used_names` set loop; `tools/README.md:573` explicitly enumerates saved outputs so updating it is required, not conditional. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified incremental UTF-8 decoder, `used_names` deduplication loop, unconditional `tools/README.md` update, and `git diff -- tools/README.md` in `V-05`. Recommendation strength: strong. |
| PR-009 | LOW | IN-SCOPE | Check P / R1 / R2 | Plan `E-01`..`E-05`, `## Required tests / validation`, `V-01`..`V-05` | Short symbol names instead of Section 11.1 `path::Symbol` anchors, unlabeled proposed symbol `allocate_compare_dir`, hardcoded `11` test count in validation bar, and unstated validation-pass ordering relative to `E-05`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Normalized citations to `path::Symbol`, labeled proposed symbol, phrased `11` as authoring-time context, clarified post-`E-05` validation ordering, and tightened wording per `technical-writing.md`. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `ModelOutcome` and `result.json` record harvested untracked files (`E-04` item 4(a))? | Add `dirty_untracked_files: List[str]` to `ModelOutcome` and `result.json`, keeping `has_dirty_diff` strictly truthful for `dirty.diff`. | Set `has_dirty_diff = True` when only untracked files exist. | `agent_workflows/model_compare.py::ModelOutcome:181-183` uses each `has_*` boolean (`has_changes_diff`, `has_changes_bundle`, `has_dirty_diff`) strictly to indicate presence of its corresponding file (`changes.diff`, `changes.bundle`, `dirty.diff`). | yes |
| D-2 | How should `build_model_command` handle `spec.agent` on subcommands outside `prompt` and `run`/`runipd`/`runagy`/`review` (`E-03`)? | Raise `CompareError` fail-closed. | Pass `--agent <agent>` blindly or silently drop `spec.agent`. | `agent_workflows/runners/oc.py:5000` defines `--agent` on `resume` as `action="store_true"` (JSONL output), so passing an agent name fails or misbehaves; fail-closed matches `model_compare.py` design posture. | yes |
