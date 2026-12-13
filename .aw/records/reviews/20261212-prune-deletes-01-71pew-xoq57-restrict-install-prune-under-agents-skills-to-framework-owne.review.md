---
subject: 71pew-xoq57
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/71pew-xoq57.jsonl; use `aw show 71pew-xoq57`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 71pew-xoq57

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01` step 2 | Referred to "the first path segment below `SKILLS_DIR`" without saying how the skills directory is resolved | States that `resolve_skills_dir(target_layout)` returns `SKILLS_DIR` for both layouts | Precision (`PR-005`) |
| `E-01` Expected outcome, `V-01` | Said the call "returns the last three paths" and that the printed set "must contain" them | States that the `.agents/skills/` members of the returned set are exactly the three owned paths, and that the other members are unchanged | The function also returns workflow-bundle, `VERSION`, and shim paths, so "returns the last three paths" was false as written (`PR-005`) |
| `E-02` Expected outcome, `E-03` case 7, `E-03` Expected outcome, `F-06`, `## Proposed changes` item 3, `V-03` | No clean-delta test; F-06 stated the narrower orphan set without evidence | Added case 7 (user skill survives a clean-delta install), the measured clean-delta reproduction in F-06, the clean-delta survival claim in E-02, and case 7 in the pre-fix failure set | Coverage of the second reproduced path (`PR-001`) |
| `## Deferred / out of scope`, execution contract item 2 | Called `99yeq-guw46` "in-flight" and `approved`, with `- Carrier: 99yeq-guw46` | States that `99yeq-guw46` is `executed` (merged in `d3048bf89`), that this repository's 64 skill packages match the 64 generated ones, and records `- Carrier-Declined:` with the reason | Stale cross-plan claim (`PR-002`) |
| `V-03` | `git worktree add --detach ... <base-commit>`, no import path pinning | Pins pre-fix commit `ab3f83ecb`, lists the support modules unchanged since then, and sets `PYTHONPATH` and `AW_NO_REEXEC=1` for the pre-fix run | Placeholder and an ambiguous import path (`PR-003`) |
| `E-03` preamble, `V-03` | No tier marker for the new test module | Requires `pytestmark = pytest.mark.core` and a `-m core` selection check in V-03 | Regression test would not run in the runner merge gate (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Public interface, spec, contract, or workflow instructions: **No**. No CLI option, output format, file format, or configuration key changes. The `pruned` result list keeps its shape. The change narrows which files `aw install` deletes, and it implements an existing spec rule (`22moq-row81`, "removable conservatively") rather than changing a spec.
2. Private data, commits, worktree isolation, merges to main, or sandbox guards: **No**. The code is the installer prune path (`engine.collect_target_framework_files`, `engine.prune_stale`), not a lane, merge, or sandbox guard.
3. Large or cross-cutting scope: **No**. Four E-items in two task groups, three `scope_paths`, one production module.
4. Declared `scope_paths`: **Yes**. `aw show 71pew-xoq57` lists `agent_workflows/engine.py`, `tests/test_skill_prune_ownership.py`, and `CHANGELOG.md`, which match E-01 to E-04.
5. Risk of data loss, breaking existing behavior, or hard-to-undo errors: **Yes**. The change governs which files the installer deletes. A wrong ownership rule either keeps deleting user skills or stops removing retired framework skills (`DECISIONS.md` D178 decision 2), and two existing tests (`tests/test_agy_skill_install.py::LegacyRouterSkillPruneTests`, `tests/test_installer.py::LegacyAwNamespaceUpgradePruneTests`) pin the retired-package removal.

Assigned tier: `standard` (question 5 is yes; questions 1 to 3 are no).

### Step R1

- Checked: `agent_workflows/engine.py` symbols `SKILLS_DIR`, `resolve_skills_dir`, `collect_target_framework_files` (comment "Generated skill packages (SKILL.md + resources) under the resolved skills dir"), `prune_stale` (the `is_shim` warn, prompt, keep branch; backup; `git rm`; dry run; manifest pop; `_remove_empty_skill_parents`), `in_framework_namespace`, `is_interactive_session`, `_record_written`, `_manifest_kind_and_host`, `_install_into_repo_impl` (`generated_members = {} if clean else {**shim_members, **skill_members}`), `_build_skill_members`, `uninstall_repo` pre-manifest fallback; `agent_workflows/manifest.py` (`recorded_hash`, `matches_recorded`, `record`, `load`, `save`, `resolve_manifest_path`, `hash_content`); `DECISIONS.md` D15 and D178; commits `7dfdc4ff8`, `ab3f83ecb`, `d3048bf89`; backlog `44tub-rit17`; plan `99yeq-guw46`; `tests/test_agy_skill_install.py::LegacyRouterSkillPruneTests`; `tests/test_installer.py::LegacyAwNamespaceUpgradePruneTests`; `tests/support.py` (`SOURCE_WORKFLOWS`, `init_repo`); `tests/repo_template.py::copy_template_repo`; `tests/test_clean_target_config_home.py::TestCleanTargetConfigHome::test_is_clean_delta_install`; `CHANGELOG.md` `## 2.0.0 (pending)` and its `- Fixed:` entries.
- Verified that `prune_stale` is the only caller of `collect_target_framework_files` and that `_install_into_repo_impl` is the only caller of `prune_stale`, so the keyword-only parameters change no other call site.
- Verified that `_build_skill_members` over `SOURCE_WORKFLOWS` generates 64 packages including `verify`, and that this repository's `.agents/skills/` holds exactly those 64 names. The only skill package names ever deleted from this repository's history are `aw` and `plan-review-long`, which matches `RETIRED_SKILL_PACKAGES`.
- Verified that `engine.py`, `manifest.py`, `install_wizard.py`, `project_context.py`, `tests/support.py`, and `tests/repo_template.py` are unchanged between `ab3f83ecb` and `d3048bf89`, so the V-03 pre-fix run at `ab3f83ecb` measures only the missing fix.
- Found `99yeq-guw46` is `executed`, not "in-flight ... `approved`" (`PR-002`).

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, exit 0) before and after revisions; E/V bijection (`E-01`..`E-04` to `V-01`..`V-04`); each V-item names concrete pasted evidence; the runtime-demonstration reachability rule (V-02 names the code path `engine.install_into_repo` -> `engine._install_into_repo_impl` -> `engine.prune_stale`); execution contract elements (resolved questions, scope fence with justify-not-stop wording, paste-real-output rule, path-scoped `aw commit`, never push, conditional worker or standalone finalize).
- Found the `<base-commit>` placeholder and the unpinned import path in V-03 (`PR-003`), and the missing core marker that would keep the new regression module out of the runner merge gate (`PR-004`).

### Step R3

- Checked: deletion safety of the changed prune path. After the fix, an unrecorded file outside generated and retired package directories is never a candidate, so it cannot be deleted. Backup before removal, `git rm` for tracked files, and the `in_framework_namespace` defense-in-depth check stay in place. A user-edited recorded skill is kept unless `--yes` or an interactive yes, matching the command-shim rule. Reading a file uses `errors="replace"` and an `OSError` skips the file rather than deleting it.
- Residual, accepted by the plan's "Behavior this plan deliberately leaves unchanged" item 2: an unrecorded user file inside a generated package directory is still pruned, with a backup. That matches the backlog item's ownership definition.
- No secrets, network, or privilege surface is touched.

### Step R4

- Checked: correctness (ownership precedence and the recursive scan inside owned packages, so the legacy `verify_digest.py` leftover stays a candidate); anti-regression (both retired-package test classes must pass unmodified, including the non-git unrecorded `aw` case that motivates `RETIRED_SKILL_PACKAGES`); clean-delta behavior; idempotence; KISS (an explicit retired-name list rather than a content heuristic); test design (behavioral, drives `install_into_repo`, asserts on disk, `pruned`, output, and manifest; no source reading, per `GUIDING_PRINCIPLES.md` P16).
- Reproduced the clean-delta path at `d3048bf89`: with a `completely-clean-target` policy, the first install wrote no skill files and kept its manifest under `AW_HOME`, and a second install with `yes=False` printed `pruned ['.agents/skills/my-own/SKILL.md [rm]'] exists False`. The plan had no test for this path (`PR-001`).
- Noted, not a finding: E-03 case 3 records with `kind="file"`, which matches what `_record_written` writes for skill files; the existing router test uses `kind="skill"`. The prune decision does not read `kind`, so either value tests the same behavior.

### Step S5

- Checked: `OQ-01` and `OQ-02`, both `Blocking: no`, `Status: resolved`, each with repository evidence (the command-shim branch of `prune_stale`, `Manifest.matches_recorded`, D178 decision 2, commit `7dfdc4ff8`, `LegacyRouterSkillPruneTests`). No finding raised a new human-owned question. No question was resolved during this review, so no `### Decisions` section is needed.

### Step S6

- Checked: re-read the complete revised plan after all edits. Swept for stale tokens (`in-flight`, `<base-commit>`, `cases 1 to 6`, `1, 2, 4, and 6`, `` `approved` ``): none remain. Confirmed headings, E/V ids, execution and validation states, and OQ `Status`/`Blocking` values are unchanged. `aw ipd lint --phase author --agent` is clean after the edits.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | UNDER-SCOPE | R4 (data loss, clean-delta path) | `agent_workflows/engine.py:9465` `_install_into_repo_impl` ("generated_members = {} if clean else"); review reproduction at `d3048bf89` printed `pruned ['.agents/skills/my-own/SKILL.md [rm]'] exists False` in a `completely-clean-target` repository | The same user-skill deletion occurs under a clean-delta install, where the generated map is empty, but no test covered that path, so a fix that only works when the generated map is non-empty would pass every planned check. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added E-03 case 7 (clean-delta setup via `resolve_policy_noninteractive` and `persist_project_policy`, asserting `result["clean_delta"]` and survival), added the measured reproduction to F-06 with the unchanged rule for recorded paths, added the clean-delta survival claim to E-02, and required case 7 in V-03's pass and pre-fix-fail lists. Recommendation strength: strong. |
| PR-002 | MEDIUM | IN-SCOPE | R1 / R7 (stale cross-plan claim) | Plan `## Deferred / out of scope` ("In-flight plan `99yeq-guw46` ... `approved`") and execution contract item 2; `.aw/records/plans/executed/20261211-awnamespace-02-99yeq-guw46-update-runner-dispatch-classifiers-cli-hints-and-repo-shims.ipd.md` (status `executed`); merge `d3048bf89` | The plan's out-of-scope row and scope fence justified themselves by a sibling that is now executed, and the row's `- Carrier:` pointed at a finished plan, which `check_engine` treats as an obligation needing `Carrier-Evidence`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote the row to state that `99yeq-guw46` is executed and that this repository's 64 skill packages match the 64 generated ones, replaced `- Carrier:` with `- Carrier-Declined:` and its reason, and kept the fence on `.agents/skills/**`, `.aw/system/managed-sections.json`, and `aw install .` with a current reason. Recommendation strength: strong. |
| PR-003 | MEDIUM | IN-SCOPE | R2 (executability) | Plan `V-03` ("git worktree add --detach /tmp/opencode/prefix-71pew <base-commit>") | V-03 contained an unresolved placeholder and did not pin the import path, so the pre-fix run could import the fixed package from the main checkout and pass, falsely showing no failures. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Pinned commit `ab3f83ecb` (the F-03 reproduction commit), recorded that the supporting modules are unchanged between it and `d3048bf89`, and required `PYTHONPATH=/tmp/opencode/prefix-71pew AW_NO_REEXEC=1`. Recommendation strength: strong. |
| PR-004 | MEDIUM | UNDER-SCOPE | R2 / R4 (regression gate) | `conftest.py::pytest_collection_modifyitems` selects only `core`-marked tests on a bare run; `tests/test_clean_delta.py:82` and `tests/test_manifest.py:38` ("pytestmark = pytest.mark.core"); plan `E-03` named no marker | The new regression module carried no tier marker, so the bare core run, which is the runner merge gate, would never run it and the release-blocking bug could return unnoticed until a thorough run. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 now requires `pytestmark = pytest.mark.core` (one install measured 0.21 to 0.29 seconds), and V-03 requires a `-m core` selection check. Recommendation strength: medium. |
| PR-005 | LOW | IN-SCOPE | P / R1 (precision) | Plan `E-01` Expected outcome ("returns the last three paths") and `V-01`; `agent_workflows/engine.py:3172` `collect_target_framework_files` also returns workflow-bundle, `VERSION`, and shim paths | The expected outcome described the whole return value when only its skills-directory members are meant, and V-01 accepted extra skills paths ("must contain"). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Restated both as the exact set of `.agents/skills/` members, with other members unchanged, and named `resolve_skills_dir(target_layout)` in E-01 step 2. Recommendation strength: medium. |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `go-pending-approval`
- Review depth: `standard`
- Release gate: the plan carries `blocks_release: next` (release `60zop-sep21`, 2.0.0, `planned`) and `from_backlog: 44tub-rit17`, matching the backlog item's `work_kind: bug` and `blocks_release: next`, so the gate is inherited.
