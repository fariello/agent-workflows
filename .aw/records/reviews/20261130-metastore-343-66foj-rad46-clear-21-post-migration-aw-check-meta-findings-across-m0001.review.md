---
subject: 66foj-rad46
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/66foj-rad46.jsonl; use aw show 66foj-rad46; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 66foj-rad46

## Round 1

This review ran in the isolated review-sweep lane worktree `review-sweep-run-20261201T041846Z-3200633`. The target plan `.aw/records/plans/pending/20261130-metastore-343-66foj-rad46-clear-21-post-migration-aw-check-meta-findings-across-m0001.ipd.md` was committed and unchanged, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings). After edits, `aw ipd lint --phase review-finalize --agent` returned `clean` (exit 0) with one advisory `info` finding, `IPD-Z603` (6 E-items against a guidance of 5), which the `Cohesion rationale` addresses. The plan is a child, so `aw ipd coverage` does not apply. The review took two passes because pass 1 added an E-item and changed `- Scope-Paths:` (s6 rule 1).

### Step T

1. Yes; it changes migration output (how legacy IPD statuses convert), the cutover code patch, and the names and locations of four records.
2. No; none of the guard modules listed in the tier question.
3. Somewhat; five independent root causes across `m0001`, the cutover code patch, and four records.
4. Yes; `- Scope-Paths:` is declared (review corrected it).
5. Yes; a wrong status mapping changes the one cutover commit, and a broken code patch blocks the cutover.

AW-TIER: standard

### Step P

- Checked: the whole plan against `.aw/system/workflows/technical-writing/technical-writing.md` requirements 1 to 12, including the Mermaid flowchart.
- Found: references to a nonexistent `artifact_meta.load_review_file`, a stale "refresh the research index" clause (INDEX files are no longer generated), and vague "update the corresponding hunks" wording (`PR-002`, `PR-006`). Fixed in place.

### Step R1

- Checked: `agent_workflows/plans.py::normalize_status` (90-103), `LEGACY_MAP` (44-47), `LEGACY_GROUP`; `agent_workflows/migrations/m0001_convert.py::build_record_log` status extraction (1218-1226), `_parse_review_file_raw` (rounds through `review_findings.parse_review_text`); `agent_workflows/migrations/m0001_verify.py::_legacy_field_pairs_for_record` (657-665) and the status comparison in `verify_round_trip` (869-872); `agent_workflows/meta_cli.py::_ROUND_HEADING_RE` (915) and its use (1434-1446), `_check_research_facets` (1064-1101); `agent_workflows/artifact_meta.py` round regex in `load_legacy_review` (4228), `_detect_file_role` (5082), `_FRESHNESS_EXCLUDED_DIRS` (5103); `agent_workflows/review_findings.py::_ROUND_RE` (478); `agent_workflows/attention_contract.py::is_nonartifact_name` (270); `.aw/system/cutover/metastore-code.cutover.patch` hunk headers for `artifact_meta.py`, `meta_cli.py`, `m0001_convert.py`, `m0001_verify.py`, `plans.py`, `selectors.py`, `tests/test_check_meta.py`; the SCRATCH PROCEDURE in executed `97mac-xac31` and its use in executed `70fod-bef11`; the four source records and their citers (`70cuz-teg18`, executed `22bek-doq45`, executed `85zog-vuv83`, `35rut-buz51`); `aw research promote --help`, `aw group specs --help`.
- Found: `artifact_meta.load_review_file` does not exist (the round regex is in `load_legacy_review`). The plan's claim that `85zog-vuv83` cites `34rip-tog84` only by id6 is wrong: it also cites the full path, and executed `22bek-doq45` cites the `19nih-jax88` path. The plan's `aw group` command lacked `--rename`, without which only the `- Set:` field changes (`PR-005`). Fixed in place.
- Narrow checks run: a read-only `aw research promote 32rik-fom52 --to reference` preview ("would ... move to reference/202610/..."), and a read-only call of `m0001_convert.build_record_log` on `71nat-juq34`, which returned status `done` and showed the status remainder ("D44") absent from both events and body sections.

### Step R2

- Checked: E/V bijection (now 6/6 after adding E-06/V-06, `- Highest E allocated: 06`), dependencies (E-01 -> E-02 -> E-06; E-01 -> E-04; E-03, E-04, E-06 -> E-05), `- Scope-Paths:`, `- Item-Dependencies: executed:64jig-han33` (sequencing only; satisfied before execution by the runner's dependency order), evidence in each `V-*`, reachability (V-items demand diffs, command output and test output only), and the gate's execution contract.
- Found: `- Scope-Paths:` declared `artifact_meta.py`, `meta_cli.py` and `tests/test_check_meta.py` as main-checkout edits that must not happen, and omitted `m0001_verify.py`, which E-01 must change (`PR-001`, `PR-002`). The gate lacked the execution-contract elements (`PR-007`). Fixed in place.

### Step R3

- Checked (full form): no identity, secret, or network surface. The changes are local parsing and record moves. The template exclusion narrows indexing to non-artifact names that `m0001_discover` and `attention_contract.is_nonartifact_name` already exclude. Executed plans are protected from edits (`--no-refs`, no hand edits).

### Step R4

- Checked: data integrity (status mapping and round trip), architecture (fixes placed where the post-cutover code lives), anti-regression (`tests/test_find_single_read.py` open count; existing `m0001` tests), testing, KISS, right-sizing per E-item, and spec/documentation sync.
- Found: E-01 as written (`plans.normalize_status(status) or status`) maps every unrecognized IPD status to `legacy/unknown`, and fixing only the converter makes `verify_round_trip` refuse `--apply` with 7 status mismatches (`PR-001`). E-02 told the executor to edit `artifact_meta.py` in the main checkout where the code patch rewrites the same lines, and to "update the corresponding hunks" of a patch by hand, with no procedure (`PR-002`). E-02 bundled two fixes with patch regeneration (11 units, advisory `IPD-Z603`), so review split it into E-02 and E-06 (`PR-003`). E-04 placed check-meta tests in the main `tests/test_check_meta.py`, which the patch converts to log-format fixtures, and its outcome was not verifiable (`PR-004`).
- Related pre-existing defect, outside this plan's 21 findings: `build_record_log` keeps only the first token of a legacy `Status` bullet and drops the rest for 34 records, against spec `45xew-rij49` AC-10. Filed as backlog `16tig-qep76` (`aw backlog new` defaulted it to `Blocks-Release: next`) and listed in the plan's deferred section.
- Spec sync: the plan's "N/A" claim cited `plans.normalize_status` as a spec contract; rewritten to name the actual existing rules (D52 alias map, the template exclusion of spec 5.2 step 3, `review_findings._ROUND_RE`, spec 4.6 naming checks).

### Step S5

- Checked: `## Open questions` (`None open`) and the questions raised by `PR-001` to `PR-007`; all were settled from repository evidence as decisions D-1 to D-5, each reversible. No question is the human's to decide, so the lane outcome records no questions.
- Sweep (s6): pass 1 split E-02 (adding E-06/V-06) and changed `- Scope-Paths:`, so pass 2 re-read every item, the conventions, findings, proposed changes, diagram, deferred list, scope check, required tests, spec sync, and gate, grepping for `load_review_file`, "research index", main-checkout `test_check_meta.py` test runs, and "by `id6`". Pass 2 corrected one leftover reference ("inside the patch (E-02)" now names E-02 and E-06) and found nothing else.
- AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | BLOCKER | IN-SCOPE | R4 A correctness: status canonicalization | `agent_workflows/plans.py:97-103` `normalize_status` returns `LEGACY_GROUP` for unknown tokens; `agent_workflows/migrations/m0001_verify.py:657-665` `_legacy_field_pairs_for_record` and `:869-872` status comparison | `normalize_status(status) or status` would rewrite every unrecognized IPD status to `legacy/unknown`. Canonicalizing only `build_record_log` makes `verify_round_trip` see `executed != done` and refuse `--apply` for the same 7 plans, so the fix would turn 7 check findings into 7 apply refusals. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 adds `canonical_legacy_status` (raw token kept for `None`, `LEGACY_GROUP`, and non-IPD types) and calls it in both the converter and the verifier; `m0001_verify.py` added to `- Scope-Paths:`; E-04 tests the DONE, pending and unknown cases and the round trip. |
| PR-002 | BLOCKER | IN-SCOPE | R2 executability / cutover patch integrity | `.aw/system/cutover/metastore-code.cutover.patch` hunk `@@ -5082,8` rewrites `artifact_meta._detect_file_role`; 13 hunks in `tests/test_check_meta.py`; SCRATCH PROCEDURE in executed `97mac-xac31` | E-02 told the executor to edit `artifact_meta.py` in the main checkout (lines the patch rewrites, so the patch would stop applying) and to update "the corresponding hunks" of a 79,000-line patch by hand with no procedure. It also cited a nonexistent `artifact_meta.load_review_file`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 and E-06 now make the fixes only inside `.aw/state/66foj-rad46/scratch` (HEAD plus both patches) and regenerate the code patch with `git diff --cached --binary $BASE`, as `70fod-bef11` did. Main-checkout `artifact_meta.py`, `meta_cli.py`, `tests/test_check_meta.py` dropped from `- Scope-Paths:`, and the gate forbids main-checkout edits to them. Symbol corrected to `load_legacy_review`. |
| PR-003 | MEDIUM | IN-SCOPE | R4 right-sizing | Lint advisory `IPD-Z603 (line 47): E-02 names 11 distinct units` | E-02 bundled the template fix, the round fix, tests, and patch regeneration. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split into E-02 (scratch creation, template fix and test) and E-06 (round fix and test, scratch test run, patch regeneration, worktree removal), with V-06. |
| PR-004 | MEDIUM | UNDER-SCOPE | R4 E testing | Plan E-04/V-04 (pre-review text); patch hunks in `tests/test_check_meta.py` | E-04 put check-meta tests in the main `tests/test_check_meta.py`, which the patch converts to log-format fixtures, so main-side legacy-fixture tests would not match the post-cutover code that raised the findings. It omitted the round-trip and unknown-status cases, and its outcome ("exercise all three code-fix categories") was not verifiable. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Check-meta tests now live in the scratch tree (E-02, E-06). E-04 covers `m0001` status cases (1) to (3) in `tests/test_m0001_conversion.py`, which no patch touches, and V-04 demands quoted assertions. |
| PR-005 | HIGH | IN-SCOPE | R1 evidence / record-repair commands | `aw group specs --help` (`--rename`: "also re-cluster the filename"; `--commit`); `.aw/records/plans/executed/20261115-ocsync-02-85zog-vuv83-...ipd.md` and `.aw/records/plans/executed/20261016-testtier-01-22bek-doq45-...ipd.md` path citations | The plan's `aw group specs 34rip-tog84 --set ocsync --order 01 --apply` would not rename the file (no `--rename`), and by default could rewrite the path citation inside executed `85zog-vuv83`, which the plan wrongly said cites only by id6. The research moves were by hand with an obsolete "refresh the research index" step. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 uses `aw research promote <id6> --to reference --apply` (preview verified), `aw group specs 34rip-tog84 --set ocsync --rename --no-refs --no-commit --apply`, leaves executed plans untouched, and keeps the `44tiw-pid47` model token in a body sentence. Conventions corrected. |
| PR-006 | LOW | IN-SCOPE | P / spec sync | Plan `## Spec / documentation sync` (pre-review text) | The "N/A" claim named `plans.normalize_status` as a spec contract instead of the actual rules. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewritten to name the D52 alias map, spec 5.2 step 3 template handling, `review_findings._ROUND_RE`, and spec 4.6 naming checks. |
| PR-007 | MEDIUM | IN-SCOPE | R2 G / S7 execution contract | `.aw/system/workflows/plan-review/steps/s7-finalize.md`; plan gate (pre-review text) | The gate lacked the open-questions line, scope fence with `--scope-reason`/`--scope-ack`, honesty rule, and conditional finalize ownership, and it instructed `aw ipd finalize` unconditionally. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Gate rewritten. It also forbids main-checkout edits to the patched files, any edit under `plans/executed/`, and any edit of the docs patch. |

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Front matter `Scope`, `Scope-Paths`, `Highest E allocated` | Main-checkout edits to patched files; no `m0001_verify.py` | Patch-only edits; `m0001_verify.py` added; Highest E 06 | PR-001, PR-002, PR-003 |
| E-01 | `normalize_status(status) or status` in the converter | One helper in converter and verifier that never returns `legacy/unknown` | PR-001 |
| E-02 / E-06 | Edit main and "update hunks" | Scratch procedure, fixes, tests, patch regeneration | PR-002, PR-003 |
| E-03 | Hand moves, `aw group` without `--rename` | Tooled verbs with `--rename --no-refs --no-commit`; provenance kept | PR-005 |
| E-04, E-05, V-01 to V-06 | Main-checkout check-meta tests; loose evidence | `m0001` tests; per-case quoted assertions; scratch evidence | PR-004 |
| Conventions, findings F-04, proposed changes, diagram, deferred, scope check, spec sync, gate | Wrong symbol and citation claims; short gate | Corrected; carrier `16tig-qep76` added | PR-002, PR-005, PR-006, PR-007 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should legacy IPD status aliases be canonicalized? | Map through `plans.normalize_status` only when the result is a recognized status; otherwise keep the raw token; apply in both converter and verifier. | `normalize_status(x) or x` (maps unknowns to `legacy/unknown`); map only `done`. | `agent_workflows/plans.py:44-47,97-103` (the D52 alias map that `plans.py` already applies when reading); `m0001_verify.py:869-872`. | yes |
| D-2 | Where do the template and round fixes go? | Inside the code patch, through the scratch procedure. | Main checkout plus hand-edited patch hunks (original plan). | Patch hunk `@@ -5082,8` rewrites `_detect_file_role`; executed `97mac-xac31` defines the scratch procedure and `70fod-bef11` used it. | yes |
| D-3 | How should `34rip-tog84` be renamed without editing an executed plan? | `aw group specs 34rip-tog84 --set ocsync --rename --no-refs --no-commit --apply`; leave the stale path in `85zog-vuv83`, which keeps the id6. | Let the tool rewrite citations (edits an executed plan); change `- Set:` to `34rip-tog84` (breaks grouping with `85zog-vuv83`, which is `ocsync-02`). | `AGENTS.md` execution contract on executed plans; `aw group specs --help`. | yes |
| D-4 | What happens to `44tiw-pid47`'s unblessed model token? | Blank `model:` and record `claude-opus-5-5` in one body sentence. | Rename the file with a model facet (breaks the `35rut-buz51` path citation); bless the token (the filename would still lack the facet). | `meta_cli._check_research_facets` (1094-1101) compares the filename facet with the declared model. | yes |
| D-5 | Should the dropped status remainder (AC-10) be fixed in this plan? | No; file backlog `16tig-qep76` as its carrier. | Expand E-01 with a `Status-Note` body section and verifier check. | Outside the 21 findings this plan owns; touches the output of 34 records, which deserves its own design and review. | yes |
