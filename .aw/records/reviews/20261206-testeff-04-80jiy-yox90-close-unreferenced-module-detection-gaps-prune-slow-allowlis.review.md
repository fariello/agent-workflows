---
subject: 80jiy-yox90
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/80jiy-yox90.jsonl; use `aw show 80jiy-yox90`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 80jiy-yox90

## Subject-Path

.aw/records/plans/pending/20261206-testeff-04-80jiy-yox90-close-unreferenced-module-detection-gaps-prune-slow-allowlis.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-06 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0), and `aw ipd lint --phase review-finalize --agent` caught `check.ipd-uncarried-obligation` on `## Deferred / out of scope (with reason)` (fixed in `PR-001`). Every target module (`agent_workflows/_cli_vocab.py`, `agent_workflows/_lazy.py`, `agent_workflows/run_analytics_attempts.py`), `tests/slow_allowlist.txt` (645 entries), `conftest.py` allowlist/budget hooks, `pyproject.toml`, and Set `testeff` sibling dependencies (`67zox-yed93`, `37vah-sat71`, `49sem-geh94`, `23qaj-keg13`) were verified directly from repository source. All five findings (`PR-001`..`PR-005`) had `Low` overall remediation risk and were fixed in place. Zero human open questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal`, `E-01`..`E-04`, `## Findings`, `## Proposed changes`, `## Deferred / out of scope`, `## Open questions` | Unexpanded acronyms (`IPD`), ungrounded Set `testeff` siblings, and unqualified helper references (`support.run_cli_inproc`, `support.clone_template_git_repo`) | Expands acronyms on first use, grounds orchestrator `67zox-yed93` and Orders 01-03 (`37vah-sat71`, `49sem-geh94`, `23qaj-keg13`), and normalizes code citations to `path::Symbol` | Technical writing standard Requirements 1, 2, 4, 5, 11 and `steps/p-proofread.md` Section 11.1 |
| `## Proposed changes (ordered, validatable)` | Prose-only description of the E-01/E-02 -> E-03 -> E-04 verification and conditional Wave 2 backlog flow | Adds a Mermaid `flowchart TD` illustrating E-01/E-02 -> E-03 -> E-04 and the `make test-all > 120s` decision branch | Technical writing standard Requirement 12(b), 12(d), 12(e) |
| `E-01`..`E-04`, `## Deferred / out of scope`, `V-01`..`V-04`, `## Approval and execution gate` | Generic test descriptions in `E-01`/`E-02`, missing `- Carrier-Declined:` subfield on `## Deferred / out of scope`, hardcoded live count `645` in `V-03`, unnoted `--scope-reason` for conditional backlog creation in `E-04`, and unconditional `aw ipd finalize` gate wording | Specifies exact verified public contracts and error paths for all three modules, adds `- Carrier-Declined:` for conditional Wave 2 evaluation, requires re-deriving allowlist counts and checking `--collect-only` + `0 unlisted slow tests`, documents `--scope-reason`/`--scope-ack`, and restores the full compliant execution contract | Checks R1, R2, R3, R4, and S5 (`PR-001`..`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/80jiy-yox90.jsonl` (`plan_role: child`, `order: 4`, `set: testeff`, `item_dependencies: executed:23qaj-keg13, executed:37vah-sat71, executed:49sem-geh94`, 4 `scope_paths`), 4 E-items across 2 task groups, Set `testeff` orchestrator `67zox-yed93` and siblings `37vah-sat71`, `49sem-geh94`, `23qaj-keg13`, `agent_workflows/_cli_vocab.py`, `agent_workflows/_lazy.py`, `agent_workflows/run_analytics_attempts.py`, `tests/slow_allowlist.txt`, `conftest.py`, and `pyproject.toml`.
1. Yes: updates `tests/slow_allowlist.txt` (consumed by `conftest.py::pytest_collection_modifyitems` and `pytest_terminal_summary`), optionally updates budget comments in `pyproject.toml`, and owns whole-Set verification for orchestrator `67zox-yed93`.
2. No: adds two behavioral unit test files, prunes `tests/slow_allowlist.txt`, optionally updates comments in `pyproject.toml`, and runs read-only verification commands plus an optional `aw backlog new` filing.
3. No: bounded to 4 E-items across 2 task groups and 4 declared `scope_paths`.
4. Yes: `scope_paths` declares all 4 primary files (`tests/test_cli_vocab_and_lazy.py`, `tests/test_run_analytics_attempts.py`, `tests/slow_allowlist.txt`, `pyproject.toml`), with explicit `--scope-reason` handling noted if `E-04` creates a conditional Wave 2 backlog item.
5. No: adding unit tests and pruning stale allowlist entries is local and easily reversible.

AW-TIER: standard

### Step R1

- Checked: `agent_workflows/_cli_vocab.py` (30 lines, 6 exported vocabulary constants, zero-heavy-import invariant), `agent_workflows/_lazy.py` (46 lines, `LazyModule` and `lazy_module`), `agent_workflows/run_analytics_attempts.py` (604 lines, `attempts_path`, `load_attempt_rows`, `parse_attempt_*`, `AttemptQueryError`, `summarize_group`, `view_attempts`, `view_tools`, `view_experiment`), `tests/slow_allowlist.txt` (verified 645 non-comment entries, `<node_id>\t<reason>` format), `conftest.py` (`_load_slow_allowlist`, `pytest_collection_modifyitems`, `pytest_sessionfinish`, `pytest_terminal_summary`), `pyproject.toml`, and direct import scans across `tests/test_*.py` confirming all three modules currently have zero direct test suites.

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, exit 0), `aw ipd lint --phase review-finalize --agent` (caught `check.ipd-uncarried-obligation` on `## Deferred / out of scope` before repair, clean exit 0 after adding `- Carrier-Declined:`), E/V 1:1 bijection (`E-01`..`E-04` -> `V-01`..`V-04`), `scope_paths` parity plus explicit `--scope-reason` for conditional `E-04` backlog creation and `--scope-ack` for optional `pyproject.toml`, `item_dependencies: executed:23qaj-keg13, executed:37vah-sat71, executed:49sem-geh94` alignment with orchestrator `67zox-yed93`, live-count re-derivation in `V-03`, and full compliant execution gate contract (`PR-004`).

### Step R3

- Checked: no production security/privacy code modified; new unit tests are purely synthetic and local (no live-repo mutations, no secrets, no outbound calls); `E-04`'s conditional `aw backlog new` follows standard tracked record tooling.

### Step R4

- Checked: concrete test coverage mapping in `E-01` and `E-02` against every public contract and error path of the three target modules, P16 / `GEMINI.md` Rule 6 behavioral-test enforcement, `pytestmark = pytest.mark.core` requirement on both new test files, allowlist format/freshness integrity in `E-03`/`V-03`, right-sizing (4 focused E-items, 4 `scope_paths`, within `IPD-Z603`), and `## Spec / documentation sync` truthfulness.

### Step S5

- Checked: pre-existing `OQ-01` (`Blocking: no`, `Status: resolved`, normalized code citations), all findings (`PR-001`..`PR-005`, all fixed in place with Low overall remediation risk), durable `- Carrier-Declined:` on `## Deferred / out of scope`, and reviewer judgment call recorded in `### Decisions` (`D-1`, `Reversible: yes`).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R2 Executability / Structural Conformance | `aw ipd lint --phase review-finalize --agent` (`check.ipd-uncarried-obligation`); plan `## Deferred / out of scope (with reason)` | `## Deferred / out of scope (with reason)` recorded a conditional Wave 2 follow-up migration bullet without an indented `- Carrier:` or `- Carrier-Declined:` subfield, causing `aw ipd lint --phase review-finalize` to exit 1 (`check.ipd-uncarried-obligation`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added indented `- Carrier-Declined:` explaining that Wave 2 is conditional on `E-04`'s post-Set `make test-all` measurement (which files a tracked backlog item via `aw backlog new` if `> 120s`) and verified `aw ipd lint --phase review-finalize --agent` exits 0 (`clean`) (recommendation strength: very strong). |
| PR-002 | MEDIUM | UNDER-SCOPE | R1 References / R4 Testing | `agent_workflows/_cli_vocab.py:1-30`; `agent_workflows/_lazy.py:1-46`; `agent_workflows/run_analytics_attempts.py:171-604`; plan `E-01`, `E-02`, `V-01`, `V-02` | `E-01` and `E-02` described tests generically without naming the verified public symbols, failure modes, and invariants (`_cli_vocab` zero-heavy-import and re-export parity; `_lazy` deferred load, single-load cache, non-triggering `repr`, `__getattr__`/`__setattr__`/`__delattr__`/`__dir__`, `ModuleNotFoundError`/`AttributeError`; `run_analytics_attempts` `AttemptQueryError`, `MINIMUM_SAMPLE_SIZE` refusal, `bool` rejection, `MAIN_ROLE` filtering, `view_tools` `top`/zero-bytes share, `view_experiment` folding), and did not pin module-level `pytestmark = pytest.mark.core` or P16 behavioral assertions. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Named every verified contract and error path in `E-01`, `E-02`, and Proposed changes 1-2, explicitly requiring `pytestmark = pytest.mark.core` and P16 behavioral assertions, and tightened `V-01`/`V-02` timing commands (recommendation strength: strong). |
| PR-003 | MEDIUM | UNDER-SCOPE | R2 Executability | `tests/slow_allowlist.txt:1-10`; `conftest.py:166,181,215-290,314-343`; `.aw/records/meta/80jiy-yox90.jsonl`; plan `E-03`, `E-04`, `V-03`, `V-04` | `V-03` treated the authoring-time count `645` as the bar without requiring re-derivation on combined HEAD, omitted preserving `<node_id>\t<reason>` format and adding genuinely `> 2s` unlisted tests (`0 unlisted slow tests`), and omitted `--collect-only` cross-checking; `E-04` did not note that filing a conditional Wave 2 backlog item creates out-of-scope paths requiring `--scope-reason` (and `--scope-ack` if `pyproject.toml` is untouched); and `V-04` omitted `conftest.py`'s host CPU/load budget condition. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`, `E-04`, `V-03`, and `V-04` to require re-derived counts, `--collect-only` stale-node verification, `0 unlisted slow tests`, `--scope-reason`/`--scope-ack` guidance for conditional backlog files and `pyproject.toml`, and `conftest.py` host CPU/load reporting (recommendation strength: very strong). |
| PR-004 | MEDIUM | UNDER-SCOPE | R2 Executability / Gate Contract | Plan `## Approval and execution gate`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-46`; `.aw/system/workflows/plan-review/steps/r2-executability.md:59-67` | Gate unconditionally instructed `aw ipd finalize` (violating conditional runner/executor ownership under `AW_EXECUTION_ROLE=worker`) and omitted scope-fence `--scope-reason`/`--scope-ack`, hard-MUST paste-output honesty, resolved-OQ, and never-push clauses. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced the gate footer with the complete compliant execution contract matching repository rules (recommendation strength: very strong). |
| PR-005 | LOW | IN-SCOPE | Check P Technical Writing, Citations & Diagram | Plan `## Goal`, `E-01`..`E-04`, `## Findings`, `## Proposed changes`, `## Deferred / out of scope`, `## Open questions`; `.aw/system/workflows/technical-writing/technical-writing.md` Reqs 1, 2, 4, 5, 11, 12; `steps/p-proofread.md` Section 11.1 | Unexpanded acronyms (`IPD`), ungrounded Set `testeff` siblings, unqualified helper references (`support.run_cli_inproc`, `support.clone_template_git_repo`), and no Mermaid flowchart illustrating the branching E-01/E-02 -> E-03 -> E-04 (`> 120s` Wave 2 backlog) workflow. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded acronyms on first use, grounded siblings (`67zox-yed93`, `37vah-sat71`, `49sem-geh94`, `23qaj-keg13`), normalized citations to `path::Symbol`, and added the synchronized Mermaid `flowchart TD` (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `## Deferred / out of scope` satisfy `check.ipd-uncarried-obligation` for the conditional Wave 2 migration bullet? | Record `- Carrier-Declined:` stating that Wave 2 is conditional on `E-04`'s post-Set `make test-all` measurement, which files a tracked backlog item via `aw backlog new` if thorough wall time exceeds 120s (and otherwise needs no follow-up). | Pre-filing an empty speculative backlog item during review (creates premature backlog noise when Orders 01-03 may already hit `< 120s`). | `80jiy-yox90` `E-04` and `OQ-01`; `67zox-yed93` `OQ-01`; `check.ipd-uncarried-obligation` (`aw ipd lint --phase review-finalize`). | yes |
