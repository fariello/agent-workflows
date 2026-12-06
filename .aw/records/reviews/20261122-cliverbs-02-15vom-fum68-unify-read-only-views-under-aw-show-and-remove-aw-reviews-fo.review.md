---
subject: 15vom-fum68
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/15vom-fum68.jsonl; use aw show 15vom-fum68; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 15vom-fum68

## Round 1

This review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261127T062613Z-2263911`). The target plan `.aw/records/plans/pending/20261122-cliverbs-02-15vom-fum68-unify-read-only-views-under-aw-show-and-remove-aw-reviews-fo.ipd.md` was committed and clean (`f5a2c87e6`), so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings). The review examined `agent_workflows/cli.py`, `agent_workflows/reviews.py`, `agent_workflows/check_engine.py`, `agent_workflows/command_surface.py`, `agent_workflows/completion.py`, `docs/cli-output-contract.md`, `docs/artifact-lifecycles.md`, `.aw/records/reviews/README.md`, `.aw/system/workflows/plan-review/steps/s5-questions.md`, `.aw/system/workflows/plan-review-long/03-resolve-and-finalize.md`, `.aw/system/cutover/metastore-docs.cutover.patch`, `tests/test_review_decisions.py`, `tests/test_cli_show.py`, `tests/test_read_verb_zero_match_refusal.py`, `tests/test_reviews_record_walkthrough_new.py`, `tests/test_command_surface_declarations.py`, `tests/test_usage_refusal_agent_record.py`, `tests/conformance_matrix.py`, spec `12com-duv52`, backlog `73zeb-gar31`, approved spec `45xew-rij49`, executed metastore plan `76wad-sax64`, prerequisite plans `34pis-dup46`, `13nor-yaz62`, and `45qob-cuk24`, and Set `cliverbs` siblings `17vin-nan46` and `28fod-toq58`. It found one `BLOCKER` (`PR-001`), four `HIGH` (`PR-002..PR-005`), two `MEDIUM` (`PR-006`, `PR-007`), and one `LOW` (`PR-008`) findings. Six findings (`PR-003..PR-008`) were fixed in place. Two findings (`PR-001` and `PR-002`) require human maintainer decisions, remain `OPEN`, are escalated into `15vom-fum68` as `- Blocking: yes` open questions (`OQ-01` and `OQ-02`), and are emitted in the lane outcome JSON with `gates_verdict: true`. No production code or test code was modified.

### Step T

1. Yes; the plan alters the public `aw show` CLI surface (adding seven reserved views/subcommands and view flags), moves `aw reviews decisions` to `aw show decisions`, and proposes removing top-level `aw reviews` for 2.0.0.
2. No; it does not touch private-data redaction, git commits, worktree isolation, merges to main, or the host sandbox.
3. Yes; it spans seven read-only view surfaces, command-surface declarations, conformance matrices, multiple test suites, docs, workflow files, and interacts with Set `cliverbs` (`17vin-nan46`, `28fod-toq58`), Set `selectors` (`13nor-yaz62`, `45qob-cuk24`), `34pis-dup46`, and Set `metastore` (`45xew-rij49`, `76wad-sax64`, `45mih-hop53`).
4. Yes; `- Scope-Paths:` originally listed 8 entries and omitted 10 affected files (now expanded to 18 entries covering all required production, declaration, test, and doc paths).
5. Yes; removing `aw reviews` outright deletes the shipped `aw reviews record` command (`76wad-sax64` / approved spec `45xew-rij49`) and breaks the pending metastore cutover (`45mih-hop53`), and registering `_runs_viewer_flags` alongside `selectors.add_selector_args` on one parser crashes `argparse` at startup.

AW-TIER: complex

### Step R1

- Checked: `agent_workflows/cli.py` (`_ViewerOrLeafSubParsersAction` lines 1098-1158, `_RunsArgumentParser` lines 1178-1188, `_COMMAND_HELP` lines 440-489, `p_ipd_board` lines 2450-2472, `_runs_viewer_flags` lines 3365-3450, `p_runs` lines 3580-3614, `p_reviews` / `p_reviews_decisions` / `p_reviews_record` lines 4545-4667, `p_show` lines 5227-5266, `p_graduation` lines 5274-5300, `p_record_history` lines 5502-5517, `_run_plans` lines 12961-13055, `_run_show` / `_run_show_meta` lines 14387-14564, `_run_record_history` lines 14830-14935, `_run_graduation` lines 14937-15025, `_dispatch` lines 21656-21662, 22096-22130, 22406-22408, 22544-22556), `agent_workflows/reviews.py` (`run_decisions` lines 262-418, `run_record` lines 421-798), `agent_workflows/check_engine.py` (lines 557, 10983), `agent_workflows/command_surface.py` (lines 221-231, 682-699, 1690-1698, 2803-2846), `docs/cli-output-contract.md` (line 437), `docs/artifact-lifecycles.md` (line 535), `.aw/records/reviews/README.md` (lines 98-100), `.aw/system/workflows/plan-review/steps/s5-questions.md` (line 47), `.aw/system/workflows/plan-review-long/03-resolve-and-finalize.md` (line 54), `.aw/system/cutover/metastore-docs.cutover.patch` (25+ `aw reviews record` citations), `tests/test_review_decisions.py`, `tests/test_cli_show.py`, `tests/test_read_verb_zero_match_refusal.py`, `tests/test_reviews_record_walkthrough_new.py`, `tests/test_command_surface_declarations.py`, `tests/test_usage_refusal_agent_record.py`, `tests/conformance_matrix.py`, git commit chronology (`f5a2c87e6` vs `feb476c6e`), and specs `12com-duv52` and `45xew-rij49`.
- Found:
  - `15vom-fum68`'s central factual premise ("`aw reviews` holds only one subcommand (`decisions`), 13 occurrences across 6 files") became false three hours after `15vom-fum68` was committed when `76wad-sax64` landed `aw reviews record` under approved spec `45xew-rij49` (`PR-001`).
  - Two distinct shipped history views exist (`_run_show_meta(..., want_history=True)` durable history vs `_run_record_history` gitignored local sidecar), and neither `15vom-fum68` nor `12com-duv52` specifies which `aw show history <id6>` delegates to (`PR-002`).
  - Single-positional `p_show` cannot parse multi-token views or isolate `_runs_viewer_flags` from `selectors.add_selector_args` (`PR-003`).
  - `15vom-fum68` attributed `aw show` normalized selectors to `45qob-cuk24` instead of `13nor-yaz62` E-03 (transitive via `45qob-cuk24`) and missed 10 affected files (`PR-005`, `PR-006`).

### Step R2

- Checked: E/V bijection (upgraded from 4/4 to 5/5 with `- Highest E allocated: 05`), dependency chain (`E-01 -> E-02 -> E-03 -> E-04 -> E-05`), `- Item-Dependencies: executed:45qob-cuk24, executed:34pis-dup46`, post-cutover qualified spec citations (`12com-duv52 R-09`, `12com-duv52 R-10`, `12com-duv52 R-11`, `12com-duv52 AC-05`), re-derivation of mutable grep counts (replaced hardcoded "all 13 references" bar), runtime-demonstration reachability (`V-01..V-05` name the exact symbols and test suites), durable carriers in `## Deferred / out of scope`, and full execution contract in `## Approval and execution gate`.
- Found: missing qualified post-cutover spec citations (`12com-duv52 R-*`/`AC-*`), hardcoded mutable count ("13 references across 6 files") used as a bar, missing core-tier validation commands and execution-contract clauses (`PR-006`, `PR-007`), and missing Scope-Paths that break Order 02's merge gate (`PR-005`). All fixed in place.

### Step R3

- Checked (full form, `complex` tier):
  - Read-only safety: `aw show stale-reviews` must keep `review_basis.stale_bases(repo_root, prune=False)` so inspecting stale reviews never deletes `.aw/state/review-basis/*.json` files (`E-02`).
  - Mutation isolation: preventing accidental deletion of `aw reviews record` (`PR-001`) preserves the metadata-log audit writer and avoids breaking post-cutover review attestation.
  - Trust-boundary input validation: invalid date/time selector expressions on any artifact-scoped `aw show` view must fail closed with exit 2 naming the offending token (`12com-duv52` R-03), and zero-match non-vocabulary selectors must preserve exit-2 refusal (`tests/test_read_verb_zero_match_refusal.py` and `tests/test_cli_show.py`).
  - No secrets, outbound calls, or privilege bypasses are introduced.

### Step R4

- Checked: correctness, architecture (`_ShowViewOrArtifactSubParsersAction` reusing `_ViewerOrLeafSubParsersAction`), anti-regression (`tests/test_cli_show.py`, `tests/test_reviews_record_walkthrough_new.py`, `tests/test_command_surface_declarations.py`, `tests/test_usage_refusal_agent_record.py`, `tests/test_read_verb_zero_match_refusal.py`), right-sizing/conceptual density per E-item, KISS, and `## Spec / documentation sync`.
- Found:
  - Missing parser architecture and `_runs_viewer_flags` vs `add_selector_args` `-s`/`-S`/`--status`/`--set` collision (`PR-003`).
  - Unwired normalized selector filtering on `show stale-reviews`, `show decisions`, and `show graduation` (`PR-004`).
  - Missing `command_surface.py`, `conformance_matrix.py`, `test_usage_refusal_agent_record.py`, `test_read_verb_zero_match_refusal.py`, `.aw/records/reviews/README.md`, workflow docs, and `CHANGELOG.md` (`PR-005`).
  - Coarse original `E-01` and `E-04` items bundled unrelated concerns (`PR-007`).
- Right-sizing check: Revised to 5 focused E-items across 3 task groups. Each E-item addresses one clear concern (router/dispatch, selector filtering + `reviews.py`, `aw reviews` retirement + surface/conformance parity, docs/workflows/changelog/spec sync, behavioral tests + validation).

### Step R5

- Checked through all eight reviewer personas (`.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`):
  - **QA/QC & Testing/regression:** Caught the 7 `["reviews", "decisions", ...]` calls in `tests/test_read_verb_zero_match_refusal.py`, `REQUIRED_LEAVES` count in `tests/test_usage_refusal_agent_record.py`, `RUNNABLE_ARGV` in `tests/conformance_matrix.py`, `test_command_surface_declarations.py` drift, and `tests/test_reviews_record_walkthrough_new.py` collision (`PR-001`, `PR-005`).
  - **UI/UX, Power user, Novice:** Caught the confusing divergence between `aw show history <id6>` and `aw show <id6> --history` (`PR-002`), ensured native per-view `--help` and strict wrong-view flag refusal via real subparsers (`PR-003`), and ensured `aw show artifact <reserved-name>` handles real filename/Set collisions cleanly (`E-01`, `E-05`).
  - **Architect & Software engineer:** Replaced ad-hoc positional branching with the repository's canonical `_ViewerOrLeafSubParsersAction` / `_RunsArgumentParser` architecture so `command_surface.discover_parser_leaves`, `completion.introspect_cli_tree`, and `_runs_viewer_flags` all compose without hacks (`PR-003`, `PR-004`).
  - **Stakeholder:** Protected approved spec `45xew-rij49` and the attended `metastore` cutover (`45mih-hop53`) from accidental breakage by escalating `PR-001` as a gating human decision (`OQ-01`).

### Step R6

- Checked: Whether `15vom-fum68` (already Order 02 of Set `cliverbs`) should be split further.
- Finding: No split recommended. Although `- Scope-Paths:` grew to 16 work paths (triggering advisory `IPD-Z603` over the 8-path guidance), the plan has only 5 focused E-items across 3 task groups delivering one atomic CLI transition (`aw show` views + `aw reviews decisions` retirement); splitting `cli.py` parser changes from their `command_surface.py` / `conformance_matrix.py` / test mirrors would break the core merge gate between child plans. Recorded in `## Scope check` and `## Approval and execution gate`.

### Step R7

- Checked: Set `cliverbs` orchestrator `17vin-nan46`, sibling `38xan-quv61` (Order 01), sibling `28fod-toq58` (Order 03), prerequisite Set `selectors` (`13nor-yaz62`, `45qob-cuk24`), prerequisite `34pis-dup46`, and Set `metastore` (`45xew-rij49`, `76wad-sax64`, `45mih-hop53`).
- Found:
  - `28fod-toq58` E-03 previously claimed `command_surface.py` cleanup for `reviews` and `show`, which would cause `15vom-fum68` (Order 02) to fail `tests/test_command_surface_declarations.py` at its own merge gate before Order 03 runs. Moved `command_surface.py` parity for `show` and `reviews` into `15vom-fum68` E-03 and documented the boundary in `## Deferred / out of scope` (`PR-005`).
  - `15vom-fum68` directly collided with executed metastore plan `76wad-sax64` and pending cutover `45mih-hop53` (`PR-001` -> `OQ-01`).
  - `15vom-fum68` depends on `executed:45qob-cuk24` (which transitively requires `executed:13nor-yaz62`) and `executed:34pis-dup46`; updated Step 0 and Scope to credit `13nor-yaz62` E-03 accurately for `aw show` and `aw ipd board` selector wiring (`PR-006`).

### Step S5

- Checked: Original `## Open questions` read "None". Two material human decisions emerged during review and cannot be resolved on reviewer authority (`Reversible: no` public CLI contract conflicts):
  - `OQ-01` (escalating `BLOCKER` `PR-001`, `- Blocking: yes`, `- Finding: PR-001`): whether to keep `aw reviews` solely for `aw reviews record` (`76wad-sax64` / approved spec `45xew-rij49`) while removing `aw reviews decisions`, relocate `aw reviews record`, or defer removal past cutover `45mih-hop53`.
  - `OQ-02` (escalating `HIGH` `PR-002`, `- Blocking: yes`, `- Finding: PR-002`): whether `aw show history <id6>` delegates to durable metadata history (`_run_show_meta(..., want_history=True)`) or the machine-local gitignored sidecar (`_run_record_history`).
- Both questions are left `open` and `- Blocking: yes` in `15vom-fum68`, carry explicit recommendations (`strong`), and are written to `.aw/state/lane-submissions/run-20261127T062613Z-2263911/02-15vom-fum68/attempt-1/outcomes/02-15vom-fum68.json` with `gates_verdict: true`.
- Three reversible architecture/scope decisions settled from repository evidence are recorded in `### Decisions` (`D-1..D-3`).

### Pass 2

- Trigger: `E-*`/`V-*` items expanded from 4 to 5 (`- Highest E allocated: 05`), `- Scope-Paths:` expanded from 8 to 18 entries, and `OQ-01`/`OQ-02` added.
- Re-checked the complete revised plan: front matter (`- Status: reviewed`, `- Readiness: no-go`, `- Review-Depth: complex`, `- Highest E allocated: 05`, `- Scope-Paths:` 18 entries), `## Workflow history`, `## Goal` and Mermaid flowchart (aligned with all 7 subparsers and fallback), `E-01..E-05`, Step 0, Findings, Proposed changes, Deferred (structured `- Carrier:` and `- Carrier-Declined:`), Scope check, Required tests, Spec sync, `OQ-01` and `OQ-02` (`- Blocking: yes`, `- Finding: PR-001`/`PR-002`), `V-01..V-05`, and full execution contract in the gate.
- Swept for superseded wording: removed stale "all 13 references across 6 files" bar, reconciled `Scope`, `E-02..E-05`, `V-02..V-05`, and `## Approval and execution gate` with `OQ-01` and `OQ-02`, and verified zero em or en dashes.
- Verified `5/5` E/V bijection, unchanged checkbox and execution states, and confirmed `aw ipd lint --phase review-finalize --agent` reports ONLY the expected `IPD-Q501` blocking-question findings on `OQ-01` and `OQ-02` (plus advisory `IPD-Z603` path-count guidance) and zero structural, carrier, or escalation errors.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | BLOCKER | IN-SCOPE | R1 / R7 / Cross-spec conflict (`aw reviews record` vs removing `aw reviews`) | agent_workflows/cli.py::p_reviews_record:4592-4666; agent_workflows/reviews.py::run_record:421-798; agent_workflows/command_surface.py:683; tests/test_reviews_record_walkthrough_new.py:121-328; tests/test_usage_refusal_agent_record.py:92-94; .aw/records/plans/executed/20261109-metastore-268-76wad-sax64-build-the-dormant-reviews-record-and-walkthrough-new-command.ipd.md (`feb476c6e`, 2026-11-23); .aw/records/specs/approved/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md; .aw/system/cutover/metastore-docs.cutover.patch | `15vom-fum68` E-02/V-02 instruct removing top-level `aw reviews` outright and asserting zero `aw reviews` matches across code, tests, and docs, resting on the 2026-11-22 premise (`73zeb-gar31` OQ-05) that `aw reviews` holds only `decisions`. Three hours after `15vom-fum68` was committed (`f5a2c87e6`), metastore plan `76wad-sax64` executed (`feb476c6e`) and shipped `aw reviews record` under approved spec `45xew-rij49`, referenced 25+ times in `metastore-docs.cutover.patch` for pending cutover `45mih-hop53`. Deleting `aw reviews` breaks approved spec `45xew-rij49` and the metastore cutover. | C:High; U:High; S:Low; F:High; Overall:High | OPEN | Escalated in `15vom-fum68` as `- Blocking: yes` `OQ-01` (`- Finding: PR-001`) and in lane outcome JSON (`q-aw-reviews-record-conflict`, `gates_verdict: true`). Recommended Option 1: keep `aw reviews` solely for `aw reviews record`, remove only `aw reviews decisions`, and amend `12com-duv52` R-11. Recommendation strength: strong. |
| PR-002 | HIGH | IN-SCOPE | R1 / R4 / Ambiguous backend for `aw show history <id6>` | agent_workflows/cli.py::_run_show_meta:14509-14563 (`aw show <id6> --history`, spec `45xew-rij49` 4.8); agent_workflows/cli.py::_run_record_history:14830-14935 and p_record_history:5502-5516 (`aw record-history <id6>` local gitignored sidecar); `15vom-fum68` E-01, Findings:81; `12com-duv52` R-09 | `15vom-fum68` specifies `aw show history <id6>` without naming whether it delegates to durable tracked metadata history (`_run_show_meta(..., want_history=True)`, already exposed as `aw show <id6> --history`) or the machine-local gitignored sidecar (`_run_record_history`). Choosing the sidecar would make `aw show history <id6>` and `aw show <id6> --history` return completely different data. | C:Low; U:High; S:Low; F:Medium; Overall:Medium-High | OPEN | Escalated in `15vom-fum68` as `- Blocking: yes` `OQ-02` (`- Finding: PR-002`) and in lane outcome JSON (`q-aw-show-history-source`, `gates_verdict: true`). Recommended Option 1: delegate `aw show history <id6>` to durable metadata history (`_run_show_meta(..., want_history=True)`). Recommendation strength: strong. |
| PR-003 | HIGH | IN-SCOPE | R1 / R4 / Single-positional `p_show` and `_runs_viewer_flags` flag collision | agent_workflows/cli.py::p_show:5227-5266; agent_workflows/cli.py::_runs_viewer_flags:3365-3450 (`-s`, `-S`, `--status`, `--set`); agent_workflows/cli.py::_ViewerOrLeafSubParsersAction:1098-1158; agent_workflows/cli.py::_RunsArgumentParser:1178-1188; `13nor-yaz62` E-03 (`add_selector_args(p_show)`); `34pis-dup46` E-03 (`--diff`) | `p_show` currently takes one positional (`action_ref`), so multi-token views (`show artifact <sel>`, `show graduation <id6>`, `show history <id6>`, `show decisions <sel>`, `show runs <target>`) fail at parse time; registering `_runs_viewer_flags` alongside `selectors.add_selector_args(p_show)` crashes `argparse` with `conflicting option string` (`-s`, `-S`, `--status`, `--set`); flat view flags also fail to reject wrong-view flags and hide view leaves from `command_surface.discover_parser_leaves`. | C:Medium; U:Low; S:Low; F:Medium; Overall:Medium | FIXED | Rewrote `E-01` and Mermaid diagram to adopt the repository's canonical `_ShowViewOrArtifactSubParsersAction` + `_ShowArgumentParser` hybrid subparser architecture with 7 real subparsers and a sibling fallback artifact parser, isolating `_runs_viewer_flags` on `show runs` and `--diff` on `show stale-reviews` (`D-1`). Recommendation strength: very strong. |
| PR-004 | HIGH | UNDER-SCOPE | R2 / R4 / Unwired normalized selectors on reserved `aw show` views (`12com-duv52` R-09) | `12com-duv52` R-09; `34pis-dup46` Decision D4; agent_workflows/reviews.py::run_decisions:262-312; agent_workflows/cli.py::_run_graduation:14937-15025; `13nor-yaz62` E-03 (`_run_plans` `include_types=False`) | After `34pis-dup46` and `13nor-yaz62`, only bare `aw show <ref>` and `aw ipd board` apply `selectors.filter_records`; `stale-reviews`, `decisions`, and `graduation` would parse and silently ignore normalized selector flags, and `show board` must use `include_types=False` while `show runs` is exempt per `12com-duv52` R-05. | C:Low; U:Medium; S:Low; F:Medium; Overall:Medium | FIXED | Added explicit per-view selector wiring in `E-01` and `E-02` (`filter_records` on `stale-reviews`, `decisions`, and `graduation`; `include_types=False` on `stale-reviews` and `board`; `ValueError` -> exit 2 per `12com-duv52` R-03; `CommandResult.command = "show decisions"` in `reviews.run_decisions`) (`D-2`). Recommendation strength: very strong. |
| PR-005 | HIGH | UNDER-SCOPE | R2 / R4 / R7 / Missing command-surface, conformance-matrix, refusal-test, workflow, and changelog files | agent_workflows/command_surface.py:221,1690; tests/test_command_surface_declarations.py:52-146; tests/conformance_matrix.py:183,185; tests/test_read_verb_zero_match_refusal.py:164,215-273,344-360; tests/test_usage_refusal_agent_record.py:92-94; agent_workflows/cli.py::_COMMAND_HELP:440-489; .aw/records/reviews/README.md:98-100; .aw/system/workflows/plan-review/steps/s5-questions.md:47; .aw/system/workflows/plan-review-long/03-resolve-and-finalize.md:54; CHANGELOG.md; `28fod-toq58` E-03 | `15vom-fum68` omitted 10 affected files and deferred `command_surface.py` updates to Order 03 (`28fod-toq58`), which would immediately fail Order 02's core pytest merge gate on `test_command_surface_declarations.py`, `test_read_verb_zero_match_refusal.py`, and `test_usage_refusal_agent_record.py` and leave stale `aw reviews decisions` guidance in docs/workflows and no 2.0.0 changelog entry. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added all missing files to `- Scope-Paths:`, added dedicated parity work in `E-03`, doc/workflow/changelog sync in `E-04`, and test updates in `E-05`, clarifying the boundary with `28fod-toq58` in `## Deferred / out of scope` (`D-3`). Recommendation strength: very strong. |
| PR-006 | MEDIUM | IN-SCOPE | R2 / R4 / Unqualified post-cutover spec citations, misattributed prerequisite, incomplete validation and execution gate | `15vom-fum68` front matter (`- From-Spec: 12com-duv52`), `Scope:6`, `Required tests:102-104`, `Approval and execution gate:143` | Post-cutover spec `12com-duv52` citations in `E-*`/`V-*` were missing `<spec-id6>` qualification (`SPEC-PLAN-TRACE`); Scope credited `aw show` selectors to `45qob-cuk24` instead of `13nor-yaz62` E-03; `Required tests` omitted bare `python3 -m pytest`, parity suites, `aw specs check`, and `--agent` on `aw sanitize`; the gate omitted resolved-OQ, scope-fence (`--scope-reason`/`--scope-ack`), honesty, and conditional `AW_EXECUTION_ROLE=worker` vs standalone `aw ipd finalize` clauses. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Qualified all `12com-duv52 R-*`/`AC-*` citations in `E-01..E-05` and `V-01..V-05`, credited `13nor-yaz62` accurately, expanded `Required tests / validation`, and added the full execution contract to `## Approval and execution gate`. Recommendation strength: very strong. |
| PR-007 | MEDIUM | IN-SCOPE | R2 / R4 / Hardcoded mutable reference count and coarse E-item granularity | `15vom-fum68` Concern:5, Scope:6, E-01:48, E-02:55, E-04:67, V-02:124 | Used a stale mutable count ("all 13 references across 6 files") as a bar instead of a re-derived property check; bundled parser + 7 views + selectors into one coarse E-01 and test migration + new tests + validation into one coarse E-04. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced hardcoded count bars with live grep property checks, split work into 5 focused E-items (`E-01..E-05`) with 1:1 `V-01..V-05`, and documented the `IPD-Z603` cohesion rationale. Recommendation strength: strong. |
| PR-008 | LOW | IN-SCOPE | P / Technical writing polish, `path::Symbol` citations, and Mermaid flowchart sync | `15vom-fum68` throughout; `.aw/system/workflows/technical-writing/technical-writing.md` | Missing `path::Symbol` citations in checklist items and Step 0; Mermaid flowchart did not reflect the 7 subparsers and sibling fallback parser; prose tightened for direct active voice and explicit error conditions with zero em/en dashes. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Normalized `path::Symbol` citations, synchronized the Mermaid flowchart with the hybrid subparser architecture, and tightened prose across the plan. Recommendation strength: strong. |

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Front matter (`Concern`, `Scope`, `Scope-Paths`, `Short-Description`, `Highest E allocated`) | 8 Scope-Paths, 4 E-items, claimed removing `aw reviews` across 13 refs and credited `45qob-cuk24` for `aw show` selectors | 18 Scope-Paths, 5 E-items, hybrid subparser architecture, `13nor-yaz62` attribution, `OQ-01` gate for `aw reviews record`, `- Status: reviewed`, `- Readiness: no-go`, `- Review-Depth: complex` | PR-001, PR-003, PR-005, PR-006, PR-007 |
| `## Goal` and Mermaid flowchart | Generic 5-branch flowchart without subparser/fallback distinction or `OQ-02` gate | Explicit `_ShowViewOrArtifactSubParsersAction` 7-subparser + sibling fallback flowchart aligned with `E-01` | PR-003, PR-008, technical writing standard requirement 12 |
| `E-01..E-05`, `V-01..V-05` | 4 coarse items without symbol anchors, selector wiring, command-surface parity, or qualified `12com-duv52` citations | Common rules plus 5 focused, symbol-cited E-items and 1:1 V-items with qualified `12com-duv52 R-09..R-11`/`AC-05` citations and re-derived checks | PR-003..PR-008 |
| `## Project conventions discovered (Step 0)`, `## Findings`, `## Proposed changes`, `## Deferred / out of scope`, `## Scope check` | 4 bullets claiming single-subcommand `aw reviews` (13 refs in 6 files) | Documented `76wad-sax64` chronology, two history engines, `_ViewerOrLeafSubParsersAction`, `_runs_viewer_flags` collision, parity tests, `28fod-toq58` boundary, and `IPD-Z603` rationale | PR-001..PR-007 |
| `## Open questions` | "None" | Added `- Blocking: yes` `OQ-01` (`- Finding: PR-001`) and `OQ-02` (`- Finding: PR-002`) with context, options, and `strong` recommendations | PR-001, PR-002 |
| `## Required tests / validation`, `## Spec / documentation sync`, `## Approval and execution gate` | 3 narrow commands, 2 docs, one-line gate | Full targeted + bare core pytest, mypy, `aw specs check`, `aw attention --check`, `aw sanitize --agent`; all docs/workflows/changelog/spec; full execution contract | PR-005, PR-006 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| I-01 | `E-03`, `OQ-01` | Whether top-level `aw reviews` remains for shipped `aw reviews record` (`76wad-sax64` / approved spec `45xew-rij49`) or `aw reviews record` is relocated | Maintainer decision between retaining `aw reviews` for `record` only vs relocating `record` and amending `45xew-rij49` + `metastore-docs.cutover.patch` vs deferring removal | Keep `aw reviews` solely for `aw reviews record`, remove only `aw reviews decisions`, and amend `12com-duv52` R-11 | strong |
| I-02 | `E-01`, `OQ-02` | Whether `aw show history <id6>` displays durable metadata history (`_run_show_meta(..., want_history=True)`) or the machine-local sidecar (`_run_record_history`) | Maintainer confirmation of the intended backend for `aw show history <id6>` | Route `aw show history <id6>` to durable metadata history (`_run_show_meta(..., want_history=True)`), matching `aw show <id6> --history` | strong |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `p_show` parse seven named read-only views plus bare artifact selectors without colliding `_runs_viewer_flags` with `selectors.add_selector_args`? | Use a hybrid subparser router (`_ShowViewOrArtifactSubParsersAction` + `_ShowArgumentParser`) modeled on `_ViewerOrLeafSubParsersAction` / `_RunsArgumentParser`, with real subparsers per view (isolating `_runs_viewer_flags` on `show runs` and `--diff` on `show stale-reviews`) and a sibling fallback artifact parser. | Flat flags on `p_show` with manual `argv` inspection in `_run_show` (rejected: crashes `argparse` on `-s`/`-S`/`--status`/`--set` collision, hides leaves from `command_surface.discover_parser_leaves`, and provides no per-view `--help`). | `agent_workflows/cli.py:1098-1188`, `3365-3450`, `5227-5266`; `agent_workflows/command_surface.py:2803-2846`; `13nor-yaz62` E-03. | yes |
| D-2 | How should normalized selector flags apply to `show stale-reviews`, `show decisions`, `show graduation`, `show board`, and `show runs`? | Apply `selectors.filter_records` on `stale-reviews` (`include_types=False`), `decisions` (by subject artifact), `graduation` (on cluster artifacts), and `board` (`include_types=False` via `_run_plans`), while exempting `runs` (`_runs_viewer_flags` only, per `12com-duv52` R-05). | Leave selector flags unwired on `stale-reviews`/`decisions`/`graduation` (rejected: violates `12com-duv52` R-09 and silently ignores user flags). | `12com-duv52` R-05, R-09; `34pis-dup46` Decision D4; `13nor-yaz62` E-03; `agent_workflows/reviews.py:262-312`. | yes |
| D-3 | Should `15vom-fum68` (Order 02) update `command_surface.py`, `conformance_matrix.py`, and `test_usage_refusal_agent_record.py` itself, or leave them to Order 03 (`28fod-toq58`)? | Own `show` and `reviews` parity in `15vom-fum68` E-03 so Order 02's core pytest merge gate passes independently; leave only completion updates and verb-first declarations in `28fod-toq58` E-03. | Defer `command_surface.py` cleanup to `28fod-toq58` (rejected: breaks `tests/test_command_surface_declarations.py` and `tests/test_usage_refusal_agent_record.py` when Order 02 runs). | `tests/test_command_surface_declarations.py:52-146`; `tests/test_usage_refusal_agent_record.py:92-94`; `28fod-toq58` E-03. | yes |

## Round 2

This round ran in the same review-sweep lane worktree (`review-sweep-run-20261127T062613Z-2263911`, attempt 2) after the maintainer answered both blocking questions (`OQ-01` and `OQ-02`) over the terminal channel on 2026-11-27:
- `OQ-01`: Option 1 - keep top-level `aw reviews` solely for `aw reviews record` until after the `metastore` cutover (`45mih-hop53`) lands, remove only `aw reviews decisions`, rename the new `aw show` view from `aw show decisions` to `aw show review-decisions` (matching `aw show stale-reviews`), and track relocating `aw reviews record` and removing `aw reviews` before 2.0.0 in follow-up backlog item `28jiz-mif11` (gated on `45mih-hop53`, blocking release `60zop-sep21`).
- `OQ-02`: Option 1 - route `aw show history <id6>` to the durable git-tracked workflow and metadata history renderer matching `aw show <id6> --history` (`agent_workflows/cli.py::_run_show_meta`), while leaving `aw record-history <id6>` intact for the machine-local gitignored sidecar.

Draft spec `12com-duv52` (R-09, R-11, AC-05), sibling `28fod-toq58` (Order 03), and orchestrator `17vin-nan46` (Order 00) were already updated on `main` (commit `4a626eb41`), and follow-up backlog `28jiz-mif11` already exists in `.aw/records/backlog/blocked/20261127-renamerevie-01-28jiz-mif11-rename-reviews-record-and-retire-aw-reviews.backlog.md`. Per maintainer instruction, this round updates only `15vom-fum68` and its review record in this lane, sweeps every superseded `aw show decisions` and `OQ-01`/`OQ-02` gate reference across `15vom-fum68`, and clears `PR-001` and `PR-002`.

### Step T

1. Yes; unchanged from Round 1 (public CLI surface changes on `aw show` and removal of `aw reviews decisions`, keeping `aw reviews record` intact).
2. No; unchanged from Round 1.
3. Yes; 5 E-items across 3 task groups and 16 work Scope-Paths (spec `12com-duv52` removed from `- Scope-Paths:` because `4a626eb41` already synced it).
4. Yes; `- Scope-Paths:` lists all 16 work paths plus the plan file.
5. Yes; unchanged from Round 1 (preserving `aw reviews record` and `aw show` compatibility).

AW-TIER: complex

### Step R1

- Checked: updated spec `12com-duv52` (`R-09`, `R-11`, `AC-05`), updated sibling `28fod-toq58` (`E-03`), and follow-up backlog `28jiz-mif11` (`.aw/records/backlog/blocked/20261127-renamerevie-01-28jiz-mif11-rename-reviews-record-and-retire-aw-reviews.backlog.md`) in this worktree. Confirmed exact alignment on `aw show review-decisions`, `aw reviews record` preservation, `aw show history <id6>` matching `aw show <id6> --history` (`_run_show_meta`), and `- Carrier: 28jiz-mif11`.

### Step R2

- Checked: `5/5` E/V bijection, `- Scope-Paths:` (dropped `12com-duv52` since `4a626eb41` already updated it), `OQ-01` and `OQ-02` marked `Status: resolved` preserving `- Blocking: yes`, `- Owner: maintainer`, and `- Finding: PR-001`/`PR-002`, `- Carrier: 28jiz-mif11` resolving cleanly, and `aw ipd lint --phase review-finalize --agent` returning clean (exit 0, 0 errors; advisory `IPD-Z603` only).

### Step R3

- Checked: preserving `aw reviews record` protects the schema-2 review-round audit writer (`76wad-sax64` / approved spec `45xew-rij49`) and pending cutover `45mih-hop53`.

### Step R4

- Checked: `show history <id6>` also accepts `--format text|json` (default `None`) so `aw show history <id6> [--format json]` matches `aw show <id6> --history [--format json]` cleanly through `_run_show_meta`.

### Step R7

- Checked: cross-plan alignment with `12com-duv52` (R-09, R-11, AC-05), `28fod-toq58` (E-03), `17vin-nan46`, and `28jiz-mif11` (commit `4a626eb41`). Zero remaining drift across Set `cliverbs` or Set `metastore`.

### Step S5

- Checked: both `OQ-01` (`- Finding: PR-001`) and `OQ-02` (`- Finding: PR-002`) are now `Status: resolved` by the maintainer (2026-11-27, terminal channel). Both gating findings (`PR-001`, `PR-002`) are marked `FIXED` in this round's `### Findings` table. No open question remains; attempt-2 outcome JSON records `{"questions": []}`.

### Pass 2

- Re-checked the complete revised `15vom-fum68` end to end and swept for every superseded `show decisions` / `aw show decisions` / `OQ-01` / `OQ-02` gating reference: zero stale `show decisions` tokens remain anywhere in `15vom-fum68` (only historical references to `aw reviews decisions` where naming the retired command).
- Verified `5/5` E/V bijection, zero em or en dashes, `- Readiness: go-pending-approval`, and `aw ipd lint --phase review-finalize --agent` passing with exit 0 (advisory `IPD-Z603` only).
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | BLOCKER | IN-SCOPE | R1 / R7 / Cross-spec conflict (`aw reviews record` vs removing `aw reviews`) | Maintainer resolution of `OQ-01` (2026-11-27, terminal channel); `12com-duv52` R-09/R-11/AC-05 (commit `4a626eb41`); `.aw/records/backlog/blocked/20261127-renamerevie-01-28jiz-mif11-rename-reviews-record-and-retire-aw-reviews.backlog.md` | Removing top-level `aw reviews` outright conflicted with shipped `aw reviews record` (`76wad-sax64` / approved spec `45xew-rij49`) and pending cutover `45mih-hop53`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Applied maintainer's `OQ-01` resolution (Option 1): `E-01..E-05` and `V-01..V-05` now retire only `aw reviews decisions`, keep top-level `aw reviews` solely for `aw reviews record`, rename the `aw show` view to `aw show review-decisions`, record `- Carrier: 28jiz-mif11` in `## Deferred / out of scope`, drop `12com-duv52` from `- Scope-Paths:` (already synced in `4a626eb41`), and mark `OQ-01` `resolved` (`D-4`). Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R1 / R4 / Ambiguous backend for `aw show history <id6>` | Maintainer resolution of `OQ-02` (2026-11-27, terminal channel); `12com-duv52` R-09/AC-05 (commit `4a626eb41`); `agent_workflows/cli.py::_run_show_meta:14509-14563` | `aw show history <id6>` did not specify durable tracked metadata history (`_run_show_meta`) vs the machine-local gitignored sidecar (`_run_record_history`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Applied maintainer's `OQ-02` resolution (Option 1): `E-01`, `E-04`, `E-05`, `V-01`, and the Mermaid flowchart route `aw show history <id6>` (with optional `--format` `text` or `json`) to `_run_show_meta(..., want_history=True)` matching `aw show <id6> --history`, leaving `aw record-history <id6>` intact for the local sidecar, and mark `OQ-02` `resolved` (`D-5`). Recommendation strength: very strong. |

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Front matter (`Concern`, `Scope`, `Scope-Paths`, `Readiness`, `Short-Description`), `## Workflow history` | `aw show decisions`, `OQ-01` gate, `12com-duv52` in Scope-Paths, `- Readiness: no-go` | `aw show review-decisions`, `aw reviews record` preserved until `28jiz-mif11`, `aw show history` routed to `_run_show_meta`, `12com-duv52` removed from Scope-Paths (16 work paths, synced in `4a626eb41`), `- Readiness: go-pending-approval`, Round 2 `/plan-review` history line | PR-001, PR-002 |
| `## Goal`, Mermaid flowchart, `E-01..E-05`, `V-01..V-05` | `decisions` view name and conditional `OQ-01`/`OQ-02` branches | Unconditional `review-decisions` subparser/cmd/hints, `show history <id6>` wired to `_run_show_meta` (with `--format`), `aw reviews record` preserved, and unconditional test assertions | PR-001, PR-002 |
| `## Project conventions`, `## Findings`, `## Proposed changes`, `## Deferred / out of scope`, `## Spec / documentation sync`, `## Open questions`, `## Approval and execution gate` | `OQ-01`/`OQ-02` `open` and blocking execution | `OQ-01` and `OQ-02` marked `resolved` with exact maintainer answers, `- Carrier: 28jiz-mif11` added in `## Deferred / out of scope`, `4a626eb41` sync noted, gate cleared of open questions | PR-001, PR-002 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-4 | How should `15vom-fum68` handle `aw reviews` and name the read-only review-decisions view? | Keep `aw reviews` solely for `aw reviews record` until after `45mih-hop53` (tracking full removal in `28jiz-mif11`), remove only `aw reviews decisions`, and name the new view `aw show review-decisions` (maintainer decision on `OQ-01`). | Remove top-level `aw reviews` now or keep `aw show decisions` (rejected by the maintainer on 2026-11-27). | Maintainer answer to `OQ-01` (2026-11-27, terminal channel); `12com-duv52` R-09/R-11/AC-05 (commit `4a626eb41`); backlog `28jiz-mif11`. | yes |
| D-5 | Which history source should `aw show history <id6>` display? | Route `aw show history <id6>` to durable git-tracked workflow and metadata history (`_run_show_meta(..., want_history=True)`, with optional `--format` `text` or `json`), leaving `aw record-history <id6>` intact for the local sidecar (maintainer decision on `OQ-02`). | Route `aw show history` to `_run_record_history` or add `--sidecar` (rejected by the maintainer on 2026-11-27). | Maintainer answer to `OQ-02` (2026-11-27, terminal channel); `12com-duv52` R-09/AC-05 (commit `4a626eb41`). | yes |


## Round 3

This re-review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261204T173856Z-3292167`) after `15vom-fum68` was demoted from `approved` to `to-review` (`stale-review` following the `m0001` metadata-v2 cutover commit `5079765c0`). The target plan `.aw/records/plans/pending/20261122-cliverbs-02-15vom-fum68-unify-read-only-views-under-aw-show-and-remove-aw-reviews-fo.ipd.md` was committed and clean, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (`exit: 0`, `error: 0`, `warning: 0`, advisory `IPD-Z603`). The review inspected `.aw/records/meta/15vom-fum68.jsonl`, spec `12com-duv52`, Set `cliverbs` orchestrator `17vin-nan46` and sibling `28fod-toq58`, prerequisites `34pis-dup46` and `13nor-yaz62`, backlog `28jiz-mif11`, metadata logs for `45mih-hop53`/`45xew-rij49`/`76wad-sax64`/`90pak-fox29`/`45qob-cuk24`/`97dup-pot89`/`38xan-quv61`, `agent_workflows/cli.py`, `agent_workflows/reviews.py`, `agent_workflows/check_engine.py`, `agent_workflows/command_surface.py`, `tests/conformance_matrix.py`, `tests/test_command_surface_declarations.py`, `tests/test_agent_surface_conformance.py`, `tests/test_usage_refusal_agent_record.py`, `tests/test_cli_show.py`, `tests/test_review_decisions.py`, `tests/test_read_verb_zero_match_refusal.py`, `tests/test_group_verb_policy.py`, `docs/cli-output-contract.md`, `docs/artifact-lifecycles.md`, `.aw/records/reviews/README.md`, `.aw/system/workflows/plan-review/steps/s5-questions.md`, `.aw/system/workflows/plan-review-long/03-resolve-and-finalize.md`, and `CHANGELOG.md`.

### Step T

1. Yes; the plan changes the public `aw show` CLI contract (adding seven reserved subcommand views and bare fallback routing) and retires `aw reviews decisions`.
2. No; the plan does not alter private-data guards, commit helpers, worktree isolation, merge locks, or sandbox profiles.
3. Large; 5 E-items across 3 task groups touching 16 work `scope_paths` (CLI parser, reviews module, check engine, command surface, conformance matrix, docs, workflows, changelog, and test suites) in Set `cliverbs`.
4. Yes; `scope_paths` in `.aw/records/meta/15vom-fum68.jsonl` declares every modified path.
5. Yes; breaking `p_show` option parsing, `COMMAND_INVENTORY` leaf parity, or `aw reviews record` would break core CLI lookup, conformance gates, and post-cutover review recording.

AW-TIER: complex

### Step R1

- Checked: all cited files, symbols, and linked artifacts against the post-`5079765c0` tree.
- Found non-existent symbol `agent_workflows/cli.py::_COMMAND_HELP` in `E-03 (1)` and `Project conventions`; the real help-description mapping is `agent_workflows/cli.py::_DESCRIPTIONS` (`"reviews"` at line 441, `"reviews decisions"` at line 486, `"show"` at line 596) (`PR-009`).
- Found `agent_workflows/cli.py::p_graduation` registers `--kind` with `dest="source_kind"` (line 5334), which `_run_graduation` reads (line 15095), and `GraduationCluster` carries both `artifacts` and `forward_artifacts` (`PR-011`, `PR-013`).
- Found `agent_workflows/command_surface.py::discover_parser_leaves` skips parent parsers with `_SubParsersAction`, `COMMAND_INVENTORY` omits the bare `runs` family root (putting its contract on `runs list`, lines 1141-1151), `tests/test_cli_show.py:255` calls `command_surface.get_declaration("show")`, and `tests/conformance_matrix.py:185` carries `"show": ["35fub-nar59"]` (`PR-010`).
- Found `45mih-hop53` is now `executed`, `45xew-rij49` is `implemented`, and `.aw/system/cutover/metastore-docs.cutover.patch` was removed on cutover; verified zero remaining `aw reviews decisions` hits outside the files in `scope_paths` (`PR-014`).

### Step R2

- Checked: `5/5` E/V bijection, `item_dependencies: [executed:34pis-dup46, executed:45qob-cuk24]`, `from_spec=12com-duv52` qualified `R-*`/`AC-*` citations in every E/V item, `scope_paths` coverage, `tests/test_usage_refusal_agent_record.py` `REQUIRED_LEAVES` net `+2` delta (`-1` bare `show`, `+3` `show graduation`/`show history`/`show artifact`) (`PR-012`), and execution gate contract.

### Step R3

- Checked: read-only inspection views (`prune=False` on `review_basis.stale_bases`) mutate nothing, invalid selector expressions fail closed with exit 2, and `aw reviews record` stays intact so the metadata-log review attestation path is preserved.

### Step R4

- Checked: hybrid `_ShowViewOrArtifactSubParsersAction` mechanics against `_ViewerOrLeafSubParsersAction` and `_RunsArgumentParser` (`cli.py:1099-1190`, `3585-3640`). Caught option-before-positional breakage if bare flags are omitted from `p_show`, silent empty-argv fallthrough when `_SubParsersAction` is optional, incompatible parent-flag rejection on `show runs` and `show stale-reviews --history`, missing `dest="source_kind"` on `show graduation --kind`, and `show graduation` filtering both reverse and forward cluster artifacts (`PR-011`, `PR-013`).
- Checked `## Spec / documentation sync`: `12com-duv52`, `17vin-nan46`, and `28fod-toq58` already match commit `4a626eb41`, and all user docs/workflows/changelog paths are in `E-04` and `scope_paths`.

### Step R5

- Checked through all eight personas (`.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`): QA/QC (`dest="source_kind"`, bare `aw show` refusal, incompatible flag rejection), Testing/regression (`test_cli_show.py:255`, `REQUIRED_LEAVES` `+2` delta, `test_agent_surface_conformance.py`), UI/UX (option-before-positional support for `aw show --history <id6>` and `aw show -s approved <setid>`), Architect (`runs`/`runs list` parity in `COMMAND_INVENTORY`), Software engineer (`_DESCRIPTIONS` vs `_COMMAND_HELP`, reverse+forward graduation filtering), Power user & Novice (`aw show artifact <reserved-name>` escape hatch and per-view `--help`), and Stakeholder (preserving settled `OQ-01`/`OQ-02` decisions and `aw reviews record` until `28jiz-mif11`).

### Step R6

- Checked: 5 E-items across 3 task groups and 16 work `scope_paths` (advisory `IPD-Z603`). Every extra path is a mandatory command-surface declaration, conformance entry, test mirror, or doc reference needed for an atomic green CLI transition; splitting across child plans would break `test_command_surface_declarations.py` and `test_read_verb_zero_match_refusal.py` mid-Set. No split recommended.

### Step R7

- Checked: Set `cliverbs` alignment across orchestrator `17vin-nan46` (Order 00), sibling `38xan-quv61` (Order 01, `reviewed`), sibling `28fod-toq58` (Order 03, `to-review`), spec `12com-duv52` (`to-review`), backlog `28jiz-mif11`, and prerequisites `34pis-dup46` and `45qob-cuk24`/`13nor-yaz62`/`97dup-pot89` (all `reviewed`). All seven `aw show` views, `reviews decisions` retirement, `reviews record` preservation, and dependency edges match across the Set.

### Step S5

- Checked: `OQ-01` and `OQ-02` remain resolved by the maintainer (2026-11-27); keeping `OQ-01` settled (retaining `28jiz-mif11` as the separate carrier for relocating `aw reviews record` now that `45mih-hop53` has executed) avoids bloating `15vom-fum68` and stays aligned with `12com-duv52`, `17vin-nan46`, and `28fod-toq58` (`D-6`). Zero open or blocking questions remain; outcome JSON records `{"questions": []}`.

### Pass 2

- Re-read the complete revised `15vom-fum68`, verified zero stale tokens (`_COMMAND_HELP`, `metastore-docs.cutover.patch`, legacy body bullets, stale `"Unresolved;"` prefix, em/en dashes), added a component `erDiagram` under `## Proposed changes` (`technical-writing.md` requirement 12(a)), and replaced bare `path:line` hints with `path::Symbol` anchors (`IPD-C801`).
- Re-ran `aw ipd lint --phase review-finalize --agent` after the anchor cleanup: `clean` (`exit: 0`, `error: 0`, `warning: 0`, advisory `IPD-Z603` only).
- `AW-REVIEW: DONE`

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `Scope`, `E-01 (1)`, `E-05 (2)` | Single dense multi-clause paragraphs | Structured IN/OUT lists and bulleted sub-items | Technical writing standard requirements 2 and 9. |
| `Proposed changes` | Flowchart only | Added component `erDiagram` matching normative entities | Technical writing standard requirement 12(a) and 12(e). |
| `Concern`, `Goal`, `E-03`, `Project conventions`, `Deferred`, `Scope check`, `OQ-01`, `OQ-02`, `Approval and execution gate` | Called `45mih-hop53` pending, cited deleted cutover patch, used legacy `- Scope-Paths:` / `- Status:` bullets, kept stale `"Unresolved;"` prefix on resolved OQs | Reconciled with post-`45mih-hop53` metadata-v2 state and `.aw/records/meta/15vom-fum68.jsonl` | `PR-014` and technical writing standard requirement 11. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | - | None remaining after revisions | - | - | - |

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-009 | HIGH | IN-SCOPE | R1 / R2 Non-existent symbol `_COMMAND_HELP` | `agent_workflows/cli.py:225` (`_DESCRIPTIONS`), `agent_workflows/cli.py:441` (`"reviews"`), `agent_workflows/cli.py:486` (`"reviews decisions"`); zero `_COMMAND_HELP` hits | `E-03 (1)` and `Project conventions` instructed editing `cli.py::_COMMAND_HELP`, which does not exist; the real dict is `cli.py::_DESCRIPTIONS`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `_COMMAND_HELP` with `_DESCRIPTIONS` in `E-03 (1)` and `Project conventions`, specifying updates to `"reviews"` and `"show"` and removal of `"reviews decisions"`. (Recommendation strength: very strong.) |
| PR-010 | HIGH | IN-SCOPE | R1 / R2 / R4 Hybrid `show` `COMMAND_INVENTORY` and `test_cli_show.py` parity | `agent_workflows/command_surface.py:1141-1151` (`runs`/`runs list`), `agent_workflows/command_surface.py:221` (`"show"`), `agent_workflows/command_surface.py:2827-2869` (`discover_parser_leaves`), `tests/conformance_matrix.py:185`, `tests/test_cli_show.py:255` | Converting `p_show` to a parent with `_SubParsersAction` drops bare `"show"` from `discover_parser_leaves`; `E-03 (2)` did not state to remove bare `"show"`, declare `"show runs"` as `summary`/`(0, 1, 2)`, move `RUNNABLE_ARGV["show"]` to `"show artifact"`, or update `tests/test_cli_show.py:255`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03 (2)-(3)`, `E-05 (1)`, `Project conventions`, `Required tests`, and `V-03` to match `runs`/`runs list` parity (`show artifact` carries bare `show`'s declaration, `show runs` mirrors `runs list`, `test_cli_show.py` checks `get_declaration("show artifact")`, and `test_agent_surface_conformance.py` is explicitly run). (Recommendation strength: very strong.) |
| PR-011 | HIGH | IN-SCOPE | R4 Argparse traps (`source_kind`, pre-positional flags, bare `aw show` refusal) | `agent_workflows/cli.py:5334` (`dest="source_kind"`), `agent_workflows/cli.py:15095`, `agent_workflows/cli.py:3615-3635` (`p_runs`), `agent_workflows/cli.py:1139-1159` | `E-01` omitted `dest="source_kind"` on `show graduation --kind` (causing silent no-op), omitted bare-mode flags on `p_show` itself (breaking `aw show --history <id6>` and `aw show -s approved <setid>`), and omitted explicit empty-argv refusal and parent-flag rejection on incompatible leaves (`show runs`, `show stale-reviews --history`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01 (1)-(2), (5)`, `E-05 (2)`, `V-01`, and the flowchart to require `dest="source_kind"`, parent-plus-sibling bare flags on `p_show`, explicit bare `aw show` exit-2 refusal with `aw.agent/v1` cannot-run output, and exit-2 rejection of incompatible parent flags on `runs` and `stale-reviews`. (Recommendation strength: very strong.) |
| PR-012 | MEDIUM | IN-SCOPE | R2 / R4 `REQUIRED_LEAVES` net delta and lost bare-`show` sweep | `tests/test_usage_refusal_agent_record.py:40-95` (`_discover_required_arg_leaves`, `len(REQUIRED_LEAVES) == 72`) | Turning `p_show` into a subparser parent drops `"show"` (`-1`) and adds `"show graduation"`, `"show history"`, and `"show artifact"` (`+3`) for a net `+2` delta, and removes automatic bare `aw show --agent`/`--json` coverage from `test_required_arg_leaf_modes`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Documented the exact net `+2` delta in `E-03 (4)` and `Project conventions`, and added explicit bare `aw show` / `--agent` / `--json` exit-2 tests to `E-05 (2)` and `V-01`. (Recommendation strength: strong.) |
| PR-013 | MEDIUM | IN-SCOPE | R1 / R4 `show graduation` reverse + forward filtering | `agent_workflows/cli.py:15100-15155` (`_run_graduation`), `agent_workflows/check_engine.py:6967-6985`, `7212-7227` (`GraduationCluster`) | `E-01 (4)` did not specify filtering both `cluster.artifacts` and `cluster.forward_artifacts` via `selectors.selector_records` and recomputing reported `setids`, `artifact_count`, `forward_count`, and `terminal_count`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified filtering both reverse and forward cluster artifact lists through `selectors.filter_records(selectors.selector_records(...))` and recomputing derived counts in `E-01 (4)` and `E-05 (2)(c)`. (Recommendation strength: strong.) |
| PR-014 | LOW | IN-SCOPE | R1 / R7 / Check P Post-cutover tense, legacy bullet labels, and dense prose | `.aw/records/meta/45mih-hop53.jsonl` (`executed`), `.aw/records/meta/45xew-rij49.jsonl` (`implemented`), `.aw/records/meta/15vom-fum68.jsonl`, `.aw/system/cutover/` absent | Plan still described `45mih-hop53` as pending, cited removed `metastore-docs.cutover.patch`, used legacy `- Scope-Paths:`/`- Status:` labels, kept `"Unresolved;"` prefixes on resolved OQs, and packed `Scope` into one paragraph. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated cutover tense, metadata-v2 field references, OQ rationales, `Scope` formatting, and added a component `erDiagram`. (Recommendation strength: strong.) |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-6 | Now that `45mih-hop53` has executed, should `15vom-fum68` still preserve `aw reviews record` and leave full `aw reviews` removal to `28jiz-mif11`? | Yes: preserve the maintainer's 2026-11-27 `OQ-01` decision and keep `28jiz-mif11` as the separate carrier for relocating `aw reviews record` and retiring `aw reviews`. | Reopen `OQ-01` and fold `28jiz-mif11` into `15vom-fum68` (rejected: `15vom-fum68` already spans 16 `scope_paths`, `28jiz-mif11` has its own naming choice and 25+ workflow/spec touchpoints, and `12com-duv52`/`17vin-nan46`/`28fod-toq58` all pin this boundary). | Maintainer `OQ-01` ruling (2026-11-27); `12com-duv52` R-11; `17vin-nan46`; `28fod-toq58`; backlog `28jiz-mif11`. | yes |
| D-7 | Should bare `"show"` stay in `COMMAND_INVENTORY` once `p_show` becomes a hybrid subparser parent? | Remove bare `"show"` from `COMMAND_INVENTORY`, move its contract to leaf `"show artifact"`, declare `"show runs"` mirroring `"runs list"`, and update `tests/test_cli_show.py` and `tests/conformance_matrix.py`. | Keep bare `"show"` in `COMMAND_INVENTORY` (rejected: violates the explicit `runs`/`runs list` family-root rule at `agent_workflows/command_surface.py:1141-1151` where `discover_parser_leaves` skips parent parsers). | `agent_workflows/command_surface.py:1141-1151`, `2827-2869`; `tests/test_cli_show.py:255`; `tests/conformance_matrix.py:185`. | yes |
