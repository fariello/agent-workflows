---
subject: 46cap-zar80
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/46cap-zar80.jsonl; use `aw show 46cap-zar80`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 46cap-zar80

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-03` item 3, `Step 0`, `F-03`, `E-04`, `V-03` | Created working `findings` record directly via `research_cmd.plan_new` with hardcoded `.<ace>.<model>.` facets for `N == 1` | Delegated working `findings` creation to `agent_workflows/synth_state.py::publish_research_record` (wrapping `research_cmd.plan_new` and `_write_planned_research_file`), covering cross-tree `NN`/Set-date allocation, `artifact_allocation_lock`, `leak_sanitizer.scan_text`, Section 6.10 MS fields, `<C>/revisions/<id6>-r00.md`, `R-97` `<C>/working.md` staging (`derive_pipeline_positions` -> `partial`), and all `R-74`/`R-61` single-author/single-survivor facet cases | Prevents bypassing owner-verb write, locking, leak scanning, MS metadata, and revision archival, and handles model-only, unknown-identity, and single-survivor facets (`PR-001`) |
| `E-01` items 1-3, `F-01`, `E-04`, `V-01` | Left `R-112` cross-reference/locator/date validation, explicit `origin` canonicalization, `single-source` agreement checking, `<C>/claims.json` atomic persistence, and `after-as-of` test coverage implicit | Specified strict `R-112` schema/cross-ref/ISO-date/safe-locator validation (`malformed` on failure), `R-110` `after-as-of` tagging without falsely tagging `"unknown"`, URL + `(repo_path, commit)` canonicalization applied to both `locator` and explicit `origin`, deterministic `single-source` agreement validation, atomic `<C>/claims.json` (`synth_schema: 1`) persistence, and matching tests in `E-04`/`V-01` | Closes trust-boundary locator/schema gaps, prevents direct-vs-secondary primary-origin double counting, enforces `R-111` deterministically, and closes `V-01` test gaps (`PR-002`) |
| `E-02` items 1-2, `F-02`, `E-04`, `V-02` | Omitted closed-enum `citation_verdicts` validation, `not-checked` defaulting for unselected/no-web-access URLs, text-edit vs source-addition vs confidence-raise `R-114e` distinction, and `quick`/`thorough` + `R-114b`/`R-114c`/`R-114d` test coverage in `V-02` | Added closed-enum `citation_verdicts` validation (`malformed` on unknown values), `not-checked` defaulting per `37jip-mej96` Section 7.5, explicit `R-114e` diff rules for text changes, source additions preserving already-`verified` sources, confidence raises, and synthesis-origin claims (`introduced-by: synthesis`), idempotent `R-114d` hook, and full behavioral tests in `E-04`/`V-02` | Eliminates ambiguity in `R-114e` diffing, prevents unknown verdict fail-open, and ensures `V-02` covers every `E-02` requirement (`PR-003`) |
| `E-03` items 1-2, `E-04`, `## Deferred`, `V-03` | Omitted `R-115` structure validation from `E-04`/`V-03`, allowed blank/unsupported `R-117a` inconclusive answers, and left Order-09 vs Order-11/Order-13 reachability boundaries for `AC-56`/`AC-56d`/`AC-94` unstated | Tightened `R-115` (`"none"` allowed strictly when contradictions and capped claims are empty; explicit listing of all `inaccessible`/`unsupported`/`not-checked` sources), required >=1 `verified` source for `R-117a` complete inconclusive answers against full `B-1..B-n` obligations, added `R-115` and negative `R-117a` tests to `E-04`/`V-03`, and stated Order-09 vs `95wan-xax29`/`43fuv-pec81` boundaries | Closes `E-03`/`V-03` coverage gap on `R-115` (`AC-56`), enforces `AC-94` verified-evidence rule, and keeps `V-03` runtime demonstrations reachable (`PR-004`) |
| `## Goal`, `E-01`, `E-03`, `Step 0`, Mermaid, `## Spec / documentation sync`, `## Approval and execution gate` | Left `URL`/`POSIX`/`UTC`/`ACE` unexpanded, used informal `mod.func` citations, omitted qualified `R-110`/`R-74`/`R-97` traceability, omitted `findings` staging and `R-115`/`R-117a` from the Mermaid diagram, and omitted transitive prerequisites and `--scope-reason`/`--scope-ack` wording | Expanded abbreviations on first use, normalized citations to Section 11.1 `path::Symbol` anchors, added qualified `37jip-mej96 R-110`, `R-74`, and `R-97` citations, synced the Mermaid flowchart with revised text, and updated the gate with transitive prerequisites (`58xac-woj13`, `38cay-zon70`) and `--scope-reason`/`--scope-ack` wording | Satisfies Technical Writing Requirements 1, 4, 12(d)-(e), `p-proofread.md` Section 11.1, `SPEC-PLAN-TRACE`, and `s7-finalize.md` (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. Yes. Defines the `agent_workflows/synth_research.py` research-evidence API, `<C>/claims.json` (`synth_schema: 1`) ledger semantics, `single-source`/`after-as-of`/`introduced-by: synthesis` markers, deterministic confidence-cap rules (`R-114a`..`R-114f`), research report structure validation (`R-115`), question completeness (`R-117a`), and `findings` working-document staging (`R-118`) consumed by sibling plans `18piz-mus56` (Order 10) and `95wan-xax29` (Order 11).
2. No. Modifies none of the private-data, commit, worktree, merge, or sandbox guard modules directly; delegates record publishing and leak scanning to `agent_workflows/synth_state.py::publish_research_record` while validating untrusted model-authored locators, claims, and verdicts at the evidence boundary.
3. No. Four execution items across four task groups touching two new files (`agent_workflows/synth_research.py` and `tests/test_synth_research_evidence.py`), situated inside the 13-child Set `awsynth` with strict upstream and downstream interfaces.
4. Yes. `scope_paths` declares `agent_workflows/synth_research.py` and `tests/test_synth_research_evidence.py`.
5. Yes. Bypassing `synth_state.publish_research_record` breaks cross-tree `NN` allocation, `artifact_allocation_lock`, `leak_sanitizer` scanning, Section 6.10 MS metadata, and `<C>/revisions/` preservation; flawed origin canonicalization or `R-114e` diffing silently misreports corroboration or permits unverified `synth-refine` claims at `high` confidence.

AW-TIER: complex

### Step R1

- Checked: `37jip-mej96` (`R-61`, `R-70`, `R-72`, `R-74`, `R-75`, `R-88`, `R-97`, `R-110`..`R-118`, Sections 6.6, 6.7.4, 7.5, and `AC-54`, `AC-55`, `AC-56`, `AC-56c`, `AC-56d`, `AC-57`, `AC-80`, `AC-94`); `agent_workflows/research_cmd.py::plan_new` (lines 206-298); `agent_workflows/research_index.py::derive_pipeline_positions` (line 599); and sibling plans `46mam-kog69` (Order 00), `58xac-woj13` (Order 01), `38cay-zon70` (Order 05), `80kev-sec91` (Order 06), `99bog-fut54` (Order 07), `32fir-xak20` (Order 08), `18piz-mus56` (Order 10), and `95wan-xax29` (Order 11).
- Verified `agent_workflows/research_cmd.py::plan_new` only plans a `PlannedFile` without writing and scans `research_root` alone, confirming `PR-001` (`synth_research.py` must delegate to `agent_workflows/synth_state.py::publish_research_record` from transitive prerequisite `38cay-zon70`).
- Normalized all code citations to Section 11.1 `path::Symbol` anchors and added missing qualified `37jip-mej96 R-110`, `R-74`, and `R-97` requirement citations (`PR-005`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` <-> `V-01`..`V-04`), declared `scope_paths` (`agent_workflows/synth_research.py`, `tests/test_synth_research_evidence.py`), `item_dependencies` (`executed:80kev-sec91, executed:99bog-fut54`), qualified `37jip-mej96` spec citations, runtime-demonstration reachability, absence of hardcoded mutable counts or code-pinning assertions, absence of disguised human preconditions (`IPD-Q502`), and execution-contract completeness.
- Closed missing `V-01`..`V-03` behavioral coverage for `after-as-of` tagging, malformed claims/sources/locators, `quick`/`thorough` citation selection, `R-114b`/`R-114c`/`R-114d`, `R-115` report structure, and negative `R-117a` inconclusive answers (`PR-002`, `PR-003`, `PR-004`).
- Clarified Order-09 vs Order-11 (`95wan-xax29`) and Order-13 (`43fuv-pec81`) boundaries for `AC-56`, `AC-56d`, and `AC-94`, and updated Scope-fence wording to canonical `--scope-reason`/`--scope-ack` (`PR-004`, `PR-005`).
- `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` both returned `outcome: clean`, exit 0, 0 findings.

### Step R3

- Checked (full form):
  - Trust-boundary input validation (`R-88`, `R-112`, `R-114`): candidate claims, sources, dates, locators, and `citation_verdicts` come from untrusted model outputs. Required strict `http`/`https` URL or safe repo-relative POSIX path + hex commit locator validation (rejecting `file://`, `javascript:`, `data:`, leading `/`, `..` traversal, and control characters) and closed-enum `citation_verdicts` validation failing unknown values as `malformed` (`PR-002`, `PR-003`).
  - Privacy and leak confinement (`R-88`): delegating working `findings` creation to `agent_workflows/synth_state.py::publish_research_record` guarantees `leak_sanitizer.scan_text` runs before writing tracked records (`PR-001`).
  - Corroboration and confidence-cap integrity (`R-113`, `R-114e`): canonicalizing both `locator` and explicit `origin` prevents gaming corroboration counts via URL formatting drift, and snapshotting the checked claims ledger prevents `synth-refine` from silently laundering unverified claims or upgrading confidence (`PR-002`, `PR-003`).
- No unresolved security or privacy finding remains.

### Step R4

- Checked:
  - Correctness and data integrity: atomic `<C>/claims.json` persistence (`mkstemp` + `fsync` + `os.replace`) conforming to `80kev-sec91`'s `synth_schema: 1` schema; explicit `R-114e` diff rules distinguishing text edits, source additions preserving already-`verified` sources, confidence raises, and `introduced-by: synthesis` claims; idempotent `R-114d` finalize hook; strict `R-115` `"none"` rule; verified-source requirement on `R-117a` inconclusive answers (`PR-002`, `PR-003`, `PR-004`).
  - Architecture and operability: delegates working `findings` staging to `agent_workflows/synth_state.py::publish_research_record` instead of duplicating owner-verb creation around `research_cmd.plan_new` (`PR-001`).
  - Anti-regression and domain invariants: reuses `synth_state.publish_research_record`, `synth_outcome.validate_companion_files`, and `research_index.derive_pipeline_positions` (`partial` while `<C>/working.md` holds live body).
  - Testing and verification: all behavioral tests in `tests/test_synth_research_evidence.py` (`E-04`, `V-01`..`V-04`), zero code-pinning assertions (P16).
  - KISS and right-sizing: 4 E-items across 2 work `scope_paths`; `## Spec / documentation sync` accurately enumerates every implemented `37jip-mej96` requirement.

### Step R5

- Checked (eight reviewer personas per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`):
  1. QA / QC: Caught `research_cmd.plan_new` not writing files or setting MS metadata, direct-primary vs secondary `origin` canonicalization mismatch, `R-114e` text-change vs source-addition ambiguity, missing `R-115` tests, and zero-verified-source inconclusive answers.
  2. Testing and regression: Closed `V-01`..`V-03` test gaps (`after-as-of`, malformed claims/locators, `quick`/`thorough` selection, `R-114b`/`R-114c`/`R-114d`, `R-115`, negative `R-117a`) and bounded Order-09 vs Order-11/13 reachability for `AC-56`, `AC-56d`, and `AC-94`.
  3. UI / UX: Ensured `malformed` diagnostics report offending fields/locators and `R-115` explicitly surfaces every `inaccessible`, `unsupported`, and `not-checked` source plus `R-114e` capped claims under `## Contradictions and open evidence`.
  4. Architect: Routed `findings` working-document creation through `agent_workflows/synth_state.py::publish_research_record` so cross-tree `NN`, locks, leak scanning, MS metadata, and revision storage remain single-sourced across the Set.
  5. Software engineer: Specified exact URL/repo canonicalization rules, `YYYY-MM-DD`/`"unknown"` date parsing, closed-enum verdict validation, atomic `<C>/claims.json` persistence, and deterministic `single-source` matrix checking.
  6. Power user: Preserved `--partition split` and `--as-of` semantics cleanly, including `N == 1`, model-only, unattributed, and single-survivor `findings` facets without false `.reconciliation.` labels.
  7. Novice: Expanded `URL`, `POSIX`, `UTC`, and `ACE` on first use and synced the Mermaid flowchart with `findings` staging, `R-115`, and `R-117a`.
  8. Stakeholder: Confirmed complete coverage of `37jip-mej96` research-evidence requirements (`R-74`/`R-97`/`R-110` limbs, `R-111`..`R-115`, `R-117a`, `R-118`) and acceptance criteria (`AC-54`, `AC-55`, `AC-56` structure limb, `AC-56c`, `AC-56d` staging limb, `AC-57`, `AC-80`, `AC-94` completeness/origin limbs).

### Step R6

- Checked: Conceptual density across `E-01`..`E-04` and 2 work `scope_paths` (`agent_workflows/synth_research.py` and `tests/test_synth_research_evidence.py`). Well within the standard size envelope (`IPD-Z603` clean, 0 findings).
- Split-Recommended: no

### Step R7

- Checked: Set `awsynth` Order 00 orchestrator `46mam-kog69` and sibling plans `58xac-woj13` (Order 01), `38cay-zon70` (Order 05), `80kev-sec91` (Order 06), `99bog-fut54` (Order 07), `32fir-xak20` (Order 08), `18piz-mus56` (Order 10), and `95wan-xax29` (Order 11).
- Interface and file-partition alignment:
  - `item_dependencies: executed:80kev-sec91, executed:99bog-fut54` matches `46mam-kog69` row 09 and transitively guarantees `58xac-woj13` and `38cay-zon70` are `executed`.
  - Zero file overlap with every other child in Set `awsynth`.
  - Consumes `synth_state.publish_research_record` (`38cay-zon70`), `research_index.derive_pipeline_positions` (`58xac-woj13`), and `claims.json` schema + `verify` `citation_verdicts` (`80kev-sec91`); supplies `partition_questions`, `merge_claims_ledger`, `enforce_confidence_caps`, `R-115` structure check, `R-117a` completeness check, and `findings` staging to `18piz-mus56` (Order 10) and `95wan-xax29` (Order 11).

### Step S5

- Checked: `## Open questions` (`None`), all five findings raised in Round 1 (`PR-001`..`PR-005`), and whether any decision requires human input.
- All five findings have `Overall: Low` remediation risk and were fixed in place directly from approved specification `37jip-mej96` and verified repository code. Zero findings remain `OPEN` or `DEFERRED`, zero `Reversible: no` reviewer decisions exist, and zero human questions are required (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, and left zero unresolved ambiguities or new findings; `aw ipd lint --phase review-finalize --agent` returned `outcome: clean`, exit 0, 0 findings. No Pass 2 is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | Owner-verb delegation for research `findings` working-document creation (`R-61`/`R-70`/`R-72`/`R-74`/`R-75`/`R-88`/`R-97`/`R-118`, R1/R3/R4/R7) | `agent_workflows/research_cmd.py:206-298`; `.aw/records/plans/pending/20261219-awsynth-05-38cay-zon70-add-aw-synth-state-store-event-log-freeze-obligations-packet.ipd.md:30`; `.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md:629,654-659,709,745` | `E-03` item 3 called `research_cmd.plan_new` directly with hardcoded `.<ace>.<model>.` facets for `N == 1`. `plan_new` only plans without writing, scans only `research_root` for Set date and `NN`, and bypasses `synth_state.publish_research_record` (which owns cross-tree `NN`/Set-date allocation, `artifact_allocation_lock`, `leak_sanitizer.scan_text`, Section 6.10 MS fields, `<C>/revisions/<id6>-r00.md`, `R-97` `<C>/working.md` staging, and full `R-74`/`R-61` single-author/single-survivor facet rules). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Revised `E-03` item 3, `Step 0`, `F-03`, `E-04`, and `V-03` to delegate working `findings` creation to `agent_workflows/synth_state.py::publish_research_record` covering `N >= 2`, `N == 1`, single-survivor `R-61`, known-ACE/model-only/unattributed D177 facets, `<C>/working.md` + `<C>/revisions/` staging, and `derive_pipeline_positions` -> `partial`. |
| PR-002 | BLOCKER | IN-SCOPE | Claims/sources trust-boundary validation, canonical `origin` normalization, `single-source` agreement check, and `<C>/claims.json` persistence (`R-88`/`R-110`/`R-111`/`R-112`/`R-113`, R1/R3/R4) | `.aw/records/plans/pending/20261219-awsynth-09-46cap-zar80-add-aw-synth-research-evidence-engine-question-partitioning.ipd.md:20-26,70,77`; `.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md:690,734-737,1121-1127,1387-1388,1615,1621,1651` | `E-01` omitted claim-to-source cross-reference and per-source quote integrity, safe locator validation (rejecting `file://`, `javascript:`, `data:`, leading `/`, `..`), `YYYY-MM-DD`/`"unknown"` date rules, explicit `origin` canonicalization matching direct primary URL citations, deterministic `single-source` agreement rejection, atomic `<C>/claims.json` (`synth_schema: 1`) persistence, and `after-as-of`/validation tests in `E-04`/`V-01`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Hardened `E-01` items 1-3, `F-01`, `E-04`, and `V-01` with strict `R-112` schema/cross-ref/date/locator validation (`malformed`), `after-as-of` tagging (`"unknown"` untagged), full URL + `(repo_path, commit)` canonicalization for both `locator` and explicit `origin`, deterministic `single-source` agreement validation, atomic `<C>/claims.json` persistence, and matching tests. |
| PR-003 | HIGH | IN-SCOPE | Citation-check verdict validation, `not-checked` defaults, `R-114e` diff semantics, and `V-02` coverage (`R-114`..`R-114f`, R2/R3/R4) | `.aw/records/plans/pending/20261219-awsynth-09-46cap-zar80-add-aw-synth-research-evidence-engine-question-partitioning.ipd.md:30-39,55-58,129-131`; `.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md:738-744,1383,1615-1616,1644` | `E-02` did not validate `citation_verdicts` against the closed 4-value enum (`malformed` on unknown values), omitted `not-checked` defaults for unselected claims and no-web-access URLs, left `R-114e` text-change vs verified-sibling source-addition vs confidence-raise semantics underspecified, and omitted `quick`/`thorough` selection and `R-114b`/`R-114c`/`R-114d` checks from `V-02`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` items 1-2, `F-02`, `E-04`, and `V-02` with closed-enum verdict validation, `not-checked` defaulting, exact `R-114e` diff rules (text edits, unchanged-text source additions, confidence raises, `introduced-by: synthesis`), idempotent `R-114d` hook, and full `V-02` test coverage. |
| PR-004 | HIGH | IN-SCOPE | Missing `R-115` structure validation tests, `R-117a` zero-verified-source inconclusive rejection, and Order-09 `AC-56`/`AC-56d`/`AC-94` reachability boundaries (R2/R4) | `.aw/records/plans/pending/20261219-awsynth-09-46cap-zar80-add-aw-synth-research-evidence-engine-question-partitioning.ipd.md:43-47,50-62,134-137`; `.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md:745-748,1617,1620,1651` | `E-04` and `V-03` omitted testing `E-03` item 1 (`R-115` report structure validation), `E-03` item 2 did not reject inconclusive answers with zero `verified` sources or check dropped `--partition split` obligations against `B-1..B-n`, and `V-03` did not bound Order-09's `synth_research.py` seam from sibling `95wan-xax29` (Order 11 finalize) and `43fuv-pec81` (Order 13 E2E). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Tightened `E-03` items 1-2 (`R-115` strict `"none"` rule and explicit listing of all unverified/inaccessible sources; `R-117a` >=1 `verified` source and full `B-1..B-n` comparison), added full `R-115` (`AC-56` structure limb) and negative `R-117a` tests to `E-04`/`V-03`, and documented Order-09 vs Order-11/13 boundaries in `## Deferred` and `V-03`. |
| PR-005 | MEDIUM | IN-SCOPE | Technical writing standard, Section 11.1 code citations, `R-110`/`R-74`/`R-97` traceability, diagram sync, and Scope-fence wording (P/R1/R2/S7) | `.aw/records/plans/pending/20261219-awsynth-09-46cap-zar80-add-aw-synth-research-evidence-engine-question-partitioning.ipd.md:10,20-26,45,69-70,86-96,114,156`; `.aw/system/workflows/technical-writing/technical-writing.md`; `.aw/system/workflows/plan-review/steps/s7-finalize.md` | Left `URL`/`POSIX`/`UTC`/`ACE` unexpanded, used informal `mod.func` citations, omitted qualified `37jip-mej96 R-110`/`R-74`/`R-97` traceability, omitted `findings` staging and `R-115`/`R-117a` from the Mermaid diagram, and used `"do not expand scope casually"` without transitive prerequisites or canonical `--scope-reason`/`--scope-ack` wording. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded abbreviations on first use, normalized citations to Section 11.1 `path::Symbol` anchors, added qualified `R-110`/`R-74`/`R-97` citations, synced the Mermaid diagram with revised text, and updated `## Approval and execution gate` with transitive prerequisites and `--scope-reason`/`--scope-ack` wording. |
