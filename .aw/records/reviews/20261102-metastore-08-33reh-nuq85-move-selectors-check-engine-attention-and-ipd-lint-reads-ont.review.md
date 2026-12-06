---
subject: 33reh-nuq85
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/33reh-nuq85.jsonl; use aw show 33reh-nuq85; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 33reh-nuq85

## Round 1

This review ran at HEAD `d962920be` in a non-interactive runner review-sweep lane worktree. The lane-input copy (revision 10) is byte-identical to the tracked plan. The tracked plan was committed and unmodified, so no pre-review snapshot was needed. `aw ipd lint --phase author` was clean before the edits, and `--phase review-finalize` was clean after them. `agent_workflows/artifact_meta.py` and `agent_workflows/meta_cli.py` do not exist yet; they are created by `96jav-hug94` and `90pak-fox29`, which run first, so interface names were checked against those plans' text.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Pin-first rule, E-01, E-04 to E-07, E-09, V-01 to V-09, V-14 | Baselines in `/tmp` and compared by summary-line pass counts | Outcome lists and checkout baselines under the gitignored `.aw/state/33reh-nuq85/`, one deterministic command, full sorted outcome lists diffed | PR-001. |
| E-03, E-05, V-03, V-05 | Bars "1,635 paths", "3,096 items and 1 violation" | Equality with baselines saved in E-01; authoring counts kept as context | PR-002. |
| D-1, E-03, V-03 | Normalized status matching for every type | Plans only; other types keep exact matching; `aw find backlog open` and `aw find specs implemented` counts are checked unchanged | PR-003. |
| D-2, E-02, V-02 | "the legacy loader grammar accepts `^-[ \t]*`" | The loader is strict (`96jav-hug94` E-11); `read_text` returns strict and loose values; public readers use loose and the cache uses strict | PR-004. |
| D-1 test-edit list | One test edit named | Also names `test_single_token_status_contract_survives`'s `_read_status(multi)` assertion and keeps its other assertions | PR-005. |
| E-07 | `_read_setid` | `_parse_setid` (the real symbol in `check_engine`) | PR-006. |
| E-08, V-08, D-5 | Three `_SKIP_NAMES` copies and `iter_scan_files` consulting the skip list | All copies named (`specs`, `releases`, `ipd_lint` too); `iter_scan_files` excludes only `meta/` because its callers scan `README.md` (38fad-gis76); D-5 added | PR-007. |
| OQ-03, E-02, Scope-Paths, spec sync | "No spec change" while adding an interface function | Spec `45xew-rij49` 4.3 gains `read_text`; declared in Scope-Paths and spec sync with its reason | PR-008. |
| E-10, V-10 | `aw check meta` CLI placement unstated | `meta` is a reserved word of `aw check`'s type positional, excluded from `aw check all` in phase B | PR-009. |
| E-11, V-11 | Synthetic log fixture construction unstated | Written from `encode_event` lines in its own git repository, not through phase-B `append` | PR-010. |
| E-12, V-12 | No legacy `.agents/` root case; "under 5 s" for a CLI-spawning matrix | `.agents/` root fixture added; wall time pasted against the core budget | PR-011. |
| Gate, E-14 | Partial execution contract | Honesty rule, `git add -A` ban, declaration wording of the fence, conditional finalize ownership, dash rule for user-facing prose | PR-012. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

1. Yes. The plan adds `aw check meta` and `aw meta repair`, changes what `aw find plans <status>` matches (D-1), adds `artifact_meta.read_text`, and (after this review) amends spec `45xew-rij49` 4.3.
2. No. It touches no guard module.
3. Yes. It has 14 E-items in 5 task groups across about 12 modules.
4. Yes. It declares Scope-Paths.
5. Yes. Every search, attention, check and lint read moves; a silent change would mislead every later gate.

AW-TIER: complex

### Step R1

- Checked: every module and symbol named in Scope and E-01 to E-11 by import and `hasattr` at HEAD. All resolve except `check_engine._read_setid`; the real symbol is `check_engine._parse_setid` (PR-006). Every existing test module named exists; `test_readers_selectors_find` and `test_check_meta` are absent, as expected.
- `selectors` "PARITY CONSTRAINT" comment above `_STATUS_RE` exists and says what Step 0 says.
- `plans.normalize_status` maps `open`, `implemented`, `active`, `planned`, `graduated` to `legacy/unknown` (measured), so D-1 as written would break non-plan status matching (PR-003).
- `96jav-hug94` E-11 says "one strict `- Field: value` grammar"; D-2 claimed the loader accepts `^-[ \t]*` (PR-004).
- `ipd_lint.lint_text` currently has `checkpoint`, `directory`, `legacy`, `doc`, `citation_anchors`, `path`; adding `state` is additive. 58 `lint_text(` test call sites confirmed.
- `_SKIP_NAMES` is defined in exactly the three modules named; the same three names are also inlined in `specs`, `releases` and `ipd_lint` (PR-007). `artifact_core.iter_scan_files` has no skip list today; its callers scan `README.md` (`artifact_refs` comment, 38fad-gis76).
- Live re-measure: `aw find plans executed` 1,611 and `--status executed` 1,636 (plan: 1,610 and 1,635); `aw attention --all` 3,102 items, 1 violation (plan: 3,096). The counts drift, which PR-002 addresses. `aw find plans zzzzzz` exits 2. `11jax-tag46` is the only upper-case `EXECUTED` match, as F-03 says. `pyproject.toml` `dependencies = ["filelock>=3"]`. `0cbfcc706` resolves.
- `aw check --help` lists no `meta` type; `aw check meta` exits 2 today, matching F-10.
- The spec's 4.4 "Gate `IPD-S405`" bullet, the 4.4 last bullet (one exclusion list) and the 4.6 table all exist as cited.

### Step R2

- Checked: the E/V bijection is 14/14; each V demands pasted runs, diffs or transcripts.
- Bars counting live artifacts (1,635 plans, 3,096 items) were fixed numbers; now equality with saved baselines (PR-002).
- Baselines under `/tmp` would be lost on lane integration, and summary-line count equality misses a test that swaps from pass to fail (PR-001).
- Reachability: V-10's `aw check meta` and V-11's `aw meta repair` are produced by E-10 and E-11; V-11's synthetic log needed a stated construction, because phase-B `append` writes the legacy format (PR-010). V-05's violation for an `incomplete` record is produced by E-05.
- `- Item-Dependencies: executed:96jav-hug94, executed:22mik-mep48` is correct: `96jav-hug94` supplies the interface and `22mik-mep48` the `short_description` writer. `90pak-fox29` (which creates `meta_cli.py`) is not listed; it depends only on `96jav-hug94`, and the Set's queue does not guarantee it runs before this plan. Covered by the E-10 wording "in `meta_cli.py`": if the module does not exist, the executor creates it (within Scope-Paths). Recorded as D-4, no finding.

### Step R3

- Checked: the plan reads metadata and adds two commands. `aw meta repair` previews by default, needs `--apply` to write and `--confirm` for a divergent tail; that matches spec 4.7. The offline test (E-13) proves no network or model use. No secrets, no trust-boundary change.

### Step R4

- A: reads only, except `aw meta repair`, which inherits `96jav-hug94`'s locked write path.
- C: one interface; `read_text` is the one addition and now amends the spec (PR-008). One skip list (PR-007).
- D: pin-first rule with outcome-list diffs (PR-001); behavior changes named in D-1 to D-5. D-1 limited to plans (PR-003); D-2 corrected (PR-004); the missed test edit named (PR-005). The legacy `.agents/` root, which `selectors`, `attention` and `check_engine` read today (measured: a repository with only `.agents/plans/pending/<plan>` is listed by `aw find` and `aw attention`), now has a case in E-12 (PR-011).
- E: each new behavior has a named module. The parity matrix spawns the CLI many times; the fixed "under 5 s" bar was replaced by a pasted wall time against the 30 s core budget (PR-011).
- F: `aw check meta` names the not-applicable rows instead of skipping them.
- Spec sync: "No spec change" was false once `read_text` was added to the spec's C5 interface list (PR-008).

### Step R5

- Checked through the eight personas:
  - QA and regression: deterministic outcome diffs; baselines that survive integration.
  - UI/UX and power user: `aw find plans executed` now agrees with `--status executed`; `aw find backlog open` unchanged.
  - Architect: one reader, one skip list, one spec-listed text entry point.
  - Engineer: real symbol names; the CLI placement of `aw check meta` is stated.
  - Novice: `aw check meta` names legacy not-applicable rows.
  - Stakeholder: AC ownership table is unchanged and consistent with `30foh-yen29`.

### Step R6

- Checked: 14 E-items in 5 groups. E-07 (`check_engine`) is the densest; OQ-02 records a split at the type boundary if execution finds it too large. Each E-item has one pin set and one V. No split recommended (D-3).

### Step R7

- Checked `96jav-hug94` (interface names, OQ-03 status column, strict E-11 grammar, E-13 `incomplete`), `90pak-fox29` (creates `meta_cli.py`; routes `rebuild` before type validation, the model for `aw check meta`), `24nef-poc55` OQ-04 and `36koq-piq50` (do not need `read_text`), `30foh-yen29` (depends on this plan; uses `read_text`; follows D-1 for `plans_index`), `99vep-riv91` (deletes `selectors` readers, merges F-12), `45mih-hop53` E-05 (takes the logged-path row and `last_history_precision`), and the orchestrator `49hok-bak49` row 08. Consistent after PR-003, PR-004 and PR-008.

### Step S5

- Checked: OQ-01 to OQ-03 are resolved and non-blocking. OQ-03 is extended from evidence (spec 4.3 function list) with the reviewer as decider (D-1 below). No question needs the human: the spec amendment adds a function, changes no rule, and is reversible before the cutover.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-001 | MEDIUM | IN-SCOPE | R2 / R4 D | V-05 "`/tmp/att_before.json`"; V-06 "`/tmp/check_before.txt`"; V-02 "same pass counts" | Baselines outside the lane workspace are lost on integration; count equality hides a test that flips from pass to fail. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Gitignored `.aw/state/33reh-nuq85/`; one deterministic outcome-list command; diffs. |
| PR-002 | MEDIUM | IN-SCOPE | R2 G live counts | E-03 "the same 1,635 paths"; E-05 "3,096 items"; measured 1,636 and 3,102 at review | Live-artifact counts were the bar and had already drifted. | Low | FIXED | Bars are equality with E-01 baselines; counts kept as context. |
| PR-003 | HIGH | IN-SCOPE | R4 D | D-1 "Both `aw find` paths match `plans.normalize_status`"; `plans.normalize_status("open") == "legacy/unknown"` (measured) | Applied to every type, D-1 would make `aw find backlog open` (27 rows) and `aw find specs implemented` (22 rows) match nothing. | Low | FIXED | D-1 applies to plans only; V-03 checks the two non-plan counts unchanged. |
| PR-004 | HIGH | IN-SCOPE | R1 / R7 | D-2 "the legacy loader grammar accepts `^-[ \t]*`"; `96jav-hug94` E-11 "one strict `- Field: value` grammar"; `tests/test_front_matter_loose_whitespace.py::test_public_readers_tolerate_loose_leading_whitespace` | The public readers' loose-whitespace contract had no source once they answer from a strict loader. | Low | FIXED | `read_text` returns strict and loose values; public readers use loose, cache uses strict; tests added. |
| PR-005 | LOW | IN-SCOPE | R4 D | `tests/test_front_matter_loose_whitespace.py::test_single_token_status_contract_survives` asserts `_read_status(multi)` is None | D-1 changes that assertion but the plan named only one test edit. | Low | FIXED | Named, with the assertions that stay. |
| PR-006 | LOW | IN-SCOPE | R1 | E-07 "`_read_setid`"; `check_engine` defines `_parse_setid`, not `_read_setid` | Wrong symbol. | Low | FIXED | Renamed. |
| PR-007 | MEDIUM | UNDER-SCOPE | R4 C / spec 4.4 | `specs.py` "skip_names = {...}"; `releases.py` inline tuple; `ipd_lint._NON_IPD_BASENAMES`; `artifact_refs` "`README.md` is scanned as a citing document (38fad-gis76)" | Three more copies were missed, and routing the README skip into `iter_scan_files` would stop citation rewrites in records READMEs. | Low | FIXED | All copies use the `layout` constants; `iter_scan_files` excludes only `meta/`; D-5; Scope-Paths extended. |
| PR-008 | MEDIUM | IN-SCOPE | Spec sync | Spec 4.3 "Functions: `read(id6) -> State`, ..., and `read_at(id6, rev)`"; plan spec sync "No spec change" | The plan adds an interface function to the spec's C5 list without amending it. | Low | FIXED | Spec 4.3 amended in E-02; declared in Scope-Paths and spec sync with its reason. |
| PR-009 | LOW | IN-SCOPE | R2 executability | `aw check --help` "type ... or 'all'"; `check_engine.SUPPORTED` has no `meta` | How `aw check meta` is wired, and whether `aw check all` includes it, was unstated; including it would break the E-07 and E-14 rule-id baselines. | Low | FIXED | Reserved word dispatched before type validation; excluded from `all` in phase B. |
| PR-010 | LOW | IN-SCOPE | R2 reachability | E-11 "exercised on synthetic log fixtures"; `90pak-fox29` E-04 (b) | In phase B `create`/`append` write the legacy format, so a fixture built through them has no log. | Low | FIXED | Fixture written from `encode_event` lines in its own git repository. |
| PR-011 | MEDIUM | UNDER-SCOPE | R4 D / E | `attention._TREE_TO_SCAN_ROOTS` "`.agents/plans`"; measured `.agents/`-only fixture listed by `aw find` and `aw attention` | No case covered the legacy `.agents/` root, which the moved readers serve today; a fixed 5 s bar was arbitrary for a CLI-spawning matrix. | Low | FIXED | E-12 `.agents/` case (keep rows or record a ledger decision); wall time pasted. |
| PR-012 | MEDIUM | UNDER-SCOPE | S7 contract | Gate text | The gate lacked the honesty rule wording, the `git add -A` ban, the fence-as-declaration wording and conditional finalize ownership. | Low | FIXED | Full gate. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-1 | Must `read_text` be added to the spec's interface list? | Yes; amend spec 4.3 in this plan | Leave the spec unamended; move `read_text` into `96jav-hug94` (already reviewed) | Spec 4.3 function list; C5; AGENTS.md "A plan may amend a spec"; reversible because no caller outside phase B depends on it | yes |
| D-2 | Normalize status matching for all types or plans only? | Plans only | All types (breaks backlog and spec matching); none (keeps the F-03 disagreement) | `plans.normalize_status` measured on `open`, `implemented`; D-1 of the plan | yes |
| D-3 | Split E-07 or the plan? | No | Split at OQ-02's type boundary | One pin set per E-item; 14 items in 5 groups | yes |
| D-4 | Add `executed:90pak-fox29` to Item-Dependencies for `meta_cli.py`? | No | Add the edge | E-10 creates the module if absent, within Scope-Paths; adding an edge changes Set ordering for one file | yes |


## Round 2

This re-review ran at HEAD `65d8bd166` in an isolated runner review-sweep lane worktree following the round-3 split (`22weq-nix66` guidance) which moved `77zot-vet48` (Order 140) out and left 3 finishing items (`E-12..E-14` / `V-12..V-14`). The tracked plan was committed and clean at turn start, so the pre-review snapshot commit was skipped unchanged. Before edits, `aw ipd lint --phase author --agent` returned `clean` with 2 info advisories (`IPD-C802` em dashes in line 219). Live re-inspection against governing spec `45xew-rij49` section 7 step 5, the split child plans (`73pow-yes18`, `44ham-gex85`, `53jar-sak21`, `43fen-fuf97`, `17gud-saw96`, `68vug-guv22`, `77zot-vet48`), and the repository technical writing standard uncovered findings `PR-001..PR-005`, all fixed in place. Pass 2 re-checked `E-12..E-14` and `V-12..V-14`, and `aw ipd lint --phase review-finalize --agent --verbose` returned `clean` with 0 errors, 0 warnings, and 0 `IPD-C802` findings.

### Proofreading

Checked `.aw/records/plans/pending/20261102-metastore-08-33reh-nuq85-move-selectors-check-engine-attention-and-ipd-lint-reads-ont.ipd.md` against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md` and `.aw/system/workflows/plan-review/steps/p-proofread.md`.

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Approval and execution gate | Omitted safety rule for uncommitted changes and untracked files | Added standard safety rule to Gate | PR-001, Technical Writing Standard Requirement 1. |
| Open questions (`OQ-01..OQ-03`) | `- Owner: none` recorded on resolved questions | Updated `- Owner:` to `plan author` and recorded decisions in `### Decisions` (D-1) | PR-002, `steps/s5-questions.md` Section 3.1. |
| Proposed changes (ordered, validatable) | Single-line summary without process diagram | Added Mermaid `flowchart TD` diagram showing execution progression across E-12..E-14 | PR-003, Technical Writing Standard Requirement 12(b). |
| Line 20, front matter | Missing front-matter metadata (`- Readiness: go-pending-approval`), missing compliance blockquote, status `to-review` | Added standard compliance blockquote, `- Readiness: go-pending-approval`, updated `Status: reviewed`, and appended workflow history entries | PR-004, Step S7 review output requirements. |
| Validation and cross-check (line 219) | Line 219 contained two em dashes (`—`) | Replaced em dashes with commas to resolve `IPD-C802` diagnostics while preserving semantic reachability rules | PR-005, Technical writing standard and IPD-C802. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

1. Yes. The finishing plan validates cache parity and offline execution for `aw find`, `aw attention`, `aw check meta`, `aw check all`, `aw ipd lint`, documents CLI output updates, adds CHANGELOG entries, and governs reader decisions D-1 to D-6.
2. No. Test modules and contract documentation only; touches no authorization gates, commit locks, sandbox boundaries, or worktree isolation logic.
3. No. Following the round-3 split, the finishing plan is right-sized at 3 E-items (E-12 to E-14) in 1 task group across 5 work Scope-Paths.
4. Yes. `- Scope-Paths:` explicitly declares all 5 target files plus the plan itself.
5. Yes. Validates cache parity and offline behavior across the core repository tools; flawed verification could conceal regressions in search, check, or attention read pipelines.

AW-TIER: complex

### Step R1

- Checked: governing spec `45xew-rij49` (C5, C5a, C12, section 7 step 5), parent orchestrator `49hok-bak49` (row 08), all split child plans (`73pow-yes18`, `44ham-gex85`, `53jar-sak21`, `43fen-fuf97`, `17gud-saw96`, `68vug-guv22`, `77zot-vet48`), and existing test suite (`tests/test_artifact_meta_loader_parity.py`, `tests/test_artifact_meta_legacy.py`).
- Checked: `- Item-Dependencies:` all resolve under `.aw/records/plans/` and align with orchestrator `49hok-bak49`.
- Found owner violations in `OQ-01`, `OQ-02`, and `OQ-03` (`PR-002`), which recorded `- Owner: none` on resolved questions. Fixed by updating to `- Owner: plan author` and recording D-1 in `### Decisions`.

### Step R2

- Checked: `E-*`/`V-*` bijection (`3/3`: `E-12..E-14` <-> `V-12..V-14`, with `- Highest E allocated: 16` preserved), dependency chain (`E-12, E-13 -> E-14`), `- Scope-Paths:` completeness (all 5 target paths and the plan declared), and runtime reachability of all `V-*` checks.
- Found missing safety rule in Approval and execution gate (`PR-001`). Fixed in Gate.

### Step R3

- Checked: safety, offline execution isolation (stripping host binaries and disabling socket connections in `E-13`), dependency invariance (`dependencies = ["filelock>=3"]`), and scope fence compliance.

### Step R4

- A (State & atomicity): Cache parity matrix tests in `E-12` across cold, warm, deleted, and corrupt SQLite cache states ensure robust handling of partial failure and cache drift.
- C (Architecture & operability): Readers move cleanly onto `artifact_meta` across the six split child plans, with `33reh-nuq85` verifying cache-parity and offline invariants before parser deletion in Order 11 (`99vep-riv91`).
- D & E (Anti-regression & verification): `E-12` tests cache parity across 5 commands and 4 cache states; `E-13` tests zero host/network dependency; `E-14` verifies residual AST/regex audit (F-12) and executes core gate suite.

### Step R5

- Checked through review personas (QA/QC, Test Engineer, Technical Writer). Replaced em dashes in line 219 (`PR-005`), added Mermaid flowchart diagram (`PR-003`), added technical writing compliance blockquote (`PR-004`).

### Step R6

- Decomposition check: 3 E-items in 1 task group, 5 work Scope-Paths. Cleanly chunked from original 14 E-items across six split child plans and `77zot-vet48`. Right-sized, no further decomposition needed.

### Step R7

- Cross-plan consistency: verified alignment with split plans `73pow-yes18`, `44ham-gex85`, `53jar-sak21`, `43fen-fuf97`, `17gud-saw96`, `68vug-guv22`, `77zot-vet48`, and `30foh-yen29`. All reader moves and governing decisions D-1 to D-6 are consistently tracked.

### Step S5

- Checked: pre-existing `OQ-01..OQ-03` (`Blocking: no`, `Status: resolved`), updated owner from `none` to `plan author`; recorded decisions (`D-1..D-3`) in `### Decisions`, all `Reversible: yes`. Zero human-owned questions remain (`questions: []`).

### Pass 2

- Re-reviewed `E-12..E-14` and `V-12..V-14` per `steps/s6-rereview.md` rule 1 after adding gate clauses, Mermaid diagram, and formatting decisions.
- Verified 3-to-3 `E-*`/`V-*` bijection, `- Highest E allocated: 16`, valid `- Scope-Paths:` and `- Item-Dependencies:`, zero em/en dashes, and `0` errors/warnings from `aw ipd lint --phase review-finalize --agent --verbose`.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R2 / S7 / Approval and execution gate | .aw/records/plans/pending/20261102-metastore-08-33reh-nuq85-move-selectors-check-engine-attention-and-ipd-lint-reads-ont.ipd.md:247 | Approval and execution gate omitted the standard safety rule for uncommitted changes and untracked files. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added standard safety rule to Gate. Recommendation strength: strong. |
| PR-002 | MEDIUM | IN-SCOPE | R1 / S5 / Open questions | .aw/records/plans/pending/20261102-metastore-08-33reh-nuq85-move-selectors-check-engine-attention-and-ipd-lint-reads-ont.ipd.md:200, .aw/records/plans/pending/20261102-metastore-08-33reh-nuq85-move-selectors-check-engine-attention-and-ipd-lint-reads-ont.ipd.md:207, .aw/records/plans/pending/20261102-metastore-08-33reh-nuq85-move-selectors-check-engine-attention-and-ipd-lint-reads-ont.ipd.md:214 | Resolved open questions `OQ-01`, `OQ-02`, and `OQ-03` carried `- Owner: none`, leaving ownership unattributed. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `- Owner:` on `OQ-01`, `OQ-02`, and `OQ-03` to `plan author` and recorded decision D-1 in `### Decisions`. Recommendation strength: strong. |
| PR-003 | LOW | IN-SCOPE | Proofreading / Technical writing standard Requirement 12 / R4 | .aw/records/plans/pending/20261102-metastore-08-33reh-nuq85-move-selectors-check-engine-attention-and-ipd-lint-reads-ont.ipd.md:133 | `Proposed changes (ordered, validatable)` lacked a Mermaid flowchart diagram required by requirement 12(b). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added Mermaid `flowchart TD` diagram to `Proposed changes` showing E-12..E-14 progression. Recommendation strength: strong. |
| PR-004 | LOW | IN-SCOPE | Proofreading / Front Matter | .aw/records/plans/pending/20261102-metastore-08-33reh-nuq85-move-selectors-check-engine-attention-and-ipd-lint-reads-ont.ipd.md:10, .aw/records/plans/pending/20261102-metastore-08-33reh-nuq85-move-selectors-check-engine-attention-and-ipd-lint-reads-ont.ipd.md:20 | Missing front-matter metadata (`- Readiness: go-pending-approval`), omitted technical writing standard compliance blockquote, status `to-review` needing update to `reviewed`, and `## Workflow history` needing review record attribution. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added standard compliance blockquote, added `- Readiness: go-pending-approval` to front matter, set `Status: reviewed`, and appended workflow history entries. Recommendation strength: strong. |
| PR-005 | LOW | IN-SCOPE | Proofreading / Technical writing standard / IPD-C802 | .aw/records/plans/pending/20261102-metastore-08-33reh-nuq85-move-selectors-check-engine-attention-and-ipd-lint-reads-ont.ipd.md:219 | Line 219 in `Validation and cross-check` contained two em dashes (`—`), triggering two `IPD-C802` linter diagnostics. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced em dashes with commas to resolve `IPD-C802` diagnostics while preserving semantic reachability rules. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should ownership of resolved open questions `OQ-01..OQ-03` be attributed? | Update `- Owner: none` to `- Owner: plan author` on all three resolved questions | Leave `- Owner: none` | `steps/s5-questions.md` Section 3.1 | yes |
| D-2 | Should `- Highest E allocated: 16` be renumbered following the round-3 split? | Preserve `- Highest E allocated: 16` | Renumber highest E to 14 | Preserves historical allocation integrity across splits; conforms to `ipd_lint` | yes |
| D-3 | How should `IPD-C802` em dashes in line 219 be resolved? | Replace em dashes with commas | Keep em dashes (rejected: triggers linter diagnostics); remove parenthetical clause (rejected: weakens reachability rule) | `steps/p-proofread.md`, `IPD-C802` | yes |
