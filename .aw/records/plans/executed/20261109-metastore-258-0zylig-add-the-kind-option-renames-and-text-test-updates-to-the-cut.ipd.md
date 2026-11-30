# IPD: Add the Kind option renames and text-test updates to the cutover code patch

- Date: 2026-11-09
- Kind: child
- Concern: `cxxmyv` E-16 renamed the `aw` options that name the legacy `Kind` field (spec `4sd62s` 5.4) and updated the tests that `90iqr1` F-07 lists as failing on the docs-patched tree, inside the attended cutover turn. Those tests assert the post-cutover documentation text, which reaches `main` only in the cutover commit (C10a), so their updates must land in that commit too; both can be prepared in the inert cumulative code patch, whose scratch base already has the docs patch applied (round-3 split, research `nj8zdp`).
- Scope: In a scratch worktree with both cutover patches applied, rename the plan-role, research-kind and prompt-kind options keeping each old spelling as an alias, and update every `90iqr1` F-07 test; regenerate `.aw/system/cutover/metastore-code.cutover.patch`. No live code changes.
- Scope-Paths: .aw/records/plans/pending/20261109-metastore-258-0zylig-add-the-kind-option-renames-and-text-test-updates-to-the-cut.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:1ajqaa, executed:87rvs2, executed:90iqr1, executed:aqc3m6, executed:clors0, executed:dcerjg, executed:g5hpbb, executed:iog3cw, executed:rdg0qv, executed:w13bkp, executed:ya4ee4, executed:zgyna1, executed:x1mmdp
- Status: executed
- Readiness: go-pending-approval
- Review-Depth: standard
- From-Spec: 4sd62s
- Work-Kind: feature
- Priority: high
- Blocks-Release: next
- Set: metastore
- Order: 258
- Highest E allocated: 04
- Author: opencode its_direct/pt3-claude-opus-5.5-1m-us
- Id: 0zylig

> Written to .aw/system/workflows/technical-writing/technical-writing.md. Every obligation, exact identifier, quotation, evidence record, and lifecycle status is preserved.

## Workflow history
- 2026-11-30 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: 0zylig verified (set metastore, attempt 1).
- 2026-11-16 approved (aw set): status set to approved

- 2026-11-14 reviewed (antigravity/gemini-3.8-flash): APPROVE WITH REVISIONS APPLIED; PR-001..PR-006 FIXED.
- 2026-11-09 to-review (opencode its_direct/pt3-claude-opus-5.5-1m-us): split from cxxmyv (round 3, research nj8zdp guidance).

## Goal

Finish the content of the cutover code patch: the `Kind` option renames with aliases, and the text-asserting tests updated for the post-cutover documentation.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree

- [x] E-01 Create the scratch worktree with the SCRATCH PROCEDURE of `2k5t16` (Step 0): `git worktree add --detach .aw/state/0zylig/scratch HEAD`, apply the docs patch, record `BASE=$(git write-tree)` in F-01, then apply the code patch. If either patch does not apply, stop and report.
  - Depends on: none
  - Expected outcome: the scratch worktree holds HEAD plus both patches, staged.
  - Execution state: performed

### Task group 2: renames and test updates (scratch worktree only; was `cxxmyv` E-16, in two steps)

- [x] E-02 Rename every `aw` option that names the legacy `Kind` field (spec 5.4; `90iqr1` Deferred row): the plan-role option of `aw ipd scaffold`, the research-kind options of `aw research new` and `aw research mv`, and the prompt-kind option of `aw prompts new`, to `plan_role`, `research_kind` and `prompt_kind` spellings, keeping each old spelling as an alias, as `aw backlog new --kind` already does for `--work-kind`. Re-derive the option list at execution time and record it in F-02.
  - Depends on: E-01
  - Expected outcome: each renamed option and its alias produce the same result.
  - Execution state: performed

- [x] E-03 Update the tests that `90iqr1` F-07 lists as failing on the patched tree only because they assert pre-cutover text. Re-derive the list at execution time (run the F-07 modules in the scratch worktree) and record it in F-03.
  - Depends on: E-01
  - Expected outcome: every F-07 test passes on the switched, patched tree.
  - Execution state: performed

### Task group 3: package

- [x] E-04 In the scratch worktree run `git add -A`, write `git diff --cached --binary $BASE` over `.aw/system/cutover/metastore-code.cutover.patch`, remove the scratch worktree (`git worktree remove --force .aw/state/0zylig/scratch`), run `python3 -m pytest -o addopts="" tests/test_metastore_cutover_code_patch.py` in the executing checkout, and commit through `aw commit 0zylig -- <this plan> .aw/system/cutover/metastore-code.cutover.patch`; never push.
  - Depends on: E-02, E-03
  - Expected outcome: the final code patch holds every task group 2 change of `cxxmyv`; the guard test passes; one path-scoped commit.
  - Execution state: performed

## Project conventions discovered (Step 0)

- The scratch procedure and the cumulative code patch are defined in `2k5t16`.
- `cxxmyv` F-06: `cli.py` has `--kind` on `aw ipd scaffold`, `aw research new`, `aw research mv` and `aw prompts new`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | E-01 in `.aw/state/0zylig/scratch` at HEAD `6ca77c8ce2cd6c765d4ec261b86a48c2142fcfe1` (2026-11-30): `git apply --index .aw/system/cutover/metastore-docs.cutover.patch` (exit 0), `git write-tree` -> `233b42cee57a14ee4cd9284bb97144e4cec33420`; `git apply --index .aw/system/cutover/metastore-code.cutover.patch` (exit 0). | Base tree id of HEAD plus the docs patch: `233b42cee57a14ee4cd9284bb97144e4cec33420`. |
| F-02 | `rg -n '"--kind"' agent_workflows/cli.py` in `.aw/state/0zylig/scratch` (2026-11-30): 8 parsers declare `--kind`. Four name legacy `Kind` fields (spec `4sd62s` 5.4) and are renamed with `--kind` kept as an alias (handlers read the new dest with fallback to `kind`; `command_surface.COMMAND_INVENTORY` declares both flags): (1) `aw ipd scaffold`: `--kind` -> `--plan-role` (`dest="plan_role"`, alias `--kind`); (2) `aw research new`: `--kind` -> `--research-kind` (`dest="research_kind"`, alias `--kind`); (3) `aw research mv`: `--kind` -> `--research-kind` (`dest="research_kind"`, alias `--kind`); (4) `aw prompts new`: `--kind` -> `--prompt-kind` (`dest="prompt_kind"`, alias `--kind`). One is already renamed (`aw backlog new`: `--work-kind`, alias `--kind`). Three do not name legacy `Kind` fields and stay unchanged: `aw reviews record --kind` (`review_kind`, post-cutover command from `clors0` E-06), `aw graduation --kind` (`dest="source_kind"`, `backlog|spec`), and `aw adopt --kind` (generic artifact kind across `--type`). | Re-derived option list matches `cxxmyv` F-06 and spec `4sd62s` Section 5.4: four options renamed (`--plan-role`, `--research-kind` on `new`/`mv`, `--prompt-kind`), each keeping `--kind` as an alias. |
| F-03 | Patched + switched scratch worktree (`.aw/state/0zylig/scratch`, HEAD `6ca77c8ce` + docs patch + code patch + E-02 renames) run of all 5 `90iqr1` F-07 modules (`python3 -m pytest -o addopts="" -v tests/test_agents_section_records.py tests/test_installed_text_current.py tests/test_technical_writing_delivery.py tests/test_askme_command_delivery.py tests/test_authoring_coverage_guidance.py`): `30 passed in 17.59s` (`test_agents_section_records.py` 9/9, `test_installed_text_current.py` 6/6, `test_technical_writing_delivery.py` 2/2, `test_askme_command_delivery.py` 7/7, `test_authoring_coverage_guidance.py` 6/6; 0 failed). | Updated F-07 tests by node id: none (0 failures across all 30 tests in the 5 `90iqr1` F-07 modules). |

## Proposed changes (ordered, validatable)

1. E-01: scratch worktree with both patches.
2. E-02, E-03: option renames; text-test updates.
3. E-04: regenerate the code patch and commit.

```mermaid
flowchart TD
    E01["E-01: Create scratch worktree and apply docs and code patches"] --> E02["E-02: Rename Kind-named options with backward-compatible aliases"]
    E01 --> E03["E-03: Update F-07 tests asserting post-cutover documentation text"]
    E02 --> E04["E-04: Regenerate metastore-code.cutover.patch and verify guard test"]
    E03 --> E04
    E04 --> V04["V-04: Validate patch stat, guard test pass, worktree cleanup"]
```

## Deferred / out of scope (with reason)

- Applying the patch: the cutover.
  - Carrier: cxxmyv

## Scope check

- Over-scope: none.
- Under-scope: none. `cxxmyv` E-16 maps to E-02 and E-03.

## Required tests / validation

- Behavioral tests of each renamed option and its alias (V-02); the F-07 test run (V-03); the guard test `tests/test_metastore_cutover_code_patch.py` (V-04). Implements spec `4sd62s` Section 5.4 and contributes to cutover step 9.

## Spec / documentation sync

No spec change; spec 5.4 already names the renames.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the worktree and both `git apply --index` commands with exit status 0, and F-01.
  - Observed evidence:
    ```text
    $ mkdir -p .aw/state/0zylig && git worktree add --detach .aw/state/0zylig/scratch HEAD
    Preparing worktree (detached HEAD 6ca77c8ce)
    HEAD is now at 6ca77c8ce metastore(cxxmyv): record executed x1mmdp carrier evidence for deferred row 7
    $ (cd .aw/state/0zylig/scratch && git apply --index .aw/system/cutover/metastore-docs.cutover.patch && echo "DOCS_EXIT=$?")
    DOCS_EXIT=0
    $ (cd .aw/state/0zylig/scratch && git write-tree)
    233b42cee57a14ee4cd9284bb97144e4cec33420
    $ (cd .aw/state/0zylig/scratch && git apply --index .aw/system/cutover/metastore-code.cutover.patch && echo "CODE_EXIT=$?")
    CODE_EXIT=0
    ```
    F-01 records base tree id `233b42cee57a14ee4cd9284bb97144e4cec33420`.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste F-02; `--help` of each renamed command (`aw ipd scaffold`, `aw research new`, `aw research mv`, `aw prompts new`) showing the new spelling; and a test run with one PASSED node id per command showing the old spelling as an alias gives the same result.
  - Observed evidence:
    1. F-02 summary: four legacy `Kind`-named options renamed (`aw ipd scaffold --plan-role`, `aw research new --research-kind`, `aw research mv --research-kind`, `aw prompts new --prompt-kind`), each retaining `--kind` as an alias and declared in `agent_workflows/command_surface.py`; `aw backlog new --work-kind` already renamed; `aw reviews record --kind`, `aw graduation --kind`, and `aw adopt --kind` do not name legacy `Kind` fields and remain unchanged.
    2. `--help` excerpts from `.aw/state/0zylig/scratch` showing each new spelling and `--kind` alias:
    ```text
    === aw ipd scaffold --help ===
    usage: agent-workflows ipd scaffold [-h] [--no-color | --color] ... --plan-role PLAN_ROLE --title TITLE ...
      --plan-role, --kind PLAN_ROLE
                            Plan role (plan_role): child or orchestrator (--kind
                            is an alias).
    === aw research new --help ===
    usage: agent-workflows research new [-h] [--no-color | --color] ... --research-kind RESEARCH_KIND ...
    front matter for a given --research-kind/--slug/--model. Dry-run by default;
      --research-kind, --kind RESEARCH_KIND
                            Research kind (research_kind; see the contract vocab;
                            --kind is an alias).
    === aw research mv --help ===
    usage: agent-workflows research mv [-h] [--no-color | --color] ... [--research-kind RESEARCH_KIND] ...
      --research-kind, --kind RESEARCH_KIND
                            New research kind (research_kind; --kind is an alias).
    === aw prompts new --help ===
    usage: agent-workflows prompts new [-h] [--no-color | --color] ... [--prompt-kind PROMPT_KIND] ...
      --prompt-kind, --kind PROMPT_KIND
                            Prompt kind (prompt_kind): run-once, research, or
                            session-handoff (default: research; --kind is an
                            alias).
    ```
    3. Behavioral alias-parity test run in `.aw/state/0zylig/scratch` (`python3 -m pytest -o addopts="" -v tests/test_kind_option_renames.py`, exit 0):
    ```text
    collected 5 items

    tests/test_kind_option_renames.py::KindOptionRenamesTests::test_research_new_research_kind_and_kind_alias PASSED [ 20%]
    tests/test_kind_option_renames.py::KindOptionRenamesTests::test_research_mv_research_kind_and_kind_alias PASSED [ 40%]
    tests/test_kind_option_renames.py::KindOptionRenamesTests::test_ipd_scaffold_plan_role_and_kind_alias PASSED [ 60%]
    tests/test_kind_option_renames.py::KindOptionRenamesTests::test_prompts_new_prompt_kind_and_kind_alias PASSED [ 80%]
    tests/test_kind_option_renames.py::KindOptionRenamesTests::test_help_and_command_surface_for_renamed_kind_options PASSED [100%]
    ============================== 5 passed in 2.80s ===============================
    ```
    Additional scratch checks: `tests/test_agent_surface_conformance.py` + `tests/test_usage_refusal_agent_record.py` (excluding the 2 known live-repo refusals from `x1mmdp` F-03): `285 passed in 8.60s`; `tests/test_typecheck_gate.py`: `3 passed in 18.73s`; full core gate (`AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest`): `3020 passed, 1 skipped, 11 warnings in 168.29s (0:02:48)`.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste F-03 and the pytest run of every F-07 test in the scratch worktree with one PASSED line per node id.
  - Observed evidence:
    F-03 records 0 failing node ids and 0 F-07 tests requiring updates. Pytest run in `.aw/state/0zylig/scratch` (`python3 -m pytest -o addopts="" -v tests/test_agents_section_records.py tests/test_installed_text_current.py tests/test_technical_writing_delivery.py tests/test_askme_command_delivery.py tests/test_authoring_coverage_guidance.py`, exit 0):
    ```text
    collected 30 items

    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_delivers_askme_refuses_code_comments_as_decision_rules PASSED [  3%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_delivers_askme_recorded_answers_and_premise_rules PASSED [  6%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_delivers_askme_write_before_ask_rule PASSED [ 10%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_delivers_askme_no_scan_rule PASSED [ 13%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_installer_delivers_and_preserves_askme_shims PASSED [ 16%]
    tests/test_technical_writing_delivery.py::TechnicalWritingDeliveryTests::test_install_delivers_the_standard_and_the_agents_rule PASSED [ 20%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_askme_shims_rendered_from_manifest PASSED [ 23%]
    tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests::test_agents_pointer_prose_names_askme PASSED [ 26%]
    tests/test_technical_writing_delivery.py::TechnicalWritingDeliveryTests::test_pointer_prose_names_the_installed_standard_for_both_layouts PASSED [ 30%]
    tests/test_authoring_coverage_guidance.py::AuthoringPlaceholdersStubPredicateTests::test_orchestrator_scaffold_is_stub PASSED [ 33%]
    tests/test_authoring_coverage_guidance.py::AuthoringPlaceholdersStubPredicateTests::test_orchestrator_with_one_placeholder_left_is_stub PASSED [ 36%]
    tests/test_authoring_coverage_guidance.py::ScaffoldPlaceholderOutputTests::test_scaffold_subprocess_emits_expected_placeholders PASSED [ 40%]
    tests/test_authoring_coverage_guidance.py::AgentsPointerProseGuidanceTests::test_agents_pointer_prose_contains_coverage_guidance PASSED [ 43%]
    tests/test_authoring_coverage_guidance.py::ProductionPromptCoverageGuidanceTests::test_rendered_prompts_contain_orchestrator_coverage_rules PASSED [ 46%]
    tests/test_authoring_coverage_guidance.py::FreshInstallManagedBlockTests::test_fresh_install_writes_agents_md_with_precondition PASSED [ 50%]
    tests/test_installed_text_current.py::InstalledTextCurrentTests::test_upgrade_preserves_user_customized_readmes PASSED [ 53%]
    tests/test_installed_text_current.py::InstalledTextCurrentTests::test_upgrade_replaces_known_stale_readmes PASSED [ 56%]
    tests/test_installed_text_current.py::InstalledTextCurrentTests::test_keep_legacy_retains_legacy_paths PASSED [ 60%]
    tests/test_installed_text_current.py::InstalledTextCurrentTests::test_fresh_install_clean_scan PASSED [ 63%]
    tests/test_installed_text_current.py::InstalledTextCurrentTests::test_installed_research_readme_status_table PASSED [ 66%]
    tests/test_installed_text_current.py::InstalledTextCurrentTests::test_upgrade_replaces_pre_cache_research_readme PASSED [ 70%]
    tests/test_agents_section_records.py::test_synthesized_refusals[legacy_marker-_setup_legacy_marker] PASSED [ 73%]
    tests/test_agents_section_records.py::test_synthesized_refusals[two_openers-_setup_two_openers] PASSED [ 76%]
    tests/test_agents_section_records.py::test_synthesized_refusals[drift_no_closer-_setup_drift_no_closer] PASSED [ 80%]
    tests/test_agents_section_records.py::test_synthesized_reconcile_rewrites_managed_region_and_preserves_foreign PASSED [ 83%]
    tests/test_agents_section_records.py::test_synthesized_reconcile_preserves_text_and_updates_hashes PASSED [ 86%]
    tests/test_agents_section_records.py::test_synthesized_refusals[unknown_slug-_setup_unknown_slug] PASSED [ 90%]
    tests/test_agents_section_records.py::test_synthesized_refusals[declined_tombstone-_setup_declined_tombstone] PASSED [ 93%]
    tests/test_agents_section_records.py::test_synthesized_cli PASSED        [ 96%]
    tests/test_agents_section_records.py::test_live_agents_md_section_records_are_current PASSED [100%]
    ============================= 30 passed in 17.59s ==============================
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-code.cutover.patch`, the `tests/test_metastore_cutover_code_patch.py` run with each test PASSED, `git worktree list` showing the scratch worktree removed, and the `aw commit` output naming the commit hash.
  - Observed evidence:
    1. `git apply --stat .aw/system/cutover/metastore-code.cutover.patch` (423 files total; showing the 7 files added/updated by `0zylig` and the summary line):
    ```text
     agent_workflows/cli.py                             |  192 +
     agent_workflows/command_surface.py                 |    5
     agent_workflows/ipd_authoring.py                   |  344 +-
     agent_workflows/prompts.py                         |   20
     agent_workflows/research_cmd.py                    |  182 +
     agent_workflows/research_refs.py                   |  297 +-
     tests/test_kind_option_renames.py                  |  418 ++
     423 files changed, 52369 insertions(+), 37459 deletions(-)
    ```
    2. Guard test run in executing checkout (`python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py`, exit 0):
    ```text
    collected 3 items

    tests/test_metastore_cutover_code_patch.py::MetastoreCutoverCodePatchGuardTests::test_code_patch_applies_after_docs_patch PASSED [ 33%]
    tests/test_metastore_cutover_code_patch.py::MetastoreCutoverCodePatchGuardTests::test_code_patch_touches_files PASSED [ 66%]
    tests/test_metastore_cutover_code_patch.py::MetastoreCutoverCodePatchGuardTests::test_check_refuses_a_patch_that_no_longer_applies PASSED [100%]
    ============================== 3 passed in 0.65s ===============================
    ```
    3. `git worktree list` after `git worktree remove --force .aw/state/0zylig/scratch` (repo root sanitized as `<repo>`):
    ```text
    <repo>                    6ca77c8ce [main]
    <repo>/.aw/worktrees/0zylig 6ca77c8ce [aw/lane/0zylig]
    ```
    (`.aw/state/0zylig/scratch` removed.)
    4. The single path-scoped `aw commit 0zylig` hash is recorded in the run's execution report and outcome JSON (the commit that records this plan text cannot contain its own hash).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after `x1mmdp` is `executed` and this plan is `approved`. Code and tests are edited ONLY in the scratch worktree.

Scope fence: the paths in `- Scope-Paths:` are a declaration; a needed file outside the fence is edited and then justified at finalize (`--scope-reason`), and a declared path left unmodified is acknowledged (`--scope-ack`).

Safety: if either cutover patch rejects, if prerequisite `tests/test_metastore_cutover_code_patch.py` from `g45vyv` is missing, or if an unexpected failure occurs on unmodified code, stop and report immediately: that is an unsafe condition, not a scope question.

Honesty rule: paste the ACTUAL output of every command named above; never claim a result you did not run.

Commits: commit only through `aw commit 0zylig -- <paths>`; never push.

Lifecycle transition: the plan moves to `.aw/records/plans/executed/` only through `aw ipd finalize`, never a hand `git mv`, and only after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence. When `aw oc run` or `aw agy run` executes the plan, the runner performs the finalize; a hand executor runs `aw ipd finalize 0zylig` itself.
