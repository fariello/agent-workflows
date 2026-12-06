---
subject: 34pis-dup46
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/34pis-dup46.jsonl; use aw show 34pis-dup46; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 34pis-dup46

## Round 1

This review ran at HEAD `591a7c3ee87d85d9448759677ee5e6bbcd0305b4` in an isolated runner review-sweep lane worktree. The target plan `.aw/records/plans/pending/20261122-rereviewux-01-34pis-dup46-clear-review-staleness-on-human-approval-and-add-aw-show-sta.ipd.md` was committed and clean at turn start, so no pre-review snapshot commit was needed. It is the only plan in Set `rereviewux`, and the Set has no orchestrator. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0; info only: `IPD-Z602` on E-02 and `IPD-C802` x2 on the scaffold validation-rule boilerplate). `aw attention --check` returned exit 0, and mypy on the six originally scoped modules reported success.

AW-TIER: complex

### Step T

1. Yes: the plan changes a spec-defined contract (the ipd-spec "Review staleness advisory" baseline, which today is "the newest git commit ... whose commit subject begins with `plan-review:`") and the `76hik-sih74` 2.9 basis-record deletion rule. It also adds public CLI surface (`aw show stale-reviews`, `aw att --stale-review`, and a new `aw set` flag).
2. Yes: it changes what a human-approval attestation (`--by-human`) means, since that attestation now clears a review-staleness signal, and it deletes local state files under `.aw/state/review-basis/`.
3. Yes: after review the plan has 8 E-items and 10 work Scope-Paths across 8 modules, past the `IPD-Z603` followability guidance (5 and 8).
4. No: the original `- Scope-Paths:` missed `agent_workflows/ipd_lint.py`, `agent_workflows/command_surface.py`, both governing specs, and `CHANGELOG.md`. All are added now.
5. Yes: a wrong baseline either hides real post-review edits from every staleness surface, or never clears them. A bulk guard that `--yes` satisfies would let an agent clear staleness on edits nobody read.

`AW-TIER: complex`

### Step R1

- Checked: `agent_workflows/plan_readiness.py` (`review_staleness_index` at 1459-1602, with its single `git log --format=%x01%H%x00%s --name-only` subject filter `subject.startswith("plan-review:")` at 1540 and its single `git cat-file --batch`; `review_staleness_from_texts` at 1365; `_STALENESS_CACHE` at 1451). Also `agent_workflows/review_basis.py` (`basis_dir` 34, `contract_digest` 40, `record_basis` 56 where empty targets unlinks, `StaleBasis` 47, `stale_bases(prune=True)` 161, `_format_rereview_command` 281, `report_stale_bases` 415; no `clear_basis` exists). `agent_workflows/status_set.py`: same-status tag and default message at 1527-1531; `--by-human` actor suffix at 1664-1665; stale warning with the hardcoded `aw oc review` at 1641; `_write_history_anyway` and `should_write_history` at 1883-1888; the pure no-op return at 2040-2046; `_offer_self_commit` subject `chore({label}): set status {target_status}` at 2546; `yes` at 3787; the interactive refusal prompt at 3800-3826; the agent/json `--yes` gate at 3888. Hint sites: `check_engine.py:4072` (`check_ipd_review_stale` 4031) and `ipd_lint.py:3022` (`_review_stale_advisory` 2973). Host config: `runner_profiles.load()` 1253 and `default_runner` 571. `.aw/config/project.json` holds only `enabled_hosts` (opencode, claude, antigravity). Both host drivers accept `--yes` (`oc_runipd.py:5124`, `agy_runipd.py:4319`). For `aw show` I checked the `cli.py:4945` parser (one positional `action_ref`), `_run_show` at 14064, and the `command_surface.py` `show` declaration at ~221. The attention legend is at `attention.py:3967-3970` and prints only when colored. Spec text: ipd-spec line 46 and `76hik-sih74` lines 660-663. Backlog `73zeb-gar31` OQ-02 is resolved as Option A.
- Found F1: the plan's baseline wording ("human-attested approval commit") cannot be implemented on the subject filter it extends. Real approval commits carry `chore(plans): set status approved` (`git log` shows `fd12f9abc`, `f64594372`) or arbitrary subjects, so a subject match would almost never fire. Fixed in E-01: the match is now on blob content, and the commit set is bounded to commits newer than the last `plan-review:` commit.
- Found F4: the plan named only one of three hardcoded hint sites, and "repo/user configuration" named no real source. Fixed with E-07.
- Found F2: two specs are contradicted by the plan, yet the plan said "No separate specification requires revision". Fixed with E-08.

### Step R2

- Checked: the E/V bijection after `aw ipd sync --apply` (E-01..E-08 to V-01..V-08, `Highest E allocated: 08`), the dependency order (E-01 before E-02, then E-06, E-03, E-04, E-07, E-05, and E-08; every `Depends on` names an earlier item), Scope-Paths completeness, and V-item evidence specificity.
- Found F3: E-02(d) gated non-interactive bulk approval on `--yes`, but agent and json callers already need `--yes` for every mutation (`status_set.py:3888`), so the guard confirmed nothing. Fixed: E-06 adds a dedicated `--accept-stale` flag with a defined trigger, refusal rule, exit code, and recording.
- Found F6: E-02 and E-04 each bundled two concerns in different files (E-02 also lacked the no-op mechanics). Fixed: split into E-02/E-06 and E-04/E-07, with `aw ipd sync`-assigned ids.
- Found F8: V-05 cited `aw sanitize` without `--agent`. V-01..V-05 named no units. The original V-02 and V-04 each validated two unrelated behaviors. Fixed: each V-item now names its units and demands falsifiable pasted evidence.
- Found F7: the gate lacked a scope-fence declaration, the honesty rule, never-push, the hand-`git mv` prohibition, and conditional lifecycle ownership. Fixed in the gate section; the fence is worded as a declaration with `--scope-reason`/`--scope-ack`, not as a STOP directive.

### Step R3

- Checked (full form): attestation integrity, local state deletion, and output leakage. Matching `--by-human` in committed blob content, not in the commit subject or the working tree, keeps the baseline tied to a committed attested record. It is still an author-asserted attestation, as it is everywhere `--by-human` is honored, so this plan widens what that attestation does without weakening how it is written. The bulk guard (E-06) is the control against an agent clearing staleness for many plans through one Set selector. Requiring a flag distinct from `--yes`, and recording it in the history actor, makes any override visible afterwards. `clear_basis` deletes only `basis_dir(repo)/<id6>.json`, where the id6 comes from a resolved record, so a crafted path cannot escape. The read-only view must use `stale_bases(prune=False)`, because the default prune deletes files; F5 made this explicit. `rereview_host` reads a user-local store that may hold institution-specific model ids, but it emits only the canonical `oc`/`agy` token.
- No separate security finding beyond F3 and F5.

### Step R4

- Checked: correctness (the baseline cannot regress to "no baseline", because a path with no `plan-review:` commit stays silent; the `same_status_message_is_duplicate` suppression is defeated only by a differing SHA clause, so a second re-affirmation after a later edit still writes), performance, operability, and tests. Measured: an unscoped `git log -G` over the 131 pending plans took about 4.5s, against 0.49s for the plain log. E-01 therefore keeps today's one-`git log` and one-`cat-file --batch` model and examines only commits newer than each path's last review. Tests: the conftest pops `AW_CONFIG_DIR` around each test, so the host tests must set it inside the test (E-05 group 6). The legend prints only when colored, so its test needs `--color` (F10). The `legacy_flags`-versus-parser tests (`tests/test_group_verb_policy.py:1042` and its siblings) require the new flags to be declared in `command_surface.py`.
- Found F9: the "Under-scope: none" claim was wrong (see F2, F4, F5). Corrected.
- Found F10: no cross-reference to approved plan `30foh-yen29`, which ports `review_staleness_index` onto `artifact_meta.read_at`. Added to the Scope check.

### Step R5

- Checked as maintainer, as a newcomer, and as an executing agent. A newcomer could not tell from the original Goal what "basis-stale" means; it is now defined in the Goal. An executor could not implement "requires `--yes` / explicit confirmation" or "derive the host from repo/user configuration" without guessing; both are now concrete (E-06, E-07). A maintainer would want to know whether an uncommitted approval clears the marker; decision D2 now states that it does not.

### Step R6

- Checked: whether to split into a Set. All eight items deliver one user-visible feature, and E-02, E-03, E-05, E-06, and E-08 depend on E-01's baseline rule, so a Set would add coordination overhead without independent deliverables. The followability advisory (`IPD-Z603`: 8 E-items, 10 work Scope-Paths) is answered in the gate's cohesion rationale rather than by splitting. No split is recommended.

### Step R7

- Checked: pending plans citing `review_staleness_index` or `stale-review`. The only other one is `30foh-yen29` (Set `metastore`, approved), which lists `plan_readiness.review_staleness_index` among the git-blob metadata readers it will port to `artifact_meta.read_at`. Overlap is low; the port must carry E-01's rule, as now noted in the Scope check. Backlog `73zeb-gar31` (verb-first CLI, OQ-02 Option A) is consistent with E-03's reserved view name and owns the escape hatch. Backlog `46pir-taf44` owns selector unification, so `aw show stale-reviews` takes no selectors here (decision D4).

### Proofreading

Checked the plan against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md`.

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| Front matter | 7 work Scope-Paths; Scope prose named one hint site | Added `ipd_lint.py`, `command_surface.py`, `CHANGELOG.md`, and both specs; Scope prose names all three hint sites and the spec sync | F2, F4, F5, F9 |
| Goal and diagram | Used "self-stale" and "basis-stale" without defining them | Defines both signals and where each is computed; diagram edges say "committed" and name the deletion | Requirement: explain terms on first use; F1 |
| E-01 | "recognizes the latest human-attested approval commit" | Blob-content baseline rule, bounded commit set, unchanged batch cost model, uncommitted approvals excluded | F1 |
| E-02 / new E-06 | One item with four sub-steps; `--yes` guard | E-02: `clear_basis` plus re-affirmation mechanics; E-06: `--accept-stale` guard with trigger, refusal, and recording | F3, F6 |
| E-03 | Unspecified dispatch, filters, and prune behavior | Reserved view name per `73zeb-gar31` OQ-02, `review_contract_diff` helper, `stale_bases(prune=False)`, json/agent/empty behavior, `--diff` declared | F5 |
| E-04 / new E-07 | Filter, legend, and host hint in one item; one hint site | E-04: filter and legend; E-07: `review_basis.rereview_host` at all three sites | F4, F6 |
| E-05 | Five test groups | Six groups keyed to E-items, with non-subject approval, uncommitted approval, `--color`, and `AW_CONFIG_DIR` cases | F8, F10 |
| New E-08 | Absent | Spec amendments, `aw specs note`, and CHANGELOG | F2, F9 |
| Spec / documentation sync | "No separate specification requires revision" | Names both specs and says why each must change | F2 |
| Scope check | "Under-scope: none" | Lists the corrected omissions and the `30foh-yen29` note | F9, F10 |
| Proposed changes, Findings table, Deferred | Referenced the old E split | Renumbered to E-01..E-08; added review decisions D1-D5; deferred the basis text diff with its reason | F6 |
| V-01..V-08 | Unit-free evidence; `aw sanitize` | Each V names its units and demands falsifiable pasted output; `aw sanitize --agent` | F8 |
| Deferred / out of scope | Four rows with no carrier | Rows 1-2 name carriers `73zeb-gar31` and `46pir-taf44`; rows 3-4 carry `Carrier-Declined` with reasons | F11 |
| Approval and execution gate | One sentence | Prerequisite check, resolved-OQ line, declaration-style scope fence, honesty rule, path-scoped commit, never-push, conditional lifecycle ownership, cohesion rationale | F7 |

The two `IPD-C802` em dashes are in the scaffold's validation-rule boilerplate (the same text as `agent_workflows/ipd_authoring.py:98`), not in authored prose, so they were left unchanged.

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step S5

- Checked: OQ-01 (`Blocking: no`, `Status: resolved`). Its condition, that only genuine `--by-human` approvals advance the baseline, is preserved. The resolution now records that the trailer/prefix option is not viable and that E-01 inspects blob content (D1). Review decisions D1-D5 are recorded in the plan and below. Deferred rows now carry `Carrier` or `Carrier-Declined` (F11). No blocking or human-owned question remains, and no finding is left OPEN or DEFERRED, so nothing is escalated.

### Pass 2

- Re-read the revised plan end to end. Every replaced mechanism (baseline rule, `--accept-stale`, `prune=False`, `rereview_host`, spec amendments) appears consistently in Goal, E-items, Proposed changes, Spec sync, and V-items. `aw ipd lint --phase author` is clean; info only: `IPD-Z602`, `IPD-Z603` x2 (8 E-items and 10 work Scope-Paths, answered in the cohesion rationale), and `IPD-C802` x2 (boilerplate).
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | HIGH | IN-SCOPE | R1 / Correctness | agent_workflows/plan_readiness.py:1540 `subject.startswith("plan-review:")`; agent_workflows/status_set.py:2546 `chore({label}): set status {target_status}`; plan E-01 | The baseline rule "latest human-attested approval commit" had no implementable definition. Approval commits do not carry a fixed subject, so extending the subject filter would almost never fire. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | E-01 defines a blob-content rule bounded to commits after the last `plan-review:` commit, keeps the batch cost model, and excludes uncommitted approvals; V-01 tests a non-`plan-review:` subject. |
| F2 | HIGH | UNDER-SCOPE | R1 / Spec sync | .aw/records/specs/implemented/20260726-ipdauthor-01-37fer-pey79-ipd-spec.spec.md:46; .aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md:660-663 | The plan changes the spec-defined staleness baseline and adds a basis-record deletion condition, yet said no spec needed revision and did not list the specs in Scope-Paths. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | both specs added to Scope-Paths; E-08 amends them with `aw specs note`; the Spec sync section says why. |
| F3 | MEDIUM | IN-SCOPE | R2 / R3 / Guard design | agent_workflows/status_set.py:3888 agent/json mutation requires `--yes`; plan E-02(d) | The bulk guard's non-interactive confirmation was `--yes`, which every agent or json mutation already passes, so the guard confirmed nothing. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | E-06 adds `--accept-stale`, with a defined trigger, exit 1 refusal rule `status.bulk_stale_approval_unconfirmed`, a TTY prompt, actor recording, parser and `command_surface` declarations; V-06 tests it. |
| F4 | MEDIUM | UNDER-SCOPE | R1 / Host awareness | agent_workflows/check_engine.py:4072; agent_workflows/ipd_lint.py:3022; agent_workflows/status_set.py:1641; agent_workflows/runner_profiles.py:1253 | Only one of three hardcoded `aw oc review` hint sites was in scope, and "repo/user configuration" named no real source (the project config has no default host). | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | E-07 adds `review_basis.rereview_host` backed by `default_runner` with an `oc` fallback on absent or broken stores, and applies it at all three sites; `ipd_lint.py` added to Scope-Paths. |
| F5 | MEDIUM | IN-SCOPE | R1 / R3 / CLI design | agent_workflows/cli.py:4960 single positional `action_ref`; agent_workflows/review_basis.py:161 `stale_bases(prune=True)`; backlog 73zeb-gar31 OQ-02 | `aw show stale-reviews` had no dispatch rule, no flag declaration, an undefined selector set, and would have deleted basis records via the default prune inside a read-only view. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | E-03 reserves the view name per OQ-02 Option A, mandates `prune=False`, defines output and exit codes, declares `--diff`, and defers selectors to `46pir-taf44`; `command_surface.py` added to Scope-Paths. |
| F6 | MEDIUM | IN-SCOPE | R2 / Followability | plan E-02 (four sub-steps across two files), E-04 (three concerns across three files); `IPD-Z602` on E-02 | Two E-items each bundled independent concerns, so one item could not be executed or validated as one step. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | split into E-02/E-06 and E-04/E-07 via `aw ipd sync --apply` (watermark 08), with the V mapping rebuilt. |
| F7 | LOW | IN-SCOPE | S7 / Execution contract | plan `## Approval and execution gate` (original line 168) | The gate lacked a scope-fence declaration, the honesty rule, never-push, the hand-`git mv` prohibition, and conditional runner/executor lifecycle ownership. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | full execution contract added, with a declaration-style fence (no STOP for scope). |
| F8 | LOW | IN-SCOPE | R2 / Evidence | plan V-01..V-05 (original lines 138-161) | V-items named no units, two V-items each validated two unrelated behaviors, and V-05 used `aw sanitize` rather than `aw sanitize --agent`. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | V-01..V-08 each name their units and demand falsifiable pasted output. |
| F9 | LOW | UNDER-SCOPE | R4 / Scope accuracy | plan `## Scope check` (original line 113); CHANGELOG.md:101 | "Under-scope: none" was false, and the CHANGELOG, which already describes the stale-review advisory, was not updated for four new CLI behaviors. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | Scope check corrected; `CHANGELOG.md` in Scope-Paths and E-08. |
| F10 | LOW | IN-SCOPE | R7 / R4 / Cross-plan and tests | .aw/records/plans/pending/20261102-metastore-09-30foh-yen29-move-runner-gate-hook-and-module-reads-onto-artifact-meta-an.ipd.md:88-89; agent_workflows/attention.py:3967 colored-only legend; conftest.py:384 pops `AW_CONFIG_DIR` | No cross-reference to `30foh-yen29`, which ports the same function. The legend test and host test would silently fail to exercise their paths without `--color` and an in-test `AW_CONFIG_DIR`. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | Scope check notes `30foh-yen29`; E-05 groups 5 and 6 specify `--color` and in-test `AW_CONFIG_DIR`. |
| F11 | LOW | IN-SCOPE | S5 / Carriers | plan `## Deferred / out of scope` rows 1-4; `aw ipd lint --phase review-finalize` `check.ipd-uncarried-obligation` | The deferred rows named no durable carrier, so once the plan executed they would vanish from `aw attention` with no record. | C:Low;U:Low;S:Low;F:Low;Overall:Low | FIXED | Rows 1 and 2 carry `- Carrier: 73zeb-gar31` and `- Carrier: 46pir-taf44`; rows 3 and 4 carry `- Carrier-Declined:` with the reason (work already done outside the plan; a deliberate, user-visible design limit). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D1 | How is a human-attested approval commit recognized? | By the committed blob: `Status: approved` and newest history record `approved` or `same-status` with `--by-human` in the actor | A commit subject prefix or trailer | `_offer_self_commit` and hand commits use no fixed subject; OQ-01 delegates the mechanism to implementation provided only genuine `--by-human` approvals count | yes |
| D2 | Does an uncommitted approval clear self-staleness? | No; it clears once committed | Read the working tree as a baseline | The ipd-spec defines the advisory from git history; one source of truth | yes |
| D3 | What confirms a stale bulk approval non-interactively? | A new `--accept-stale` flag | `--yes`; `--force` | `--yes` is mandatory for all agent/json mutations, and `--force` already carries other meanings | yes |
| D4 | Does `aw show stale-reviews` accept selectors? | No, in this plan | Positional selectors | Selector unification is owned by `46pir-taf44`; narrowing is available through `aw att -t plan --stale-review <selector>` | yes |
| D5 | Where does the hint host come from? | The user-local `default_runner`, falling back to `oc` | `project.json` `enabled_hosts` | `enabled_hosts` lists three hosts and no default | yes |

## Round 2

This re-review ran at HEAD `1c718b23b7888c3860c5f3728ecf725975b6f293` in an isolated review-sweep lane worktree after `34pis-dup46` was demoted `approved -> to-review` following the `metadata-v2` cutover (`45xew-rij49`) and subsequent codebase changes. The target plan `.aw/records/plans/pending/20261122-rereviewux-01-34pis-dup46-clear-review-staleness-on-human-approval-and-add-aw-show-sta.ipd.md` was committed and clean at turn start, so no pre-review snapshot commit was needed. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0; 0 errors, 0 warnings, 5 info: `IPD-Z602`, `IPD-Z603` x2, `IPD-C802` x2 boilerplate).

AW-TIER: complex

### Step T

1. Yes: the plan amends two specs (`37fer-pey79` and `76hik-sih74`), adds a new override key (`"accept-stale"`) to `artifact_meta.SUPPORTED_OVERRIDES`, and adds public CLI surfaces (`aw show stale-reviews [--diff]`, `aw att --stale-review`, `aw set --accept-stale`).
2. Yes: it defines what a committed `--by-human` metadata-log event clears, registers a new metadata-log override token in `artifact_meta.py`, and deletes local state files under `.aw/state/review-basis/`.
3. Yes: 8 E-items across 3 task groups touching 13 work Scope-Paths (9 production modules, 1 test file, 2 specs, and `CHANGELOG.md`).
4. No: prior `scope_paths` omitted `agent_workflows/artifact_meta.py`, which must register `"accept-stale"` in `SUPPORTED_OVERRIDES`; added via `artifact_meta.append` during this review.
5. Yes: an unsound metadata-log baseline check or stale SQLite cache invalidation either hides real post-approval edits or fails to clear staleness after human approval; conflating basis-file existence with basis-staleness falsely blocks bulk approval on clean plans.

AW-TIER: complex

### Step R1

- Checked: `agent_workflows/plan_readiness.py` (`review_staleness_from_texts` lines 1694-1793, persistent SQLite `review_staleness_cache` + incremental `head_moved_groups` `git log --grep=^plan-review:` lines 2212-2280, cold-miss `git log --grep=^plan-review:` + `git cat-file --batch` + `artifact_meta.read_at` lines 2469-2622); `agent_workflows/artifact_meta.py` (`SUPPORTED_OVERRIDES` lines 110-117, `validate_envelope` lines 630-642, `read_at` lines 7325-7430, `append` lines 8025-8085); `agent_workflows/attention_contract.py` (verified `history_block` and `newest_history_record` do not exist); `agent_workflows/review_basis.py` (`basis_dir` line 34, `stale_bases(prune=True)` lines 187-307); `agent_workflows/status_set.py` (`same_status_message_is_duplicate` lines 1447-1512, `_prepare_status_change` lines 1707-2305 including `aw oc review` at 1886 and `event_overrides` at 1908-1938, `apply_status_change` lines 2308-2439, `_RETRY_FLAG_ALLOWLIST` lines 2452-2477, `_offer_self_commit` line 2715, `run_set_command` refusal/dry-run/`--yes` gate lines 3756-4515); `agent_workflows/check_engine.py::check_ipd_review_stale` (line 4646); `agent_workflows/ipd_lint.py` (`leaf_action_blocks` lines 1206-1240, `_review_stale_advisory` line 3471); `agent_workflows/cli.py` (`p_ipd_set` 2492, `p_show` 5269, `p_set` 5877, `_run_show` 14518-14635 including `_run_show_meta` at 14541); `agent_workflows/command_surface.py` (`show` 221, `next` 348, `set` 735, `ipd set` 1087); `agent_workflows/renderers.py::JsonRenderer` (lines 370-377); `agent_workflows/attention.py` (`scan()` staleness at 2168-2191, legend at 5685-5688, `run_attention_command` `use_db_first` filters and deferred staleness block at 6958-7156); `agent_workflows/runner_profiles.py` (`RunnerProfileError` 491, `default_runner` 571, `load` 1253); `agent_workflows/specs.py::run_note` (lines 1215-1270); both specs (`37fer-pey79` line 46, `76hik-sih74` lines 660-669, verified neither has a `## Workflow history` heading); `CHANGELOG.md` (`## 2.0.0 (pending)` and line 108); `tests/test_review_staleness_advisory.py`, `tests/test_readers_check_engine.py`, `tests/test_cli_show.py`, `tests/test_group_verb_policy.py`, `conftest.py` (lines 405, 467, 470); related records via `aw show` (`30foh-yen29` executed, `73zeb-gar31` graduated, `46pir-taf44` graduated, `15vom-fum68` pending with `executed:34pis-dup46`).
- Found `PR-201` (BLOCKER), `PR-202` (HIGH), `PR-203` (HIGH), `PR-204` (HIGH), `PR-205` (HIGH), `PR-206` (HIGH), `PR-207` (MEDIUM), and `PR-208` (LOW); all fixed in place.

### Step R2

- Checked: E/V 1:1 bijection (`E-01..E-08` <-> `V-01..V-08`, unchanged IDs and checkboxes), dependency order (`E-01 -> E-02 -> E-06`, `E-01/E-02 -> E-03`, `E-01 -> E-04`, `E-07` independent, all -> `E-05` & `E-08`), updated `scope_paths` (14 total / 13 work paths, all verified present on disk), `item_dependencies` (`none`), concrete and satisfiable evidence in every `V-*` (replaced unsatisfiable legacy `## Workflow history` head demands in `V-02` and `V-08` with `aw show <id6> --history`, and aligned `V-03`, `V-04`, `V-06` with post-cutover code paths), and execution contract in the gate (declaration-style scope fence, honesty rule, path-scoped `aw commit 34pis-dup46`, never-push, no hand-`git mv`, conditional runner/executor `aw ipd finalize` ownership).

### Step R3

- Checked (full form): metadata-v2 attestation integrity, closed-vocabulary override enforcement, read-only state safety, and output leakage. Requiring a qualifying approval commit `C` to have actually modified `<log_rel>` AND its final `append` group to carry `"by_human": true` with `transition(to="approved")` or `note` prevents a later `.ipd.md`-only edit commit from inheriting an older approval's unchanged log blob and silently clearing staleness. Registering `"accept-stale"` in `artifact_meta.SUPPORTED_OVERRIDES` preserves `validate_envelope`'s closed-vocabulary guarantee. Using `review_basis.stale_bases(repo, prune=False)` in E-02, E-03, and E-06 ensures read-only and refused paths never delete `.aw/state/review-basis/*.json`. `rereview_host()` emits only `"oc"` or `"agy"` and catches `(RunnerProfileError, OSError)`.

### Step R4

- Checked: correctness and data integrity (metadata-v2 companion log matching, SQLite `review_staleness_cache` `HEAD`-advance invalidation when committing an already-cached uncommitted approval, `review_contract_diff` handling metadata-v2 `scope_paths`, `attention.py` DB-first and list-mode ordering for `--stale-review`, true `stale_bases(prune=False)` basis-staleness predicate), anti-regression (preserving single-plan stderr stale advisory pinned by `tests/test_review_staleness_advisory.py::TestFourSurfaces::test_ipd_set_approved_human_and_agent_modes` and `CommandResult` JSON/agent rendering pinned by `tests/test_cli_show.py`), right-sizing (each E-item remains one cohesive concern executable in one focused pass), and spec/doc sync (`37fer-pey79`, `76hik-sih74`, `CHANGELOG.md` under `## 2.0.0 (pending)` with zero em/en dashes).

### Step R5

- Checked through all eight personas (QA/QC, testing/regression, UI/UX, architect, software engineer, power user, novice, stakeholder): caught the post-cutover metadata-v2 regressions that would have caused every E-01, E-02, E-03 (`--diff`, `--format json`), E-04 (DB-first & `--id6`), E-06 (`SUPPORTED_OVERRIDES` crash & false-positive basis guard), and V-02/V-08 check to fail at execution time.

### Step R6

- Checked: decomposition assessment re-evaluated at 8 E-items and 13 work Scope-Paths (14 total). No split is recommended: all eight items serve one cohesive feature, E-02/E-03/E-05/E-06/E-08 depend on E-01's baseline rule, every E-item is right-sized to one concern, and downstream `15vom-fum68` (Set `cliverbs`, Order 02) already depends on `executed:34pis-dup46`. Updated the gate's cohesion rationale with the accurate 13 work Scope-Paths count.

### Step R7

- Checked: `34pis-dup46` is the sole plan in Set `rereviewux` (no orchestrator or siblings). Cross-Set consistency checked against `30foh-yen29` (now `executed`, already ported `review_staleness_index` onto metadata-v2), `73zeb-gar31` (graduated into Set `cliverbs`), `46pir-taf44` (graduated into Set `selectors`), and downstream `15vom-fum68` (Set `cliverbs`, Order 02, `to-review`, declaring `executed:34pis-dup46` and extending `aw show stale-reviews` with normalized selector flags and the hybrid `p_show` subparser router). Preserving `aw show stale-reviews [--diff]`'s exit codes and `CommandResult` contract keeps `15vom-fum68`'s handoff clean.

### Proofreading

Checked the complete revised plan against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md` and Section 11.1 code-citation rules.

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `Scope`, `Scope check`, `Required tests / validation` | Omitted `agent_workflows/artifact_meta.py`; described `30foh-yen29` as future work and `73zeb-gar31`/`46pir-taf44` as ungraduated | Added `agent_workflows/artifact_meta.py` (13 work Scope-Paths, 14 total); updated `30foh-yen29` (`executed`), `73zeb-gar31`/`46pir-taf44` (`graduated`), and downstream `15vom-fum68` (`executed:34pis-dup46`) | `PR-202`, `PR-207` |
| `Goal` and Mermaid diagram | Cited legacy git-text staleness only; diagram omitted metadata log | Defined self-stale over metadata-v2 `Scope-Paths` + E/V blocks and basis-stale via `review_basis.stale_bases`; aligned diagram edge label with text | `PR-201`, `PR-208`, Technical Writing req 12(d)-(e) |
| `E-01` & `V-01` | Inspected `.ipd.md` `- Status:` and nonexistent `attention_contract.history_block`/`newest_history_record`; ignored SQLite `head_moved_groups` cache | Metadata-v2 `<sha>:<log_rel>` matching (commit must modify `<log_rel>`, status `approved`, final `append` group `by_human: true` with `transition` or `note`), legacy fallback, and dropping `--grep=^plan-review:` from both incremental and cold-miss `git log` | `PR-201` |
| `E-02` & `V-02` | Checked `basis_dir` existence; demanded legacy `## Workflow history` head on disk | Uses `review_basis.stale_bases(repo, prune=False)` for basis-staleness; writes metadata-v2 `note` event; preserves single-plan stderr warning; `V-02` inspects `aw show <id6> --history` | `PR-203`, `PR-206` |
| `E-06` & `V-06` | Checked `basis_dir` existence; wrote legacy actor only; cited bare `status_set.py ~3888` | Registers `"accept-stale"` in `artifact_meta.SUPPORTED_OVERRIDES`, records in `event_overrides` + `_RETRY_FLAG_ALLOWLIST`, uses `stale_bases(prune=False)`, places guard after `(a)`-`(g)` and skipped on `--dry-run`, replaces line number with `path::Symbol` | `PR-202`, `PR-203`, `PR-208` |
| `E-03` & `V-03` | `review_contract_diff` ignored metadata-v2 `scope_paths`; dispatched after `_run_show_meta`; demanded bare JSON list | Adds `reviewed_scope_paths`/`current_scope_paths` to `review_contract_diff`; dispatches `stale-reviews` before `_run_show_meta` (refusing `--history` with exit 2); emits `CommandResult(..., data={"rows": rows})` via `get_renderer(ctx).emit(res, ctx)` | `PR-204` |
| `E-04` & `V-04` | Filtered `review_stale` before DB-first enrichment and skipped list mode | Runs `use_db_first` staleness enrichment when `not is_list_mode or stale_review_filter` before filtering, prunes drift, and tests `--stale-review --id6` | `PR-205` |
| `E-05` & `E-07` | Missed cache-invalidation, `.ipd.md`-only post-approval edit, clean-basis-file, `--id6` list mode, and `OSError` fallback cases | Added explicit test coverage for all post-cutover edge cases and `(RunnerProfileError, OSError)` catch in `rereview_host` | `PR-201`..`PR-205` |
| `E-08`, `V-08`, `Project conventions`, `Gate` | Demanded legacy `## Workflow history` heads on specs, legacy `- Status: approved` in gate, and miscounted 10 work Scope-Paths | Uses `aw show 37fer-pey79 --history` / `aw show 76hik-sih74 --history`, updates `37fer-pey79` text for metadata-v2 logs, names `## 2.0.0 (pending)` in `CHANGELOG.md`, refreshes conventions, updates gate to 13 work Scope-Paths | `PR-206`, `PR-207`, `PR-208` |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step S5

- Checked: `OQ-01` (`Blocking: no`, `Status: resolved`) preserved with updated post-cutover rationale citing metadata-v2 companion-log inspection (`D-1`). All Round 2 design refinements (`D-1..D-5`) are grounded in repository code and approved specs (`45xew-rij49`, `37fer-pey79`, `76hik-sih74`) and are `Reversible: yes`. All deferred rows carry valid `Carrier` (`73zeb-gar31`, `46pir-taf44`) or `Carrier-Declined`. Zero findings remain OPEN or DEFERRED, and zero human-owned questions remain.

### Pass 2

- Re-read the revised plan end to end after updating `scope_paths` via `artifact_meta.append` and replacing two accidental em dashes in `E-03`. Verified zero residual superseded tokens (`attention_contract.history_block`, `~3888`, `will later port`, `10 work Scope-Paths`, `basis_dir` existence, bare JSON list, legacy `## Workflow history` heads). Re-ran `aw ipd lint --phase review-finalize --agent`: `outcome: clean`, `exit: 0`, 0 errors, 0 warnings, 5 info (`IPD-Z602`, `IPD-Z603` x2, `IPD-C802` x2 boilerplate).
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-201 | BLOCKER | IN-SCOPE | R1 / R4 / Metadata-v2 baseline & cache | agent_workflows/plan_readiness.py:2237-2260,2472-2497,2570-2591 `plan_readiness.review_staleness_index`; agent_workflows/artifact_meta.py:8047-8061 `artifact_meta.append`; agent_workflows/attention_contract.py (no `history_block`/`newest_history_record`); plan E-01 | E-01 targeted pre-cutover `.ipd.md` `- Status:` / `## Workflow history` via nonexistent `attention_contract` helpers, which never match post-cutover metadata-v2 plans (whose `--by-human` events live in `.aw/records/meta/<id6>.jsonl` and whose re-affirmations do not modify `.ipd.md`). Additionally, `review_staleness_index`'s incremental `head_moved_groups` check filters with `--grep=^plan-review:`, so committing an already-cached uncommitted approval under another subject would never invalidate the SQLite cache. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote E-01 and V-01 for metadata-v2 companion logs (commit must modify `<log_rel>`, replay to `approved`, and have final `append` group carrying `by_human: true` with `transition(to="approved")` or `note`, preventing `.ipd.md`-only edits from hijacking unchanged log blobs), kept legacy fallback via `artifact_meta.history_records`, and removed `--grep=^plan-review:` from both incremental and cold-miss `git log` checks. |
| PR-202 | HIGH | UNDER-SCOPE | R1 / R3 / Metadata-v2 override schema | agent_workflows/artifact_meta.py:110-117 `SUPPORTED_OVERRIDES`, 635-641 `validate_envelope`; agent_workflows/status_set.py:1908-1938 `_prepare_status_change`, 2452-2477 `_RETRY_FLAG_ALLOWLIST`; plan E-06, `scope_paths` | E-06 recorded `--accept-stale` only in the legacy `actor` string (not persisted in metadata-v2 JSONL logs); passing `"accept-stale"` in `event_overrides` raises `ValueError("unknown override 'accept-stale'")` unless registered in `artifact_meta.SUPPORTED_OVERRIDES`. `_RETRY_FLAG_ALLOWLIST` also omitted `--accept-stale`, and `agent_workflows/artifact_meta.py` was missing from `scope_paths`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `agent_workflows/artifact_meta.py` to `scope_paths` (via `artifact_meta.append`), `Scope`, `Required tests / validation`, and E-06; specified registering `"accept-stale"` in `SUPPORTED_OVERRIDES`, appending to `event_overrides` and `_RETRY_FLAG_ALLOWLIST`, and verifying logged `overrides` in V-06. |
| PR-203 | HIGH | IN-SCOPE | R1 / R4 / Basis-staleness predicate | agent_workflows/review_basis.py:187-307 `review_basis.stale_bases`; plan E-02, E-06 | E-02 and E-06 used `basis_dir(repo)/<id6>.json` existence as the basis-stale predicate. Every plan reviewed under `--review-unreviewed-deps` has a basis file even when its prerequisite never changed, so file existence falsely triggers E-06's bulk-stale refusal on clean plans (with no stale reason) and falsely writes re-affirmations in E-02. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated E-02 and E-06 to evaluate basis-staleness via `review_basis.stale_bases(repo, prune=False)` filtered by consumer `id6` (providing true staleness and `StaleBasis.reason` strings without pruning), while keeping `clear_basis` on `--by-human` approval/re-affirmation and preserving the single-plan stderr advisory warning. |
| PR-204 | HIGH | IN-SCOPE | R1 / R4 / CLI & diff contract | agent_workflows/plan_readiness.py:1694-1718 `review_staleness_from_texts`; agent_workflows/cli.py:14539-14588 `_run_show`; agent_workflows/renderers.py:370-377 `JsonRenderer`; tests/test_cli_show.py; plan E-03, V-03 | `review_contract_diff` ignored metadata-v2 `scope_paths` (stored in `.aw/records/meta/<id6>.jsonl`), `_run_show` dispatches `--format json`/`--history` to `_run_show_meta` before selector lookup (breaking `aw show stale-reviews --format json`), and E-03 required a bare top-level JSON list instead of `aw show`'s `CommandResult` / `aw.agent/v1` envelope (`data={"rows": rows}`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated E-03 and V-03 to pass optional `reviewed_scope_paths`/`current_scope_paths` to `review_contract_diff`, dispatch `stale-reviews` before `_run_show_meta` (exiting 2 on `--history`), and emit `CommandResult(..., data={"rows": rows})` via `get_renderer(ctx).emit(res, ctx)`. |
| PR-205 | HIGH | IN-SCOPE | R1 / R4 / Attention DB-first & list mode | agent_workflows/attention.py:6958-7156 `attention.run_attention_command`; plan E-04, V-04 | E-04 placed the `--stale-review` filter right after type/selector filters, but in the default metadata-v2 `use_db_first` path `review_staleness_index` does not populate `it.review_stale` until lines 7120-7155 and is skipped entirely in `is_list_mode` (`--id6`, `--paths`, `--filenames`), so filtering earlier would always return zero plans. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated E-04 and V-04 to run the `use_db_first` staleness enrichment whenever `not is_list_mode or stale_review_filter` before filtering, prune `drift` with `prune_drift_to_selection`, and test both board mode and `--id6` list mode. |
| PR-206 | HIGH | IN-SCOPE | R2 / Satisfiable evidence | .aw/records/specs/implemented/20260726-ipdauthor-01-37fer-pey79-ipd-spec.spec.md (no `## Workflow history` heading); .aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md (no `## Workflow history` heading); agent_workflows/specs.py:1255 `specs.run_note`; plan V-02, V-08, Gate | V-02 and V-08 demanded pasting `## Workflow history` heads from disk, which no longer exist after `metadata-v2` (history lives in `.aw/records/meta/<id6>.jsonl`), making both V-items unsatisfiable; the Gate also cited legacy `- Status: approved`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated V-02 and V-08 to verify history via `aw show <id6> --history` (`aw show 37fer-pey79 --history`, `aw show 76hik-sih74 --history`), aligned E-08's `37fer-pey79` text with companion-log storage, and updated the Gate to reference status `approved` in `aw show 34pis-dup46`. |
| PR-207 | MEDIUM | IN-SCOPE | R1 / R7 / Cross-plan & scope counts | `aw show 30foh-yen29` (`executed`); `aw show 73zeb-gar31` (`graduated`); `aw show 46pir-taf44` (`graduated`); `aw show 15vom-fum68` (`item_dependencies: executed:34pis-dup46`); `aw show 34pis-dup46` (13 work Scope-Paths); plan `Scope check`, `Deferred`, `Gate` | `Scope check` described executed plan `30foh-yen29` as future work, `Deferred` did not note graduation into `cliverbs` (`15vom-fum68` directly depends on `executed:34pis-dup46`) and `selectors` (`13nor-yaz62`), and the Gate miscounted work Scope-Paths as 10 instead of 13. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `Scope check`, `Deferred / out of scope`, `Review decisions`, and the Gate's cohesion rationale with accurate live statuses, downstream `15vom-fum68` handoff note, and 13 work Scope-Paths (14 total). |
| PR-208 | LOW | IN-SCOPE | P / R1 / Citations & technical writing | plan E-06 (`status_set.py ~3888`, now line 4274); `Project conventions discovered`; `Goal` Mermaid diagram; `E-08` CHANGELOG section | Bare line-number hint drifted, `Project conventions discovered` described pre-cutover caching/history mechanics, the Mermaid diagram omitted metadata-log context, and E-08 did not name `## 2.0.0 (pending)` in `CHANGELOG.md`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced bare line numbers with `path::Symbol` citations, refreshed `Project conventions discovered` to match post-cutover modules, synced the Mermaid diagram with text, and named `## 2.0.0 (pending)` in E-08. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How does E-01 recognize a committed `--by-human` approval commit in metadata-v2? | Require the commit to have modified `.aw/records/meta/<id6>.jsonl`, replay to `approved`, and carry `by_human: true` with `transition(to="approved")` or `note` in its final `append` group (with legacy bullet-format fallback when no log exists) | Check only `<sha>:<log_rel>` state without requiring the commit to have modified `<log_rel>`; match commit subjects | `agent_workflows/artifact_meta.py:8047-8061`, `agent_workflows/status_set.py:1996-2170`; requiring `<log_rel>` modification prevents a later `.ipd.md`-only edit commit from inheriting an older approval's unchanged log blob | yes |
| D-2 | How should `review_staleness_index` invalidate its persistent SQLite cache on `HEAD` advance? | Drop `--grep=^plan-review:` from both `head_moved_groups` (`<prev_head>..<head>`) and cold-miss `git log` over `git_query_paths` | Keep `--grep=^plan-review:` on `head_moved_groups` | `agent_workflows/plan_readiness.py:2237-2260`; committing an already-cached uncommitted approval under `chore(plans): set status approved` advances `HEAD` without changing file mtimes/sizes, so `--grep=^plan-review:` would serve stale cache hits indefinitely | yes |
| D-3 | How should E-02 and E-06 determine whether a plan is basis-stale? | Call `review_basis.stale_bases(repo, prune=False)` filtered by consumer `id6` | Check `basis_dir(repo)/<id6>.json` file existence | `agent_workflows/review_basis.py:187-307`; basis files exist for clean non-stale provisional reviews too, whereas `stale_bases(prune=False)` returns only genuinely stale records with their reason strings | yes |
| D-4 | How should `aw show stale-reviews` render `--json`, `--agent`, and `--format json`? | Emit `CommandResult(command="show", status="clean", exit_code=0, ..., data={"rows": rows})` through `get_renderer(ctx).emit(res, ctx)` (dispatched before `_run_show_meta`) | Emit a bare top-level JSON list | `agent_workflows/cli.py:14539-14588`, `agent_workflows/renderers.py:370-377`, `tests/test_cli_show.py`; keeps `aw show` uniform across all views and compatible with downstream `15vom-fum68` | yes |
| D-5 | Should `34pis-dup46` be split into a multi-plan Set given 13 work Scope-Paths? | Keep as one cohesive plan | Split into an Order 00 orchestrator and child plans | All 8 E-items deliver one feature anchored on E-01, each E-item is right-sized to one concern, and downstream `15vom-fum68` already declares `executed:34pis-dup46` | yes |
