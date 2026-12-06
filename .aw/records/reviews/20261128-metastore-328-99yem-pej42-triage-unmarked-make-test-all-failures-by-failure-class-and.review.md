---
subject: 99yem-pej42
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/99yem-pej42.jsonl; use aw show 99yem-pej42; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 99yem-pej42

## Round 1

This review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261128T152149Z-3403443`). The target plan `.aw/records/plans/pending/20261128-metastore-328-99yem-pej42-triage-unmarked-make-test-all-failures-by-failure-class-and.ipd.md` was committed and clean, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings). The review examined backlog item `49yar-win94`; spec `45xew-rij49` (Sections 4.1-4.4, 5.2-5.3); `Set: metastore` orchestrator `49hok-bak49` (`Highest E allocated: 237`, rows 325-328, `E-13`, `E-179`, `E-234..E-237`) and sibling plans `70fod-bef11`, `22new-seq98`, `96rag-wec18`, and `70pav-qiq66` (`aw ipd lint --phase pre-execution` verified clean); `aw backlog new --help`, `aw research new --help`, and `aw ipd --help`; and post-patch `agent_workflows/migrations/chain.py::MetadataSchemaError` (via a read-only temporary git index). It found two `HIGH`, one `MEDIUM`, and one `LOW` finding (`PR-001..PR-004`), all `Overall:Low` remediation risk and all fixed in place. Because `PR-001` widened `- Scope-Paths:` from `.aw/records/backlog/open/` to `.aw/records/backlog/`, a full Pass 2 re-review was executed per `s6-rereview.md`. No production code or test code was modified.

### Step T

1. Yes; the plan mutates approved capstone plan `70pav-qiq66` and approved orchestrator `49hok-bak49` (wiring new child plans, `E-NNN`/`V-NNN` `CONFIRM` pairs, and `- Item-Dependencies:` edges), creates a tracked research report under `.aw/records/research/`, files backlog items under `.aw/records/backlog/`, and authors the follow-on `metastore` child plans ahead of `70pav-qiq66`.
2. No; the plan runs read-only pytest triage inside `.aw/state/99yem-pej42/scratch` and writes only planning, research, and backlog records under `.aw/records/`, without touching privacy, commit-lock, worktree-isolation, merge-to-main, or sandbox guard modules.
3. No; bounded to 5 execution items across 3 task groups, cleanly separating scratch baseline (`E-01`), chunked measurement (`E-02`), classification and bug filing (`E-03`), research report (`E-04`), and follow-on plan authoring/wiring (`E-05`).
4. Yes; `- Scope-Paths:` declares every tracked file and record directory modified by this plan (updated to `.aw/records/backlog/` so graduating/blocking newly filed class-(c) items stays in scope).
5. Yes; wiring `70pav-qiq66` or `49hok-bak49` with broken E/V bijection, stale `- Highest E allocated:`, missing `E-179`/`E-13` dependency edges, or unreviewed/auto-approved plans would either fail `pre-execution` lint or let `70pav-qiq66` launch prematurely before unmarked batches run.

AW-TIER: complex

### Step R1

- Checked: every cited artifact, CLI verb, and symbol: backlog item `49yar-win94`; spec `45xew-rij49` (Sections 4.1-4.4, 5.2-5.3); orchestrator `49hok-bak49` (lines 1-25, 141, 970, 1244-1260, 1504-1507, 2785-2800); sibling plans `70fod-bef11`, `22new-seq98`, `96rag-wec18`, and `70pav-qiq66` (lines 1-25, 110-165, plus `aw ipd lint --phase pre-execution` returning `clean`); `aw backlog new --help`, `aw research new --help`, `aw ipd --help`; and post-patch `agent_workflows/migrations/chain.py:21,315-332` (`MetadataSchemaError`) and `agent_workflows/artifact_meta.py:6636,6691`.
- Found: `aw research new --apply` does not refresh the research manifest (requires `aw research index` before `aw research index --check` exits 0), `aw backlog new` requires `--summary` and `--apply` (dry-run by default), and graduating/blocking newly filed items moves them out of `.aw/records/backlog/open/` into `graduated/` or `blocked/` (`PR-001`); `E-05` omitted `49hok-bak49`'s `V-NNN` bijection, `- Highest E allocated:` bump, `E-179`/`E-13` `- Depends on:` updates, `## Workflow history` notes, `aw ipd scaffold --apply`, and `aw ipd lint --phase pre-execution` on `49hok-bak49` (`PR-002`). All findings fixed in place.

### Step R2

- Checked: E/V bijection (`5/5`: `E-01..E-05` to `V-01..V-05`, `- Highest E allocated: 05`), dependency chain (`E-01 -> E-02 -> E-03 -> E-04 -> E-05`), `- Scope-Paths:` (updated to `.aw/records/backlog/` covering `open/`, `graduated/`, and `blocked/`), `- Item-Dependencies: executed:96rag-wec18` (consistent with `49hok-bak49` row 328 and `70pav-qiq66` depending on `executed:99yem-pej42`), no hardcoded collected test counts, runtime-demonstration reachability (all `V-01..V-05` demand command outputs and lint checks reachable by construction), durable carriers for all deferred items (`70fod-bef11`, `22new-seq98`, `96rag-wec18`, `49yar-win94`, `70pav-qiq66`), and `## Approval and execution gate` execution contract.
- Found: `V-04`'s `aw research index --check` was unreachable without `aw research index` in `E-04` (`PR-001`); `E-05`/`V-05` linted approved `49hok-bak49` only at `--phase author` instead of `--phase pre-execution` (`PR-002`); `E-02` needed explicit disjoint alphabetical chunk coverage and non-`-q` summary output (`-o addopts="-n auto --dist=worksteal"`) and `## Approval and execution gate` omitted `--scope-reason`/`--scope-ack` finalize scope-fence wording (`PR-003`). Fixed in place.

### Step R3

- Checked (full form, `complex` tier):
  - Approval-authority boundary: `E-05`, `Project conventions`, and `## Approval and execution gate` enforce that newly authored child plans are created via `aw ipd scaffold --apply` and set only to `- Status: to-review` (never `approved`), preserving the human approval boundary.
  - Orchestrator & capstone integrity: `E-05` requires `aw ipd lint --phase pre-execution` on both `70pav-qiq66` and `49hok-bak49`, plus `aw backlog check` and `aw attention --check`, preventing malformed dependencies or broken E/V bijection on approved plans (`PR-002`).
  - Workspace containment and secrets: all pytest runs and probes run inside gitignored `.aw/state/99yem-pej42/scratch`, removed in `E-03` before committing; `.aw/system/cutover/metastore-code.cutover.patch`, `.aw/system/cutover/metastore-docs.cutover.patch`, and all live source/test files remain untouched; no secrets or network calls are introduced.

### Step R4

- Checked: correctness, data integrity, architecture, anti-regression, testing/verification, KISS, right-sizing/conceptual density per E-item, and `## Spec / documentation sync`.
- Found:
  - Missing `aw research index` in `E-04`, missing `--summary`/`--apply` on `aw backlog new` in `E-03`, and narrowed `.aw/records/backlog/open/` in `- Scope-Paths:` (`PR-001`).
  - Incomplete `49hok-bak49` update contract (`V-NNN`, `- Highest E allocated:`, `E-179`/`E-13`, `## Workflow history`, `pre-execution` lint) and `aw ipd scaffold --apply` / research-id cross-reference in `E-05` (`PR-002`).
  - Missing `E-01` stop branch in Mermaid flowchart, disjoint chunk / summary-output flags in `E-02`, and missing finalize scope-fence / hard-MUST honesty wording in gate (`PR-003`).
  - Technical writing polish and `F-06` static-audit anchor (`PR-004`).
- Right-sizing check: 5 E-items across 3 task groups. Keeping follow-on batch plans concise by referencing the `E-04` research report id6 (rather than duplicating full per-node tables inside every child plan) and sizing batches at ~15 to 25 modules (~100 to 150 failures) keeps `E-05` bounded and cleanly executable in one pass without splitting.
- Spec and documentation sync check: verified spec `45xew-rij49` Sections 4.1-4.4 and 5.2-5.3 already define post-cutover metadata and unmigrated schema-1 `MetadataSchemaError` refusals; no spec or documentation edit is needed.

### Step R5

- Checked (all eight reviewer personas per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`):
  - QA/QC: caught the guaranteed `aw research index --check` failure in `V-04` (`E-04` omitted `aw research index`), the dry-run/missing-`--summary` `aw backlog new` command in `E-03`, and the missing `49hok-bak49` `V-NNN` / `- Highest E allocated:` / `E-179`/`E-13` updates in `E-05` (`PR-001`, `PR-002`).
  - Testing and regression: ensured `E-02` partitions 100% of `tests/test_*.py` into disjoint chunks without `-q` hiding summary details (`PR-003`), and required `pre-execution` lint on both `70pav-qiq66` and `49hok-bak49` (`PR-002`).
  - Architect: kept the triage table normalized in one tracked research report (`E-04`) referenced by id6 from each `E-05` child plan instead of duplicating large tables across plans (`PR-002`), and aligned `- Scope-Paths:` with `.aw/records/backlog/` so backlog status transitions stay inside the scope fence (`PR-001`).
  - Software engineer: named canonical tooling (`aw backlog new --apply`, `aw research new --apply`, `aw research index`, `aw ipd scaffold --apply`, `aw ipd set to-review`, `aw backlog set`) so no files are hand-named or left unindexed (`PR-001`, `PR-002`).
  - UI/UX / Power user / Novice / Stakeholder: fixed the Mermaid flowchart to show the `E-01` stop branch (Technical Writing Req 12(d)) and clarified `Concern`, `Scope`, and `Goal` with plain-language first-use explanations for all internal IDs (`PR-003`, `PR-004`).

### Step R6

- Checked: decomposition and splitting criteria across all 5 E-items.
- Conclusion: no split needed. Separating triage and follow-on plan authoring (`99yem-pej42`) from executing the unmarked conversion batches (Orders 329+) is already the right decomposition under maintainer Option 3 on `70pav-qiq66` `OQ-02`. All 5 E-items form one cohesive triage-to-planning pass.

### Step R7

- Checked: `Set: metastore` cross-plan consistency across orchestrator `49hok-bak49` (rows 325-328, `E-13`, `E-179`, `E-234..E-237`), reviewed predecessors `70fod-bef11` (Order 325), `22new-seq98` (Order 326), and `96rag-wec18` (Order 327), and approved capstone `70pav-qiq66` (Order 257, includes `executed:99yem-pej42` in `- Item-Dependencies:`).
- Conclusion: dependency ordering (`53rot-fuh82 -> 70fod-bef11 -> 22new-seq98 -> 96rag-wec18 -> 99yem-pej42 -> [Orders 329+] -> 70pav-qiq66 -> 95jip-sef30 -> 45mih-hop53`), scope partitioning (zero code-patch or live-code edits in `99yem-pej42`), and backlog carrier link (`49yar-win94`) are consistent across the Set.

### Step S5

- Checked: `## Open questions` (`None open`). All four findings (`PR-001..PR-004`) have `Overall:Low` remediation risk and are settled by authoritative repository evidence (`aw` CLI help, `49hok-bak49`, `70pav-qiq66`, spec `45xew-rij49`, and workflow contracts). Three reversible review decisions are recorded in `### Decisions` (`D-1..D-3`). No blocking or human-owned question remains; outcome JSON records `{"questions": []}`.

### Pass 2

- Triggered per `s6-rereview.md` Rule 1 because `PR-001` changed `- Scope-Paths:` (`.aw/records/backlog/open/` -> `.aw/records/backlog/`).
- Re-checked the complete revised plan across R1, R2, R3, R4, R7, and P: front matter (`- Scope-Paths:`, `- Item-Dependencies: executed:96rag-wec18`, `- Status: reviewed`, `- Review-Depth: complex`, `- Readiness: go-pending-approval`), `## Workflow history`, `## Goal`, `E-01..E-05`, `## Project conventions discovered (Step 0)`, `## Findings` (`F-01..F-06`), `## Proposed changes` and updated Mermaid `flowchart TD` (with `P{"Patches apply and 0 core failures?"}` branch matching `E-01`), `## Deferred / out of scope` (carriers `70fod-bef11`, `22new-seq98`, `96rag-wec18`, `49yar-win94`, `70pav-qiq66`), `## Scope check`, `## Required tests / validation`, `## Spec / documentation sync`, `## Open questions`, `V-01..V-05`, and `## Approval and execution gate`.
- Swept for superseded wording (zero remaining `.aw/records/backlog/open/` in `- Scope-Paths:` or gate, zero omitted `aw research index` or `--summary`/`--apply` on `aw backlog new`, zero author-only lint on `49hok-bak49`).
- Verified `5/5` E/V bijection, zero bare `file:line` citations in the plan, zero em or en dashes, and clean `aw ipd lint --phase review-finalize --agent`. No further edits needed.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R1 / R2 / R4 / Missing `aw research index` in `E-04`, missing `--summary`/`--apply` on `aw backlog new` in `E-03`, and narrowed `.aw/records/backlog/open/` in `- Scope-Paths:` | `aw research new --help`; `aw backlog new --help`; .aw/records/plans/pending/20261128-metastore-328-99yem-pej42-triage-unmarked-make-test-all-failures-by-failure-class-and.ipd.md:7,50,57,147 | `E-04` omitted `aw research index` (and `--summary`), making `V-04`'s `aw research index --check` fail with manifest drift; `E-03` invoked `aw backlog new` without required `--summary` or `--apply` (dry-run by default); and `- Scope-Paths:` listed `.aw/records/backlog/open/`, excluding `graduated/` and `blocked/` when `E-05` links newly filed class-(c) bugs to their owning plans. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `--summary` and `--apply` to `aw backlog new` in `E-03`, added `--summary` and `aw research index` to `E-04`/`V-04`, widened `- Scope-Paths:` and gate scope fence to `.aw/records/backlog/`, added `F-06`, and re-checked in Pass 2 (`D-1`). Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R2 / R4 / R7 / Incomplete `49hok-bak49` orchestrator update contract and `aw ipd lint --phase pre-execution` gap in `E-05` | .aw/records/plans/pending/20261102-metastore-00-49hok-bak49-build-the-artifact-metadata-store-of-spec-45xew-rij49-orchestrato.ipd.md:1-25,141,970,1244-1260,1504-1507,2785-2800; `aw ipd --help`; .aw/records/plans/pending/20261128-metastore-328-99yem-pej42-triage-unmarked-make-test-all-failures-by-failure-class-and.ipd.md:62,120,151 | `E-05` instructed adding rows and `CONFIRM` items to `49hok-bak49` and linting `49hok-bak49` at `--phase author`, omitting matching `V-NNN` items, bumping `- Highest E allocated:` (from `237`), wiring the new `E-NNN` IDs into `E-179` (`CONFIRM 70pav-qiq66`) and `E-13` (`CONFIRM 45mih-hop53`), recording dated `## Workflow history` notes on `70pav-qiq66` and `49hok-bak49`, using `aw ipd scaffold --apply`, and running `aw ipd lint --phase pre-execution` on approved `49hok-bak49`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-05`, `V-05`, `Required tests / validation`, `Proposed changes`, and `F-06` to require `aw ipd scaffold --apply`, research-id cross-references, `aw backlog set` linking, complete `49hok-bak49` `E-NNN`/`V-NNN`/`Highest E allocated`/`E-179`/`E-13`/history updates, and `aw ipd lint --phase pre-execution` on both `70pav-qiq66` and `49hok-bak49` (`D-2`). Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | R2 / S7 / P / Mermaid `E-01` branch omission (Req 12(d)), `E-02` chunk partitioning/output flags, and gate scope fence | .aw/system/workflows/technical-writing/technical-writing.md (Requirement 12(b), 12(d)); .aw/system/workflows/plan-review/steps/s7-finalize.md:31-46; .aw/records/plans/pending/20261128-metastore-328-99yem-pej42-triage-unmarked-make-test-all-failures-by-failure-class-and.ipd.md:38,45,92-98,160 | The Mermaid `flowchart TD` omitted the `E-01` stop branch (`Patches apply and 0 core failures? -> No -> Stop and report`); `E-02` did not explicitly require disjoint 100% coverage of `tests/test_*.py` or override `-q` in `addopts`; and `## Approval and execution gate` omitted the `--scope-reason`/`--scope-ack` finalize scope-fence declaration and hard-MUST honesty wording. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added the `E-01` decision/stop branch to the Mermaid flowchart, specified disjoint alphabetical partitioning of all `tests/test_*.py` with `-o addopts="-n auto --dist=worksteal"` in `E-02`/`V-02`, and completed the finalize scope-fence and honesty-rule clauses in `## Approval and execution gate` (`D-3`). Recommendation strength: very strong. |
| PR-004 | LOW | IN-SCOPE | P / Technical writing standard clarity, first-use ID explanations, and spec sync precision | .aw/system/workflows/technical-writing/technical-writing.md (Requirements 1, 2, 5, 11); .aw/records/plans/pending/20261128-metastore-328-99yem-pej42-triage-unmarked-make-test-all-failures-by-failure-class-and.ipd.md:5-6,30,74-82,124 | `Concern` and `Scope` packed unexplained internal IDs into dense run-on sentences; `## Spec / documentation sync` cited Sections 4.1-4.7 broadly without naming Sections 5.2-5.3 for schema-1 `MetadataSchemaError` refusals; and `## Findings` lacked a static-audit anchor (`F-06`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split run-on sentences in `Concern`, `Scope`, and `E-01..E-05`, explained first-use IDs in plain language, updated spec sync to Sections 4.1-4.4 and 5.2-5.3, and added `F-06`. Recommendation strength: strong. |

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Front matter (`Concern`, `Scope`, `- Scope-Paths:`), `## Goal`, `## Project conventions` | Dense sentences with unexplained internal IDs; `- Scope-Paths:` listed `.aw/records/backlog/open/` | Clear direct sentences explaining first-use IDs; widened `- Scope-Paths:` to `.aw/records/backlog/`; named `aw backlog new --apply`, `aw research new --apply`, `aw research index`, and `aw ipd scaffold --apply` | PR-001, PR-002, PR-004 |
| `E-02`, `E-03`, `E-04`, `E-05`, `V-02`, `V-04`, `V-05`, Mermaid diagram | Omitted `--summary`/`--apply` on `aw backlog new`, omitted `aw research index`, omitted `49hok-bak49` `V-NNN`/`Highest E allocated`/`E-179`/`E-13`/`pre-execution` lint, linear Mermaid flowchart | Complete CLI commands, `aw research index` refresh, complete `49hok-bak49` orchestrator contract + `pre-execution` lint on both `70pav-qiq66` and `49hok-bak49`, disjoint 100% `tests/test_*.py` chunking, and Mermaid stop branch matching `E-01` | PR-001..PR-003 |
| `## Findings`, `## Spec / documentation sync`, `## Approval and execution gate` | 5 findings (`F-01..F-05`); broad Sections 4.1-4.7 sync claim; gate omitted `--scope-reason`/`--scope-ack` and hard-MUST honesty wording | Added `F-06` static audit, updated spec sync to Sections 4.1-4.4 and 5.2-5.3, and completed scope-fence and honesty-rule clauses in gate | PR-001, PR-003, PR-004 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should `- Scope-Paths:` declare `.aw/records/backlog/` instead of `.aw/records/backlog/open/` so `E-05` can graduate or block newly filed class-(c) production-bug backlog items onto their new plans? | Widen `.aw/records/backlog/open/` to `.aw/records/backlog/` in `- Scope-Paths:` (and re-review in Pass 2), and require `aw backlog new --summary ... --apply` in `E-03` plus `aw research index` in `E-04`. | Keep `.aw/records/backlog/open/` and leave newly filed bugs unlinked in `open/` (rejected: `AGENTS.md` requires graduating/blocking backlog items once their review-ready plan is authored, which moves them to `graduated/` or `blocked/` and would fail the scope fence). | `aw backlog new --help`; `aw research new --help`; `AGENTS.md` ("Acting on a backlog item"); `70fod-bef11` backlog carrier pattern (`22puz-gub26`, `15yix-rat90`, `55vob-tos68`, `39nig-buv76`). | yes |
| D-2 | Which lint checkpoint and structural updates must `E-05` enforce on orchestrator `49hok-bak49`? | Require `## Child IPDs` rows, matching `E-NNN`/`V-NNN` pairs, `- Highest E allocated:` bump, `E-179` (`CONFIRM 70pav-qiq66`) and `E-13` (`CONFIRM 45mih-hop53`) `- Depends on:` wiring, dated `## Workflow history` notes, and `aw ipd lint --phase pre-execution` on both `49hok-bak49` and `70pav-qiq66`. | Keep `aw ipd lint --phase author` on `49hok-bak49` without specifying `V-NNN`, `- Highest E allocated:`, or `E-179`/`E-13` (rejected: `49hok-bak49` is `Status: approved`, so `--phase author` misses `pre-execution` gates and omitting `V-NNN` or `E-179`/`E-13` breaks orchestrator integrity). | `.aw/records/plans/pending/20261102-metastore-00-49hok-bak49-build-the-artifact-metadata-store-of-spec-45xew-rij49-orchestrato.ipd.md:1-25,141,970,1244-1260,2785-2800`; `aw ipd lint --phase pre-execution` on `70pav-qiq66`. | yes |
| D-3 | How should `E-02` run the alphabetical unmarked test chunks so `V-02` captures full summaries without missing any test module? | Partition 100% of `tests/test_*.py` into disjoint sorted chunks of ~30 to 40 modules and run `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line <chunk>`. | Keep `python3 -m pytest -m 'not core and not slow and not livecorpus' --tb=line <chunk>` inheriting `-q` from `pyproject.toml` without stating disjoint 100% module coverage (rejected: risks omitting modules or obscuring chunk summaries). | `pyproject.toml:227`; `99yem-pej42:45,139`. | yes |
