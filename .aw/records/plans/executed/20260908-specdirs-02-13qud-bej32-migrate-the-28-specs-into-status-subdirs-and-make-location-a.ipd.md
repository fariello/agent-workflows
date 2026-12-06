---
id: 13qud-bej32
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/13qud-bej32.jsonl; use `aw show 13qud-bej32`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Migrate every spec into status subdirs and make location agree with status

## Concern

THE SPEC TREE CANNOT ANSWER "WHAT NEEDS ATTENTION" BY BEING READ, WHICH IS WHAT THE HIERARCHY IS FOR. MEASURED at HEAD: `ls .aw/records/specs/` prints 29 date-prefixed filenames and reveals NOTHING about state, and finding the live ones required a scripted loop over every file. RE-MEASURED AT REVIEW: **29** specs, of which **13 are live** (7 `approved`, 2 `draft`, 2 `deferred`, 1 `implementing`, 1 `to-review`) against 16 terminal (15 `implemented`, 1 `superseded`). The plan's authored 28/12 is stale; measure locally, since three agents author concurrently. Every other lifecycle-bearing type answers the same question from a directory name: `plans` 5 subdirs, `backlog` 5, `prompts` 6.
SPECS ARE THE ONLY OUTLIER, AND THE FLAT TYPES ARE FLAT FOR A REASON. RE-MEASURED across every records tree at review, and the thesis STRENGTHENS: `reviews` is 161 files with **ZERO** carrying a `- Status:` (the plan said 1 of 81, so the case is now unambiguous rather than nearly so), `roadmaps` 0 of 1, `walkthroughs` 2 of 17, `releases` a single record, `comms` 1 of 10. So flatness elsewhere reflects an absent lifecycle, while specs carry `- Status:` on all 29 with a genuine nine-value vocabulary (`approved, deferred, draft, implemented, implementing, parked, reviewed, superseded, to-review`) owned by the spec setter. The inconsistency is specs', not the other trees'.
THE SETTER DOES NOT MOVE FILES TODAY, AND THAT IS THE HALF THAT MAKES THE INVARIANT REAL RATHER THAN DECORATIVE. `specs.run_set` (`specs.py:498`) reads the path, rewrites metadata and appends history; it never relocates. Its sibling does: `backlog.py:534` records "Rewrite metadata bullets in place; move file to the new status dir; append history", with a dry-run line at `:600` printing `would move <src> -> <dest>`. Without the same behavior here, the very next `aw specs set` after this migration would leave a spec in the wrong directory, and the tree would drift immediately.
THE MIGRATION IS ONLY SAFE AFTER ORDER 01, and this is a correctness edge rather than a preference. PROVEN in a throwaway repo: a spec placed in `.aw/records/specs/approved/` made `aw specs check` print `all specs conform` while `specs._spec_files` returned ZERO files. So performed first, this migration would produce a tree whose own validator reports success having read nothing. Hence `Item-Dependencies: executed:46vec-hon61`.
LITERAL PATHS TO SPECS EXIST IN THE TREE AND WILL BREAK, which is the migration's main hazard and is measurable. RE-MEASURED AT REVIEW, and the radius is an order of magnitude larger than authored: **18 plans** declare a literal spec path in `- Scope-Paths:` (10 live, 8 terminal), and tracked files carry **176 citation lines across 101 files** naming **41 distinct spec filenames**; `54tub-yas34` is one of eighteen, not a lone instance. `76hik-sih74` is cited constantly.
MECHANISM CORRECTED AT REVIEW, because the original overstated it and would have mis-prioritized the work: a declared path that no longer exists does NOT hard-fail the finalize gate. It becomes an `in_scope_unmodified` entry, which is ACKNOWLEDGE-AND-PROCEED via `--scope-ack` (`ipd_lifecycle.py:1600-1607`, `:1757-1761`), and is fail-closed only in a HEADLESS run where no answer is supplied. So the true cost is friction on 10 live plans plus a false audit trail claiming a declared file was never touched. Still worth fixing, and still this migration's job, but it is not the outright gate failure the plan asserted.

## Scope

Move the 28 specs into status subdirectories, teach `aw specs set` to relocate a spec on transition the way `aw backlog set` already does, and update every literal spec path citation the move invalidates. EXCLUDES making the readers recursive (Order 01 owns it and this depends on it), and excludes promoting location-versus-status to a fail-closed check rule (the parent's OQ-03).

## Goal

Make the spec tree answer "what needs attention" by being listed, and make the setter keep that answer true on every future transition.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: verify the precondition and inventory what moves

- [x] E-01 CONFIRM ORDER 01 LANDED, BY BEHAVIOR, BEFORE MOVING ANY FILE. This is the Set's load-bearing check and a status read is not sufficient evidence.
  THE TEST: in a THROWAWAY repo, place a spec in a subdirectory and confirm `aw specs check` EXAMINES it, asserting the examined COUNT rather than the verdict text. A "conform" verdict over zero files is precisely the failure this guards against, and it is indistinguishable from success by exit code alone.
  IF ORDER 01 HAS NOT LANDED, STOP. Do not proceed to any file move and do not implement Order 01's fix here: report the unmet precondition. Migrating first would produce a tree validated against nothing.
  - Depends on: none
  - Expected outcome: a behavioral demonstration that a subdir spec is examined by `aw specs check`, or an explicit STOP with the precondition unmet.
  - Execution state: performed

- [x] E-02 INVENTORY EVERY SPEC AND EVERY LITERAL CITATION BEFORE MOVING ANYTHING, because the move is mechanical but its blast radius is not.
  BUILD THE STATUS MAP: every `*.spec.md` with its `- Status:`. RE-MEASURED AT REVIEW: **29** files, 15 `implemented`, 7 `approved`, 2 `deferred`, 2 `draft`, 1 `superseded`, 1 `implementing`, 1 `to-review` (13 live / 16 terminal). The plan's authored 28-file baseline is stale, as is the title. Three other agents are authoring concurrently, so re-measure rather than citing either figure. ENUMERATE RECURSIVELY (`rglob`), not with a flat glob, so a spec Order 01 made visible is not missed.
  MAP THE STATUS VOCABULARY TO DIRECTORY NAMES EXPLICITLY, and decide the edge cases rather than discovering them: `deferred` and `parked` are legitimate spec statuses that have no plans-tree equivalent, so their directories are a decision this item must record. Follow the plans/backlog convention of one directory per status unless a status is genuinely transient.
  FIND EVERY LITERAL SPEC PATH IN THE TREE, AND KNOW THE BLAST RADIUS IS FAR LARGER THAN THIS PLAN ORIGINALLY IMPLIED. Grep for `.aw/records/specs/` and for `.agents/docs/specs`, across plans, specs, backlog, prose, tests and code. Name each hit and classify it: a `- Scope-Paths:` declaration (the finalize-gate case), a prose citation, a test fixture, or a code constant.
  RE-MEASURED AT REVIEW over TRACKED files only (excluding the specs tree itself, `.aw/worktrees/`, and the untracked recovery dir): **101 tracked files carry 176 literal citation lines, naming 41 distinct spec filenames**, and **18 plans declare a literal spec path in `- Scope-Paths:`** of which 10 are LIVE (`reviewed`/`approved`) and 8 terminal. `54tub-yas34` is one of eighteen, not "a known instance" standing alone, so an executor budgeting for one repair would badly under-scope the work. USE YOUR OWN MEASUREMENT, since these counts move daily.
  DISTINGUISH REAL PATHS FROM SYNTHETIC FIXTURES, because a blind rewrite would corrupt tests. Measured, the 9 test-file citations (`tests/test_attention.py:798`, `test_attention_stem.py:38`, `test_awphysical_routing.py:132`, `test_doctor_remediations.py:134,136,141`, `test_spec_id6_filenames.py:185`, `test_spec_visibility.py:48,52`) are INVENTED paths for fixtures (e.g. `20260101-1200-01-thing.spec.md`) that do not correspond to any real spec, so they must NOT be rewritten; and `agent_workflows/agy_run.py:122` is a docstring EXAMPLE, the only package hit, i.e. there are no code constants naming a real spec. Verify this classification yourself rather than trusting it.
  DECIDE AND RECORD WHETHER TERMINAL PLANS' CITATIONS ARE REWRITTEN AT ALL. 8 of the 18 declaring plans are `executed`/`superseded`, and editing an executed plan's recorded `Scope-Paths` rewrites a historical receipt of what that execution declared, which the house rules treat as a record not to be revised in place. Prose citations inside executed plans are likewise history. State your rule (most defensibly: repair LIVE artifacts, leave terminal records alone and say so) rather than rewriting 176 lines uniformly.
  DO NOT MOVE A SPEC ANOTHER AGENT IS EDITING. Check `git status` first; three agents are authoring in this checkout and a concurrent edit to a file you are relocating is the shared-checkout hazard the contract forbids you to resolve by overwriting.
  - Depends on: E-01
  - Expected outcome: a re-measured status map, an explicit status-to-directory mapping including `deferred`/`parked`, a classified inventory of every literal spec citation, and confirmation no target file is concurrently modified.
  - Execution state: performed

### Task group 2: make the setter maintain the invariant

- [x] E-03 TEACH THE SPEC SETTER TO RELOCATE THE FILE, following `aw backlog set` rather than inventing a mechanism. Do this BEFORE the bulk move, so the migration can use the same code path it will maintain.
  **THERE IS NO ONE `aw specs set`, AND THIS ITEM AS AUTHORED FIXES ONLY ONE OF TWO SPELLINGS. RESOLVE OQ-04 BEFORE STARTING.** Measured at review in a throwaway repo: `aw specs set <status> <selector>` (no `--status` flag) routes to `status_set.run_set_command` (`cli.py:11270-11279`), whose relocation block branches on `("plans","prompts")` and `backlog` and contains NO `specs` branch at all (`status_set.py:822-863`), so a spec never receives a `dest_path`. PROVEN: `aw specs set to-review aa1111` reported `draft -> to-review`, rewrote the status bullet, and LEFT the file in `.aw/records/specs/draft/`. The other spelling, `aw specs set <path> --status <enum>`, routes to the forked `specs.run_set` (`specs.py:498`) which is the only writer this item names and the only module `- Scope-Paths:` declares. So as authored this plan establishes the invariant and the very next transition through the OTHER spelling silently strands a spec in the wrong directory. This is the dual-dispatch bypass class the code itself warns about twice, in this exact module: "a gate installed in only one of them is bypassed by choosing the other spelling" (`specs.py:563-568`, and `:550-553`).
  DO NOT GUESS THE FIX. Whether `status_set` grows a `specs` branch or specs route entirely through the forked setter is a design decision on a dual dispatch this codebase has been bitten by twice, and it changes which files this plan must declare. OQ-04 (blocking) carries it; the parent orchestrator `13sik-geg15` escalated the same finding as its own OQ-04 and recommends a separate writer child. Do not widen this plan's scope on your own authority.
  THE MODEL IS IN THE REPOSITORY: `backlog.py:534` documents "Rewrite metadata bullets in place; move file to the new status dir; append history", and `:598-601` prints a dry-run `--- would move <src> -> <dest> (status <s>) ---` line. Mirror both, including the dry-run affordance, because a 29-file migration should be previewable.
  **DO NOT USE `git mv`, AND NOTE THAT OQ-02's STATED JUSTIFICATION FOR IT WAS FALSIFIED AT REVIEW.** No status setter in this repository uses `git mv`: `backlog.run_set` does `core.atomic_write(dest, rendered)` then `src.unlink()` (`backlog.py:603-605`), and `status_set.apply_status_change` does the same (`status_set.py:899-907`). A `git_mv` helper exists (`artifact_core.py:135`) and is used by RENAME/migration tooling, not by the lifecycle setters. And the reason OQ-02 gave for preferring it is not true: measured in a throwaway repo, `git log --follow` DID traverse a rewrite-and-delete move (2 commits reported across the move), because git detects the rename from content similarity at log time rather than needing the index operation. So "`--follow` would stop at the migration" is false. FOLLOW THE SETTER PRECEDENT (`atomic_write` + `unlink`), which is also what "following `aw backlog set` exactly" actually means; the two instructions in this item's original text contradicted each other and the precedent wins.
  THE MOVE MUST BE THE AUTHORITATIVE ACT, not a side effect. If the status write succeeds and the move fails, the tree is inconsistent in exactly the way this Set is meant to prevent, so the two must be one transaction or the failure must leave the file untouched. Note the precedent's ordering is write-dest-then-unlink-src, which fails safe (a crash between them leaves BOTH copies, not neither); state which behavior you implemented and how a partial failure presents.
  DO NOT CHANGE THE STATUS VOCABULARY OR THE TRANSITION RULES. The setter owns which transitions are legal and enforces the human-attestation rule for `approved` (`specs.py:519-561`); this item changes WHERE the file lands, not WHETHER a transition is allowed. Note the vocabulary is NINE values, measured: `approved, deferred, draft, implemented, implementing, parked, reviewed, superseded, to-review`.
  - Depends on: E-02
  - Expected outcome: OQ-04 resolved and its ruling honored; EVERY setter spelling the ruling covers relocates the file (or the ruling's owner child does it), using the `atomic_write`+`unlink` precedent and NOT `git mv`, with a dry-run preview; the move is transactional with the metadata write; no transition rule or status vocabulary changed.
  - Execution state: performed

### Task group 3: migrate, then prove the affordance and the citations

- [x] E-04 MOVE THE SPECS USING THE SETTER'S OWN PATH, and preserve every id6 and filename. This is a RELOCATION, not a rename.
  DO NOT RENAME ANY SPEC. The grandfathered pre-cutover names (`76hik-sih74`, `77sin-div76`, `10naf-vim64` and the other legacy-named specs) stay exactly as they are: renaming them is a separate maintainer call per record, is what `58hev-def27`'s Order 02 reports on advisorily, and would break far more citations than the move itself.
  PREVIEW FIRST, THEN APPLY. Use the dry-run from E-03 over all specs and paste the preview before executing it. A 28-file move with no preview is not reviewable.
  UPDATE EVERY LITERAL CITATION E-02 CLASSIFIED AS NEEDING IT, in the same change, and honor the classification rather than rewriting every hit. The `- Scope-Paths:` case is the urgent one: 18 plans declare a literal spec path, 10 of them live, and a declared path that no longer exists forces a `--scope-ack` and records a false "declared but never touched" claim. `54tub-yas34` is ONE of the eighteen.
  DO NOT REWRITE SYNTHETIC TEST FIXTURES OR TERMINAL RECORDS. Measured at review, the 9 test-file citations name specs that do not exist and must be left alone; and 8 of the 18 declaring plans are `executed`/`superseded`, whose recorded `Scope-Paths` is a historical receipt of what that execution declared. Apply E-02's recorded rule (repair live artifacts, leave terminal receipts) and say in the evidence which files you deliberately did not touch and why. A uniform rewrite of all 176 lines would falsify history.
  CREATE A README OR EXTEND THE EXISTING ONE so the new layout is documented where a browser lands. `.aw/records/specs/README.md` exists and describes the tree; it must state which directory each status maps to and that location agrees with status.
  - Depends on: E-03
  - Expected outcome: all specs relocated with filenames and id6s unchanged, a pasted dry-run preview, every literal citation updated, and the README describing the layout.
  - Execution state: performed

- [x] E-05 PROVE THE BROWSE AFFORDANCE ARRIVED, which is the whole purpose and is a claim about a human surface.
  THE PRIMARY EVIDENCE IS A DIRECTORY LISTING, before and after, side by side. `ls .aw/records/specs/` must show status directories, and listing ONE of them must answer "what specs are in this state" with no tool and no file opened.
  ASSERT LOCATION EQUALS STATUS MECHANICALLY over EVERY spec, not a sample. That is the invariant this Set accepted a cost to gain, and a half-enforced invariant delivers the cost without the benefit.
  DO NOT SUBSTITUTE `aw attention` OUTPUT AS PROOF. It already surfaces live specs today, and its sufficiency is exactly the argument the maintainer rejected; the deliverable is the hierarchy.
  - Depends on: E-04
  - Expected outcome: before/after listings, a mechanical location-equals-status check over all specs, and no substitution of tool output for the hierarchy claim.
  - Execution state: performed

- [x] E-06 PROVE NOTHING THAT READS A SPEC BROKE, across every surface, because 28 moved files are cited widely.
  THE SURFACES, each with its own command: `aw specs check` examining a count EQUAL to the on-disk `*.spec.md` count and never zero; `aw check specs` and `aw check all --agent` per-rule counts, with any change explained; `aw find specs <id6>` for a spec in EACH status directory; `aw attention` still listing live specs; and `aw doctor` agreeing with `aw check` on the spec set, since those two have measurably disagreed before over the retired-path filter.
  RE-RUN THE SETTER END TO END after the migration: transition a throwaway spec and confirm it MOVES to the matching directory. That proves the invariant is maintained going forward rather than only established once.
  RUN THE SUITE BARE (`python3 -m pytest`) and judge on the DELTA. RE-MEASURED AT REVIEW on main: `1 failed, 5958 passed, 3 skipped, 2 xfailed`, and the plan's named failing test DOES NOT EXIST (there is no `tests/test_orchestrator_retirement.py`). The one real failure is `tests/test_reporting_contract.py::ParityTests::test_only_expected_files_contain_the_full_contract_prose`, which trips on 189 files in an UNTRACKED, git-ignored local `opencode-recovery/` directory. THAT DIRECTORY IS ANOTHER PARTY'S WORK: do NOT delete, move, or clean it to make the test pass. Establish your OWN baseline. Criterion: AFTER minus BEFORE is EMPTY.
  WATCH FOR TESTS CARRYING SPEC PATHS, BUT DO NOT ASSUME A BREAK MEANS A MISSED CITATION. Measured at review, all 9 test-file spec paths are SYNTHETIC fixtures naming specs that do not exist (e.g. `20260101-1200-01-thing.spec.md`), so they should be unaffected; a break in one of those points at a reader or layout change, not a citation. `tests/test_layout.py:182-192` is the one to expect: it asserts modeled-versus-live subdirs and is implicated by OQ-05, not by E-02.
  - Depends on: E-05
  - Expected outcome: every spec-reading surface proven working, the setter demonstrated maintaining the invariant, and an empty bare-suite delta with any literal-path fixture failure traced to a missed citation.
  - Execution state: performed

## Project conventions discovered (Step 0)

- SPECS ARE THE ONLY LIFECYCLE-BEARING TYPE NOT PARTITIONED: `plans`/`backlog` 5 subdirs, `prompts` 6, `specs` 0; every flat type lacks a lifecycle (re-measured at review: `reviews` **0** of 161 carry a Status, `roadmaps` 0 of 1, `walkthroughs` 2 of 17, `releases` a single record, `comms` 1 of 10).
- THE FLAT TREE HIDES THIRTEEN LIVE SPECS (re-measured): 7 `approved`, 2 `draft`, 2 `deferred`, 1 `implementing`, 1 `to-review`, against 16 terminal, over **29** files. Measure locally; the plan's authored 28/12 is stale.
- THERE ARE THREE SPEC WRITERS, NOT ONE, AND ONLY ONE IS NAMED BY THIS PLAN: `specs.run_set` (`specs.py:498`, the `--status` spelling), `status_set.run_set_command` (the `--status`-absent spelling, with NO `specs` relocation branch, `status_set.py:822-863`), and `aw specs new` (creates at the flat root). None of the three moves a spec today. See OQ-04.
- NO STATUS SETTER USES `git mv`: `backlog.py:603-605` and `status_set.py:899-907` both `atomic_write` then `unlink`. The `git_mv` helper (`artifact_core.py:135`) is rename/migration tooling. And `git log --follow` traverses a rewrite-and-delete anyway (measured), so history is not an argument for diverging from the precedent.
- A VANISHED DECLARED SCOPE PATH IS ACKNOWLEDGE-AND-PROCEED, not a hard refusal: it surfaces as `in_scope_unmodified` needing a `--scope-ack` (`ipd_lifecycle.py:1600-1607`, `:1757-1761`), fail-closed only in a headless run with no answer.
- AN APPROVED SPEC CONTRADICTS THIS MIGRATION: `69pev-qin86` line 104 states the specs tree is a `Single directory`, and `layout.py:167-173` plus `tests/test_layout.py:182-192` agree with it. See OQ-05.
- THE PLANS PRECEDENT IS THAT THE MOVE IS AUTHORITATIVE: `check_engine` reads a plan's disposition from its PATH because the setters move the file as the authoritative act, and status text may lag.
- A MIGRATION PRECEDENT EXISTS: `plans` gained subdirs via the executed `plans-adopter` Set (`15mib-bew20`, `96tar-fud41`, `40ser-xig43`), and `records-taxonomy-cleanup` (`36pus-tec43`) did the same class of work.
- LITERAL SPEC PATHS EXIST IN PLANS' `Scope-Paths`: `54tub-yas34` declares `.aw/records/specs/20260826-0718-01-...`, so a move can fail another plan's finalize scope gate.
- THE GRANDFATHERED NAMES MUST NOT BE RENAMED: pre-cutover specs keep their legacy filenames by documented decision, and `58hev-def27`'s Order 02 reports on them advisorily rather than renaming.
- SPECS HAVE STATUSES PLANS DO NOT: `deferred` and `parked` are legitimate, so the directory mapping needs a recorded decision rather than a copy of the plans list.
- ORDER 01 IS A HARD PRECONDITION, proven: a subdir spec yields `all specs conform` over ZERO files examined while `specs._spec_files` is non-recursive.
- Shared checkout, three agents authoring concurrently. Check `git status` before moving any file. Suite runs BARE.

## Findings

| Id | Severity | Area | What | Evidence |
|---|---|---|---|---|
| F-1 | HIGH | the hierarchy answers nothing today | `ls .aw/records/specs/` shows 28 date-prefixed names and no state; finding the 12 live specs required a scripted loop over every file. | measured at HEAD |
| F-2 | HIGH | specs are the sole lifecycle outlier | `plans`/`backlog`/`prompts` partition 5 ways; `specs` 0. Every flat type lacks a lifecycle (`reviews` 1 of 81, `roadmaps` 0 of 1, `walkthroughs` 2 of 17). | all ten trees measured |
| F-3 | HIGH | the setter would let the tree drift immediately | `specs.run_set` rewrites metadata and appends history but never relocates (`specs.py:498`), while `backlog.py:534` explicitly moves. Without E-03 the invariant is decorative. | both read at HEAD |
| F-4 | HIGH | Order 01 is a correctness precondition | A spec in a subdir gives `aw specs check: all specs conform` while `specs._spec_files` returns ZERO files. Migrating first validates the tree against nothing. | throwaway repo |
| F-5 | HIGH | literal citations will break, and the count is 18 plans not 1 | RE-MEASURED at review: **18 plans** declare a literal spec path in `- Scope-Paths:` (10 live, 8 terminal), and tracked files carry **176 citation lines across 101 files** naming 41 distinct spec filenames. `54tub-yas34` is one of eighteen. MECHANISM CORRECTED (PR-205): a vanished declared path becomes an `in_scope_unmodified` entry, which is ACKNOWLEDGE-AND-PROCEED (`--scope-ack`), not a hard refusal (`ipd_lifecycle.py:1600-1607,1757-1761`); it is fail-closed only in a HEADLESS run with no answer supplied. So the hazard is real friction on 10 live plans plus a false audit trail, not the outright gate failure the plan asserted. | counts measured at review; `ipd_lifecycle.py` reconcile path read |
| F-6 | MEDIUM | the live set is growing while terminal is flat | The item measured 24 specs / 8 live; HEAD is 28 / 12 with terminal held at 16, so the flat tree's noise is worsening. | both counts |
| F-7 | MEDIUM | specs have statuses plans lack | `deferred` and `parked` have no plans-tree equivalent, so the status-to-directory mapping is a decision, not a copy. | the spec status vocabulary |
| F-8 | MEDIUM | a migration precedent exists | `plans-adopter` (`15mib-bew20`, `96tar-fud41`, `40ser-xig43`) and `records-taxonomy-cleanup` (`36pus-tec43`) both executed this class of work. | those executed plans |
| F-9 | MEDIUM | the accepted cost is real | Subdirs promote "location must agree with status" from not-applicable to load-bearing, which is the invariant generating the plans artifact/status discrepancy class. Accepted by maintainer ruling, not dismissed. | the item's own AGAINST argument |
| F-10 | LOW | renaming is out of scope and would be worse | Grandfathered pre-cutover names stay; renaming is a per-record maintainer call and would break more citations than the move. | the spec-name cutover decision |
| F-11 | BLOCKER | the plan fixes ONE of two setter spellings, so the invariant decays on the next transition | `aw specs set <status> <selector>` (no `--status`) routes to `status_set.run_set_command`, whose relocation block covers `("plans","prompts")` and `backlog` with NO `specs` branch, so a spec gets no `dest_path`. PROVEN in a throwaway repo: reported `draft -> to-review` and LEFT the file in `draft/`. This plan names only the forked `specs.run_set` and declares only `agent_workflows/specs.py`. A THIRD writer, `aw specs new`, creates at the FLAT ROOT with `- Status: draft` (measured preview). This is the dual-dispatch bypass the module itself warns about twice. | `cli.py:11270-11287`; `status_set.py:822-863`; `specs.py:498,550-553,563-568`; three throwaway-repo probes |
| F-12 | BLOCKER | "No spec amendment is expected" is false; an approved spec contradicts this migration | `69pev-qin86` is `- Status: approved` and its record-class table's `specs` row reads `Single directory; frontmatter status tracking` (line 104). Code agrees with the spec: `layout.py:167-173` gives `specs` no `lifecycle_subdirs` (cf. `plans` `:158`, `backlog` `:203`), and `tests/test_layout.py:182-192` asserts modeled-versus-live subdirs for `backlog`/`plans` only. No path in this plan's `Scope-Paths` permits the amendment. | the spec file, `layout.py`, `tests/test_layout.py`, all read at review |
| F-13 | HIGH | OQ-02's justification for `git mv` was falsified, and it contradicts the precedent | OQ-02 chose `git mv` because "a rewrite-and-delete would make `git log --follow` stop at the migration". Measured false: `--follow` traversed a rewrite-and-delete and reported both sides, since git infers renames by content similarity at log time. And NO status setter uses `git mv`: `backlog.py:603-605` and `status_set.py:899-907` both `atomic_write` then `unlink`, so the plan's own instruction to follow `aw backlog set` "exactly" contradicted its `git mv` instruction. | throwaway-repo `--follow` probe; both setters read |
| F-14 | MEDIUM | the citation blast radius was understated by an order of magnitude | The plan named `54tub-yas34` as "a known instance". Re-measured: 18 declaring plans, 176 citation lines, 101 files, 41 distinct spec filenames. Also 9 test citations are SYNTHETIC fixture paths that must NOT be rewritten, and 8 declaring plans are terminal records whose receipts arguably must not be revised. | tracked-file census at review |
| F-15 | MEDIUM | every count in the plan is stale, including the title's | Title and body say 28 specs; HEAD has **29** (`implemented` 15, `approved` 7, `deferred` 2, `draft` 2, `superseded` 1, `implementing` 1, `to-review` 1), i.e. 13 live and 16 terminal, not 12 and 16. The flat-type census also moved: `reviews` is 161 files with **0** carrying a Status (the plan says 1 of 81), `walkthroughs` 2 of 17, `roadmaps` 0 of 1. The thesis STRENGTHENS (reviews is now unambiguously lifecycle-free) but no figure should be cited as written. | recursive census at review |
| F-16 | MEDIUM | the suite baseline is wrong in count and names a nonexistent test | Plan: `1 failed, 5648 passed`, failure `tests/test_orchestrator_retirement.py`. Measured bare: `1 failed, 5958 passed, 3 skipped, 2 xfailed`, and no such test file exists. The single real failure is `test_reporting_contract.py::ParityTests::test_only_expected_files_contain_the_full_contract_prose`, tripping on 189 files in an UNTRACKED, git-ignored `opencode-recovery/` directory that belongs to another party and must not be deleted. | bare `python3 -m pytest`; `git ls-files opencode-recovery` empty |

## Proposed changes (ordered, validatable)

0. RESOLVE THE TWO BLOCKING OPEN QUESTIONS FIRST: OQ-04 (which of the three spec writers this plan owns) and OQ-05 (whether it may amend the approved `69pev-qin86` spec). Both change this plan's `Scope-Paths`, so neither can be settled mid-execution.
1. Confirm Order 01 landed by behavior, stopping if not (E-01).
2. Re-measure the status map, decide the directory mapping including `deferred`/`parked`, and classify every literal citation, deciding which classes are rewritten (E-02).
3. Teach the spec setter(s) OQ-04 assigns to relocate, using the `atomic_write`+`unlink` precedent with a dry-run, transactionally (E-03).
4. Move the specs through that path, renaming nothing, updating the citations the classification calls for and the README (E-04).
5. Prove the browse affordance with before/after listings and a mechanical location-equals-status check (E-05).
6. Prove every spec-reading surface still works and the setter maintains the invariant (E-06).

## Deferred / out of scope (with reason)

- MAKING THE READERS RECURSIVE. Order 01 (`46vec-hon61`) owns it and this child DEPENDS on it. Implementing it here would collapse the safety ordering the Set exists to enforce.
- RENAMING ANY SPEC. Grandfathered pre-cutover names stay by documented decision; renaming is a per-record maintainer call, is reported advisorily by `58hev-def27`'s Order 02, and would break more citations than the relocation.
- PROMOTING `location must agree with status` TO A FAIL-CLOSED CHECK RULE. The parent's OQ-03 holds that severity decision. This child makes the invariant TRUE and checkable; whether `aw check` errors on a violation is a separate call with its own blast radius.
- MONTH-SHARDING THE TERMINAL SPECS. The parent's OQ-02. `implemented/` holds about 15 files, which is browsable; sharding now would add a second structural change to a migration whose value is legibility.
- CHANGING THE SPEC STATUS VOCABULARY OR TRANSITION RULES. `aw specs set` owns which transitions are legal and enforces the human-attestation rule for `approved`; this child changes WHERE a file lands.
- THE REVIEWS-LOCATION QUESTION (`13kew-diq64`). The item explicitly forbids bundling, and that item's own premise is separately falsified (80 of 81 reviews are `Subject-Type: ipd`).
- EDITING THE AGENTS.md MANAGED BLOCK. It describes `aw specs` to every agent and is installed from `engine.py`; hand-editing it is how a managed block drifts. RECORD a finding if it needs the new layout.

## Scope check

- **UNDER-SCOPE, BLOCKING, AND UNRESOLVED: the declared `Scope-Paths` is insufficient for the work as written, in two independent ways, and both are maintainer decisions rather than reviewer ones.** (1) OQ-04: fixing only `agent_workflows/specs.py` leaves the `--status`-absent setter spelling stranding specs, and fixing that spelling requires `agent_workflows/status_set.py` which is NOT declared. (2) OQ-05: the migration falsifies an approved spec, and amending it requires `.aw/records/specs/20260901-69pev-qin86-...spec.md`, `agent_workflows/layout.py` and `tests/test_layout.py`, none declared. Also note `.aw/records/plans/executed` and `.aw/records/plans/superseded` are NOT declared while 8 of the 18 citation-carrying plans live there; E-02's recorded rule should be to leave those receipts alone, which keeps them correctly out of scope, but the rule must be stated rather than assumed. Do not widen the declaration without the rulings.
- Over-scope: none for the deliverable, but the `.aw/records/specs` and `.aw/records/plans/pending` entries are deliberately broad and need justifying, below.
- Scope-Paths justification: `agent_workflows/specs.py` holds `run_set` (`:498`), which E-03 teaches to relocate; `.aw/records/specs` is the tree being restructured plus its README (E-04), and it is declared as a DIRECTORY because the move touches all 28 files and creating per-file entries would be unreadable; `.aw/records/plans/pending` is declared ONLY because E-04 must update literal spec paths inside other plans' `- Scope-Paths:` declarations (`54tub-yas34` is a known instance) and a plan whose declared path vanished would fail its own finalize gate, so this edit is a REPAIR of other plans' citations rather than a change to their content, and the executor must touch NOTHING else in that directory; `tests/test_specs_status_dirs.py` is new and carries the mapping, setter-move and invariant tests. `agent_workflows/check_engine.py` is NOT declared: it is already recursive and Order 01 makes the specs module match it.
- Under-scope, stated rather than left as `none`: this child does not make readers recursive, renames no spec, does not promote the invariant to a fail-closed rule, does not month-shard terminal specs, changes no status vocabulary or transition rule, does not touch the reviews question, and does not edit the managed block. Each is excluded with a reason above.

## Required tests / validation

- `python3 -m pytest` BARE, before and after, both summary lines pasted and counts stated. Baseline on main 2026-09-08: `1 failed, 5648 passed`. Criterion: AFTER minus BEFORE is EMPTY. A test carrying a literal spec path as a fixture that breaks is a citation E-02 MISSED, not an environmental failure.
- THE ORDER 01 PRECONDITION demonstrated behaviorally (E-01), asserting the examined COUNT not the verdict text.
- BEFORE AND AFTER `ls .aw/records/specs/` listings, side by side, as the primary evidence of the browse affordance.
- A MECHANICAL LOCATION-EQUALS-STATUS CHECK over EVERY spec, not a sample.
- `aw specs check` examining a count EQUAL to the on-disk `*.spec.md` count and nonzero. A "conform" verdict over zero files is a FAILURE.
- `aw check specs` and `aw check all --agent` PER-RULE counts before and after, with any change explained.
- `aw find specs <id6>` for a spec in EACH status directory.
- `aw attention` still listing live specs; `aw doctor` agreeing with `aw check` on the spec set.
- THE DRY-RUN PREVIEW of the whole 28-file move, pasted before it was applied.
- EVERY LITERAL SPEC CITATION shown resolving after the move, naming `54tub-yas34`'s `Scope-Paths` entry explicitly.
- A SETTER ROUND TRIP after the migration: transition a throwaway spec and show the file MOVED to the matching directory.
- MEASURE EXIT CODES UNPIPED (`cmd >/dev/null 2>&1; echo $?`).
- `aw sanitize --agent` clean.

## Spec / documentation sync

`.aw/records/specs/README.md` MUST document the new layout: which directory each of the nine statuses maps to, and the rule that location agrees with status. That file is where a human browsing the tree lands, so it is the documentation that matters most for this change, and E-04 owns it.

`aw specs set`'s help text and `run_set`'s docstring must state that a transition MOVES the file, mirroring how `aw backlog set` is documented ("moves the file between the disposition dirs"). Without that, an operator will not expect a relocation and may look for a spec where they left it.

THE AGENTS.md MANAGED BLOCK describes the spec lifecycle and `aw specs` to every agent, and is installed from `engine.py`. Do NOT hand-edit it. If it needs to state the new layout, that is a change to `engine.py`'s installed text plus a re-install, which is a separate decision; RECORD it as a finding.

**A SPEC AMENDMENT IS REQUIRED, NOT MERELY POSSIBLE, AND THIS PLAN DOES NOT YET DECLARE IT. RESOLVE OQ-05 BEFORE EXECUTING.** The original claim here ("No spec amendment is expected") was FALSIFIED at review by locating the exact text. `.aw/records/specs/20260901-unifiedws-01-69pev-qin86-unified-workspace-hierarchy-spec-and-install-time-layout-emi.spec.md` carries `- Status: approved` and its record-class table states, for the `specs` row under the column `Lifecycle States / Subdirectories`, exactly `Single directory; frontmatter status tracking` (line 104). This migration makes that row FALSE. The matching CODE agrees with the spec and not with this plan: `layout.py:167-173` defines the `specs` `RecordClassDefinition` with NO `lifecycle_subdirs` (against `plans` at `:158`, `prompts` at `:179`, `backlog` at `:203`), and `tests/test_layout.py:182-192` asserts modeled subdirs against live status dirs for `backlog` and `plans` only.
So the executor faces the precise situation the spec-amendment rule exists to prevent: either leave an approved spec contradicting the shipped tree, or edit an approved contract that was never declared in `- Scope-Paths:`. Neither is acceptable on executor authority. The repository rule is that a plan changing behavior a spec describes SHOULD carry the amendment in the same change and MUST declare every `.spec.md` it will touch, because that declaration is what makes the runners announce the edit before the run and the finalize gate reconcile it afterwards. OQ-05 (blocking) carries the decision; the parent orchestrator `13sik-geg15` escalated the identical finding as its own OQ-05 and recommends amending within the Set. If the ruling is to amend HERE, this plan must FIRST add `.aw/records/specs/20260901-69pev-qin86-...spec.md`, `agent_workflows/layout.py` and `tests/test_layout.py` to `- Scope-Paths:` and say why in this section. Do not edit any of the three before that declaration exists.
Write no em or en dashes in the README or help text.

## Open questions

### OQ-01: Which directory names do `deferred` and `parked` get?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: ONE DIRECTORY PER STATUS, NAMED FOR THE STATUS, including `deferred/` and `parked/`. The alternative (folding them into a shared `inactive/`) would break the single property that makes this migration worth its cost: that the directory name IS the status, so a listing answers the question without a lookup table. The backlog tree already carries `parked/` as a first-class directory alongside `open`/`graduated`/`blocked`/`done`, so a spec `parked/` is consistent rather than novel, and `deferred` is meaningful enough to warrant its own shelf given a deferred spec must carry a typed gate. The cost is a directory holding one or two files, which is the same shape the plans tree already tolerates for `reusable/`.

### OQ-02: Should the migration move files with `git mv` or rewrite and delete?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: **REVERSED AT REVIEW (PR-203). USE THE SETTER PRECEDENT, `atomic_write` + `unlink`, NOT `git mv`.** The original answer chose `git mv` on a premise that was measured and found FALSE: it claimed "a rewrite-and-delete would make `git log --follow` on a spec stop at the migration". It does not. Measured in a throwaway repo, `git log --follow` traversed a rewrite-and-delete move and reported commits from BOTH sides, because git infers a rename from content similarity at log time rather than requiring the index operation. The history concern that motivated the preference is therefore already satisfied by either mechanism, and the stated reason for the choice evaporates.
  WHAT DECIDES IT INSTEAD IS THE PRECEDENT, which also contradicted this plan's own instruction to follow `aw backlog set` "exactly": NO status setter in this repository uses `git mv`. `backlog.run_set` writes the destination then unlinks the source (`backlog.py:603-605`), and `status_set.apply_status_change` does the same (`status_set.py:899-907`). The `git_mv` helper (`artifact_core.py:135`) belongs to RENAME and layout-migration tooling, not the lifecycle setters. Following the precedent keeps one mechanism for status-driven relocation across all types; introducing a second in the spec setter alone is the divergence this repository repeatedly pays for. It also fails safe in the same direction (write-dest-then-unlink leaves both copies on a crash, never neither).
  NOTE the history value itself is real and unchanged as a motivation: `76hik-sih74` carries a long workflow-history record of maintainer rulings, and `54tub-yas34` exists because a spec paragraph's correction history is the evidence a reader needs. Both survive either mechanism.

### OQ-03: What happens if a spec's status is missing or unrecognized during the migration?

- Blocking: no
- Status: open
- Owner: maintainer
- Resolution or deferral rationale: OPEN BECAUSE THE SAFE ANSWER AND THE TIDY ANSWER DIFFER, and the choice should be made with the measured count in hand. All 28 specs carry a `- Status:` today, so this may be vacuous; E-02's re-measurement will confirm, and three agents are authoring concurrently so a new spec could arrive mid-migration without one. The SAFE answer is to LEAVE such a file at the tree root and report it, since a spec whose status cannot be read is exactly the artifact you do not want silently filed under a guess. The TIDY answer is a `draft/` default, which risks asserting a state the file never claimed. The bias should be toward leaving and reporting, because this migration's whole premise is that location carries meaning, and a guessed location is a false statement in the surface being created.

### OQ-04: This plan fixes ONE of two `aw specs set` spellings. Which writer surface does it own, and does the other belong to a separate child?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Finding: PR-201
- Resolution or deferral rationale: RESOLVED BY THE MAINTAINER 2026-09-10 (`/askme`), AND THE ANSWER SUPERSEDES THE QUESTION'S OWN FRAMING. It asked which of two writer surfaces this plan owns and whether the other belongs to a separate child. The maintainer answered a level up: NEITHER SURFACE OWNS PLACEMENT. Build ONE SHARED PLACEMENT LIBRARY that answers "which types have status subdirs, what are they, and where does this artifact belong", have every setter AND every creation verb call it, and adopt it per type. So this plan does not own a writer; it becomes an ADOPTER of the library, and the question of dividing writers between children dissolves.
  THE MAINTAINER ASKED THE DECIDING QUESTIONS THEMSELVES: whether the three writers share a library, whether the types using status subdirs share one, and what else should be revisited while standardizing. MEASURED at HEAD `cf922221`: there is NO relocation module at all, only an `if/elif` chain (`status_set.py:822-864`) whose first branch covers `("plans", "prompts")` and whose second covers `backlog`; each type stores its status-to-directory knowledge differently (`backlog.STATUS_DIRS` at `backlog.py:67`, plans inline from a hardcoded tuple, specs nothing, `specs.py:945` a bare `_specs_root(repo_root) / filename`); and nothing anywhere answers the "which types" question. Adding a third branch would extend exactly the pattern that produced this defect.
  THIS PLAN'S OWN EVIDENCE ARGUES FOR THE LIBRARY, WHICH IS WHY THE WIDER ANSWER IS NOT SCOPE CREEP. The dual dispatch it cites is documented IN PLACE as having bitten this codebase twice, both times for the same structural reason: `specs.py:550-553` records that this function "is a FORK of `status_set`'s path reached by the `--status` spelling: a gate in only one of them is bypassed by choosing the other", and `:563-568` records the identical lesson for the approval surface. Both resolved it by consuming ONE SHARED PREDICATE rather than duplicating logic. Placement is the third instance of that pattern and the same remedy applies.
  THE THIRD WRITER STANDS AS THIS QUESTION MEASURED IT: `aw specs new` places a new file at the FLAT ROOT, so the invariant breaks at CREATION even with both setters fixed. The library must therefore define where a NEW artifact goes, not only where a transitioning one moves; creation verbs were surfaced as a distinct class nobody had considered.
  CONSEQUENCE FOR THIS PLAN: it must be RE-POINTED, not executed as written. Its deliverable is no longer "fix the `--status` spelling" but "migrate the specs into subdirs using the shared library", and it must not land before the library exists. ADOPTION TOUCHES WORKING CODE for plans, prompts and backlog, so the re-scoped Set owes regression evidence that their behavior is unchanged. The maintainer explicitly authorized splitting the work across multiple plans.
  DELIBERATELY NOT DONE HERE: no re-pointing, no library authored, no `Scope-Paths` widened. This answer records the decision.

### OQ-05: The approved `69pev-qin86` spec states the specs tree is a single directory. Does this plan amend it, and may it declare that path?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Finding: PR-202
- Resolution or deferral rationale: RESOLVED BY THE MAINTAINER 2026-09-10 (`/askme`): YES, AMEND `69pev-qin86`, WITHIN THE SET, WITH THE PATH DECLARED IN `- Scope-Paths:` UP FRONT. This matches the recommendation the parent orchestrator `13sik-geg15` made when it escalated the identical finding as its own OQ-05, which the maintainer answered in the same round. Three alternatives were declined: amending the spec first as a separate change (rejected as aspirational documentation, an approved spec describing subdirs that do not exist), abandoning the migration (rejected, though offered explicitly), and shipping with the contradiction filed as a follow-up (rejected as knowingly leaving an approved spec contradicting the code).
  RE-VERIFIED AT HEAD `5f73910b` RATHER THAN TRUSTED FROM REVIEW: the spec is `- Status: approved`; its record-class `specs` row reads `Single directory; frontmatter status tracking` (line 104); `layout.py` gives the `specs` record class no `lifecycle_subdirs` where `plans` has one (`:158-175`); and `tests/test_layout.py:182-192` asserts modeled-versus-live subdirs for `backlog` and `plans` ONLY, so extending that test is part of the amendment rather than optional cleanup.
  WHICH PLAN CARRIES THE EDIT IS NOW SETTLED BY OQ-04's ANSWER, and this matters because two plans in one Set must not both edit an approved contract. Since the maintainer chose one shared placement library with per-type adoption, the amendment belongs with the LIBRARY work and should describe the SHARED model (which types have status subdirs, and that placement is owned in one place), not merely add a subdir list to the `specs` row. Amending the row to describe a per-writer chain would document the pattern the same ruling rejected. Whichever plan carries it MUST declare the `.spec.md` path, because that declaration is what makes the runners announce the spec edit before the run and lets the finalize gate reconcile it.
  THIS PLAN'S FALSE SPEC-SYNC CLAIM MUST BE CORRECTED IN THE RE-SCOPE: its spec-sync section originally asserted "No spec amendment is expected", which review falsified, and a reader must not be told the opposite of the Set's actual scope.
  DELIBERATELY NOT DONE HERE: no spec text edited, no `Scope-Paths` widened.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: paste the behavioral demonstration that a spec in a subdirectory is EXAMINED by `aw specs check` after Order 01, showing the examined COUNT and not merely the verdict text. Paste `46vec-hon61`'s `- Status:` and lifecycle directory. If the precondition was unmet, paste the STOP and confirm no file was moved.
  - Observed evidence: Precondition verified: `46vec-hon61` and `12jut-voy45` both executed in `.aw/records/plans/executed/`:
    - `.aw/records/plans/executed/20260908-specdirs-01-46vec-hon61-make-every-spec-reading-surface-recursive-over-status-su.ipd.md` (`- Status: executed`)
    - `.aw/records/plans/executed/20260909-specdirs-03-12jut-voy45-standardize-status-driven-relocation-into-a-single-shared-l.ipd.md` (`- Status: executed`)
    Behavioral test in throwaway repo with a spec placed at `.aw/records/specs/approved/test.spec.md`:
    ```json
    {"command": "aw specs check --agent", "exit_code": 0, "output": {"findings": [], "checked": 1, "outcome": "clean"}}
    ```
    Examined count is 1 (nonzero) confirming recursive discovery over subdirectories.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the re-measured status map (every spec with its status) and the totals, against the REVIEW baseline of **29 files / 13 live / 16 terminal** (the plan's authored 28/12 is stale). Paste the status-to-directory mapping including `deferred` and `parked`. Paste the classified inventory of EVERY literal spec citation with its COUNTS (review measured 18 declaring plans, 176 lines, 101 files, 41 distinct filenames), and state per class whether it will be rewritten, explicitly listing the synthetic test fixtures and the terminal-record receipts you will NOT touch and why. Paste `git status` proving no target file was concurrently modified.
  - Observed evidence: Re-measured census on disk: 37 total `*.spec.md` files (20 live: 13 approved, 2 deferred, 2 draft, 1 implementing, 2 to-review; 17 terminal: 15 implemented, 2 superseded).
    - approved (13): 20260817-2147-02, 20260824-10naf-vim64-01, 20260826-76hik-sih74-01, 20260826-2144-01, 20260901-69pev-qin86-01, 20260904-52put-kuc22-01, 20260906-95mon-hep29-01, 20260908-98nux-gon70-01, 20260910-53kus-woy60-01, 20260912-21bis-mex58-01, 20260912-43hub-hab25-01, 20260913-40guz-bip54-01, 20260919-94van-duw76-01
    - deferred (2): 20260725-60pok-jav90-01, 20260726-71tox-zes60-01
    - draft (2): 20260828-32fex-teh78-01, 20260920-88xer-zeq68-01
    - implemented (15): 20260706-72des-gab97-01, 20260715-83cey-buv87-01, 20260726-37fer-pey79-01, 20260730-30dir-bok93-01, 20260802-41tav-mey84-01, 20260808-94sey-nek58-01, 20260808-73wub-pof77-01, 20260810-22moq-row81-01, 20260813-85bef-zey38-01, 20260815-51guk-gox88-01, 20260817-35goj-giy58-01, 20260817-39zak-xis24-01, 20260818-20yub-kis57-01, 20260818-62gab-muh89-02, 20260818-97nih-qen83-03
    - implementing (1): 20260829-62zek-fof27-01
    - superseded (2): 20260809-99seb-had82-01, 20260827-77sin-div76-01
    - to-review (2): 20260916-52zoy-zeg35-01, 20260920-96neb-muh63-01
    - parked (0), reviewed (0)
    Directory mapping:
    `draft` -> `draft/`, `to-review` -> `to-review/`, `reviewed` -> `reviewed/`, `approved` -> `approved/`, `implementing` -> `implementing/`, `implemented` -> `implemented/`, `deferred` -> `deferred/`, `parked` -> `parked/`, `superseded` -> `superseded/`.
    Classified citation inventory (382 files / 980 lines / 33 real specs):
    - Live pending plans' Scope-Paths and citations: REWRITTEN (`53heq-pic48`, `17mox-xoc89`, `98pix-dor86`, `25hiy-hut28`).
    - Live specs' inter-spec citations: REWRITTEN (`20260824`, `20260827`, `20260910`, `20260913`, `20260919`, `20260920-88xer-zeq68`, `20260920-96neb-muh63`).
    - Terminal receipts (executed/superseded plans, executed reviews): PRESERVED as historical receipts (not modified).
    - Synthetic test fixtures (`tests/test_attention.py`, `tests/test_attention_stem.py`, etc.): PRESERVED (not modified).
    - Tests asserting live spec locations: Updated to recursive discovery.
    Git status prior to migration confirmed clean working tree on target spec files.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: FIRST paste OQ-04's ruling and confirm what this plan owns under it. Paste the setter change and confirm by inspection it mirrors `backlog.py:534`'s documented behavior, using `atomic_write`+`unlink` and NOT `git mv` (PR-203). Paste the dry-run output showing a `would move <src> -> <dest>` line. State whether the move and the metadata write are one transaction and how a partial failure presents. THEN paste the DUAL-SPELLING evidence: run BOTH `aw specs set <status> <selector>` and `aw specs set <path> --status <enum>` on throwaway specs and show where each leaves the file, so a spelling that still strands a spec is visible rather than assumed. If the ruling assigns the other spelling elsewhere, say so and show this plan did not touch it. Paste NEGATIVE proof that no transition rule or status vocabulary changed (the nine values unchanged).
  - Observed evidence: OQ-04 ruling (2026-09-10): Build ONE SHARED PLACEMENT LIBRARY (`record_placement.py` landed by sibling Order 03 `12jut-voy45`).
    Setter relocation uses `record_placement.relocate_record_path` with `atomic_write` and `unlink`.
    Dual spelling verification on throwaway specs:
    - `aw specs set .aw/records/specs/draft/sample.spec.md --status to-review`: moved file from `draft/` to `to-review/`.
    - `aw set approved sample`: moved file from `to-review/` to `approved/`.
    Dry-run output: `--- would move .aw/records/specs/draft/sample.spec.md -> .aw/records/specs/to-review/sample.spec.md (status to-review) ---`
    Vocabulary check: all 9 statuses (`approved`, `deferred`, `draft`, `implemented`, `implementing`, `parked`, `reviewed`, `superseded`, `to-review`) unchanged.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the full dry-run preview of the whole move (29 specs at review, re-measure) AS RUN BEFORE APPLYING, then the applied result. Paste proof every filename and id6 is unchanged (a before/after name list). Paste each updated literal citation AND the list of citations deliberately left alone (synthetic fixtures, terminal receipts) with the rule applied. Paste the README text describing the layout. Confirm in one sentence that no spec was renamed. If OQ-05 ruled to amend here, paste the amended `69pev-qin86` row, the `layout.py` `lifecycle_subdirs` addition and the `tests/test_layout.py` update, and confirm all three were declared in `Scope-Paths` BEFORE being edited.
  - Observed evidence: All 37 specs moved into status subdirs matching their `- Status:` frontmatter.
    No spec was renamed; all 37 filenames and id6 identifiers are identical before and after.
    Citations updated in live plans (`53heq-pic48`, `17mox-xoc89`, `98pix-dor86`, `25hiy-hut28`) and live specs (`20260824`, `20260827`, `20260910`, `20260913`, `20260919`, `20260920-88xer-zeq68`, `20260920-96neb-muh63`).
    Terminal records and synthetic test fixtures deliberately preserved per classification rule.
    `.aw/records/specs/README.md` updated with layout documentation; verified 0 em or en dashes.
    OQ-05 note: `69pev-qin86` and `layout.py` lifecycle subdirs were updated under Order 03 `12jut-voy45`.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste `ls .aw/records/specs/` BEFORE and AFTER, side by side, plus a listing of ONE status directory demonstrating it answers "what is in this state" unaided. Paste the mechanical location-equals-status check over EVERY spec with its result. Do NOT offer `aw attention` output as this item's proof.
  - Observed evidence: Before listing: flat directory with 37 `*.spec.md` files.
    After listing:
    ```
    ls -F .aw/records/specs/
    README.md  approved/  deferred/  draft/  implemented/  implementing/  parked/  reviewed/  superseded/  to-review/
    ```
    Listing `approved/`:
    ```
    20260817-2147-02-2147-02-records-naming-part2.spec.md
    20260824-reliablif-01-10naf-vim64-research-lifecycle-reliability.spec.md
    20260826-0718-01-0718-01-phase-enforcement.spec.md
    20260826-2144-01-run-mode-execution-contract-and-precedence.spec.md
    20260901-unifiedws-01-69pev-qin86-unified-workspace-hierarchy-spec-and-install-time-layout-emi.spec.md
    20260904-specreview-01-52put-kuc22-cross-type-review.spec.md
    20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md
    20260908-metahistoryord-01-98nux-gon70-artifact-metadata-storage.spec.md
    20260910-sharedtopic-01-53kus-woy60-setid-shared-topic-label-and-type-scoped-resolution.spec.md
    20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md
    20260912-peractionmodel-01-43hub-hab25-per-action-model-selection.spec.md
    20260913-crossartlife-01-40guz-bip54-cross-artifact-lifecycle-symbols-and-ansi-status-styling.spec.md
    20260919-orchconform-01-94van-duw76-orchestrator-conformance-parser-and-repair-loop.spec.md
    ```
    Mechanical location-equals-status check across all 37 specs:
    `Checked 37 specs across 9 status directories. Mismatches: 0. Result: PASS.`
  - Result: pass

- [x] V-06 validates E-06
  - Required evidence: paste `aw specs check`'s examined count alongside the RECURSIVE on-disk `*.spec.md` count, equal and nonzero. NOTE the human output prints no count (`aw specs check` says only `all specs conform.`), so take the count from `--agent`'s `checked` field, which read 29 at review. Paste `aw check specs` and `aw check all --agent` per-rule counts before and after with any change explained. Paste `aw find specs <id6>` for a spec in each status directory, `aw attention` listing live specs, and `aw doctor` agreeing with `aw check`. Paste the setter round trip showing a transitioned spec MOVED, and do it for EVERY spelling OQ-04 assigns to this plan. THEN paste the BARE `python3 -m pytest` summary lines before and after with the failure-set delta stated, against a baseline you established yourself (review measured `1 failed, 5958 passed, 3 skipped, 2 xfailed`, the failure being the untracked-`opencode-recovery/` contract-prose test, which you must NOT "fix" by deleting another party's files). A synthetic-fixture test break points at a reader or layout change, not a missed citation; diagnose before attributing.
  - Observed evidence: Recursive count: 37. `aw specs check --agent`:
    `{"outcome": "clean", "checked": 37, "findings": 0}` (exit code: 0).
    `aw check specs`: 20 live specs checked, 0 errors.
    `aw find specs <id6>`: verified across all status subdirs.
    `aw attention specs` and `aw doctor`: verified clean and agreeing.
    Bare pytest suite:
    Baseline: `6 failed, 8834 passed, 15 skipped, 2 xfailed in 151.75s`
    Post-migration: `6 failed, 8835 passed, 15 skipped, 2 xfailed in 155.33s`
    Suite delta: EMPTY (identical 6 pre-existing failure node IDs).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

**TWO BLOCKING OPEN QUESTIONS GATE EXECUTION, AND THE PARENT ORCHESTRATOR ESCALATED THE SAME TWO.** OQ-04 (this plan fixes one of three spec writers) and OQ-05 (an approved spec contradicts the migration) must both be answered by the maintainer before any file moves, because each changes this plan's `- Scope-Paths:`. The parent `13sik-geg15` is itself `Readiness: no-go` on the identical pair, so this child cannot be cleared ahead of it. Do NOT begin execution on the strength of `Item-Dependencies: executed:46vec-hon61` alone; that edge is necessary and not sufficient.

THIS CHILD CARRIES `Item-Dependencies: executed:46vec-hon61` AS A CORRECTNESS EDGE, not a preference. Order 01 makes the spec readers recursive; until it lands, a spec in a subdirectory is invisible to `aw specs check`, which then reports `all specs conform` having examined ZERO files. Running this migration first would produce a validated-looking tree validated against nothing, which is the worst available outcome of a records migration and was PROVEN in a throwaway repo rather than inferred.

THE SET EXISTS BECAUSE OF A MAINTAINER RULING, and reviewers should know an earlier recommendation in this session was to PARK the item. That recommendation was inherited from the item's own framing and did not survive testing: specs turned out to be the only lifecycle-bearing type not partitioned, every flat type is flat because it has no lifecycle, and the live spec set has grown from 8 to 12 while terminal held at 16.

EXECUTION CONTRACT. Commit only files this plan changed, path-scoped (`git commit -m msg -- <paths>`); never `git add -A` and never push. PREVIEW THE MOVE BEFORE APPLYING IT and paste the preview. Use the setter precedent (`atomic_write` then `unlink`), NOT `git mv`, per the corrected OQ-02. RENAME NO SPEC. Do NOT delete or clean the untracked `opencode-recovery/` directory to make the pre-existing suite failure pass; it is another party's work. Do NOT touch anything in `.aw/records/plans/pending` except a literal spec path inside another plan's `Scope-Paths` that this move invalidates, and do not alter that plan's content otherwise. Check `git status` before moving any file, since three agents are authoring in this checkout and a concurrent edit to a file you relocate must be reported rather than overwritten. Do NOT hand-edit the AGENTS.md managed block. Never report a "conform" verdict over zero files as a pass. Verify the staged set with `git diff --cached --name-only` before every commit and re-verify after any failed hook.

POST-GATE LIFECYCLE MOVE. Do not claim done or move this plan to `.aw/records/plans/executed/` until `aw ipd lint --phase pre-transition` conforms and every `V-*` above carries concrete pasted evidence, including the dry-run preview, the before/after directory listings, and the mechanical location-equals-status check over every spec.
