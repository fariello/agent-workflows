---
subject: 60yuk-pav30
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/60yuk-pav30.jsonl; use aw show 60yuk-pav30; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 60yuk-pav30

## Round 1

This review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261202T031140Z-1924388`). The target plan `.aw/records/plans/pending/20261201-metastore-348-60yuk-pav30-replace-retired-index-md-allowlist-fixture-in-test-agents-bl.ipd.md` was committed and clean, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings). The review examined backlog item `25xug-mek66`; `Set: metastore` orchestrator `49hok-bak49` (`E-257`, Order 348 row), prerequisite `65niq-jux66` (Order 347), executed plan `58vom-qon62` (Order 344), and rehearsal `66zar-wuj71` (Order 260); `tests/test_agents_block_target_neutral.py` (all 5 test methods, line 23 `pytestmark = pytest.mark.slow`, line 248 allowlist fixture); `agent_workflows/doctor.py::_DANGLING_REF_ALLOWLIST` on both `main` and `.aw/system/cutover/metastore-code.cutover.patch` (confirming `"CONTRIBUTING.md"` is one of the 5 active post-cutover entries and `"DECISIONS.md"` is absent, and confirming `tests/test_agents_block_target_neutral.py` is absent from the code patch); and `.pre-commit-config.yaml` (`ruff 0.4.4` in pre-commit cache vs `0.16.3` on PATH). It found one `MEDIUM` and one `LOW` finding (`PR-001` and `PR-002`), both `Overall:Low` remediation risk and both fixed in place. A second pass (`Pass 2`) re-verified every revised section, confirmed zero stale claims or hardcoded test-count bars, and confirmed `aw ipd lint --phase review-finalize --agent` returned `clean` (`AW-REVIEW: DONE`). No production code or test code was modified.

### Step T

1. Yes; updates `.aw/system/cutover/metastore-code.cutover.patch` relied on by plans `66zar-wuj71` and `45mih-hop53`.
2. No; modifies only `.aw/system/cutover/metastore-code.cutover.patch` (adding a 1-line test fixture hunk for `tests/test_agents_block_target_neutral.py`) and the plan itself; does not touch commit, isolation, leak, or sandbox code.
3. No; bounded to 4 execution items across 2 task groups and 2 declared `- Scope-Paths:` cohesive around backlog `25xug-mek66`.
4. Yes; `- Scope-Paths:` declares both files modified by the plan (the plan itself and `.aw/system/cutover/metastore-code.cutover.patch`).
5. Yes; regenerating `.aw/system/cutover/metastore-code.cutover.patch` against the wrong base, with unintended file changes, or with venv `ruff 0.16.3` instead of pre-commit-cache `ruff 0.4.4` breaks `tests/test_metastore_cutover_code_patch.py` or causes hook rewrites during cutover `45mih-hop53`.

AW-TIER: standard

### Step R1

- Checked: every cited artifact, symbol, patch hunk, and test method: backlog `25xug-mek66`; orchestrator `49hok-bak49` (`Order 348`), prerequisite `65niq-jux66`, executed plan `58vom-qon62`, and deferred carrier `66zar-wuj71`; `tests/test_agents_block_target_neutral.py` (line 23 `pytestmark = pytest.mark.slow`, line 248 `"Contains allowlisted `TODO.md` and `INDEX.md`.\n"`, line length 72 chars after replacing with `CONTRIBUTING.md`, confirmed no other `INDEX.md` or `INDEX.json` references); `agent_workflows/doctor.py::_DANGLING_REF_ALLOWLIST:762-778` on `main` and inside `.aw/system/cutover/metastore-code.cutover.patch` (confirmed the exact 5 post-cutover entries: `.aw/state/index.db`, `TODO.md`, `CONTRIBUTING.md`, `.aw/config/research-models.toml`, `.aw/inbox/`); and `.pre-commit-config.yaml:44-51`.
- Found: `Project conventions` line 65 inaccurately described `tests/test_agents_block_target_neutral.py` as "unmarked" (line 23 sets `pytestmark = pytest.mark.slow`), and `Findings`/`Proposed changes` omitted `AgentsBlockTargetNeutralTests` in the `path::Class.method` citation (`PR-002`). Fixed in place.

### Step R2

- Checked: E/V bijection (`4/4`: `E-01` through `E-04` to `V-01` through `V-04`, `- Highest E allocated: 04`), dependency chain (`E-01 -> E-02 -> E-03 -> E-04`), `- Scope-Paths:` (exact 2 modified files), `- Item-Dependencies: executed:65niq-jux66`, concrete per-item evidence in `V-01` through `V-04`, re-derivation of collected test counts rather than using counts as V-item bars, runtime-demonstration reachability (all `V-*` items demand tree ids, diffs, ruff outputs, worktree lists, and pytest outputs reachable by construction via `E-01` through `E-04`), durable carrier for deferred item (`66zar-wuj71` present in `pending/`), and `## Approval and execution gate`.
- Found: authoring-time collected test counts (`4 passed, 1 failed`, `5 passed`) used as bars in E-01/E-03/E-04/V-03/V-04, plus missing pre-commit-cache `ruff 0.4.4` pointer and single-hunk code patch diff verification (`PR-001`), and missing `--scope-reason`/`--scope-ack` gate clause (`PR-002`). Fixed in place.

### Step R3

- Checked (full form, `standard` tier):
  - Workspace containment and pre-cutover boundary: the 1-line fixture edit occurs strictly inside gitignored `.aw/state/60yuk-pav30/scratch` (removed in E-03), never modifying live `tests/test_agents_block_target_neutral.py`, `agent_workflows/doctor.py`, or `.aw/system/cutover/metastore-docs.cutover.patch`, and E-03 verifies the regenerated code patch diff adds only the 1-line hunk for `tests/test_agents_block_target_neutral.py`.
  - Secrets and external calls: none introduced; `ruff 0.4.4` comes from the local pre-commit cache.

### Step R4

- Checked: correctness and data integrity (`CONTRIBUTING.md` verified active in post-cutover `_DANGLING_REF_ALLOWLIST`, line length 72 <= 88 for `ruff-format` v0.4.4), architecture and operability (exact `97mac-xac31` scratch regeneration flow against `$BASE`), anti-regression and domain invariants (no assertions weakened, `agent_workflows/doctor.py` untouched, live `tests/test_agents_block_target_neutral.py` untouched on `main`), testing and verification, KISS and principles, right-sizing and conceptual density per E-item (4 cohesive E-items, 2 Scope-Paths; no split warranted), cross-plan alignment with `65niq-jux66`, `66zar-wuj71`, and `49hok-bak49`, and `## Spec / documentation sync`.
- Found: `PR-001` and `PR-002`, both `Overall:Low` remediation risk and both fixed in place.
- Spec and documentation sync check: verified `## Spec / documentation sync` truthfully states N/A because this is a test-only cutover patch alignment with the already-approved retirement of `INDEX.md` in specification `45xew-rij49`.

### Step S5

- Checked: `## Open questions` (`None open`). Both findings (`PR-001` and `PR-002`) have `Overall:Low` remediation risk and are settled by authoritative repository evidence (`25xug-mek66`, `tests/test_agents_block_target_neutral.py`, `agent_workflows/doctor.py`, `.aw/system/cutover/metastore-code.cutover.patch`, `.pre-commit-config.yaml`, `r2-executability.md`, `s7-finalize.md`, and `technical-writing.md`). One reversible review decision is recorded in `### Decisions` (`D-1`). No blocking or human-owned question remains; outcome JSON records `{"questions": []}`.

### Pass 2

- Re-ran checks: `R1`, `R2`, `R4`, `P`, and `aw ipd lint --phase review-finalize --agent` after applying `PR-001` and `PR-002`.
- Result: `4/4` E/V bijection verified; `- Scope-Paths:` unchanged (exact 2 modified files); `Project conventions` accurately cites `pytestmark = pytest.mark.slow`; V-01/V-03/V-04 demand re-derived behavior and `0 failed` rather than hardcoded test counts; E-03/V-03 verify pre-commit-cache `ruff 0.4.4` and single-hunk patch diff; zero em or en dashes; and `aw ipd lint --phase review-finalize --agent` returned `clean` (exit 0).
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | R2 / Hardcoded collected test counts in E-01/E-03/E-04/V-03/V-04 bars, pre-commit-cache `ruff 0.4.4` pointer, and single-hunk patch diff check | `.aw/system/workflows/plan-review/steps/r2-executability.md:65`; `.pre-commit-config.yaml:44-51`; `60yuk-pav30` E-01, E-03, E-04, V-03, V-04 | E-01, E-03, E-04, V-03, and V-04 treated authoring-time collected test counts (`4 passed, 1 failed`, `5 passed`) as bars instead of context alongside re-derived behavior and `0 failed` checks. E-03 and V-03 also omitted the pre-commit-cache pointer for `ruff 0.4.4` (noting bare `ruff` on `PATH` is `0.16.3`) and verification that the regenerated code patch diff adds only the 1-line `tests/test_agents_block_target_neutral.py` hunk. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated E-01, E-03, E-04, V-01, V-03, and V-04 to keep authoring counts as context and demand re-derived behavior and `0 failed` across all collected tests, specified pre-commit-cache `ruff 0.4.4`, and required confirming the regenerated patch diff adds only the 1-line `tests/test_agents_block_target_neutral.py` hunk (`D-1`). Recommendation strength: very strong. |
| PR-002 | LOW | IN-SCOPE | R1 / P / S7 / Inaccurate `unmarked` claim for `pytestmark = pytest.mark.slow`, Section 11.1 citations, `EOF` expansion, and `--scope-reason`/`--scope-ack` gate clause | `tests/test_agents_block_target_neutral.py:23`; `.aw/system/workflows/technical-writing/technical-writing.md`; `.aw/system/workflows/plan-review/steps/p-proofread.md`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:37-46`; `60yuk-pav30` lines 6, 52, 65, 72, 77, 133 | `Project conventions` line 65 stated `tests/test_agents_block_target_neutral.py` is "unmarked", whereas line 23 sets `pytestmark = pytest.mark.slow`. In addition, `Scope` packed one long sentence, `EOF` in E-03 was unexpanded on first use, `Findings` and `Proposed changes` omitted `AgentsBlockTargetNeutralTests` in the `path::Class.method` citation, and `## Approval and execution gate` omitted explicit `--scope-reason`/`--scope-ack` wording. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Corrected `Project conventions` to cite `pytestmark = pytest.mark.slow`, split `Scope`, expanded `end-of-file (EOF)`, standardized `tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests.test_probe_filtering_and_edge_cases` citations, and added the `--scope-reason`/`--scope-ack` clause to `## Approval and execution gate`. Recommendation strength: strong. |

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Front matter (`Concern`, `Scope`), `## Goal`, `E-01` through `E-04`, `Project conventions`, `## Findings`, `## Proposed changes`, `## Scope check`, `## Required tests / validation`, `## Spec / documentation sync`, `V-01` through `V-04`, `## Approval and execution gate` | Described `tests/test_agents_block_target_neutral.py` as unmarked; used hardcoded collected test counts (`4 passed, 1 failed`, `5 passed`) as bars; omitted pre-commit-cache `ruff 0.4.4` pointer and single-hunk patch diff verification; unexpanded `EOF`, inconsistent `Class.method` citations, and missing `--scope-reason`/`--scope-ack` gate wording | Accurately cites `pytestmark = pytest.mark.slow`; keeps authoring counts as context and demands re-derived behaviors with `0 failed`; specifies pre-commit-cache `ruff 0.4.4` and single-hunk code patch diff check; expands `end-of-file (EOF)`, standardizes `path::Class.method` citations, and completes the execution gate | PR-001, PR-002 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should E-03/V-03/V-04 replace hardcoded collected test counts (`5 passed`) with re-derived behavior and `0 failed` bars plus a single-hunk code patch diff check? | Yes; keep authoring counts as context, demand all collected tests pass with `0 failed` covering the target behaviors under pre-commit-cache `ruff 0.4.4`, and confirm `git diff -- .aw/system/cutover/metastore-code.cutover.patch` adds only the 1-line `tests/test_agents_block_target_neutral.py` hunk. | Leave hardcoded test counts as V-item bars without a single-hunk diff check (rejected: violates `r2-executability.md:65` and risks undetected scratch pollution in `metastore-code.cutover.patch`). | `.aw/system/workflows/plan-review/steps/r2-executability.md:65`; `.pre-commit-config.yaml:44-51`; `.aw/system/cutover/metastore-code.cutover.patch`. | yes |
