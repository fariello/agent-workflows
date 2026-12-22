---
subject: 89bij-gow97
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/89bij-gow97.jsonl; use `aw show 89bij-gow97`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 89bij-gow97

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `V-02` | Required running `python3 -m pytest tests/test_agent_surface_conformance.py tests/test_shared_flag_honored.py -k "synth config init"` | Replaced `-k "synth config init"` with valid pytest expression `-k "synth and config and init"` | Unquoted spaces in `-k` cause a pytest exit-4 syntax error (`PR-001`) |
| `E-03`, `## Proposed changes (ordered, validatable)`, `V-01`, `V-03` | Did not pass `env=iso.env_overrides, cwd=iso.project_dir` to `discover_models` in test 2, did not specify `{"provider": ...}` schema or `subprocess.run` blocker in test 2, and omitted `discover_agy_catalog` stub/delegation assertions | Required passing `env=iso.env_overrides, cwd=iso.project_dir` with a valid `{"provider": ...}` `opencode.json` fixture, checking executable basename in the `subprocess.run` guard, and asserting `discover_agy_catalog()` returns `None` while `discover_agy_catalog(runner=...)` delegates | Ensures test 2 actually reads `iso.xdg_config_home` rather than ambient `os.environ` and covers both catalog probes (`PR-002`, `PR-003`) |
| `E-01` | Annotated `stub_isolated_catalog_probes(monkeypatch: Any) -> None` without noting that `tests/conformance_matrix.py` does not currently import `Any`, `Callable`, or `Mapping` | Added explicit note to update the `from typing import ...` line in `tests/conformance_matrix.py` | Prevents undefined-name lint failures when adding typed wrapper signatures (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. No. This plan modifies only test harness and conformance test files under `tests/`. Production `agent_workflows/synth_config.py`, `agent_workflows/oc_models.py`, CLI options, output schemas, and specification `37jip-mej96` R-12 remain unchanged.
2. No. None of the three declared `scope_paths` touch modules guarding private data, commits, worktree isolation, merges to main, or the sandbox (`quickpipe.excluded_paths`).
3. No. Five execution items across two task groups touching three closely coupled conformance test files (`tests/conformance_matrix.py`, `tests/test_agent_surface_conformance.py`, `tests/test_shared_flag_honored.py`).
4. Yes. All three modified test files are explicitly declared in `.aw/records/meta/89bij-gow97.jsonl` (`scope_paths`, unchanged during review).
5. No. Reversible test-only fixture edits; `tests/conformance_matrix.py` is shared across CLI conformance suites, so signature compatibility is verified immediately by the targeted conformance suites.
- Selected tier: `standard` (shared conformance harness seam across three test modules interacting with `oc_models.discover_models` and `synth_config.discover_agy_catalog`; full `R1`, `R2`, `R3`, and `R4` checks applied).

AW-TIER: standard

### Step R1

- Checked: `aw check citations` on the plan (0 unresolved across 66 citations before edit; re-verified after edit), backlog `.aw/records/backlog/graduated/20261222-synth-config-01-93dos-xij74-synth-config-init-timeout.backlog.md`, `tests/conformance_matrix.py` (`from typing import` line 50, `IsolatedProject` line 1005, `clone_isolated_project` line 1091), `tests/test_agent_surface_conformance.py` (`isolated_mutation_project` line 227, `test_agent_surface_conformance_mutation` line 235), `tests/test_shared_flag_honored.py` (`isolated_mutation_project` line 151, `test_json_flag_honored_mutation` line 291, `test_fields_flag_honored_mutation` line 321), `tests/test_synth_cli_and_protocol.py::_patch_synth_catalog_probes` (line 183), `agent_workflows/oc_models.py` (`CATALOG_TIMEOUT` line 725, `ModelCatalog` line 762, `resolve_config_path` line 632, `models_from_config` line 837, `catalog_from_config` line 1119, `discover_models` line 1138), and `agent_workflows/synth_config.py` (`_oc_models` module import line 45, `AGY_CATALOG_TIMEOUT` line 174, `discover_agy_catalog` line 1415, `discover_runner_catalog` line 1451, `config_init` line 2578, `has_sol_profile` line 2628).
- Verified zero direct by-value imports of `discover_models` or `discover_agy_catalog` across `agent_workflows/*.py`, confirming `monkeypatch.setattr` on the module attributes intercepts all callers. Verified empirically that `aw check --agent`, `aw attention --check`, and `aw sanitize --agent` all exit 0 on HEAD, while `V-02`'s `-k "synth config init"` exits 4 with a pytest expression syntax error (`PR-001`).

### Step R2

- Checked: `E-01`..`E-05` to `V-01`..`V-05` 1:1 bijection, `scope_paths` (3 files) and `item_dependencies` (`none`) in `.aw/records/meta/89bij-gow97.jsonl`, `aw ipd lint --phase author --agent` (exit 0, 0 findings), `IPD-Q502` (no disguised prose preconditions), live-artifact re-derivation convention, runtime-demonstration reachability and evidence feasibility, and execution contract in `## Approval and execution gate` (all five required elements present and conformant).
- Caught and fixed `PR-001` (HIGH): `V-02` demanded `-k "synth config init"`, which fails pytest `-k` parsing with exit code 4; verified empirically that `-k "synth and config and init"` exits 0 and selects the exact three parametrized mutation cases.

### Step R3

- Checked: full security and privacy rubric (authentication/authorization, secrets/trust boundaries, file/subprocess safety, sensitive-data exposure, privileged bypasses).
- Production code is untouched. `stub_isolated_catalog_probes` runs only inside isolated test fixtures via `monkeypatch.setattr` (auto-restored on fixture teardown), never reads credentials (delegating only to `oc_models.catalog_from_config`, which reads provider/model key names only and ignores options/headers), and eliminates unintended external CLI subprocess launches (`opencode`, `agy`) during isolated conformance runs.

### Step R4

- Checked: correctness and test isolation (caught `PR-002`: `E-03` test 2 needed explicit `env=iso.env_overrides, cwd=iso.project_dir` because `isolated_mutation_project` does not mutate `os.environ` or `Path.cwd()`, and omitted `discover_agy_catalog` stub/delegation coverage; caught `PR-003`: missing `Any`/`Callable`/`Mapping` imports in `tests/conformance_matrix.py` and executable-basename matching in `E-03` test 1), architecture and KISS (single shared helper in `tests/conformance_matrix.py` with lazy imports preserving stdlib-only module import posture, zero production coupling to `PYTEST_CURRENT_TEST`), anti-regression and invariants (preserves `37jip-mej96` R-12 production `config_init` probing, explicit `runner` injection, and isolated `opencode.json` fallback), right-sizing (5 single-concern E-items across 3 files), Mermaid flowchart alignment with prose (`technical-writing.md` requirement 12), and `## Spec / documentation sync` truthfulness (`N/A` verified: test-fixture and regression-test edits only).

### Step S5

- Checked: `## Open questions` (`No open questions`), `## Deferred / out of scope (with reason)` carriers (three explicit `Carrier-Declined` rationales verified against `37jip-mej96` R-12 and `PYTEST_CURRENT_TEST` decoupling), and all three Round 1 findings (`PR-001`..`PR-003`).
- All three findings had `Overall: Low` remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, zero open questions were resolved or added by this review round (so `### Decisions` is omitted), and zero human decisions are required (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, swept every revised section (`E-01`, `E-03`, `Proposed changes`, `V-01`, `V-02`, `V-03`) for consistency, and introduced no new ambiguities or findings. No Pass 2 is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | Unsatisfiable `pytest -k` syntax in `V-02` (R2) | `.aw/records/plans/pending/20261222-synth-config-01-89bij-gow97-stub-live-catalog-probes-in-isolated-conformance-fixtures.ipd.md#Validation and cross-check (verify before reporting done)` (`V-02`) | `V-02` required running `pytest ... -k "synth config init"`, which fails pytest `-k` expression parsing with exit code 4 (`ERROR: Wrong expression passed to '-k': synth config init: at column 7: expected end of input; got identifier`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `-k "synth config init"` with `-k "synth and config and init"` in `V-02` (verified empirically via `pytest --collect-only` to exit 0 and select the exact three parametrized mutation cases; recommendation strength: `very strong`). |
| PR-002 | MEDIUM | IN-SCOPE | Missing `env`/`cwd` wiring and `discover_agy_catalog` coverage in `E-03` (R4/R2) | `agent_workflows/oc_models.py::resolve_config_path:647`, `tests/conformance_matrix.py::IsolatedProject:1005`, `tests/test_agent_surface_conformance.py::isolated_mutation_project:227` | `E-03` test 2 wrote `iso.xdg_config_home / "opencode" / "opencode.json"` without specifying `env=iso.env_overrides, cwd=iso.project_dir` when calling `discover_models` (causing `resolve_config_path` to read `conftest.py`'s empty `os.environ["XDG_CONFIG_HOME"]` instead of `iso.xdg_config_home`), and omitted testing `discover_agy_catalog`'s `None` default and explicit-`runner` delegation required by `E-01`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`, `Proposed changes`, `V-01`, and `V-03` to pass `env=iso.env_overrides, cwd=iso.project_dir` with a valid `{"provider": ...}` fixture and `subprocess.run` blocker, and added assertions for `discover_agy_catalog()` returning `None` and `discover_agy_catalog(runner=...)` delegating directly (recommendation strength: `strong`). |
| PR-003 | LOW | IN-SCOPE | Missing `typing` imports in `E-01` and executable basename check in `E-03` (R1/R4) | `tests/conformance_matrix.py:50` (`from typing import Dict, List, Optional, Sequence, Tuple`), `.aw/records/plans/pending/20261222-synth-config-01-89bij-gow97-stub-live-catalog-probes-in-isolated-conformance-fixtures.ipd.md#Detailed Implementation Checklist (TODO)` (`E-01`, `E-03`) | `E-01` annotated `stub_isolated_catalog_probes(monkeypatch: Any)` and wrapper parameters without noting that `tests/conformance_matrix.py` currently lacks `Any`, `Callable`, and `Mapping` imports; `E-03` test 1 did not specify checking the command executable basename so resolved paths to `opencode` or `agy` are also caught. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added explicit note in `E-01` to import `Any`, `Callable`, and `Mapping` in `tests/conformance_matrix.py`, and specified checking `Path(str(cmd[0])).name` in `E-03` test 1 (recommendation strength: `medium`). |
