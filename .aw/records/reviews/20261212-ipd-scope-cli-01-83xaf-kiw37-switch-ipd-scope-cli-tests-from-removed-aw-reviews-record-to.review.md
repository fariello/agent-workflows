---
subject: 83xaf-kiw37
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/83xaf-kiw37.jsonl; use `aw show 83xaf-kiw37`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 83xaf-kiw37

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-02` | Commit command used the placeholder `<this plan path>`; Expected outcome fixed the bar at "All 5 tests" | Commit command names the real plan path; Expected outcome requires no failures, errors, or skips and names the sweep roots | Remove an executor guess; drop a test-count bar (`PR-002`, `PR-004`) |
| `## Findings` F-01 | Called `e808dc601` "the current branch tip" | Calls it the authoring tip and an ancestor of the reviewed tip `00877edf5` | Factual accuracy (`PR-005`) |
| `## Findings` relationship diagram | `62gaz-ver17` "edits three other test files" | "edits four specs and three other test files" | Diagram matches `62gaz-ver17` `scope_paths` (`PR-005`) |
| `## Scope check` | No statement about remaining single-line `aw reviews record` strings in `tests/` | States that `62gaz-ver17` owns the fixture strings and comments, and names the wider sweep roots | Make the sweep boundary explicit (`PR-001`) |
| `## Required tests / validation`, `V-02` | `5 passed` bar; double-quote, `tests/`-only multi-line grep plus a single-line `git grep` | No-failure bar with both repointed tests shown `PASSED`; one quote-agnostic, line-agnostic `grep -rPzl` over `agent_workflows/`, `tests/`, `tools/`, `conftest.py` with an exact expected file list | Accurate evidence and a wider stale-call sweep (`PR-001`, `PR-002`) |
| `V-02` item 5 | Commit stat lists only the test file and the plan | Also allows the plan's own metadata log | The finalize lifecycle implicitly allows that path (`PR-003`) |
| `## Spec / documentation sync` | Said `66kos-fij26` and `62gaz-ver17` already document `aw meta log-review` | Names `66kos-fij26` (CLI and help) and `80dew-xag29` (CHANGELOG, READMEs) as executed; `62gaz-ver17` (specs) as pending and not a dependency | `62gaz-ver17` is approved, not executed (`PR-005`) |
| `OQ-01` | `Owner: maintainer` | `Owner: plan author`, with a sentence saying the operator instructions decided it | No maintainer answered this question (`PR-006`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. The two `IPD-C802` em-dash advisories are in the scaffold's standard validation-rule paragraph, not authored prose. | None | None | strong |

### Step T

1. No. The plan edits one test file. It changes no spec, CLI option, output format, file format, or configuration key.
2. No. It touches none of the guarded modules (`leak_sanitizer.py`, `local_leaks.py`, `git_commit_helper.py`, `commit_lock.py`, `lane_containment.py`, `egress_policy.py`, `host_sandbox_profile.py`).
3. No. Two E-items in two task groups; one work file.
4. Yes. `scope_paths` is `["tests/test_ipd_scope_cli.py"]` (`aw show 83xaf-kiw37`).
5. Low. A wrong token swap fails the two tests visibly. The edit is one `git revert` away. The only material risk is weakening the tests, and V-01 forbids any change except the two token pairs.
- Selected tier: `standard` (the plan's own size assessment). The change is small, but it closes a release-gating bug and the operator asked for checks of sweep scope, evidence, and the `62gaz-ver17` relationship, so the standard checks ran.

AW-TIER: standard

### Step R1

- Checked: `tests/test_ipd_scope_cli.py` (`_run_aw` at line 41 drives `cli.main`; review calls at lines 269-283 and 427-441; five `test_` functions; no `core` marker), `git log` for `cd6ad1e0a` and `e855ac76b` (`e855ac76b` is an ancestor of `cd6ad1e0a`), `git merge-base --is-ancestor e808dc601 HEAD` (true), `python3 -m agent_workflows meta log-review --help` (accepts `subject`, `--round`, `--kind`, `--verdict`, `--readiness`, `--review-depth`, `--reviewer`), backlog `82tad-xar27` (status `graduated`, `blocks_release: next`, `work_kind: bug`), metadata `.aw/records/meta/83xaf-kiw37.jsonl` (`from_backlog: 82tad-xar27`, `blocks_release: next`, `work_kind: bug`, `item_dependencies: none`), plan `62gaz-ver17` (approved; E-04 edits three fixture files; E-05 sweep pattern `aw reviews record|reviews-record\.`; `scope_paths` four specs and three tests), `tests/test_review_decisions.py::ReviewsDecisionsVerbTests.test_top_level_reviews_is_retired_while_meta_log_review_is_registered` (line 477, file `pytestmark = pytest.mark.core`), `tests/test_reviews_record_walkthrough_new.py::test_reviews_record_top_level_reviews_is_retired` (line 341), `conftest.py::pytest_collection_modifyitems` (core filter applies only to bare runs), `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed` (plan file and own metadata log are implicitly in scope), release record `60zop-sep21` (`status: planned`, the target of `next`).
- Every citation resolves. F-01's tip `e808dc601` is no longer the branch tip (`PR-005`). The `Spec / documentation sync` claim that `62gaz-ver17` already documents the command was inaccurate, because that plan is approved but not executed (`PR-005`).
- Reviewer demonstration: a scratch copy of the test file with only the two token pairs swapped, run with `python3 -m pytest -o addopts="" -p no:cacheprovider -m ""`, printed `5 passed in 1.78s`. The working tree file was not modified.

### Step R2

- Checked: E/V bijection (E-01 to V-01, E-02 to V-02), `scope_paths`, `item_dependencies: none`, every `V-*` evidence demand, the execution gate, and `## Open questions`.
- Bijection holds. Dependencies are correct: the plan needs no other plan, and `62gaz-ver17` edits disjoint files (verified from its `scope_paths`).
- V-02 used `5 passed` as its bar. A collected test count is an artifact of test organization, not a stable fact (`PR-002`).
- V-02 item 3 searched only `tests/` and only double quotes, and its second `git grep` duplicated the first in a weaker form (`PR-001`).
- V-02 item 5 would fail if the commit touched the plan's own metadata log, which the lifecycle implicitly allows (`PR-003`).
- E-02 left the plan path as a placeholder (`PR-004`).
- No disguised human precondition (`IPD-Q502`). The gate states runner or hand-run finalize ownership and does not instruct a raw `git mv`.
- Lint: `aw ipd lint --phase author --agent` before edits and `aw ipd lint --phase review-finalize --agent` after edits both returned `outcome: clean`, exit 0, 0 errors, 0 warnings, 2 `IPD-C802` info advisories.

### Step R3

- Checked (full form): the plan edits only test call sites that run inside a `tmp_path` git repository. No identity, authorization, secret, trust-boundary input, outbound call, or sensitive data path is involved. The commit goes through `aw commit` with a path list; no push. No finding.

### Step R4

- Checked: correctness (the swap preserves every argument; `aw meta log-review` accepts all of them), anti-regression (the two tests keep their behavioral assertions on `aw ipd set reviewed` and `aw ipd set approved`; V-01 forbids any other line change), tests (both repointed tests plus the two refusal tests), KISS (smallest fix; no production change), right-sizing (E-01 is one concern in one file; E-02 is verification and commit), and the spec sync claim (no spec describes these tests; the claim's wording was corrected under `PR-005`).
- Release gate: the plan carries `blocks_release: next` and `work_kind: bug`, inherited from backlog `82tad-xar27` through `from_backlog`. That satisfies the live-bug gating rule and the handoff rule. No finding.
- Stale-command sweep scope: the backlog item asks to fix both call sites and to add the file to the `62gaz-ver17` sweep. This plan fixes the call sites and performs its own call-site sweep instead of editing an approved plan. The remaining single-line `aw reviews record` strings in `tests/` (three `actor.tool` fixture values and two comment or docstring mentions) are not command calls. `62gaz-ver17` E-04 owns the fixture values. The plan did not say this (`PR-001`).

### Step S5

- Checked: `OQ-01` and the questions raised by findings.
- `OQ-01` is resolved and non-blocking. It recorded `Owner: maintainer` although no maintainer answered; the operator instructions for the graduation run decided it (`PR-006`). The decision is reversible: `62gaz-ver17` can still be re-opened for review later.
- No finding remains `OPEN` or `DEFERRED`, so no escalation is needed.
- No question needs a human decision. Nothing was recorded in the outcome `questions[]`.

### Step S6

- Checked: whether review edits added or removed `E-*` or `V-*` items or changed `scope_paths` or `item_dependencies`. They did not. Edits changed wording and evidence demands inside existing items only. No new question arose. One pass is sufficient.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | UNDER-SCOPE | Stale-command sweep | Plan `V-02` item 3 (old text `grep -rPzl --include='*.py' '"reviews",\s*\n\s*"record",' tests/`); `tests/test_dirty_plan_overlap_gate.py:138` `"aw reviews record"` | The sweep searched only `tests/`, only double quotes, and only the multi-line form, and a second `git grep` repeated the single-line case. The plan did not say who owns the remaining single-line `aw reviews record` strings in `tests/`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | V-02 item 3 is now one quote-agnostic, line-agnostic search over `agent_workflows/`, `tests/`, `tools/`, `conftest.py` with an exact expected file list (verified by the reviewer before E-01: it lists the two refusal-test files plus `tests/test_ipd_scope_cli.py`). `## Scope check` now assigns the fixture strings to `62gaz-ver17` E-04. |
| PR-002 | MEDIUM | IN-SCOPE | Evidence accuracy (R2 re-derivation convention) | Plan `V-02` item 1 and `## Required tests / validation` (old text "reporting `5 passed`") | A collected test count was the pass bar. Adding or splitting a test in the file would make correct work fail its V-item. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | The bar is now "no failures, errors, or skips" with both repointed tests shown `PASSED` under `-v`; the test names are marked as pointers to re-derive. |
| PR-003 | LOW | IN-SCOPE | Evidence accuracy | Plan `V-02` item 5; `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed` | The commit-stat demand allowed only the test file and the plan. The plan's own metadata log is implicitly in scope and could legitimately appear. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Item 5 now also permits `.aw/records/meta/83xaf-kiw37.jsonl`. |
| PR-004 | LOW | IN-SCOPE | Executability | Plan `E-02` (old text `<this plan path>`) | The commit command left the plan path for the executor to fill in. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 names the full plan path. |
| PR-005 | LOW | IN-SCOPE | References | Plan F-01 (`e808dc601` "current branch tip"); `## Spec / documentation sync` ("documented by `66kos-fij26` and `62gaz-ver17`"); relationship diagram; `.aw/records/meta/62gaz-ver17.jsonl` `scope_paths` | F-01 called a past commit the current tip. The sync section said approved plan `62gaz-ver17` already documents the command. The diagram omitted the four specs that `62gaz-ver17` edits. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | F-01 says authoring tip and ancestor of `00877edf5`. The sync section cites executed plans `66kos-fij26` and `80dew-xag29` and calls `62gaz-ver17` pending and not a dependency. The diagram label names the specs. |
| PR-006 | LOW | IN-SCOPE | Open-question ownership (S5 rule 5) | Plan `OQ-01` (old text `- Owner: maintainer`) | No maintainer answered `OQ-01`; the operator instructions for the graduation run decided it. A false `Owner: maintainer` passes every mechanical check. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Owner is `plan author`, and the resolution says the operator instructions decided it. Recorded as `D-1`. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should this plan also amend approved plan `62gaz-ver17` to add `tests/test_ipd_scope_cli.py` to its sweep, as backlog `82tad-xar27` suggests? | No. Keep the plans disjoint; this plan performs its own wider call-site sweep. | Re-open `62gaz-ver17` for review and add the file to its E-04 and E-05. | Operator instructions for this review forbid approving or modifying approved plans; `62gaz-ver17` `scope_paths` exclude `tests/test_ipd_scope_cli.py`; the reviewer's sweep shows no other call site. | yes |
| D-2 | Which single-line `aw reviews record` strings in `tests/` must this plan sweep? | Only command calls. Fixture `actor.tool` values and comments stay with `62gaz-ver17` E-04. | Edit the three fixture values here too. | `62gaz-ver17` E-04 and its `scope_paths` name those three files; editing them here would overlap an approved plan. | yes |
