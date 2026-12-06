---
subject: 65ruq-ren27
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/65ruq-ren27.jsonl; use aw show 65ruq-ren27; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 65ruq-ren27

## Round 1

This review ran non-interactively in an isolated review-sweep lane worktree (run `run-20261124T195117Z-1319864`, HEAD `a98989734`). The target plan `.aw/records/plans/pending/20261121-awmetarepair-01-65ruq-ren27-verify-aw-meta-repair-subparser-description-and-required-lea.ipd.md` was committed and unmodified (last commit `512763389`), so no pre-review snapshot commit was made. Before edits, `aw ipd lint --phase author --agent` returned `clean` with two `IPD-C802` info advisories (em dashes in the runtime-demonstration reachability rule sentence). After edits, it returned `clean` with zero findings.

The review read backlog item `86qob-nim46` (graduated, `Work-Kind: bug`, `Blocks-Release: next`), `agent_workflows/cli.py::_build_parser` (`p_meta_repair`), `tests/test_cli.py::SubcommandDescriptionTests.test_every_subparser_has_fuller_description`, `tests/test_usage_refusal_agent_record.py::test_exclusion_set_size_and_members` and `_discover_required_arg_leaves`, and the markers on the four test modules the plan runs. Measured at review HEAD:

- `git merge-base --is-ancestor 0cb279ae0c1f2778e89b862ea80cb80f555ef733 HEAD` exits 0; `0cb279ae0` is dated `2026-11-21 00:11:45 -0500`, after `6de2e014d` (`2026-11-20 23:51:17 -0500`).
- `test_exclusion_set_size_and_members` asserts `len(REQUIRED_LEAVES) == 72`, not `70`. `git log -S'== 72'` names `6be40f11b` (`feat(76wad-sax64): add dormant aw reviews record and aw walkthrough new`). `REQUIRED_LEAVES` has 72 entries and contains `"meta repair"`.
- `meta repair` description is 280 characters against a 92-character help; `meta` is 201 against 62 (the plan said 278 and 206).
- `python3 -m pytest -o addopts="" -p no:randomly -n 0 tests/test_cli.py -k SubcommandDescriptionTests`: `2 passed, 63 deselected in 0.29s`.
- `python3 -m pytest -o addopts="" -p no:randomly -n 0 tests/test_usage_refusal_agent_record.py -k "test_exclusion_set_size_and_members or (test_required_arg_leaf_modes and meta)"`: `2 passed, 185 deselected in 0.23s`.
- `--collect-only` of the plan's `tests/test_shared_flag_honored.py -k "... and meta"` selector collects exactly 1 test.
- Only `tests/test_cli.py` is slow-marked; `tests/test_meta_repair_cli.py` is core-marked, and the other two carry no module marker, so the plan's plain `python3 -m pytest <paths>` commands run them.

`AW-TIER: simple`
`AW-REVIEW: DONE`

### Step T

1. No: the plan changes no spec, interface, or contract; it edits only itself.
2. No: it touches no guard module and writes no code.
3. No: 3 E-items in one task group, all verification commands.
4. Yes: `- Scope-Paths:` names only the plan file.
5. No: a mistake loses nothing; the plan stops and reports on any failure rather than editing code.

Tier: simple.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Concern | Implied the count stays `70` | Notes `6be40f11b` raised the pinned total to `72` with `meta repair` still a member | PR-001 |
| Short-Description | "REQUIRED_LEAVES=70" | "REQUIRED_LEAVES count" | PR-001 |
| Goal | "keeps `REQUIRED_LEAVES` at `70`" | Keeps `meta repair` counted; the pinned total is `72` | PR-001 |
| E-02 expected outcome | Silent on the total | A pass at a total other than `70` is expected, not drift | PR-001 |
| E-03 and V-03 | Ran pre-transition lint inside the item it gates; repo-wide `git status --short` | Lint moved to the gate; `git status --short -- agent_workflows tests` must be empty | PR-002, PR-003 |
| Project conventions, F-02, F-03 | 278/206 characters; count `70` | 280/201 measured; history through `72` | PR-001, PR-004 |
| Ordered changes 3, flowchart, Required tests | `aw ipd lint` among the E-03 gates | Lifecycle gate listed separately | PR-002 |
| Deferred row 1, OQ-01, Spec sync | Stated `== 70` as current | States it is now `== 72` | PR-001 |
| Validation rule sentence | Two em dashes | Commas and parentheses | `IPD-C802` |
| POST-GATE LIFECYCLE | Finalize without `aw ipd begin` | Runner owns begin and finalize; a standalone executor runs begin, then the evidence commit, then finalize | PR-002 |

#### Issues

- None remaining. Lint reports zero findings after revision; the plan contains no em or en dashes.

### Step Q

- Checked: what the change could break and what depends on it. The plan edits no code, so it can break nothing at runtime; the risk is a false verdict. Two paths led there. First, the plan pinned `REQUIRED_LEAVES` at `70` in its Goal and Short-Description while HEAD pins `72`, so an executor reading the Goal literally could report a regression on a passing test, or "fix" it back to `70` (PR-001). Second, E-03 required `aw ipd lint --phase pre-transition` to report `conforming` while E-03 itself is still `pending`, which that lint refuses, so the item could never be marked performed in order (PR-002). E-03's repo-wide `git status --short` would also show the plan file the executor is required to edit, plus lane-runner state, so "zero edits" was not checkable as written (PR-003). The character counts were off by a few characters (PR-004); the test's `len(desc) > len(hlp)` condition holds either way.
- Checked: the `0cb279ae0` ancestry and timeline claims, the test selectors (each collects the tests the plan names), the `-o addopts=""` requirement for slow-marked `tests/test_cli.py`, and backlog `19nim-guc50` (exists) for the deferred thorough-suite row. All hold.

### Step S5

- Checked: no question needs a human. OQ-01 stays resolved (verify only); its rationale now cites the current count.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | Correctness of the verification target | `tests/test_usage_refusal_agent_record.py::test_exclusion_set_size_and_members` asserts `== 72`; `git log -S'== 72'` names `6be40f11b` (`76wad-sax64`); `REQUIRED_LEAVES` has 72 entries including `meta repair` | The Goal and Short-Description say the count stays `70`, which is false at HEAD and invites a false regression report or a wrong edit. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Goal, Concern, Short-Description, E-02, F-03, Deferred, and OQ-01 verify membership of `meta repair` and accept the pinned total. |
| PR-002 | MEDIUM | IN-SCOPE | Lifecycle | Pre-transition lint refuses a `pending` E-item; `aw ipd finalize --help` validates a matching `aw ipd begin` receipt | E-03 ran the lint that gates E-03 itself, and the gate ordered finalize without begin. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Lint moved to the gate's POST-GATE LIFECYCLE clause, with runner-owned begin/finalize or begin, evidence commit, finalize by hand. |
| PR-003 | LOW | IN-SCOPE | V reachability | The executor must edit the plan file (in Scope-Paths); a lane also writes runner state | "`git status --short` shows zero edits to Python source or test files" was not checkable from repo-wide output. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 and V-03 use `git status --short -- agent_workflows tests`, which must print nothing. |
| PR-004 | LOW | IN-SCOPE | Reference accuracy | In-process measurement: `meta repair` description 280, `meta` description 201 | The plan cited 278 and 206 characters. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Conventions and F-02 carry the measured values. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | What should the plan verify about `REQUIRED_LEAVES`? | That `meta repair` is a member and the pinned assertion passes | Require the total to equal `70` (rejected: false at HEAD after `6be40f11b`) | PR-001 measurement | yes |
| D-2 | Review tier | simple | standard (rejected: every Step T answer except 4 is no, and the plan edits no code) | Step T answers | yes |

### Plans reviewed and not reviewed

- ELIGIBLE: 65ruq-ren27 (reviewed; APPROVE WITH REVISIONS APPLIED; PR-001..PR-004 FIXED)
- NOT REVIEWED: (none)


## Round 2

This re-review ran non-interactively in an isolated review-sweep lane worktree (run `run-20261204T173847Z-3288032`, HEAD `d4010678d`) after `65ruq-ren27` was demoted from `approved` to `to-review` (`stale-review`, commit `9cfcdd271`) following the `metadata_schema: 2` cutover (`aw migrate metadata`, `2026-12-03T23:51:24Z`). The target plan `.aw/records/plans/pending/20261121-awmetarepair-01-65ruq-ren27-verify-aw-meta-repair-subparser-description-and-required-lea.ipd.md` was committed and unmodified, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (`exit: 0`, `findings: 0`).

All empirical claims were re-verified against HEAD `d4010678d`:

- `git merge-base --is-ancestor 0cb279ae0c1f2778e89b862ea80cb80f555ef733 HEAD` exits `0`; commit dates for `6de2e014d`, `0cb279ae0`, `6be40f11b`, `92a2865db`, and `b61073951` match the plan.
- `agent_workflows/cli.py::_build_parser` keeps `p_meta_repair` at a 280-character `description=` against a 92-character `help=`, and `p_meta` at 201 against 62; `aw meta repair --help` prints the multi-line description.
- `tests/test_cli.py` retains `pytestmark = pytest.mark.slow`, collects `65` tests with `-o addopts=""`, and `python3 -m pytest -o addopts="" tests/test_cli.py -k "SubcommandDescriptionTests" -v` passes (`2 passed, 63 deselected in 1.05s`).
- `tests/test_usage_refusal_agent_record.py` has no slow or livecorpus module markers, collects `187` tests, pins `assert len(REQUIRED_LEAVES) == 72` with `"meta repair"` present, and `python3 -m pytest -o addopts="" tests/test_usage_refusal_agent_record.py -k "test_exclusion_set_size_and_members or (test_required_arg_leaf_modes and meta)" -v` passes (`2 passed, 185 deselected in 0.22s`).
- `tests/test_meta_repair_cli.py` retains `pytestmark = pytest.mark.core` (`7` tests collected); `tests/test_shared_flag_honored.py` has no module marker and `-k "test_parser_usage_refusal_fields_honored_required_leaves and meta"` collects `1` test.
- `aw sanitize --agent` exits `0` with `"outcome":"clean"` (`findings: 0`).
- Backlog `86qob-nim46` (`work_kind: bug`, `blocks_release: next`) remains `graduated`; backlog `19nim-guc50` remains `graduated` with child plan `89sek-bur83` still `to-review` in `pending/`; `docs/cli-output-contract.md` Section 15 and `CHANGELOG.md` document `aw meta repair <id6> [--apply] [--confirm]`.

`AW-TIER: simple`
`AW-REVIEW: DONE`

### Step T

1. No: the plan is verification-only and changes no spec, public CLI interface, output format, file format, or contract.
2. No: it edits no code or guard modules (it runs `aw sanitize --agent` read-only).
3. No: 3 execution items (`E-01`..`E-03`) in 1 task group, all verification commands.
4. Yes: `scope_paths` in `.aw/records/meta/65ruq-ren27.jsonl` (inspected with `aw show 65ruq-ren27`) lists only `.aw/records/plans/pending/20261121-awmetarepair-01-65ruq-ren27-verify-aw-meta-repair-subparser-description-and-required-lea.ipd.md`.
5. No: the plan performs read-only verification and stops on any failure rather than modifying source or test files, so a mistake cannot lose data or break code.

Tier: simple.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Concern | Legacy bullet names ``(`Work-Kind: bug`, `Blocks-Release: next`)`` | Metadata-v2 field names (`work_kind: bug`, `blocks_release: next` in `.aw/records/meta/86qob-nim46.jsonl`, inspected with `aw show 86qob-nim46`) | PR-005 |
| Scope | Clause (3) bundled `aw ipd lint` inside E-03 alongside `python3 -m pytest` and `aw sanitize --agent` | Separates post-gate `aw ipd lint --phase pre-transition --agent` after every `V-*` reads `pass` | PR-006 |
| Scope check | Legacy `` `- Scope-Paths:` `` bullet reference | `scope_paths` in `.aw/records/meta/65ruq-ren27.jsonl` (inspected with `aw show 65ruq-ren27`) | PR-005 |
| V-02 | "the summary lines" (plural) for one pytest invocation | "the summary line" (singular) | PR-006 |
| Approval and execution gate | Legacy `` `- Status: approved` ``, `` `- Scope-Paths:` ``, and `` `- Blocks-Release: next` `` bullet references | Metadata-v2 fields `status: approved`, `scope_paths`, and `blocks_release: next` (in `.aw/records/meta/65ruq-ren27.jsonl`, inspected with `aw show 65ruq-ren27`) | PR-005 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | - | None remaining after revision. | - | - | - |

### Step Q

- Checked: what this change could break, what depends on it, and whether any cited code, test, or lifecycle contract drifted between Round 1 (2026-11-25) and Round 2 (2026-12-04). The plan edits no source or test files, so runtime risk is zero; backlog `86qob-nim46` (`blocks_release: next`) depends on `65ruq-ren27` reaching `executed/` to close via executed-carrier handoff. All code, git ancestry, test markers, `REQUIRED_LEAVES` count (`72`), subparser description lengths (`280 > 92`, `201 > 62`), and `aw sanitize --agent` claims still hold at HEAD `d4010678d`. Two minor consistency defects were found and fixed in place: five legacy metadata-v1 bullet references (`- Scope-Paths:`, `- Status: approved`, `- Blocks-Release: next`, `Work-Kind: bug`) left over after `aw migrate metadata` (`PR-005`), and `## Scope` clause (3) still listing `aw ipd lint` inside E-03's command group plus plural "summary lines" in `V-02` (`PR-006`).

### Step S5

- Checked: `OQ-01` remains `Status: resolved`, `Blocking: no`, `Owner: plan author`, backed by re-verified repository evidence. All three deferred rows carry `- Carrier-Declined:` rationales. No human decision is required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-005 | LOW | IN-SCOPE | Post-cutover metadata accuracy (Step P / Technical writing req. 4) | `.aw/config/project.json` (`metadata_schema: 2`), `.aw/records/meta/65ruq-ren27.jsonl`, and `65ruq-ren27` lines 12, 92, 144, 146, 152 | Five body passages still referenced legacy metadata-v1 bullets (`- Scope-Paths:`, `- Status: approved`, `- Blocks-Release: next`, `Work-Kind: bug`) removed by `aw migrate metadata`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced all five references with metadata-v2 field names (`scope_paths`, `status: approved`, `blocks_release: next`, `work_kind: bug`) and `.aw/records/meta/<id6>.jsonl` / `aw show <id6>` citations. |
| PR-006 | LOW | IN-SCOPE | Internal consistency (Step P / `_findings.md` 2.4) | `65ruq-ren27` `## Scope` line 16 vs `E-03` line 38; `V-02` line 130 | `## Scope` clause (3) still grouped `aw ipd lint` with `E-03` commands even though Round 1 (`PR-002`) moved pre-transition lint to the post-gate lifecycle clause; `V-02` used plural "summary lines" for a single pytest invocation. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Scope` clause (3) to separate post-gate `aw ipd lint --phase pre-transition --agent` after every `V-*` reads `pass`, and changed "summary lines" to "summary line" in `V-02`. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Update legacy metadata-v1 bullet references in the plan body after `metadata_schema: 2`? | Yes, replace with metadata-v2 field names and `aw show <id6>` citations | Leave legacy bullet names unchanged (rejected: those bullets no longer exist in the plan file and mislead an executor checking scope or status) | `.aw/config/project.json` (`metadata_schema: 2`), `.aw/records/meta/65ruq-ren27.jsonl`, `steps/t-tier.md`, `steps/r2-executability.md` | yes |
| D-2 | Review tier for Round 2 re-review | simple | standard (rejected: every Step T answer except 4 is no, and the plan edits no code) | Step T answers and `.aw/records/meta/65ruq-ren27.jsonl` (`scope_paths` lists only the plan file) | yes |

### Plans reviewed and not reviewed

- ELIGIBLE: 65ruq-ren27 (reviewed; APPROVE WITH REVISIONS APPLIED; PR-005..PR-006 FIXED)
- NOT REVIEWED: (none)
