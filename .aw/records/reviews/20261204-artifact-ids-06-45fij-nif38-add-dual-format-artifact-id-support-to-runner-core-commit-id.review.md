---
subject: 45fij-nif38
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/45fij-nif38.jsonl; use `aw show 45fij-nif38`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 45fij-nif38

## Subject-Path

.aw/records/plans/pending/20261204-artifact-ids-06-45fij-nif38-add-dual-format-artifact-id-support-to-runner-core-commit-id.ipd.md

## Round 1

This review ran non-interactively in the isolated review-sweep lane worktree `review-sweep-run-20261204T153858Z-3039698`. The plan was tracked and unchanged, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings). The review read the plan, its metadata log `.aw/records/meta/45fij-nif38.jsonl`, governing spec `76yeh-wib20` (`.aw/records/specs/to-review/20261127-humanidset-01-76yeh-wib20-human-scannable-artifact-ids-and-mnemonic-setids.spec.md`, R1, R4.1-R4.4, R5.1-R5.3, AC-1..AC-3), the prerequisite plans `93day-tot39` (Order 01) and `64hiw-mat56` (Order 05), the sibling plans `53vox-xax13`, `81qep-vug20`, `47yek-wer64`, `66bit-yoh27`, `30zam-viv94`, and `46guc-fag89`, and the code in `agent_workflows/runner_shared.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/completion.py`, `agent_workflows/artifact_core.py`, `agent_workflows/artifact_naming.py`, `agent_workflows/oc_runipd.py`, `agent_workflows/agy_runipd.py`, and `agent_workflows/work_cmd.py`.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Findings` table | Evidence column cited bare line numbers (`17240`/`17415`, `18711`/`18720`, `21416`, `40633`, `60529`) and one row merged unrelated defects | One row per defect with `path::Symbol:line` citations | Citation form (spec Section 11.1); PR-003 |
| `E-01`, `## Project conventions discovered`, `V-01`, `E-03` | Named a nonexistent symbol `_extract_carrier_ids` and listed `announce_run_order` as an edit site | `_extract_carrier_id6s`; `run_order_rationale` named as the site, `announce_run_order` as its caller | Accuracy; PR-003 |
| `## Goal`, `E-02`, `V-02` | Claimed newline-bearing `AW_ITEM_ID6` values are rejected | States that the existing `.strip()` removes a trailing newline and that internally malformed values are rejected | Accuracy against `git_commit_helper.py::agent_commit_identity:594`; PR-004 |
| `## Proposed changes` flowchart and numbered list | Three nodes with no E-ids; no node for selector dispatch | Each node and list item names its E-id; `E-05` node added; `E-02` drawn as independent of `E-01` | Diagram matches the checklist (technical writing requirement 12); PR-001, PR-008 |
| `## Deferred / out of scope` | Named `81qep-vug20` in prose but carried only `53vox-xax13` | Carriers for `81qep-vug20` and for Orders 07-10 | Traceability; PR-007 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: tier questions against the plan text, `scope_paths` in `.aw/records/meta/45fij-nif38.jsonl`, and the code each E-item touches.
1. Yes, in a bounded way: the plan widens the IDs that runner selectors (`aw oc run <selector>`, `aw agy run <selector>`), run manifests, and the `AW-Item` commit trailer accept. Legacy six-character behavior is unchanged and no `.spec.md` file is in `scope_paths`.
2. Yes: `agent_workflows/git_commit_helper.py` guards agent commit identity and the immutable `AW-Run` / `AW-Item` trailers.
3. No: 5 E-items in one task group across 3 production modules (one verify-only) and 1 new test file.
4. Yes: `scope_paths` lists the 4 work files plus the plan file.
5. Yes: a wrong `AW-Item` trailer is permanent once committed, and a selector that resolves to the wrong artifact would run the wrong plan.
- AW-TIER: standard

### Step R1

- Checked: every symbol, path, and claim in `E-01..E-04`, `## Project conventions discovered`, and `## Findings` against the worktree.
- PR-003: `_extract_carrier_ids` does not exist; the function is `agent_workflows/runner_shared.py::_extract_carrier_id6s:60500`. `announce_run_order:61407` only calls `run_order_rationale:61245`, where the `s.lower()` folding lives (line 61395).
- PR-005: the plan omitted the `Path(norm_p).stem[:6]` backlog fallback in `agent_workflows/runner_shared.py::check_review_lane_artifacts:9196`, which truncates `43bim-tox82` to `43bim-`; the `"must be a valid 6-char id6"` violation text in `::validate_questions:31825`; the `\d{2}` order width and `re.IGNORECASE` flag in `::_BACKLOG_ID6_FROM_NAME_RE:40633`; and the "6-char id6" docstring of `::_open_backlog_id6_from_path:40662`.
- PR-006: none of the helpers the plan consumes exist today. `agent_workflows/artifact_core.py` defines only `ID6_RE:55` and `is_valid_id6:61`. `93day-tot39` E-01 adds `ID10_PATTERN`, `ARTIFACT_ID_PATTERN`, `is_valid_artifact_id`, `normalize_artifact_id_lookup`, and `iter_artifact_ids_in_text`, and `93day-tot39` E-02 makes `artifact_naming.identity_parts` dual-format. The dependency is transitive (`45fij-nif38` -> `executed:64hiw-mat56` -> `executed:93day-tot39`) and correct, but the plan never named `93day-tot39`.
- Confirmed: `agent_workflows/completion.py` has no `{6}`, `ID6_RE`, `is_valid_id6`, `len == 6`, or `[:6]` (grep exit 1). `agent_workflows/worktree_lease.py::_lane_dirname` keeps hyphens.

### Step R2

- Checked: right-sizing, E-item ordering and dependencies, E/V bijection, evidence strength, and the execution contract.
- PR-001: `E-01` combined five concerns, and its selector bullet was incomplete. Replacing the `len(sel_str) == 6` guards alone leaves `sel_str in plans` (`agent_workflows/runner_shared.py::expand_selectors:18708`) testing the raw token and every branch returning `candidates = [sel_str]`, so `43BIMTOX82` would not match `manifest["plans"]` keyed `43bim-tox82` and spec `76yeh-wib20` AC-2 would fail. Selector dispatch was split into new `E-05` / `V-05` (allocated with `aw ipd sync --apply`, watermark `05`).
- PR-008: `E-03` depended only on `E-02` although it tests `E-01`; `E-02` depended on `E-01` although `git_commit_helper.py` does not use `runner_shared`; `V-01` and `V-02` listed units without accept and reject cases; `V-01` did not check the `oc_runipd` / `agy_runipd` re-export. Dependencies and evidence were rewritten; `## Required tests / validation` now also runs `tests/test_question_carrier.py` and the existing selector tests (`-k selector`, 21 nodes collected across 5 files).
- Execution contract: gate item 1 now names `93day-tot39` and tells the executor to stop if a prerequisite helper is absent. That stop is the allowed "prerequisite whose symbols are absent" case in `steps/s7-finalize.md`, not a scope-question stop. Items 2-5 already carried the scope fence with `--scope-reason` / `--scope-ack`, the paste-real-output rule, path-scoped `aw commit` with no push, and conditional runner/executor finalize ownership. Item 3 now names `V-01..V-05`.

### Step R3

- Checked: the full security form against the three trust-boundary inputs this plan touches: the `AW_ITEM_ID6` environment value, runner selector tokens, and filenames and mirror IDs read from lane branches.
- PR-004: `agent_workflows/git_commit_helper.py::agent_commit_identity:594` strips the environment value before testing it, so the plan's "newline-bearing env values are rejected" claim was false for a trailing newline and `V-02` demanded behavior the code does not have. The fix keeps the strip (the runner writes the value from the queue item's stored ID at `oc_runipd.py:3011` and `agy_runipd.py:2600`) and deliberately adds no lookup normalization to the trailer path: an uppercase, compact, non-ASCII, or internally malformed value omits the trailer, which records unknown ownership as `git_commit_helper.py::run_item_trailers` requires.
- `runner_shared.ID6_RE` moves from `^...$` to `\A...\Z` with `re.ASCII`, closing the trailing-newline gap for every `ID6_RE.fullmatch` / `.match` site.
- Path safety: `perform_coordinator_proposal_file:58213` builds `{records_rel}/meta/{mirror_id}.jsonl` after validation. `ARTIFACT_ID_PATTERN` admits only ASCII letters, digits, and one interior hyphen, so `/`, `\`, and `..` cannot reach the path.
- No secrets, logging of sensitive data, privileged bypass, or outbound calls are introduced.

### Step R4

- Checked: design against spec `76yeh-wib20` R1 (single pattern source), R4.1 (lookup normalization only at explicit lookup), R4.2 (canonical serialization), and the module-import convention in the `agent_workflows/runner_shared.py` header (lines 66-77).
- PR-002: rebuilding `ID6_RE` from `_core.ARTIFACT_ID_PATTERN` needs a module-level `artifact_core` binding, because `ID6_RE:242` is compiled at import time and every existing `_core` import in `runner_shared.py` is function-local. The plan was silent on this, and the header restricts module-level first-party imports by review convention. Measured with `python3 -X importtime -c "import agent_workflows.runner_shared"`: `artifact_core` already loads transitively through `render_stream` -> `run_selection_policy` -> `selectors`, so the import adds no module to the graph. A scratch file with a module-level and a function-local `import artifact_core as _core` passed `ruff check` with no findings. `E-01` now names the import and its justification comment.
- `_open_backlog_id6_from_path` now uses `artifact_naming.identity_parts`, the single filename-grammar reader, instead of a second hand-written filename regex.

### Step S5

- Checked: pre-existing open questions (none), questions raised by PR-001..PR-008, and instruction conflicts.
- Every question was resolved from repository evidence and recorded in `### Decisions` (`D-1..D-4`). No human-only decision remains and no question blocks. Governing spec `76yeh-wib20` is still `to-review`; gate item 1 already makes its approval a precondition.

### Step S6

- Checked: the revised plan end to end after `E-05` / `V-05` were added.
- `E-01..E-05` map one-to-one to `V-01..V-05`; dependencies are `E-01` none, `E-05` on `E-01`, `E-02` none, `E-03` on `E-01, E-02, E-05`, `E-04` on `E-03`. The flowchart and numbered list match. Stale wording was swept from `## Goal`, `## Scope check`, `## Findings`, and the gate. No em or en dashes remain.
- `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` both returned `clean` (exit 0, 0 findings).
- Re-review needed: yes. This pass added an E/V pair (`E-05` / `V-05`), which `steps/s6-rereview.md` rule 1 names as a re-review trigger, so the runner should run another pass.
- AW-REVIEW: AGAIN

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R2 / R4 executability | `agent_workflows/runner_shared.py::expand_selectors:18708` (`elif sel_str in plans`), `:18711`, `:18720` (`len(sel_str) == 6`), `candidates = [sel_str]`; `::match_spec_selector:18528`; `::run_order_rationale:61395` | Selector normalization only replaced the length guards. The plan-key test and every ID branch kept the raw token, so a compact `43BIMTOX82` selector would miss manifest entries keyed `43bim-tox82` (spec `76yeh-wib20` AC-2 fails). The work was also buried in an already-overloaded `E-01`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split selector dispatch into new `E-05` / `V-05`: normalize once, use the normalized ID for the plan, spec, and backlog tests, return `candidates = [norm_id]`, keep the raw token for Set and filename tests, and normalize in `match_spec_selector`, `_describe_unresolved_plan_selector_impl`, and `run_order_rationale` (`D-1`). Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R4 architecture | `agent_workflows/runner_shared.py::ID6_RE:242`; module header lines 66-77; `python3 -X importtime` shows `artifact_core` under `selectors` | Building `ID6_RE` from `_core.ARTIFACT_ID_PATTERN` needs a module-level `artifact_core` import that the module convention restricts, and the plan neither named it nor justified it. It also did not say that `ID6_RE` covers ten call sites at once. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | `E-01` now adds the module-level import with a justification comment (already loaded transitively, no cycle) and lists the `ID6_RE` call sites the constant extends (`D-3`). Recommendation strength: strong. |
| PR-003 | MEDIUM | IN-SCOPE | R1 references | `agent_workflows/runner_shared.py::_extract_carrier_id6s:60500`; `::announce_run_order:61407`; plan `## Findings` row 1 | The plan named a nonexistent symbol `_extract_carrier_ids`, listed the caller `announce_run_order` as the edit site, and cited bare line numbers. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Corrected the symbol names in `E-01`, `E-03`, `E-05`, `V-01`, and conventions; rewrote `## Findings` with `path::Symbol:line` citations, one row per defect. Recommendation strength: very strong. |
| PR-004 | MEDIUM | IN-SCOPE | R3 trust boundary | `agent_workflows/git_commit_helper.py::agent_commit_identity:594` (`.strip()` before `_ENV_ITEM_ID6_RE.match` at 595); `agent_workflows/oc_runipd.py:3011`; `agent_workflows/agy_runipd.py:2600` | The plan and `V-02` required rejecting newline-bearing `AW_ITEM_ID6` values, but the code strips first, so the demand was unsatisfiable without an unplanned behavior change. The trailer path's normalization stance was unstated. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | `E-02` keeps the strip, validates with `is_valid_artifact_id`, adds no lookup normalization, imports `artifact_core` function-locally, and removes the dead constant. `V-02` names the exact accept and omit cases (`D-2`). Recommendation strength: strong. |
| PR-005 | MEDIUM | UNDER-SCOPE | R1 completeness | `agent_workflows/runner_shared.py::check_review_lane_artifacts:9196` (`stem[:6]`); `::validate_questions:31825` ("must be a valid 6-char id6"); `::_BACKLOG_ID6_FROM_NAME_RE:40633` (`\d{2}`, `re.IGNORECASE`); `::_open_backlog_id6_from_path:40662` | Four six-character assumptions in the target file were not in the plan: a truncating stem fallback, a violation message, a backlog filename regex with fixed order width and case folding, and a docstring. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added each to `E-01` (`identity_parts` before `stem[:6]`; message text; `identity_parts` plus case-sensitive validation for backlog names; docstring) and to `V-01` / `E-03` evidence (`D-4`). Recommendation strength: strong. |
| PR-006 | MEDIUM | IN-SCOPE | R1 / R2 prerequisites | `agent_workflows/artifact_core.py::ID6_RE:55`, `::is_valid_id6:61` (only ID helpers today); `93day-tot39` E-01, E-02; `.aw/records/meta/45fij-nif38.jsonl` `item_dependencies: executed:64hiw-mat56` | Every helper the plan consumes comes from Order 01 `93day-tot39`, which the plan never named; an executor reading the plan alone could not tell where the helpers come from or what to do if they are missing. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Named `93day-tot39` and the transitive dependency chain in conventions and `## Scope check`; gate item 1 now says to stop and report if a prerequisite helper is absent rather than redefine it. Recommendation strength: strong. |
| PR-007 | LOW | IN-SCOPE | R2 traceability | plan `## Deferred / out of scope`; sibling plans `81qep-vug20`, `47yek-wer64`, `66bit-yoh27`, `30zam-viv94`, `46guc-fag89` | `81qep-vug20` was named as an owner but not listed as a carrier, and other `artifact_core.ID6_RE` consumers (Orders 07-10) had no deferral entry. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added carriers `81qep-vug20`, `47yek-wer64`, `66bit-yoh27`, `30zam-viv94`, and `46guc-fag89` with a one-line scope reason. Recommendation strength: medium. |
| PR-008 | MEDIUM | IN-SCOPE | R2 validation strength | plan `E-02`, `E-03` `Depends on`; `V-01`, `V-02` (before revision) | `E-03` depended only on `E-02`; `E-02` falsely depended on `E-01`; `V-01` / `V-02` named units without falsifiable accept and reject cases and did not check the host re-exports. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote dependencies (`E-02` none; `E-03` on `E-01, E-02, E-05`); `V-01`, `V-02`, and `V-05` now name concrete inputs, outputs, and the `ID6_RE` identity check; added `tests/test_question_carrier.py` and the existing selector tests to validation. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should selector dispatch stay inside `E-01` or become its own step? | New `E-05` / `V-05`, depending on `E-01` | Keep it in `E-01` (rejected: `E-01` already had five concerns, against the plan's own right-sizing rule); move it to another plan (rejected: same file, same Set Order, small change) | plan right-sizing rule in `## Detailed Implementation Checklist (TODO)`; `agent_workflows/runner_shared.py::expand_selectors:18695-18728` | yes |
| D-2 | Should `AW_ITEM_ID6` reject a trailing newline, and should it normalize compact or uppercase values? | Keep the existing `.strip()`; validate strictly with `is_valid_artifact_id`; no lookup normalization | Remove the strip (rejected: changes behavior for no stated gain and breaks the runner's own writes if a newline ever appears); normalize (rejected: the value is a stored ID written by the runner, and a trailer must record only a value the run itself reported) | `agent_workflows/git_commit_helper.py::agent_commit_identity:594`, `::run_item_trailers:263` docstring; `agent_workflows/oc_runipd.py:3011` | yes |
| D-3 | How should `runner_shared.ID6_RE` reach `ARTIFACT_ID_PATTERN`? | Module-level `from agent_workflows import artifact_core as _core` with a justification comment | Duplicate the pattern literal (rejected: spec `76yeh-wib20` R1 single source); a lazily compiled proxy object (rejected: changes the `re.Pattern` type that `oc_runipd` / `agy_runipd` re-export); replace every call site with a function call (rejected: ten edits instead of one) | `python3 -X importtime -c "import agent_workflows.runner_shared"` (artifact_core already loaded via `selectors`); `ruff check` on a scratch file with module-level plus function-local `_core` imports: "All checks passed!"; `agent_workflows/runner_shared.py` header lines 66-77 | yes |
| D-4 | How should `_open_backlog_id6_from_path` parse a backlog filename? | `artifact_naming.identity_parts` plus `is_valid_artifact_id` | Widen `_BACKLOG_ID6_FROM_NAME_RE` in place (rejected: a second filename grammar that would drift from `artifact_naming`) | `agent_workflows/artifact_naming.py::identity_parts:303` docstring ("The one reader every display surface ... uses") | yes |
