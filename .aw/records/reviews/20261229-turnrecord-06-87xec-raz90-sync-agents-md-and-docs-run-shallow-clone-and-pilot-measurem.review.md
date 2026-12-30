---
subject: 87xec-raz90
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/87xec-raz90.jsonl; use aw show 87xec-raz90; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 87xec-raz90

## Round 1

Reviewed `.aw/records/plans/pending/20261229-turnrecord-06-87xec-raz90-sync-agents-md-and-docs-run-shallow-clone-and-pilot-measurem.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0), and `aw check citations` reported 0 unresolved citations across 86 checks. Four findings (`PR-001` `HIGH`, `PR-002` `MEDIUM`, `PR-003` `MEDIUM`, `PR-004` `LOW`, all `Overall:Low` Remediation Risk) were identified and fixed in place with zero remaining open questions and no `scope_paths`, `item_dependencies`, or `E-*`/`V-*` count changes (`verdict`: `APPROVE WITH REVISIONS APPLIED`, `readiness`: `go-pending-approval`, `review_depth`: `complex`).

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01`, `## Project conventions discovered`, `## Findings`, `## Proposed changes` item 1, `## Required tests / validation`, `V-01`, `E-05` | Guarded `agents_pointer_prose` edits with 8 tests, omitting `tests/test_companion_containment_and_storage.py` (which enforces companion-mode tokens and excludes AW-internal tokens) and companion `AW_BLOCK_BUDGET_BYTES + 750` cap | Added `tests/test_companion_containment_and_storage.py` and companion-containment invariants across `E-01`, `E-05`, `## Project conventions discovered`, `## Required tests / validation`, and `V-01` | Prevented companion-install regressions when tightening `agents_pointer_prose` (`PR-001`) |
| `E-04`, `## Findings`, `## Proposed changes` diagram & item 3, `V-04` | Described `aw <host> run audit` in pytest without stubbing `launch_audit_turn`, and presented the deterministic fixture `unattributed` step share without labelling it as a deterministic-fixture baseline | Specified `agent_workflows/runner_shared.py::handle_audit_command` with a stubbed `launch_audit_turn` callback (zero live host/network calls), and explicitly labelled the pilot `unattributed` share as a deterministic-fixture baseline per `11dih-koc76` Section 9 | Prevented live-host invocation in pytest and preserved honest pilot limits (`PR-002`) |
| `E-02`, `E-03`, `E-05`, `## Proposed changes`, `## Required tests / validation`, `V-02`, `V-03`, `V-05` | Left `34yef-mak44` preservation on `changed_paths`/`plan_items` implicit in `E-02`, ran bare repo-wide `aw check citations` in `V-02`/`V-05`, and omitted `tests/test_docs_check.py` from `V-03` | Made the `11dih-koc76` vs `34yef-mak44` split explicit in `E-02`/`V-02`, scoped `aw check citations` to the three edited doc files, and added `tests/test_docs_check.py` + `aw check citations` to `V-03` | Tightened documentation citation and link verification (`PR-003`) |
| `## Goal`, `E-03`, `E-04`, `## Scope check`, `## Spec / documentation sync` | Described `11dih-koc76` as `approved` instead of `implementing`, omitted `(proposed)` on `tests/test_turn_events_e2e_and_pilot.py`, and left `CLI`/`EUR` unexpanded at first use | Updated `11dih-koc76` status to `implementing (graduated from approved)`, marked proposed test module, and expanded `Command-Line Interface (CLI)` and `EUR (Euro)` | Technical Writing Standard Requirements 1, 5, and 7 (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. Yes: modifies the managed `AGENTS.md` instruction contract (`agent_workflows/engine.py::agents_pointer_prose` and `.aw/system/managed-sections.json`) installed into managed target repositories and updates `docs/run-analytics.md`, `docs/cli-human-guide.md`, and `docs/cli-output-contract.md` (`11dih-koc76 R-07`, `AC-07`).
2. Yes: updates `AGENTS.md` managed sections (including security/commit/isolation guidance) under the hard 8,192-byte instruction budget and companion-containment boundary (`tests/test_companion_containment_and_storage.py`) and runs `aw sanitize --agent` as part of whole-Set verification.
3. Yes: 5 `E-*` items in Order 06 (final integration and verification child) of the 6-child Set `turnrecord`, validating all 10 new Set test modules and all 7 acceptance criteria of `11dih-koc76` on combined `HEAD`.
4. Yes: `scope_paths` explicitly declares all 7 files in `.aw/records/meta/87xec-raz90.jsonl` (inspected via `aw show 87xec-raz90`).
5. Yes: exceeding the 8,192-byte `aw:block` cap, dropping required pointer-prose or companion tokens, or introducing em/en dashes or broken doc links breaks installer/packaging/docs CI gates across managed targets.

AW-TIER: complex

### Step R1

- Checked: `aw check citations` on `87xec-raz90` (0 unresolved across 86 citations pre-edit; verified again post-edit on both plan and review), `.aw/records/meta/87xec-raz90.jsonl` (`from_spec: 11dih-koc76`, `item_dependencies: executed:41ziz-tup75, executed:66cut-mow28`, 7 `scope_paths`), governing spec `11dih-koc76` (`.aw/records/specs/implementing/20261228-specturnrec-01-11dih-koc76-tracked-turn-events.spec.md` Sections 6, 7, 8, 9), Set `turnrecord` orchestrator `44tuz-sef46`, all five reviewed predecessor children (`89mij-zex34`, `20yuw-hud44`, `49puh-cin85`, `41ziz-tup75`, `66cut-mow28`), `agent_workflows/engine.py::agents_pointer_prose` (measured 8,144 B `aw` / 7,971 B `legacy` `aw:block` bytes against the 8,192 B budget), `tools/regen_agents_block.py` (confirmed it modifies only `AGENTS.md` and `.aw/system/managed-sections.json`), `docs/run-analytics.md` (`34yef-mak44` at lines 65, 133, 318), `docs/cli-human-guide.md`, `docs/cli-output-contract.md`, `agent_workflows/ipd_lifecycle.py::_collect_prior_turn_seqs`, `tests/test_companion_containment_and_storage.py`, `tests/test_instrdiscovery_install_upgrade.py`, `tests/test_instrdiscovery_packaging_layouts.py`, `tests/test_instrdiscovery_rule_inventory.py`, `tests/test_walktest_offline.py`, and `tests/test_docs_check.py`.
- Confirmed every measured byte count, doc citation count, em/en-dash baseline (0 across all 4 files), and test file existence; identified and fixed four gaps (`PR-001`..`PR-004`).

### Step R2

- Checked: `E-01`..`E-05` to `V-01`..`V-05` 1:1 bijection, 7 declared `scope_paths`, `item_dependencies: executed:41ziz-tup75, executed:66cut-mow28`, post-cutover qualified `11dih-koc76` trace citations across every `E-*` and `V-*`, concrete non-tautological test/command evidence in every `V-*`, live-artifact/test-count rules, runtime-demonstration reachability, `## Deferred / out of scope (with reason)` carriers (both `Carrier-Declined` per `11dih-koc76` N3 and N4), `## Approval and execution gate` (all 5 execution contract clauses conformant), and `IPD-Q502` (zero disguised human preconditions).

### Step R3

- Checked: full security and privacy rubric against `11dih-koc76 R-07`, `11dih-koc76 R-08`, `tests/test_companion_containment_and_storage.py`, `tools/regen_agents_block.py`, and `aw sanitize --agent`.
- Confirmed `agents_pointer_prose` preserves companion-containment exclusions (`PR-001`), `tools.regen_agents_block` modifies only `AGENTS.md` and `.aw/system/managed-sections.json`, `test_turn_events_e2e_and_pilot.py` runs strictly offline with zero network or live-host calls (`PR-002`), and `E-05` runs `aw sanitize --agent` on combined `HEAD`.

### Step R4

- Checked: correctness/data integrity (exact 8,144 B `aw` / 7,971 B `legacy` budget verification and companion containment, `PR-001`; stubbed `handle_audit_command` and honest deterministic-fixture pilot labelling, `PR-002`; split `11dih-koc76` vs `34yef-mak44` citations and `test_docs_check.py` coverage, `PR-003`), architecture/operability (reusing `tools.regen_agents_block`, `ipd_lifecycle._collect_prior_turn_seqs`, and existing `aw check` / `aw sanitize` gates), anti-regression (all 9 pointer-prose/budget/containment tests plus `test_docs_check.py` and `test_run_index_analyze_migration.py`), testing/verification, KISS, right-sizing (5 focused E-items in 1 task group, 7 `scope_paths`), and `## Spec / documentation sync` (`PR-004`).

### Step R5

- Checked: all eight reviewer personas (QA/QC, testing/regression, UI/UX, architect, software engineer, power user, novice, stakeholder) per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`.
- Testing/regression and QA/QC caught the omitted `tests/test_companion_containment_and_storage.py` guard (`PR-001`), the unstubbed `aw <host> run audit` pytest trap (`PR-002`), and `V-03` missing `test_docs_check.py` (`PR-003`); stakeholder and architect views ensured the deterministic pilot `unattributed` step share is honestly labelled as a fixture baseline (`PR-002`) and that `docs/run-analytics.md` preserves `34yef-mak44` for `changed_paths`/`plan_items` (`PR-003`).

### Step R6

- Checked: plan size (5 `E-*` items, 1 task group, 7 `scope_paths`), cohesion (final docs/AGENTS.md sync, shallow-clone E2E/pilot harness, and whole-Set verification on combined `HEAD`), and Set `turnrecord` decomposition (Order 06 of 6, strictly disjoint from all five predecessor children).
- Split-Recommended: no

### Step R7

- Checked: cross-plan consistency across Set `turnrecord` (`44tuz-sef46` Order 00, reviewed `89mij-zex34` Order 01, reviewed `20yuw-hud44` Order 02, reviewed `49puh-cin85` Order 03, reviewed `41ziz-tup75` Order 04, reviewed `66cut-mow28` Order 05, `87xec-raz90` Order 06).
- Verified `87xec-raz90` depends on `executed:41ziz-tup75, executed:66cut-mow28`, names all 10 new Set `turnrecord` test modules with exact matching paths across Orders 01..06, keeps `scope_paths` strictly disjoint from all five predecessor children, and discharges every documentation and verification item deferred to `87xec-raz90` across Orders 01..05.

### Step S5

- Checked: `## Open questions`, `## Approval and execution gate`, `## Deferred / out of scope (with reason)`, and all four findings (`PR-001` through `PR-004`).
- Confirmed zero open questions, zero disguised human preconditions (`IPD-Q502`), both deferred rows carry valid `Carrier-Declined` rationales referencing `11dih-koc76` N3 and N4, and all four findings are `FIXED` in place at `Low` Remediation Risk with zero autonomous judgement calls needing a `### Decisions` section.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R1/References & R4/Anti-Regression | `tests/test_companion_containment_and_storage.py:730-760`; `tests/test_instrdiscovery_packaging_layouts.py:636`; `agent_workflows/engine.py::agents_pointer_prose:1463` | `E-01` and `V-01` listed eight test modules guarding `agents_pointer_prose` edits under the 8,192-byte `aw:block` cap (48 B headroom on `aw`, 221 B on `legacy`), but omitted `tests/test_companion_containment_and_storage.py`, which enforces required companion tokens and excludes AW-internal tokens (`runner_shared.py`, `oc_runipd.py`, `ipd-spec`) in `managed_comp`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `tests/test_companion_containment_and_storage.py` and companion-containment invariants (including `AW_BLOCK_BUDGET_BYTES + 750` cap) to `E-01`, `E-05`, `## Project conventions discovered`, `## Findings`, `## Required tests / validation`, and `V-01`. Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R4/Correctness & R4/Honesty | `.aw/records/specs/implementing/20261228-specturnrec-01-11dih-koc76-tracked-turn-events.spec.md` Section 7 `AC-04`, Section 9; `agent_workflows/runner_shared.py::handle_audit_command:18190`; `87xec-raz90` `E-04`, `V-04` | `E-04(b)` invoked `aw <host> run audit` inside pytest without specifying stubbing `runner_shared.handle_audit_command`'s `launch_audit_turn` callback (risking live host/network execution), and `E-04(d)`/`V-04` did not explicitly label the deterministic harness's `unattributed` step share as a deterministic-fixture baseline (per `11dih-koc76` Section 9 honest limits). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-04`, `## Findings`, `## Proposed changes` diagram and item 3, and `V-04` to drive `runner_shared.handle_audit_command` with a stubbed `launch_audit_turn` callback and label the pilot `unattributed` share honestly as a deterministic-fixture baseline alongside mean/p95 byte growth and write latency. Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | R1/References & R2/Executability | `docs/run-analytics.md:63-65`, `133-134`, `318`; `tests/test_docs_check.py:158`; `87xec-raz90` `E-02`, `V-02`, `V-03`, `E-05`, `V-05` | `E-02(e)` did not explicitly state splitting mixed `docs/run-analytics.md` lines (`L133`, `L318`) so `turns`/`turn_items` cite `11dih-koc76` while `changed_paths`/`plan_items` keep `34yef-mak44`; `V-02`/`V-05` ran bare repo-wide `aw check citations` instead of targeting the edited docs; and `V-03` omitted `tests/test_docs_check.py` after editing `docs/cli-human-guide.md` and `docs/cli-output-contract.md`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified the `11dih-koc76` vs `34yef-mak44` citation split in `E-02`/`V-02`, scoped `aw check citations` to the three edited doc files across `E-05`/`V-02`/`V-03`/`V-05`, and added `tests/test_docs_check.py` to `V-03`. Recommendation strength: strong. |
| PR-004 | LOW | IN-SCOPE | P/Proofread & R1/References | `.aw/records/specs/implementing/20261228-specturnrec-01-11dih-koc76-tracked-turn-events.spec.md:3`; `87xec-raz90` `## Goal`, `E-03`, `E-04`, `## Spec / documentation sync` | `## Goal` called `11dih-koc76` `approved` instead of `implementing`, `tests/test_turn_events_e2e_and_pilot.py` lacked `(proposed)`, and `CLI` / `EUR` were unexpanded on first use. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `11dih-koc76` status to `implementing (graduated from approved)`, added `(proposed)` on `tests/test_turn_events_e2e_and_pilot.py`, and expanded `Command-Line Interface (CLI)` and `EUR (Euro)`. Recommendation strength: medium. |
