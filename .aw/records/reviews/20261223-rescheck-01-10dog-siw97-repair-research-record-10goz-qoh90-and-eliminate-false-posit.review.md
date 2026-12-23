---
subject: 10dog-siw97
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/10dog-siw97.jsonl; use `aw show 10dog-siw97`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 10dog-siw97

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01` steps 1 & 3, `E-04` step 1, `V-01`, `V-04` | `allow_name_invalid` did not verify stored `state.path` matches `p.resolve()`; `order` check risked falsy-zero refusal on Order `00`; derived `date` lacked 8-digit calendar validation | Required path-ownership match (`artifact_meta.source_path`), explicit `order is not None` / non-bool integer check (`0 <= order <= 999`), and `_rcmd._refuse_unsafe_date` validation on derived `date`; added duplicate-copy refusal test case | Prevents forged front-matter `id:` hijacking, Order `00` bugs, and malformed derived dates (`PR-001`) |
| `E-02` step 1, `E-04` step 2, `V-02`, `V-04` | Fence tracker omitted CommonMark backtick-in-info-string rule and tracking of all open fences | Specified CommonMark Section 4.5 rules (0-3 leading spaces, reject backtick fences whose info string contains a backtick, track all open fences) and added inline-span non-suppression test | Prevents inline ```` ```example-ids` ```` spans or nested fences from swallowing real citations (`PR-002`) |
| `E-02` step 2, `E-04` step 2, `V-02`, `V-04` | Described prefix check via `text[:m.start()]` without bounding the contiguous path token or mentioning sharded paths | Specified contiguous path-prefix extraction bounded by whitespace/delimiters (normalizing `\` to `/`) covering direct and monthly-sharded non-research trees | Handles sharded `roadmaps/202607/...roadmap.md` cleanly without matching unrelated earlier text (`PR-003`) |
| `E-05`, `Proposed changes` item 5, `Required tests / validation`, `V-03(d)`, `V-05` | Demanded `aw attention --check` exit 0, budget-enforced bare `python3 -m pytest`, and non-existent top-level `errors`/`warnings` keys on `aw check research --all --json` | Removed unrelated `aw attention --check` exit-0 gate, switched core correctness check to `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest`, scoped `aw check citations` to the plan, and aligned `V-03(d)` with actual `aw check research --all --json` keys (`exit_code`, `status`, `diagnostics[].severity`) | Removes live-repo environmental blockers and aligns `V-03(d)` with real JSON output (`PR-004`) |
| `E-04` step 2, `V-02(b)` | Omitted fast in-process constraint for core-marked `tests/test_research_index.py` and pre-`E-03` exit-1 clarification on `V-02(b)` | Required new `tests/test_research_index.py` tests to remain fast in-process unit tests (zero git subprocesses) and clarified `V-02(b)` exit code if run before `E-03` | Protects the 30s core wall-time budget and prevents false `V-02` confusion (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 10dog-siw97`, `.aw/records/meta/10dog-siw97.jsonl`, `.aw/records/plans/pending/20261223-rescheck-01-10dog-siw97-repair-research-record-10goz-qoh90-and-eliminate-false-posit.ipd.md` (5 `E-*` items, 4 task groups, 8 `scope_paths` spanning 4 production modules, 2 live record files, and 2 test files; singleton Set `rescheck`, no `.spec.md` edits).

1. Yes (minor/additive): extends `aw research mv` to accept log-backed `name-invalid` research records, implements spec `37jip-mej96` `OQ-17` (`example-ids` fence exemption in `artifact_core.find_dangling_citations_counted`), and filters non-research tree prefixes in `research_contract.iter_id6_citations`.
2. No: does not touch any guarded module under `agent_workflows/`.
3. Yes (moderate): five execution items across four production modules, one live research record + metadata log, and two test suites.
4. Yes: all eight paths are explicitly listed in `scope_paths`.
5. Yes (bounded): weak `allow_name_invalid` confinement could let `aw research mv` move an unrelated file, and a naive fence tracker could swallow real dangling citations after an inline backtick span.

AW-TIER: standard

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261223-rescheck-01-10dog-siw97-repair-research-record-10goz-qoh90-and-eliminate-false-posit.ipd.md` (0 unresolved across 145 checked), backlog `54hih-zom95`, `.aw/records/meta/10goz-qoh90.jsonl`, `.aw/records/research/20261024-specflow-17-10goz-qoh90-spec-synthesis-section-comparison.agy.gemini-3.8-flash-high.assessment.md`, spec `37jip-mej96` Sections `6.7.5`, `6.7.6`, and `OQ-17`, `agent_workflows/research_archive.py::_resolve_research_for_mutation`, `agent_workflows/research_archive.py::_resolve_one_research`, `agent_workflows/research_refs.py::_find_by_id6`, `agent_workflows/research_refs.py::plan_mv`, `agent_workflows/research_refs.py::_apply_renames`, `agent_workflows/research_refs.py::run_mv`, `agent_workflows/artifact_core.py::find_dangling_citations_counted`, `agent_workflows/research_contract.py::iter_id6_citations`, `agent_workflows/meta_cli.py::_index_alias_check`, `tests/test_research_index.py`, and `tests/test_research_archive.py`.
- Verified `10goz-qoh90` carries `ace=agy` and `model=gemini38flashhigh` in Section 1 and `model: "gemini38flashhigh"` in `.aw/records/meta/10goz-qoh90.jsonl`. Verified `10goz-qoh90` `name-invalid` is the sole `error`-severity diagnostic in `aw check research --all --json` and `aw research index --check --json`. Verified `run_mv` does not call `parse_name` on `src`.

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, 0 findings), E/V 1:1 bijection, `scope_paths`, `item_dependencies`, execution contract in `## Approval and execution gate`, all five `Carrier-Declined` deferred items, and live outputs of `aw check meta --agent` (exit 0), `aw check all --agent` (exit 0), `aw check research --all --json`, `aw research index --check --json`, and `aw attention --check --agent` (exits 1 on unrelated stranded lane `aw/lane/86qob-rep95`).
- Found and fixed `PR-004` (removed unrelated `aw attention --check` exit-0 gate, switched core correctness gate to `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest`, scoped `aw check citations`, and fixed `V-03(d)` JSON keys) and `PR-005` (`V-02(b)` pre-`E-03` exit note and fast in-process test requirement for core-marked `tests/test_research_index.py`).
- Execution contract verified complete: zero open questions (no `IPD-Q502` disguised preconditions), declarative scope fence with `--scope-reason`/`--scope-ack`, pasted-output honesty rule, path-scoped `aw commit 10dog-siw97` with never-push, and conditional runner/executor `aw ipd finalize` ownership.

### Step R3

- Checked: Confinement and path-traversal safety in `allow_name_invalid` (`agent_workflows/research_archive.py::_resolve_research_for_mutation`), historical record immutability in `_apply_renames`, and `aw sanitize --agent` validation.
- Found and fixed `PR-001` (added stored-`path` ownership verification via `artifact_meta.source_path` so a forged duplicate file inside `research_root` carrying another record's front-matter `id:` cannot pass `allow_name_invalid` confinement). No remaining security or privacy findings.

### Step R4

- Checked: Correctness, edge cases, behavioral test policy (`GEMINI.md` Rule 6 / `GUIDING_PRINCIPLES.md` P16), right-sizing (5 E-items, 4 task groups, 8 `scope_paths`), `## Spec / documentation sync` (`N/A` with reason, verified against `37jip-mej96` Sections `6.7.5`, `6.7.6`, and `OQ-17`), and Mermaid diagrams (`erDiagram` and `flowchart TD` match text per `technical-writing.md` Requirement 12).
- Found and fixed `PR-001` (Order `00` falsy-zero guard and derived-date validation), `PR-002` (CommonMark Section 4.5 fence rules rejecting backtick info strings containing `` ` `` and tracking all open fences), and `PR-003` (contiguous path-prefix extraction covering monthly-sharded non-research paths).

### Step S5

- Checked: `## Open questions`, `## Deferred / out of scope (with reason)`, `## Approval and execution gate`, and all findings (`PR-001` through `PR-005`).
- All five findings carry `Overall: Low` remediation risk and were fixed in place. Zero open questions, zero disguised prose preconditions (`IPD-Q502`), zero irreversible reviewer decisions, and all five deferred items carry grounded `Carrier-Declined` rationales.

### Step S6

- Checked: Revisions did not add or remove any `E-*` or `V-*` item, did not change `scope_paths` or `item_dependencies`, and introduced no new questions or structural ambiguities. Re-ran `aw ipd lint --phase review-finalize --agent` and `aw check citations` after revisions.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R3 Security / R4 Correctness | `.aw/records/plans/pending/20261223-rescheck-01-10dog-siw97-repair-research-record-10goz-qoh90-and-eliminate-false-posit.ipd.md` (`E-01` steps 1 & 3); `agent_workflows/research_archive.py::_resolve_research_for_mutation`; `agent_workflows/research_refs.py::plan_mv` | `E-01` step 1 did not verify that the log-backed state's stored `path` resolves to `p.resolve()` (allowing a duplicate file with forged front-matter `id:` inside `research_root` to pass confinement); `E-01` step 3 risked rejecting Order `00` (`order == 0` falsy) and omitted 8-digit calendar validation on derived `date`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Tightened `E-01` steps 1 & 3, `E-04` step 1, `V-01`, and `V-04` to require `artifact_meta.source_path` ownership match, explicit `order is not None` / non-bool range check (`0 <= order <= 999`), and `_rcmd._refuse_unsafe_date` validation on derived `date`. Recommendation strength: `very strong`. |
| PR-002 | HIGH | IN-SCOPE | R4 Correctness | `.aw/records/plans/pending/20261223-rescheck-01-10dog-siw97-repair-research-record-10goz-qoh90-and-eliminate-false-posit.ipd.md` (`E-02` step 1); `agent_workflows/artifact_core.py::find_dangling_citations_counted` | `E-02` step 1 omitted two CommonMark Section 4.5 rules: backtick opening fences whose info string contains another backtick (such as inline prose ```` ```example-ids` ````) must not open a fence, and all open fences (not only `example-ids`) must be tracked so inner fence lines inside an outer block do not toggle skip state. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added both CommonMark Section 4.5 rules to `E-02` step 1 and added an inline ```` ```example-ids` ```` non-suppression test case in `E-04` step 2 and `V-04`. Recommendation strength: `very strong`. |
| PR-003 | MEDIUM | IN-SCOPE | R4 Correctness | `.aw/records/plans/pending/20261223-rescheck-01-10dog-siw97-repair-research-record-10goz-qoh90-and-eliminate-false-posit.ipd.md` (`E-02` step 2); `agent_workflows/research_contract.py::iter_id6_citations` | `E-02` step 2 inspected `text[:m.start()]` without defining the contiguous path-prefix delimiter boundary or monthly-sharded non-research trees (`roadmaps/202607/...roadmap.md`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified contiguous path-prefix extraction bounded by whitespace/delimiters (normalizing `\` to `/`) in `E-02` step 2 and added a sharded `roadmaps/202607/...` test case in `E-04` step 2 and `V-04`. Recommendation strength: `strong`. |
| PR-004 | HIGH | IN-SCOPE | R2 Executability | `.aw/records/plans/pending/20261223-rescheck-01-10dog-siw97-repair-research-record-10goz-qoh90-and-eliminate-false-posit.ipd.md` (`E-05`, `V-03(d)`, `V-05`); `CONTRIBUTING.md` "load-immune cached correctness gate" | `E-05`/`V-05` demanded `aw attention --check` exit `0` (currently exits `1` on unrelated live lane `aw/lane/86qob-rep95`) and budget-enforced bare `python3 -m pytest` (exposed to pre-existing 30s overrun in backlog `15gez-jaw54`); `V-03(d)` cited non-existent top-level `errors`/`warnings` keys on `aw check research --all --json`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed unrelated `aw attention --check` exit-0 gate, switched core correctness check to `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest`, scoped `aw check citations` to this plan, and updated `V-03(d)` to check `exit_code: 0`, `status: "conforms"`, and 0 diagnostics with `severity` in `{"error", "warning"}`. Recommendation strength: `very strong`. |
| PR-005 | LOW | IN-SCOPE | R2 Executability | `.aw/records/plans/pending/20261223-rescheck-01-10dog-siw97-repair-research-record-10goz-qoh90-and-eliminate-false-posit.ipd.md` (`E-04` step 2, `V-02(b)`); `tests/test_research_index.py` | `V-02(b)` did not note that `aw research index --check --json` still exits `1` on `10goz-qoh90` if run before `E-03`; `E-04` step 2 did not remind executors to keep new tests in core-marked `tests/test_research_index.py` fast in-process unit tests without git subprocesses. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added the pre-`E-03` exit-code clarification to `V-02(b)` and the fast in-process unit-test constraint to `E-04` step 2. Recommendation strength: `medium`. |
