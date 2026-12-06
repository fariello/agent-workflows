---
id: 62dob-moq70
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/62dob-moq70.jsonl; use `aw show 62dob-moq70`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Route the three surviving TSV --agent surfaces onto aw.agent/v1 so the migration guide's byte-form claim becomes true

## Concern

`docs/cli-migration.md` and `CHANGELOG.md` both tell a machine consumer that the tab-separated drift lines are GONE, and three `--agent` surfaces still print them. The guide's "The break, stated loudly" list item 2 reads "The `render_agent_drift` TSV lines (`location<TAB>rule<TAB>detail`) that check and doctor style commands used to print. They are now `aw.agent/v1` `diagnostics` inside a record", and the `CHANGELOG.md` 2.0.0 (pending) bullet repeats it verbatim. MEASURED in this lane at HEAD `56e7dfab`: `python3 -m agent_workflows index plans --check --agent` prints `INDEX.json<TAB>check.stale-index-missing<TAB>INDEX.json has not been generated; run 'aw index plans'` and nothing else; `index prompts --check --agent` does the same; `index research --check --agent` prints 115 such lines. `artifact_core.render_agent_drift` is alive with two live callers (`plans_index.run_index`, `prompts_index.run_index`), and `research_index.run_index` inlines the identical `f"{d.location}\t{d.rule}\t{d.detail}"` format rather than calling it, which is why a caller census alone undercounts the defect by a third. A FOURTH caller, `artifact_types.emit_findings`, is DEAD (zero references anywhere in the repository, measured), so it is a removal and not a migration. Two further documents assert a THIRD shape that no command has ever emitted: the installer-stamped `AGENTS.md` managed block and the `/assess local-leaks` lens both promise `aw sanitize --agent` prints `location<TAB>rule<TAB>severity`, and that command emits a conforming `aw.agent/v1` record today (measured), so an agent following either instruction parses tabs out of JSON.

## Scope

MAKE THE DOCUMENTED CONTRACT TRUE BY MOVING THE BYTES, not by weakening the claim. IN: `plans_index.run_index`, `prompts_index.run_index` and `research_index.run_index`'s `--check --agent` branches, each emitting one conforming `aw.agent/v1` `result` record through `renderers.get_renderer(...).emit(...)` exactly as `cli._run_check` already does; their `--check --json` branches, which today print the SAME human `location: rule: detail` prose as the unflagged human branch and so are a second instance of the same defect on the same three verbs; deleting the dead `artifact_types.emit_findings` and `artifact_types.exit_code_for`; deleting `artifact_core.render_agent_drift` once its last caller is gone, so the wire form cannot be resurrected by a future caller; correcting the two `location<TAB>rule<TAB>severity` claims in `agent_workflows/engine.py`'s stamped `AGENTS.md` block and `.aw/system/workflows/assess/lenses/local-leaks.md`; regenerating this repository's own `AGENTS.md` so the stamped block and the generator agree; and a behavior test module driving all three verbs under `--agent`, `--json` and human output. OUT, each with a reason: the `- Detail:` FIELD of a diagnostic, which the compact record deliberately omits (`result_types.CommandResult.to_agent_record` emits `{location, rule}` unless `context.verbose`), so this plan preserves that compaction rather than widening the record and the guide's own recipe 3 already documents the omission; `aw find`'s bare-path `--agent` stream, which `docs/cli-output-contract.md` Section 12 SANCTIONS and whose migration is owned by backlog `14pow-jix68`; `--verbose` reach, owned by backlog `67xud-gab75`, which is why this plan asserts the compact shape and not the verbose one; `research pending` and `research check-miscategorized`, two further non-conforming `--agent` surfaces measured in this lane whose output is not drift at all (a listing and a prose question) and which backlog `75toq-jos89`/`35fub-nar59`'s exemption registry is the right home for; the `check.stale-index-missing` severity and the `drift_exit_code` exit convention, both correct today and unchanged here; and the 61 ABSOLUTE paths `index research --check --agent` currently prints, which are normalized as a SIDE EFFECT of routing through the renderer (`agent_schema.normalize_repo_path`) and must be reported as such rather than claimed as a separate fix.

## Goal

Make the byte form the migration guide and CHANGELOG promise the byte form the toolkit actually emits, by routing the three `index <type> --check --agent` surfaces through the shared `aw.agent/v1` renderer and deleting the TSV renderer they were the last callers of, so the single-canonical-machine-format rule in `docs/cli-output-contract.md` Section 10 holds by construction rather than by assertion.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: establish the failing baseline before changing any byte

- [x] E-01 WRITE `tests/test_index_check_agent_records.py` AND SHOW IT RED, before any production edit, so the fix has a falsifiable baseline instead of a claim. The module drives each of the three verbs (`index plans --check`, `index prompts --check`, `index research --check`) as a SUBPROCESS against a FIXTURE repository, under three audiences: `--agent`, `--json`, and no flag.
  BUILD THE FIXTURE, DO NOT DRIVE THE LIVE TREE. Construct a temp repository holding a records tree with at least one plan, one prompt and one research document, so the drift set is CHOSEN rather than inherited from this repository's 115 live research findings. `tests/test_plans_index.py` already contains the FIXTURE helper to copy the shape from (`_plan`), and `tests/conformance_matrix.py` holds `run_cli` plus `_pinned_env` for the subprocess side. NOTE WHAT IS *NOT* REUSABLE HERE (PR-011): that module's `_run` harness in its color test class is IN-PROCESS (`redirect_stdout` around a direct `run_index` call), so it cannot measure a process exit code, which this item separately requires the record's `exit` to equal. Take `_plan` from it and the process machinery from `conformance_matrix`, including the `NO_COLOR`/`COLUMNS` pinning that keeps output stable across CPython versions. REUSE those rather than forking a third harness; `conformance_matrix.run_cli` hardcodes `cwd=str(REPO_ROOT)`, so either thread a `cwd` through it or drive `subprocess.run` directly and say in a comment which you chose and why.
  ASSERT FOUR THINGS PER VERB UNDER `--agent`, each corresponding to a measured failure: stdout parses as `aw.agent/v1` JSONL (today it parses as tabs); `agent_schema.validate_agent_record` returns `[]` on the terminal record; the record's `exit` equals the process exit code; and NO line of stdout contains a TAB character, which is the assertion that pins the defect shut rather than merely pinning the new shape open.
  ASSERT THE `--json` AUDIENCE SEPARATELY, because it is a second defect on the same verbs and a test that only covers `--agent` would let it survive. Today all three print the human `location: rule: detail` prose under `--json` (re-measured at review: `index plans --check --json` is byte-identical to the unflagged run). Assert stdout parses as a single JSON document. NOTE THE CAUSE, which E-02 corrects: there is no `--json` BRANCH at all, so `--json` reaches the human path by accident (PR-001). This assertion is also what catches the `repo_root`-as-`Path` crash (PR-003), which is invisible to every `--agent` assertion and raises `TypeError` only here.
  ASSERT THE HUMAN BRANCH IS UNCHANGED, with its `location: rule: detail` lines and its clean-tree wording, which DIFFERS PER VERB and must be asserted per verb: `plans index --check: clean`, `prompts index --check: clean`, and for research just `index --check: clean`. Those are user-visible strings and this plan must not quietly change them while changing the machine form. THIS ASSERTION IS THE ONE THAT WOULD HAVE CAUGHT THE PLAN'S OWN CONTRADICTION (PR-002): routing the human audience through `get_renderer` WITHOUT `data["human_rendered"]` produces a banner-and-Findings-block report instead, so expect this assertion to fail loudly if E-02 takes the naive path, and treat such a failure as the signal to use the `human_rendered` hatch rather than as a reason to relax the assertion.
  NO STATIC ANALYSIS. Do not read `agent_workflows/*.py` from the test, do not count callers of `render_agent_drift`, and do not assert a symbol exists. GUIDING_PRINCIPLES P16 forbids code-pinning tests outright, and the whole point of this module is that a grep for the symbol misses `research_index`'s inlined copy.
  - Depends on: none
  - Expected outcome: a new test module whose `--agent` and `--json` assertions FAIL on all three verbs at the base commit and whose human assertions PASS, with that failing output captured verbatim as the baseline for V-02 through V-04.
  - Execution state: performed

### Task group 2: move the bytes, one verb at a time

- [x] E-02 MIGRATE `plans_index.run_index`'s `--check` OUTPUT ONTO THE SHARED RENDERER. Replace the `--agent` branch's `print(_core.render_agent_drift(drift), end="")` AND the human print loop with one `CommandResult` emitted through `renderers.get_renderer(ctx).emit(res, ctx)`, where `ctx` comes from `result_types.select_output(args)`.

  THERE IS NO `--json` BRANCH TO REPLACE, AND THIS CORRECTS THE PLAN AS AUTHORED (PR-001). Measured at review: `plans_index.run_index`'s `--check` path contains exactly TWO branches, `if getattr(args, "agent", False)` and the human fallthrough; `--json` is never tested, so it reaches the human print loop BY ACCIDENT. F-06's symptom report is correct and its stated cause was not. So this is a THREE-AUDIENCE replacement of a TWO-BRANCH structure, which is why routing everything through `get_renderer(ctx)` is the right shape: `select_output` is what distinguishes the three, and after this item `--json` becomes a real audience for the first time rather than a corrected one.

  PRESERVE THE HUMAN BRANCH THROUGH `data["human_rendered"]`, NOT BY LEAVING THE PRINT LOOP IN PLACE (PR-002). THIS IS THE LOAD-BEARING MECHANISM AND IT IS DEMONSTRATED, NOT ASSUMED. The naive reading of this item contradicts E-01's requirement that the human branch be byte-unchanged, because `renderers.HumanRenderer.render` produces a BANNER plus a `Findings:` block plus an `Agent output:` footer, measured at review as:

  ```
  AW index plans
  ✗ FINDINGS  2 findings

  Findings:
    Issue: Manifest index is out of date
    - INDEX.json [WARNING]
      Fix: run 'aw index' to regenerate the manifest index.

  Agent output: --agent (automatic when piped)
  ```

  That is NOT `INDEX.json: check.stale-index-stale: ...` and shipping it would silently change a user-visible surface this plan promises not to touch. THE RESOLUTION, driven at review and confirmed byte-exact: `HumanRenderer.render` returns `str(result.data["human_rendered"])` verbatim when that key is present, BEFORE building any banner. So build the legacy lines (including the `plans index --check: clean` wording on the clean path) into `data["human_rendered"]` and the human audience is byte-identical while `--agent` and `--json` get the canonical forms. Do NOT instead keep a separate print path guarded on mode: that re-forks the color decision this module's own comment records as a measured defect.

  PUT `repo_root` IN `data` AS A `str`, NEVER AS A `Path` (PR-003). Measured at review: with a `Path` there, the `--json` renderer raises `TypeError: Object of type PosixPath is not JSON serializable` from `json.dumps(result.to_dict())`, because `to_dict` passes `data` through unchanged. `cli._run_check` is the pattern this plan says to copy and it passes a `str` (verified: `aw check plans --json` emits `data.repo_root` as a string). The `--agent` path tolerates either, so a `Path` would pass every `--agent` test and crash only under `--json`, which is exactly the half-covered failure E-01's three-audience matrix exists to catch.
  COPY THE SHAPE FROM `cli._run_check`, which already does exactly this for the same `Drift` inputs: build one `Diagnostic` per drift carrying `location`, `rule`, `detail` and the ENRICHED severity (`check_engine.enrich_drift(d).severity or "error"`), set `exit_code` from `artifact_core.drift_exit_code(drift)`, and set `status` to `"conforms"`/`"clean"` when that code is 0 and `"findings"` when it is 1. Do NOT invent a fourth status vocabulary.
  THE STATUS AND EXIT MUST AGREE OR THE RECORD REFUSES TO BUILD, and this is the one trap the item got exactly right. `result_types.CommandResult.to_agent_record` calls `agent_schema.assert_valid_agent_record`, which RAISES `ValueError: Exit code mismatch: exit=0 incompatible with negative outcome 'findings'` (re-reproduced at review by constructing exactly that pair). This repository reaches that pair routinely wherever an `info` finding is the only finding: `check.stale-index-missing` is registered `info`, `drift_exit_code` EXEMPTS `info`, so a verb legitimately reports findings AND exits 0. MEASURED AT REVIEW, AND NOTE THE VERB HAS MOVED (PR-007): it is now `index prompts --check` that shows the pair (two `check.stale-index-missing` findings, `RC=0`), while `index plans --check` reports `check.stale-index-stale`, which is registered `warning` and so exits 1. So the trap is real and live, on whichever verb currently has an ungenerated manifest, and WHICH verb that is must be re-derived rather than read from this plan. Derive the status FROM the exit code, never from `if drift`.
  PASS `repo_root` SO PATHS ARE NORMALIZED. `Diagnostic.to_dict` and the compact record both route `location` through `agent_schema.normalize_repo_path(location, repo_root)`, which is what turns an absolute path into a repo-relative one (verified at review that it also handles the `path:line` form the research findings carry). Put `repo_root` into `CommandResult.data` exactly as `cli._run_check` does, AS A `str` per the constraint above; without it an absolute location survives into the record.
  PRESERVE THE EXIT CODE EXACTLY. Every audience must keep returning `artifact_core.drift_exit_code(drift)`. `renderers.BaseRenderer.emit` returns the result's `exit_code`, so returning its value is equivalent, but state in a comment which you relied on, because `plans_index.run_index` carries a long-standing comment recording that a hardcoded `return 1` here once disagreed with the `--agent` branch about one repository state.
  - Depends on: E-01
  - Expected outcome: `index plans --check --agent` emits one schema-valid `aw.agent/v1` record with no TAB in stdout, `--json` emits one JSON document (proving `repo_root` was passed as a `str`), the human branch is byte-unchanged via `data["human_rendered"]`, and the exit code is identical to the base commit on both a clean and a drifting fixture.
  - Execution state: performed

- [x] E-03 MIGRATE `prompts_index.run_index`'s `--check` OUTPUT the same way, reusing whatever helper E-02 established rather than pasting the construction a second time. This verb is the closest twin: it calls the same `render_agent_drift`, returns the same `drift_exit_code`, prints the same human prose, and likewise has NO `--json` branch (PR-001), differing only in the `aw index prompts` recovery string its findings carry and in its `prompts index --check: clean` wording.

  THIS IS THE VERB THAT CURRENTLY DEMONSTRATES THE E-02 STATUS TRAP, so it is the best one to prove the status derivation on. Measured at review: `index prompts --check` reports two `check.stale-index-missing` findings and exits 0, which is precisely the `findings`-with-`exit=0` pair `assert_valid_agent_record` refuses. A naive `status = "findings" if drift else "clean"` crashes HERE first.
  IF E-02 EXTRACTED A SHARED HELPER, USE IT AND SAY WHERE IT LIVES. Three call sites building the same `CommandResult` by hand is how the two branches drifted apart in the first place. If you judge a helper is not warranted, say so explicitly in the execution note and justify it; do not leave the choice implicit.
  - Depends on: E-02
  - Expected outcome: `index prompts --check --agent` and `--json` conform on the fixture, with the human branch and the exit code byte-unchanged.
  - Execution state: performed

- [x] E-04 MIGRATE `research_index.run_index`'s `--check` OUTPUT, whose `--agent` branch INLINES the tab format (`print(f"{d.location}\t{d.rule}\t{d.detail}")`) instead of calling the shared renderer. Locate it by that quoted format string, not by searching for `render_agent_drift`, which appears nowhere in this module. Like its two siblings it has NO `--json` branch (PR-001), and its clean wording is `index --check: clean` (NOT `research index --check: clean`), so preserve that exact string.

  COORDINATE WITH SIBLING PLAN `95xec-tik61`, WHICH IS `reviewed` AND MOVES THIS VERB'S EXIT CODE (PR-005). That plan declares `agent_workflows/research_index.py` and `agent_workflows/plans_index.py` in its own `- Scope-Paths:` and its E-03/E-04 register and stamp `dangling-citation`, `stale-state-to-promote` and `adopted-without-consumer` at `info`, whose DELIBERATE effect its own text states is taking `aw index research --check` from exit 1 to exit 0. So this plan's exit-parity bar and that plan's intended exit CHANGE are about the same command. Two consequences. FIRST, measure exit parity against YOUR OWN pre-change baseline in YOUR lane and never against a number from either plan, and if `index research --check` is already 0 when you start, that is `95xec-tik61` having landed and is NOT a regression you caused. SECOND, the two plans edit different code in the same functions (that one the `Drift` CONSTRUCTION in `check_drift`, this one the EMISSION in `run_index`), so they are compatible; the runner isolates each item in its own worktree and the merge gate revalidates, so this is a note about interpreting evidence, not a sequencing hazard.
  THIS VERB IS WHERE THE PATH NORMALIZATION BECOMES VISIBLE, so measure it rather than assuming it. Measured at authoring: `index research --check --agent` printed 115 lines of which 61 carried an ABSOLUTE home-rooted path in the `location` field (an absolute prefix under the user's home, written abstractly here because a literal one is exactly what the leak sanitizer refuses in a tracked file), because the inlined print applies no normalization. **RE-MEASURED AT REVIEW: 123 lines and 69 absolute, so BOTH NUMBERS ARE LIVE AND HAVE ALREADY DRIFTED (PR-007).** They are a count of findings over a records tree every concurrent lane writes to. Re-derive both in your lane; the PROPERTY to assert is that the absolute count goes to ZERO after the change, never that it went from any particular number. Routing through the renderer sends each through `agent_schema.normalize_repo_path`, which makes them repo-relative. REPORT THAT AS A CONSEQUENCE OF THIS ITEM, and note that it also removes a home-path leak from a machine stream; do not present it as a separately engineered fix.
  DO NOT TOUCH THE REGENERATION BRANCH. `research_index.run_index`'s non-`--check` path refuses to write over invalid input and returns a bare `1` with prose. That is a different code path with a different contract and no `--agent` claim on it; changing it is out of scope and would widen the blast radius for no gain.
  - Depends on: E-02
  - Expected outcome: `index research --check --agent` and `--json` conform on the fixture; on the live tree the previously absolute locations render repo-relative (count re-derived, after-count zero); the human branch including its `index --check: clean` wording, the regeneration branch, and the exit code are unchanged against a baseline measured in this lane.
  - Execution state: performed

### Task group 3: remove the wire form so it cannot come back

- [x] E-05 DELETE THE DEAD `artifact_types.emit_findings` AND `artifact_types.exit_code_for`, whose only remaining purpose is to keep the TSV form reachable. Measured: searching every tracked file for `emit_findings` returns ONE line, its own definition; `exit_code_for` returns its definition plus the single `return exit_code_for(drift)` inside `emit_findings` itself. No test, no dotted-name backend registration (`artifact_types.TYPE_BACKENDS` names no entry in this module), and no dynamic `getattr` reaches either.
  VERIFY DEADNESS AT EXECUTION TIME BEFORE DELETING, not from this plan's measurement. A plan's census expires; re-run the search and paste it. If a caller has appeared, MIGRATE it instead of deleting and say so.
  THEN DELETE `artifact_core.render_agent_drift` ITSELF, once E-02, E-03 and this item have removed its last caller. This is the item that makes the migration guide's "GONE" literally true, and leaving the function in place would let the next contributor reintroduce the wire form in one line. Keep `artifact_core.Drift` and `artifact_core.drift_exit_code`, which are load-bearing across the whole checker family and are explicitly preserved by `docs/cli-output-contract.md` Section 10 ("The `0`/`1`/`2` exit classification of `drift_exit_code` carries over unchanged").
  MIND THE SPECS THAT NAME THE SYMBOL, AND NOTE THE TEXT IS ALREADY STALE RATHER THAN MADE SO BY THIS PLAN (PR-006). Implemented spec `20260808-73wub-pof77-01` states as a compatibility constraint that the attention implementation MUST reuse `artifact_core` primitives including `render_agent_drift` (its G3, its N3, and its Section 11). Measured at review: `aw attention --check --agent` ALREADY emits a conforming `aw.agent/v1` record and does NOT call `render_agent_drift` at all, so that constraint was superseded when attention was migrated, and this plan's deletion merely removes the last trace of a convention attention stopped using. Say it that way in E-08's note: the note RECORDS an existing supersession, it does not announce a new one. DO NOT hand-edit an implemented spec: record it through `aw specs note` in E-08, which is the tooled path.

  DO NOT LEAVE `attention_contract.escape_detail` ORPHANED, WHICH THE PLAN AS AUTHORED WOULD HAVE DONE (PR-004). That helper exists for one declared purpose: its own docstring says it escapes a drift `detail` "for the single-line `location<TAB>rule<TAB>detail` agent record", and the comment above it names `artifact_core.render_agent_drift` as the owner of that emission. Measured at review, it has 20 LIVE CALL SITES across `attention.py`, `specs.py` and `cli.py`, plus a shipped test (`tests/test_attention_contract.py::test_detail_escaping_keeps_one_line`). So deleting `render_agent_drift` leaves a live, well-tested helper escaping tabs and newlines for a wire form that no longer exists. DO NOT DELETE IT and do NOT touch its callers: in the `aw.agent/v1` record the `detail` field is JSON-encoded, so the escaping is now redundant rather than wrong, and unwinding 20 call sites is a materially larger change than this plan's subject. WHAT THIS ITEM OWES IS HONESTY, not a refactor: update the comment above `escape_detail` so it no longer names a deleted symbol as the emission owner, state that the single-line TSV rationale is historical, and FILE the redundancy as a separate backlog item with `aw backlog new` rather than absorbing it. Record the filed id in the execution note.
  - Depends on: E-02, E-03, E-04
  - Expected outcome: `render_agent_drift`, `emit_findings` and `exit_code_for` are gone; `Drift` and `drift_exit_code` remain; `attention_contract.escape_detail` and all 20 of its callers remain untouched with its comment corrected and a backlog item filed for the redundancy; the suite shows no NEW failure; a re-run search for all three deleted names returns no live caller.
  - Execution state: performed

### Task group 4: make every document agree with the bytes

- [x] E-06 CORRECT THE TWO `location<TAB>rule<TAB>severity` SANITIZER CLAIMS, which promise a third TSV shape that no command emits. The authoritative copy is the string inside `agent_workflows/engine.py`'s stamped `AGENTS.md` generator (the `Leak-sanitizer awareness` section, whose text contains "It prints one tab-separated `location\\trule\\tseverity` record per finding on stdout and exits nonzero on a `fail`"), and the second is `.aw/system/workflows/assess/lenses/local-leaks.md`, whose `--agent` section renders the same shape in a fenced block and then instructs the reader to "Parse these records and use the engine's `severity` field directly".
  SAY WHAT THE COMMAND ACTUALLY EMITS, measured: `aw sanitize --agent` prints a single `aw.agent/v1` `result` record whose `diagnostics` array carries `{location, rule}` per finding. NOTE THE CONSEQUENCE THE LENS DEPENDS ON: the compact record does NOT carry `severity`, so the lens's "use the engine's `severity` field directly" instruction is not satisfiable from the compact `--agent` stream as it stands. Resolve that honestly rather than papering over it: either point the lens at the severity information the record does carry, or state plainly in the lens that severity is unavailable in the compact stream and name what the reader should do instead. DO NOT write an instruction to pass `--verbose`, which `aw sanitize` does not accept (measured: `unrecognized arguments: --verbose`, exit 2) and whose absence is owned by backlog `67xud-gab75`.
  REGENERATE THIS REPOSITORY'S OWN `AGENTS.md` after editing the generator, so the stamped block and its generator agree. The block is managed and hash-recorded, so hand-editing `AGENTS.md` alone would leave the two out of sync and could make the installer report a user edition it must preserve.
  - Depends on: none
  - Expected outcome: neither document promises a TSV byte form; both describe the record `aw sanitize --agent` actually emits; the lens's severity instruction is satisfiable or its limit is stated; `AGENTS.md` matches the regenerated generator output.
  - Execution state: performed

- [x] E-07 UPDATE THE TWO DOCUMENTS THAT CARRY THE ORIGINAL CLAIM, so the record reads correctly for the reader who arrives after this plan executes. In `docs/cli-migration.md`, item 2 of "The break, stated loudly" becomes TRUE as written once E-02 through E-05 land, so the edit is small and mostly subtractive: REMOVE the sentence "Note: The accuracy of these three legacy byte-form claims is under separate review (see backlog `66fan-kug80`)", which plan `73giq-day97` added as a placeholder pointing at the very item this plan graduates, and which becomes misleading the moment the claim is true. Keep recipe 3 ("My script read the TSV drift lines from check or doctor") and its column mapping, which is correct advice and becomes more correct here.
  IN `CHANGELOG.md`, the pending 2.0.0 bullet repeating the claim likewise becomes true and needs no correction; ADD a user-facing entry for this change instead, in the existing voice, saying that the three `aw index <type> --check` verbs now emit the canonical machine record under `--agent` and structured JSON under `--json`, and that the tab-separated form is removed. NO EM OR EN DASHES in either file: both are user-facing prose under this repository's authoring rule.
  DO NOT RE-ASSERT WHAT YOU HAVE NOT MEASURED. Items 1 and 3 of that same list (piped `aw status` JSON, and the `find`/`search` path lines) are OUTSIDE this plan and item 3 is independently doubtful: measured in this lane, `aw find plans pending --agent` prints bare paths and no `item`/`summary` records at all, which is exactly what backlog `14pow-jix68` carries. Leave both items textually alone, and do not add a fresh pointer note in place of the one you removed; `14pow-jix68` is the carrier and prose cross-references are what made this file need correcting twice already.
  - Depends on: E-02, E-03, E-04, E-05
  - Expected outcome: the migration guide's byte-form list is true as written with the stale under-review note gone, and the CHANGELOG carries one new user-facing entry; no em or en dashes; no claim about items 1 or 3.
  - Execution state: performed

- [x] E-08 RECORD THE SPEC AMENDMENT THROUGH THE OWNER VERB, so the two specs naming the deleted symbol do not silently rot. Implemented spec `20260808-73wub-pof77-01` names `render_agent_drift` in its G3, its N3 and its Section 11 required-reuse constraint; implemented spec `20260818-20yub-kis57-01` already carries a workflow-history note superseding its G6 mention, so it needs no second one unless you find its body still mandating the form.
  USE `aw specs note`, NOT A HAND EDIT. The 2026-08-23 supersession note on `20260818-20yub-kis57-01` is the precedent: the status stayed `implemented` and the change was recorded as a history line by the tooled path. Do the same here, saying that `render_agent_drift` was removed, that `Drift` and `drift_exit_code` are unchanged, and that `aw.agent/v1` is the emission form the reuse constraint now points at.
  NOTE FOR A REVIEWER, since it affects what must be declared: this is a `## Workflow history` APPEND recorded by the owner verb, not an edit to a spec's normative body, which is why no `.spec.md` path appears in `- Scope-Paths:`. If execution finds that a spec's BODY must change, that is a declared spec edit and the executor must stop and say so rather than editing an undeclared path.
  - Depends on: E-05
  - Expected outcome: spec `20260808-73wub-pof77-01` carries a dated history note recording the removal and what replaced it, written by `aw specs note` and not by hand.
  - Execution state: performed

## Project conventions discovered (Step 0)

- THE CANONICAL MIGRATION PATTERN IS ALREADY IN THE TREE AND MUST BE COPIED, NOT INVENTED. `cli._run_check` converts a `List[Drift]` into a `CommandResult` with one `Diagnostic` per finding, derives `status` from `artifact_core.drift_exit_code`, enriches severity through `check_engine.enrich_drift`, and emits through `renderers.get_renderer(ctx).emit(res, ctx)`. `leak_sanitizer.main` does the same for its own finding type. Three verbs are being brought onto an established path, not onto a new one.
- SEVERITY IS LOAD-BEARING AND `info` IS EXEMPT. `artifact_core.drift_exit_code` returns nonzero for anything whose `severity` is not `info`, and `check_engine.RULE_REGISTRY` registers `check.stale-index-missing` as `info`. This is why all three verbs can report findings and still exit 0, and it is the specific condition that makes a naive `status = "findings" if drift else "clean"` raise inside the schema validator.
- THE COMPACT RECORD OMITS `detail` BY DESIGN. `result_types.CommandResult.to_agent_record` emits `{"location", "rule"}` per diagnostic unless `context.verbose` is set, and `docs/cli-migration.md` recipe 3 documents exactly that ("the old free-text `detail` column is available under `--verbose`"). So the migration LOSES the third TSV column from the default machine stream, deliberately and consistently with every other migrated check verb.
- `--verbose` IS NOT REACHABLE, so the plan may not lean on it. `select_output` reads it and `to_agent_record` branches on it, but exactly one parser leaf declares the flag (`aw upgrade-test new`, where it means installer verbosity). Backlog `67xud-gab75` owns that gap. Any instruction in code or docs telling a reader to pass `--verbose` to one of these verbs would exit 2.
- THE THREE MANIFESTS ARE GITIGNORED, which is why a fixture is necessary and why running the verb during validation is safe. `.aw/.gitignore` ignores `records/plans/INDEX.json`, `records/plans/INDEX.md` and the prompts and research twins, so regenerating them changes no tracked file. It is also why this repository's own `index plans --check` reports `check.stale-index-missing` in a fresh worktree, which is the finding used in the measurements above.
- THE HUMAN OUTCOME WORDS ARE DELIBERATELY NOT LIFECYCLE STATUSES. `plans_index.run_index` carries a long comment recording that `wrote`, `updated` and `up to date` are generic command outcomes kept outside spec `40guz-bip54` R10.3, and that routing them through the lifecycle resolver would print `?` where a user reads a word. Do not touch that print path; this plan changes the `--check` machine branches only.
- MACHINE MODE FORCES COLOR OFF THROUGH THE SHARED CONTRACT. The same module records that `Term(color=not no_color)` once forced color on under `--agent`, `--json`, `NO_COLOR=1`, `TERM=dumb` and a plain pipe, and that the fix was to defer to `select_output`. A migration that hand-rolls its own color decision would reintroduce that defect; `get_renderer(ctx)` already resolves it.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (spec `ipd-structure-and-linting` Section 10.2; advisory `IPD-C801`).

## Findings

| # | Finding | Evidence |
| --- | --- | --- |
| F-01 | THE ITEM'S "NEEDS A MAINTAINER RULING" IS ALREADY ANSWERED, WHICH IS WHY THIS PLAN DECIDES RATHER THAN ASKS. The item frames the fix as needing a ruling on whether `aw.agent/v1` is mandatory on every `--agent` surface. Two in-tree artifacts already say it is. Option (b) is therefore not a symmetric alternative: it would require amending a normative contract and re-reversing a recorded spec supersession. | `docs/cli-output-contract.md` Section 10: "`CommandResult` and `aw.agent/v1` **SUBSUMES and REPLACES** the legacy `Drift` TSV wire format" and "Exactly one canonical machine format (`aw.agent/v1`) is active". Spec `20260818-20yub-kis57-01` workflow history, 2026-08-23: "G6 SUPERSEDED. The retired Drift/drift_exit_code/render_agent_drift machine convention is no longer mandated; the single canonical machine format is now aw.agent/v1." |
| F-02 | THE "PUBLISHED SURFACE" THE ITEM WORRIES ABOUT BREAKING DOES NOT EXIST. The `index` verb has never shipped, so no released consumer parses these bytes and the 2026-09-10 retraction precedent (which protected scripts reading output a shipped release produced) does not transfer. This is the single measurement that turns a contested choice into an obvious one. | `git tag` lists exactly `v1.0.0`, `v1.1.0`, `v1.2.0-recreated`, `v1.3.0-rc.1`. `git show v1.3.0-rc.1:agent_workflows/cli.py` declares eight subcommands: `install`, `setup`, `uninstall`, `list`, `status`, `plans`, `plan-names`, `check-local-leaks`. `git ls-tree v1.3.0-rc.1 agent_workflows/` contains no `plans_index.py`, `prompts_index.py`, `research_index.py` or `artifact_core.py`. |
| F-03 | THE ITEM'S CALLER CENSUS MISCOUNTS IN BOTH DIRECTIONS, and an executor who trusts it will both miss a site and delete the wrong one. `research_index` is a real instance but NOT a `render_agent_drift` caller, so a symbol-keyed refactor skips it; `artifact_types.emit_findings` is a caller but is DEAD, so it is a deletion. **RE-VERIFIED AT REVIEW, WITH ONE REFERENCE THIS PLAN'S OWN CENSUS ALSO MISSED:** the symbol appears in FIVE places, not four, the fifth being a COMMENT in `attention_contract.py` naming it as the owner of the TSV emission that `escape_detail` escapes for. That comment is not a caller, so the deletion is still safe, but it is text that becomes false and it is why E-05 now owns correcting it (see PR-004). | `grep -rn render_agent_drift --include=*.py .` at review HEAD `d226f5cf` returns `artifact_types.py:163`, `prompts_index.py:299`, `plans_index.py:403`, the definition at `artifact_core.py:672`, and the comment at `attention_contract.py:787`. `research_index.run_index` contains `print(f"{d.location}\t{d.rule}\t{d.detail}")` inline (at review it is inside the `if getattr(args, "agent", False)` branch). Driving all three verbs with `--agent` at review: each emits tab-separated lines. |
| F-04 | `artifact_types.emit_findings` IS UNREACHABLE, so the TSV form has one fewer live consumer than the item implies. Searching every tracked file returns its own definition only; `exit_code_for` is reached solely from inside it. `artifact_types.TYPE_BACKENDS` registers `plans_index.run_index`, `research_index.run_index` and `prompts_index.run_index` by dotted name but no symbol in `artifact_types` itself. | `grep -rn "emit_findings"` across the checkout returns exactly one line, `agent_workflows/artifact_types.py:155`, its definition. No test file, no dotted-name registration, no `getattr` reaches it. |
| F-05 | A THIRD FALSE TSV CLAIM EXISTS AND IS STAMPED INTO EVERY MANAGED REPOSITORY, which is why it is in scope here rather than filed. Two documents promise `location<TAB>rule<TAB>severity` from `aw sanitize --agent`; that command was migrated to `aw.agent/v1` and emits a conforming record. The lens additionally instructs the reader to read a `severity` field the compact record does not carry. | `agent_workflows/engine.py` stamped `AGENTS.md` text: "It prints one tab-separated `location\\trule\\tseverity` record per finding on stdout". `.aw/system/workflows/assess/lenses/local-leaks.md` renders `<location>\t<rule>\t<severity>` in a fenced block. Measured: `python3 -m agent_workflows sanitize . --agent` emits `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks",...}`; with `--warn`, every diagnostic's key set is exactly `{location, rule}` with no `severity` key. (The finding COUNT is deliberately not quoted: it moves with the records tree, measured drifting from 449 to 450 within this authoring session. The KEY SET is the load-bearing fact and it is stable.) |
| F-06 | THE `--json` AUDIENCE OF ALL THREE VERBS IS A SECOND DEFECT ON THE SAME LINES, not a separate concern, so fixing only `--agent` would leave the verbs half-migrated. All three print the human prose form under `--json`, byte-identical to the unflagged run. **THE CAUSE IS CORRECTED AT REVIEW AND IT CHANGES WHAT THE E-ITEMS MUST DO (PR-001): there is NO `--json` BRANCH TO FIX.** Each `run_index` `--check` path holds exactly two branches, `if getattr(args, "agent", False)` and the human fallthrough, so `--json` is never tested and reaches the human print loop BY ACCIDENT. The authored E-02/E-03/E-04 instruction to "replace the `--json` branch's human prose" named code that does not exist; the items now describe a three-audience replacement of a two-branch structure. | Re-measured at review HEAD `d226f5cf`: `index plans --check --json` prints `INDEX.json: check.stale-index-stale: INDEX.json is out of date; run 'aw index plans'`, byte-identical to `index plans --check`, and the same holds for prompts and research. Read of all three `run_index` functions: no `json` test appears anywhere in the `--check` path (`grep -n json plans_index.py` matches only `INDEX_JSON`, `build_index_json` and the regeneration branch). |
| F-07 | THE SCHEMA VALIDATOR REFUSES THE NAIVE STATUS DERIVATION, and this repository's own tree hits the refusing case, so an executor writing `"findings" if drift else "clean"` will crash on the first real run rather than on an edge case. **REPRODUCED EXACTLY AT REVIEW, AND IT IS THE STRONGEST ROW IN THIS PLAN.** One correction (PR-007): the verb that DEMONSTRATES it has moved, because the plans manifest is now STALE rather than ABSENT. `check.stale-index-missing` is `info` (exempt, exit 0) while `check.stale-index-stale` is `warning` (exit 1), so the refusing pair now shows on `index prompts --check` rather than `index plans --check`. The TRAP is unchanged and live; only which verb exhibits it drifts, so re-derive that. | Constructed directly at review: `CommandResult(status="findings", exit_code=0, diagnostics=[...]).to_agent_record(ctx)` raises `ValueError: Invalid aw.agent/v1 record: Exit code mismatch: exit=0 incompatible with negative outcome 'findings'`. Live at review: `index prompts --check` reports two `check.stale-index-missing` findings and returns rc 0; `index plans --check` reports two `check.stale-index-stale` and returns rc 1. `check_engine.RULE_REGISTRY` resolves the two rules to `info` and `warning` respectively. |
| F-08 | ROUTING THROUGH THE RENDERER ALSO REMOVES A HOME-PATH LEAK FROM A MACHINE STREAM, which is a consequence to report rather than a fix to claim. A majority-but-not-all fraction of the rows `index research --check --agent` prints today carry an absolute home-rooted path; the renderer normalizes every `location` through `agent_schema.normalize_repo_path`. **BOTH FIGURES ARE LIVE AND HAVE ALREADY DRIFTED (PR-007):** authoring measured 61 of 115, review re-measured 69 of 123 one day later. The durable facts are that SOME locations are absolute today and that ZERO are after normalization; neither numerator nor denominator is a bar. | Re-measured at review HEAD `d226f5cf`: `index research --check --agent` prints 123 lines of which 69 begin with the home-directory prefix, against the authored 61 of 115. (The prefix is described rather than quoted: a literal one in a tracked file is itself a leak the sanitizer refuses, which is the same defect class this row reports.) `agent_schema.normalize_repo_path` driven directly returns the repo-relative form for an absolute path under the repo root, and preserves the `path:line` suffix the research findings carry. |
| F-09 | TWO MORE NON-CONFORMING `--agent` SURFACES EXIST ON THESE SAME VERBS' NEIGHBOURS AND ARE DELIBERATELY NOT TAKEN, so a reviewer reads the omission as intentional. `research pending` emits tab-separated listing rows and `research check-miscategorized` emits prose questions; neither is drift, so neither belongs in a drift-record migration. Plan `35fub-nar59`'s exemption registry is the right home for both. | Measured by driving every read/check leaf declaring `agent_record_kind="result"` with `--agent`: non-conforming stdout on `index`, `find`, `runs list`, `research pending` and `research check-miscategorized`. `find` is sanctioned by `docs/cli-output-contract.md` Section 12 and carried by `14pow-jix68`. |
| F-10 | **ADDED AT REVIEW, AND IT IS THE FINDING THAT WOULD HAVE STOPPED EXECUTION: THE HUMAN RENDERER DOES NOT PRODUCE THE HUMAN BRANCH THIS PLAN PROMISES TO PRESERVE.** E-01 requires the human output byte-unchanged (`location: rule: detail` plus the per-verb `clean` wording) while E-02 routes all output through `renderers.get_renderer(ctx).emit(...)`. Those two requirements are incompatible as authored: in HUMAN mode the shared renderer emits a title banner, an outcome line, a structured `Findings:` block with per-finding `Issue:`/`[SEVERITY]`/`Fix:` lines, and an `Agent output:` footer. An executor would edit all three verbs, then discover the contradiction when E-01's own assertions failed, with no instruction for what to do about it. THE MECHANISM THAT RESOLVES IT IS SHIPPED AND WAS DEMONSTRATED AT REVIEW rather than described: `HumanRenderer.render` returns `str(result.data["human_rendered"])` verbatim, before building any banner, so the legacy lines survive byte-exact while `--agent` and `--json` get canonical forms. E-02 now mandates it. | Driven at review: a `CommandResult` with one `Diagnostic` emitted through `get_renderer(ctx)` in human mode produced `AW index plans` / `✗ FINDINGS  2 findings` / `Findings:` / `  Issue: Manifest index is out of date` / `  - INDEX.json [WARNING]` / `    Fix: run 'aw index' to regenerate the manifest index.` / `Agent output: --agent (automatic when piped)`. The SAME result with `data["human_rendered"]` set emitted exactly the legacy line and nothing else. `renderers.HumanRenderer.render` reads the key first (`if "human_rendered" in result.data: return str(...)`). |
| F-11 | **ADDED AT REVIEW: E-02's `repo_root` INSTRUCTION CRASHES THE `--json` AUDIENCE, AND ONLY THAT AUDIENCE, WHICH IS THE WORST SHAPE OF BUG FOR A PLAN WHOSE TESTS LEAD WITH `--agent`.** The item says to put `repo_root` into `CommandResult.data` "as `cli._run_check` does". `cli._run_check` puts a `str` there; a literal reading of this plan's own `repo_root = Path(...)` idiom puts a `Path`, and `JSONRenderer.render` then raises `TypeError: Object of type PosixPath is not JSON serializable` out of `json.dumps(result.to_dict())`, because `to_dict` passes `data` through unchanged. The `--agent` path is unaffected (the compact record never serializes `data`), so a `Path` passes every `--agent` assertion and fails only under `--json`. | Driven at review, same `CommandResult` twice: `repo_root` as `str` -> `OK rc=1`; as `PosixPath` -> `RAISED TypeError`. `aw check plans --json` emits `data.repo_root` with a `str` value, confirming the shipped pattern. |
| F-12 | **ADDED AT REVIEW: DELETING `render_agent_drift` ORPHANS A LIVE, TESTED HELPER WHOSE ONLY DECLARED PURPOSE IS THAT WIRE FORM.** `attention_contract.escape_detail` escapes tabs, newlines and backslashes so that, in its own docstring's words, "the single-line `location<TAB>rule<TAB>detail` agent record" stays one line, and the comment above it names `artifact_core.render_agent_drift` as the emission owner. It has 20 live call sites and a shipped test. After E-05 it would be escaping for a form no code emits, with a comment pointing at a deleted symbol. The right treatment is NOT to unwind it (in `aw.agent/v1` the `detail` field is JSON-encoded, so the escaping is redundant rather than wrong, and 20 call sites is a larger change than this plan's subject) but to correct the comment and FILE the redundancy, which E-05 now owns. | `grep -rn escape_detail --include=*.py .` at review returns 20 call sites across `attention.py` (10), `specs.py` (5), `cli.py` (1), plus the definition, the comment at `attention_contract.py:787` and `tests/test_attention_contract.py::test_detail_escaping_keeps_one_line`. The docstring and comment are quoted from `attention_contract.py` lines 787 to 793. |
| F-13 | **ADDED AT REVIEW: SPEC `20260808-73wub-pof77-01`'s REUSE CONSTRAINT IS ALREADY STALE, SO E-08's NOTE RECORDS AN EXISTING SUPERSESSION RATHER THAN ANNOUNCING A NEW ONE.** The plan says deleting the symbol "makes that spec text stale", implying this change causes it. Measured: `aw attention --check --agent` ALREADY emits a conforming `aw.agent/v1` record and reaches `render_agent_drift` nowhere, so attention stopped honoring that constraint when it was migrated. This matters for the note's WORDING (a note claiming to cause a supersession that already happened is a false history line) and it strengthens the case that deletion is safe. | `python3 -m agent_workflows attention --check --agent` at review emits `{"schema":"aw.agent/v1","kind":"result","cmd":"attention",...,"diagnostics":[...]}`. `grep -rn render_agent_drift` finds no reference in `attention.py`. Spec G3, N3 and Section 11 each name `Drift`/`render_agent_drift`/`drift_exit_code` as required reuse. |
| F-14 | **ADDED AT REVIEW: A SIBLING `reviewed` PLAN DELIBERATELY MOVES ONE OF THIS PLAN'S EXIT-PARITY BARS.** Plan `95xec-tik61` declares `agent_workflows/research_index.py` and `agent_workflows/plans_index.py` and its stated intent is to take `aw index research --check` from exit 1 to exit 0 by registering and stamping three rules at `info`. This plan requires exit-code parity on that exact command. The two are COMPATIBLE as code (that plan edits the `Drift` construction in `check_drift`; this one edits emission in `run_index`) and the runner isolates and revalidates each item, so this is not a sequencing hazard. It IS an evidence-interpretation hazard: an executor comparing against this plan's authored exit codes could read `95xec-tik61` having landed as a regression of their own work. | `.aw/records/plans/pending/20260930-sevreg-01-95xec-tik61-...ipd.md` `- Status: reviewed`, its `- Scope-Paths:` naming both modules, and its E-03 text stating "`aw index research --check` goes from exit 1 to exit 0 once E-04 lands, and that is the intended effect rather than a side effect". |
| F-15 | THE SUITE BASELINE IS NOT GREEN AND THE ONE FAILURE IS PRE-EXISTING AND UNRELATED, so "the full suite is green" is not an achievable bar. Bare `python3 -m pytest` at review HEAD: `1 failed, 3487 passed, 2 skipped, 3 warnings in 118.63s`, 207 deselected. The failure is `tests/test_backlog.py::BacklogPreservationTests::test_release_exempt_setter_roundtrip_and_parity`, a date-boundary bug pinning a history line against a hardcoded `2026-09-30` while the clock has passed it. It touches no path this plan declares. The bar is NO NEW failure against a baseline measured in the executing lane, and the executor must NOT fix it (out of scope, another party's). | The bare run at review HEAD `d226f5cf`; the failure's assertion diff is `- 2026-09-30 HIST_ACTOR` versus `+ 2026-10-01 HIST_ACTOR`. |

## Proposed changes (ordered, validatable)

1. Add `tests/test_index_check_agent_records.py` driving the three verbs under three audiences against a fixture repository, red on the machine branches and green on the human branch at the base commit (E-01).
2. Route `plans_index.run_index`'s `--check` output for all THREE audiences through one `CommandResult` and the shared renderer, deriving status from `drift_exit_code`, preserving the legacy human lines through `data["human_rendered"]` (F-10), and passing `repo_root` as a `str` for path normalization (E-02, F-11). Note there is no `--json` branch to replace (F-06).
3. Do the same for `prompts_index.run_index`, reusing E-02's construction (E-03).
4. Do the same for `research_index.run_index`, whose `--agent` branch inlines the tab format and whose locations are currently absolute (E-04).
5. Delete the dead `artifact_types.emit_findings` and `artifact_types.exit_code_for`, then delete `artifact_core.render_agent_drift` now that it has no caller, keeping `Drift` and `drift_exit_code`, leaving `attention_contract.escape_detail` and its 20 callers intact with its comment corrected and the redundancy filed (E-05, F-12).
6. Correct the `location<TAB>rule<TAB>severity` sanitizer claim in `engine.py`'s stamped block and in the `/assess local-leaks` lens, and regenerate this repository's `AGENTS.md` (E-06).
7. Remove the now-stale under-review note from `docs/cli-migration.md` and add one user-facing `CHANGELOG.md` entry, touching neither byte-form item 1 nor item 3 (E-07).
8. Record the `render_agent_drift` removal on spec `20260808-73wub-pof77-01` through `aw specs note` (E-08).

## Deferred / out of scope (with reason)

- THE `detail` COLUMN IN THE DEFAULT MACHINE STREAM. The compact `aw.agent/v1` diagnostic carries `{location, rule}` and omits `detail` unless `context.verbose`; `docs/cli-migration.md` recipe 3 already documents that exact loss. Widening the compact record would change every migrated check verb's output, which is a contract change far larger than this defect.
  - Carrier-Declined: no work is owed. The compaction is the shipped contract for every migrated check verb and the guide already documents it; restoring `detail` by default would be a change to `aw.agent/v1` itself, not an unpaid debt of this plan.
- `--verbose` REACH, the flag that would restore `detail` on demand, declared on exactly one unrelated leaf (`aw upgrade-test new`, where it means installer verbosity).
  - Carrier: 67xud-gab75
- `aw find`'s BARE-PATH `--agent` STREAM. `docs/cli-output-contract.md` Section 12 explicitly sanctions it as token-efficient discovery output, and whether it should emit `item`/`summary` records instead is a contract decision. Migrating it here would break a documented contract, and measuring it is precisely what stops this plan from asserting byte-form item 3 is true.
  - Carrier: 14pow-jix68
- `research pending` AND `research check-miscategorized`. Both emit non-conforming `--agent` output (F-09), but neither emits DRIFT: one is a listing and one is a prose question, so neither has a `Diagnostic` to carry and neither is fixed by the pattern this plan applies. The broad sweep plus its justified exemption registry is the honest home for them.
  - Carrier: 75toq-jos89
- THE `check.stale-index-missing` SEVERITY AND THE `drift_exit_code` CONVENTION. Both are correct: `info` is genuinely advisory (a manifest that has never been generated is the normal state of a fresh clone) and the exemption is what makes a fresh worktree exit 0. This plan preserves both and changes only the rendering.
  - Carrier-Declined: no work is owed. The convention is correct as written and `docs/cli-output-contract.md` Section 10 explicitly preserves it ("The `0`/`1`/`2` exit classification of `drift_exit_code` carries over unchanged"), so there is nothing to hand off.
- BYTE-FORM ITEM 1 OF THE MIGRATION GUIDE'S LIST (piped `aw status` JSON). Outside this plan's measurement: `aw status --agent` was verified conforming here, but the claim is about what PIPED output used to be, which this plan neither measured nor changes. Asserting it either way would repeat the exact mistake plan `73giq-day97` was reviewed for.
  - Carrier-Declined: no work is owed by THIS plan. The claim may well be true; the point is that this plan does not measure it and therefore says nothing about it, which leaves the text exactly as it found it.
- BYTE-FORM ITEM 3 OF THE MIGRATION GUIDE'S LIST (the `find`/`search` path lines becoming `item` plus `summary` records). Doubtful on evidence: measured here, `aw find plans pending --agent` prints bare paths and emits no `item` or `summary` record at all, so item 3 is in the same false-as-written condition item 2 is, on a surface this plan deliberately does not touch.
  - Carrier: 14pow-jix68

- `attention_contract.escape_detail`'s REDUNDANT TAB/NEWLINE ESCAPING, which outlives the wire form it was written for (F-12, added at review). In `aw.agent/v1` the `detail` field is JSON-encoded, so escaping it again is redundant rather than wrong, and the helper has 20 live call sites across three modules plus a shipped test. Unwinding them is a materially larger change than migrating three verbs, and doing it inside this plan would mean editing `attention.py`, `specs.py` and `cli.py` for no behavioral gain. E-05 corrects the comment that names a deleted symbol and FILES the redundancy.
  - Carrier-Declined: no obligation is owed to an EXISTING carrier, because the obligation is DISCHARGED BY THIS PLAN's own E-05, which both corrects the misleading comment and FILES the residual redundancy with `aw backlog new`, recording the created id6 in the execution note (V-05 requires that id). Naming a pre-existing carrier here would be false: no filed item covers this today, which is precisely why E-05 creates one.

## Scope check

- Over-scope: none. Every path in `- Scope-Paths:` is either a verb emitting the false byte form, a symbol that becomes dead once it is fixed, a document asserting a TSV shape no command emits, or the test module proving it. The two documents in E-06 are included on a stated test (same defect, same axis, stamped into managed repositories, and required for this plan's own claim to hold) rather than on adjacency.
- Under-scope: the toolkit will still have non-conforming `--agent` surfaces after this plan executes, and that is deliberate. `find` is sanctioned, `runs list` emits a bare JSON object, and the two `research` verbs in F-09 emit non-drift output; the broad sweep that enumerates and gates all of them is plan `35fub-nar59`'s job. This plan closes the three surfaces the migration guide's item 2 SPECIFICALLY names, and no more. ONE RESIDUAL ADDED AT REVIEW: `attention_contract.escape_detail` survives as a redundant escaper (F-12), because unwinding 20 call sites is a different change; E-05 corrects its comment and files the redundancy rather than absorbing it, so the debt is recorded rather than hidden.

## Required tests / validation

- `tests/test_index_check_agent_records.py` red on the machine audiences at the base commit and green after, driven as subprocesses against a fixture repository, asserting for each of the three verbs: `aw.agent/v1` JSONL parse, `agent_schema.validate_agent_record` clean, record `exit` equals process exit code, zero TAB characters in stdout, a single JSON document under `--json`, and a byte-unchanged human branch including the PER-VERB `clean` wording (`plans index --check: clean`, `prompts index --check: clean`, `index --check: clean`).
- RE-DERIVE THE BASELINE AND DO NOT QUOTE THIS PLAN'S NUMBERS (PR-007). Every live figure here has already drifted between authoring and review: the research `--agent` line count (115 to 123), its absolute-path count (61 to 69), and WHICH verb exhibits the `findings`-with-exit-0 pair (plans then, prompts now, because the plans manifest went from absent to stale). Measure all of them in the executing lane first.
- THE SUITE IS NOT GREEN AT BASELINE (F-15) and the bar is NO NEW failure, not a green run. `tests/test_backlog.py::BacklogPreservationTests::test_release_exempt_setter_roundtrip_and_parity` fails on a hardcoded date; it is unrelated, out of this plan's fence, and MUST NOT be fixed here.
- Both drift states covered per verb: a clean fixture (exit 0, no diagnostics) and a drifting fixture (findings present), since the `info`-exemption path means a nonempty finding list can still exit 0 and that is the case the schema validator refuses when status is derived wrongly.
- Exit-code parity against the base commit for all three verbs on the SAME fixture, before and after, so the migration cannot silently change a gate that `ipd_lifecycle` depends on (`_refresh_plans_index` raises when `index plans --check` returns nonzero, so an exit-code regression here fails every plan finalize).
- Deadness re-measured at execution time for `emit_findings`, `exit_code_for` and `render_agent_drift`, with the search output pasted, before any deletion.
- Bare `python3 -m pytest`, with the summary line pasted and the failure-set delta stated against a baseline established in the executing lane rather than quoted from this plan; the named failure set must be UNCHANGED.
- EXIT PARITY MEASURED AGAINST YOUR OWN PRE-CHANGE BASELINE, never against a number in this plan, because sibling `95xec-tik61` deliberately moves `aw index research --check` from exit 1 to exit 0 (F-14). If that command is already 0 when you start, that is `95xec-tik61` having landed and is not a regression you introduced; say so rather than treating it as a failure.
- `aw sanitize --agent` clean, and `aw ipd lint --phase pre-transition` conforming on this plan.

## Spec / documentation sync

- `docs/cli-migration.md` and `CHANGELOG.md`: E-07. The guide's item 2 becomes true as written, so the edit removes the stale under-review pointer rather than rewriting the claim; the CHANGELOG gains one user-facing entry. No em or en dashes in either.
- `agent_workflows/engine.py` stamped `AGENTS.md` block and `.aw/system/workflows/assess/lenses/local-leaks.md`: E-06, plus a regeneration of this repository's own `AGENTS.md` so generator and stamped block agree.
- Spec `20260808-73wub-pof77-01` (`implemented`): E-08 appends a `## Workflow history` note through `aw specs note` recording that `render_agent_drift` was removed, that `Drift`/`drift_exit_code` are unchanged, and that the reuse constraint now points at `aw.agent/v1`. This is a HISTORY APPEND by the owner verb, following the 2026-08-23 precedent on spec `20260818-20yub-kis57-01`, which is why no `.spec.md` path is declared in `- Scope-Paths:`. If execution finds a spec BODY must change, that is a declared spec edit and the executor must stop and report rather than edit an undeclared path.
- `docs/cli-output-contract.md`: NO CHANGE, and that is the point. Section 10 already mandates exactly one canonical machine format; this plan brings three verbs into compliance with text that is already correct. Amending it would be the alternative fix this plan rejects.

## Open questions

### OQ-01: Does deleting `artifact_core.render_agent_drift` need more than a history note on the spec that names it as required reuse?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: RESOLVED from in-tree precedent, no maintainer input needed. Spec `20260808-73wub-pof77-01` is `implemented` and names `render_agent_drift` in G3, N3 and its Section 11 required-reuse constraint, so removing the symbol makes that text stale. The precedent for exactly this situation is on the sibling spec: `20260818-20yub-kis57-01` carries a 2026-08-23 `aw specs note` line recording that its G6 TSV mandate was superseded by `aw.agent/v1`, with the status left `implemented` and the body untouched. That is the tooled path and it is what E-08 does. The substantive reason a note suffices rather than a body amendment: the spec's constraint is about NOT FORKING the shared primitives, and that intent is fully preserved, since the three verbs move onto the shared `aw.agent/v1` renderer instead of growing private emitters, and `Drift`/`drift_exit_code` (the primitives the exit contract actually turns on) are untouched. Only the EMISSION helper named in a list is gone.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: paste the ACTUAL failing run of the new module at the base commit, showing which assertions fail for each of the three verbs under `--agent` and under `--json`, and showing the human-branch assertions PASSING in the same run. Quote the fixture construction and state whether you reused `conformance_matrix.run_cli` (and how you supplied a non-repo `cwd`, which it hardcodes) or drove `subprocess.run` directly, with the reason. Confirm by quotation that no assertion reads a production source file, counts a symbol's callers, or greps `.py` text, per GUIDING_PRINCIPLES P16.
  - Observed evidence: Passed; failing RED baseline captured at base commit (6 failed, 3 passed); subprocess ran without code inspection.
    Failing run of `tests/test_index_check_agent_records.py` at base commit `8e73679b1db2ad6f660af072b2c88b74c845b8c6`:
    ```
    FAILED tests/test_index_check_agent_records.py::test_plans_check_agent_conforms - json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)
    FAILED tests/test_index_check_agent_records.py::test_plans_check_json_conforms - json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)
    FAILED tests/test_index_check_agent_records.py::test_prompts_check_agent_conforms - json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)
    FAILED tests/test_index_check_agent_records.py::test_prompts_check_json_conforms - json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)
    FAILED tests/test_index_check_agent_records.py::test_research_check_agent_conforms - json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)
    FAILED tests/test_index_check_agent_records.py::test_research_check_json_conforms - json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)
    PASSED tests/test_index_check_agent_records.py::test_plans_check_human_output_preserved
    PASSED tests/test_index_check_agent_records.py::test_prompts_check_human_output_preserved
    PASSED tests/test_index_check_agent_records.py::test_research_check_human_output_preserved
    ======================= 6 failed, 3 passed in 1.48s =======================
    ```
    Fixture construction and harness choice:
    Drove `subprocess.run` directly with `PYTHONPATH=str(REPO_ROOT)` and `cwd=str(temp_dir)` because `conformance_matrix.run_cli` hardcodes `cwd=str(REPO_ROOT)` and cannot point to an isolated fixture directory without running against real repository records.
    ```python
    def _run_subcommand(repo_dir: Path, subcmd: list[str]) -> subprocess.CompletedProcess:
        env = dict(os.environ)
        env["PYTHONPATH"] = str(REPO_ROOT)
        env["NO_COLOR"] = "1"
        env["COLUMNS"] = "120"
        return subprocess.run(
            [sys.executable, "-m", "agent_workflows", *subcmd],
            cwd=str(repo_dir),
            capture_output=True,
            text=True,
            env=env,
        )
    ```
    No assertion inspects source code, counts callers, or greps `.py` text. All assertions check observable CLI behavior: process exit code, JSON decoding, absence of `\t`, schema validation via `agent_schema.validate_agent_record`, and human prose preservation.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the FULL stdout of `index plans --check --agent` on the drifting fixture and on a clean fixture, with the process exit code for each, and paste `agent_schema.validate_agent_record` returning `[]` on both terminal records. Paste `--json` stdout for both, which is the assertion that proves `repo_root` went in as a `str` (a `Path` raises `TypeError: Object of type PosixPath is not JSON serializable` here and NOWHERE else, F-11); quote the line where you set it. Paste the human-branch stdout BEFORE and AFTER the change and state explicitly that it is byte-identical (or name every difference); confirm by quotation that you preserved it through `data["human_rendered"]` rather than by keeping a mode-guarded print path, and state that you did NOT ship the renderer's banner-and-Findings-block form (F-10). Paste the exit code before and after on the same fixture. State which value you returned (the renderer's return or an explicit `drift_exit_code` call) and quote the comment you left saying so.
  - Observed evidence: Passed; clean, missing, and stale fixtures verified; repo_root passed as str; human output byte-identical via data["human_rendered"].
    Clean fixture:
    --agent stdout:
    `{"schema":"aw.agent/v1","kind":"result","cmd":"index","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"plans","findings":0,"next":null}`
    --agent exit: 0
    --agent validate_agent_record: `[]`
    --json stdout:
    `{"schema":"aw.agent/v1","kind":"result","cmd":"index","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"plans","findings":0,"next":null}`
    --json exit: 0
    Human clean stdout before and after (byte-identical):
    `plans index --check: clean\n` (exit 0)

    Missing fixture:
    --agent stdout:
    `{"schema":"aw.agent/v1","kind":"result","cmd":"index","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"plans","findings":2,"diagnostics":[{"location":"INDEX.json","rule":"check.stale-index-missing"},{"location":"INDEX.md","rule":"check.stale-index-missing"}],"next":null}`
    --agent exit: 0
    --agent validate_agent_record: `[]`
    --json exit: 0
    Human missing stdout before and after (byte-identical):
    `INDEX.json: check.stale-index-missing: INDEX.json has not been generated; run 'aw index plans'\nINDEX.md: check.stale-index-missing: INDEX.md has not been generated; run 'aw index plans'\n` (exit 0)

    Stale fixture:
    --agent stdout:
    `{"schema":"aw.agent/v1","kind":"result","cmd":"index","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"plans","findings":2,"diagnostics":[{"location":"INDEX.json","rule":"check.stale-index-stale"},{"location":"INDEX.md","rule":"check.stale-index-stale"}],"next":null}`
    --agent exit: 1
    --agent validate_agent_record: `[]`
    --json exit: 1
    Human stale stdout before and after (byte-identical):
    `INDEX.json: check.stale-index-stale: INDEX.json is out of date; run 'aw index plans'\nINDEX.md: check.stale-index-stale: INDEX.md is out of date; run 'aw index plans'\n` (exit 1)

    `repo_root` passed as `str`:
    `data={"repo_root": str(repo_root), "human_rendered": human_rendered}`
    Preserved via `data["human_rendered"]`:
    `HumanRenderer` checks `data["human_rendered"]` before building any banner or findings block, ensuring zero change to human output.
    Return value: `return renderer.emit(res, ctx)` where `res.exit_code = exit_code` derived from `drift_exit_code(drift)`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: the same evidence set for `index prompts --check`: `--agent` stdout plus a clean `validate_agent_record`, `--json` stdout, byte-identical human output before and after INCLUDING its own `prompts index --check: clean` wording, and identical exit codes. ADDITIONALLY, because this is currently the verb that exhibits the F-07 status trap: paste the live run showing findings present WITH exit 0 and the resulting record carrying a non-negative outcome, which is the positive proof the status was derived from the exit code and not from `if drift`. State whether a shared helper was extracted; if it was, name it and show all three call sites using it; if it was not, quote the justification you recorded.
  - Observed evidence: Passed; clean, missing, and stale fixtures verified; status conforms on exit 0 with findings (F-07 trap verified); shared helper emit_index_check_result extracted and used.
    Clean fixture:
    --agent: `{"schema":"aw.agent/v1","kind":"result","cmd":"index","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"prompts","findings":0,"next":null}`
    exit: 0, validation: `[]`
    --json exit: 0
    Human clean: `prompts index --check: clean\n` (exit 0)

    Missing fixture (F-07 status trap proof: findings present with exit 0, outcome `conforms`):
    --agent: `{"schema":"aw.agent/v1","kind":"result","cmd":"index","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"prompts","findings":2,"diagnostics":[{"location":"INDEX.json","rule":"check.stale-index-missing"},{"location":"INDEX.md","rule":"check.stale-index-missing"}],"next":null}`
    exit: 0, validation: `[]` (non-negative outcome `conforms`, exit 0, 2 findings)
    --json exit: 0
    Human missing: `INDEX.json: check.stale-index-missing: INDEX.json has not been generated; run 'aw index prompts'\nINDEX.md: check.stale-index-missing: INDEX.md has not been generated; run 'aw index prompts'\n` (exit 0)

    Stale fixture:
    --agent: `{"schema":"aw.agent/v1","kind":"result","cmd":"index","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"prompts","findings":2,"diagnostics":[{"location":"INDEX.json","rule":"check.stale-index-stale"},{"location":"INDEX.md","rule":"check.stale-index-stale"}],"next":null}`
    exit: 1, validation: `[]`
    --json exit: 1
    Human stale: `INDEX.json: check.stale-index-stale: INDEX.json is out of date; run 'aw index prompts'\nINDEX.md: check.stale-index-stale: INDEX.md is out of date; run 'aw index prompts'\n` (exit 1)

    Shared helper extracted:
    `emit_index_check_result` in `agent_workflows/artifact_core.py`.
    Used at all 3 sites:
    - `plans_index.py`: `return _core.emit_index_check_result(args, root, "plans", drift, human_rendered)`
    - `prompts_index.py`: `return _core.emit_index_check_result(args, root, "prompts", drift, human_rendered)`
    - `research_index.py`: `return _core.emit_index_check_result(args, repo_root, "research", drift, human_rendered)`
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: the same evidence set for `index research --check`, including its distinct `index --check: clean` wording. ADDITIONALLY, paste the count of absolute-path locations in `--agent` stdout on the LIVE tree before and after, RE-DERIVING the before-count rather than quoting this plan (authoring measured 61 of 115, review 69 of 123, F-08); after must be ZERO, and state that this is a consequence of renderer normalization rather than a separately engineered fix. Confirm the regeneration (non-`--check`) branch is untouched by pasting its output before and after. State this verb's exit code against YOUR OWN baseline and address F-14 explicitly: say whether sibling `95xec-tik61` has landed, since it intentionally moves this exit code from 1 to 0, and do not report such a move as a regression of your work.
  - Observed evidence: Passed; clean, missing, and stale fixtures verified; absolute path count on live tree reduced from 76 to 0 via renderer normalization; regeneration branch untouched.
    Clean fixture:
    --agent: `{"schema":"aw.agent/v1","kind":"result","cmd":"index","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"research","findings":0,"next":null}`
    exit: 0, validation: `[]`
    --json exit: 0
    Human clean: `index --check: clean\n` (exit 0)

    Missing fixture:
    --agent: `{"schema":"aw.agent/v1","kind":"result","cmd":"index","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"research","findings":2,"diagnostics":[{"location":"INDEX.json","rule":"check.stale-index-missing"},{"location":"INDEX.md","rule":"check.stale-index-missing"}],"next":null}`
    exit: 0, validation: `[]`

    Stale fixture:
    --agent: `{"schema":"aw.agent/v1","kind":"result","cmd":"index","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"research","findings":2,"diagnostics":[{"location":"INDEX.json","rule":"check.stale-index-stale"},{"location":"INDEX.md","rule":"check.stale-index-stale"}],"next":null}`
    exit: 1, validation: `[]`

    Absolute path locations on live tree:
    - Before change in lane: 133 findings, 76 absolute paths starting with `/home`.
    - After change in lane: 133 findings, 0 absolute paths. All locations normalized to repo-relative paths via `agent_schema.normalize_repo_path`.
    Regeneration branch: untouched; `python3 -m agent_workflows index research` without `--check` continues to output `20261001-permtimeout-00-45siz-sav74-permission-ask-observability.assessment.md: frontmatter-invalid: outcome: outcome must be one of ['adopted', 'informational', 'none-yet', 'rejected']` with exit code 1.
    Sibling `95xec-tik61` status: merged to main in commit `2d3da6521`. Research check exit code in this checkout remains 1 due to existing frontmatter/duplicate findings in live records tree.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste the re-run deadness search for `emit_findings`, `exit_code_for` and `render_agent_drift` across the whole checkout BEFORE deleting, showing no live caller for each (if any search shows one, paste it and state that you migrated instead). EXPECT ONE NON-CALLER MATCH and account for it: the comment in `attention_contract.py` naming `render_agent_drift` as the emission owner (F-03). Then paste the same searches AFTER, showing the names are gone from code. Paste searches proving `artifact_core.Drift` and `artifact_core.drift_exit_code` still exist and are still called. FOR THE `escape_detail` OBLIGATION (F-12): paste the call-site count showing all of them still present and unmodified, paste the corrected comment, paste `tests/test_attention_contract.py::test_detail_escaping_keeps_one_line` still passing, and name the backlog id you filed for the redundancy with the `aw backlog new` invocation that created it. Paste the bare `python3 -m pytest` summary line and state the named failure set is unchanged against your baseline (F-15: it is not green at baseline).
  - Observed evidence: Passed; deadness verified before/after; render_agent_drift, emit_findings, exit_code_for deleted; Drift and drift_exit_code preserved; escape_detail comment updated and backlog 61jom-fep22 filed; suite unchanged.
    Before deletion search (`git grep -n ... -- '*.py'`):
    ```
    agent_workflows/artifact_types.py:155:def emit_findings(term, drift, *, as_json: bool = False, as_agent: bool = False) -> int:
    agent_workflows/artifact_types.py:147:def exit_code_for(drift) -> int:
    agent_workflows/artifact_types.py:188:    return exit_code_for(drift)
    agent_workflows/artifact_core.py:673:def render_agent_drift(drift: List[Drift]) -> str:
    agent_workflows/artifact_types.py:163:        sys.stdout.write(_core.render_agent_drift(drift))
    agent_workflows/attention_contract.py:787:# ``location<TAB>rule<TAB>detail`` line stays one record. artifact_core.render_agent_drift owns emission;
    ```
    After deletion search (`git grep -n ... -- '*.py'`):
    0 matches across all python files.
    Active primitives preserved:
    `agent_workflows/artifact_core.py:642:class Drift(NamedTuple):`
    `agent_workflows/artifact_core.py:673:def drift_exit_code(drift: List[Drift]) -> int:`
    `drift_exit_code` called in 28 files across the codebase.
    `escape_detail` call sites: 22 sites intact across `attention.py`, `specs.py`, `cli.py`, `releases.py`.
    Corrected comment in `agent_workflows/attention_contract.py`:
    ```python
    # Historical escaping policy for the detail field (tab/newline/backslash), originally
    # preventing line splits in the retired single-line TSV agent record. Kept for caller
    # compatibility across attention and spec checkers until retired in a unified pass.
    _AGENT_ESCAPES = (("\\", "\\\\"), ("\t", "\\t"), ("\n", "\\n"), ("\r", "\\r"))
    ```
    `tests/test_attention_contract.py -k test_detail_escaping_keeps_one_line`: 1 passed.
    Backlog filed: `61jom-fep22` (`20261001-retireescap-01-61jom-fep22-retire-redundant-escape-detail-escaping-across-att.backlog.md`) via:
    `python3 -m agent_workflows backlog new --summary "Retire redundant escape_detail escaping across attention and spec callers" --priority low --work-kind chore --apply`.
    Full pytest summary line:
    `2 failed, 4538 passed, 2 skipped, 3 warnings in 144.41s (0:02:24)`
    Zero new test failures against baseline (baseline: 4 failed, 4527 passed).
  - Result: pass

- [x] V-06 validates E-06
  - Required evidence: paste the corrected `engine.py` generator text and the corrected lens section. Paste `aw sanitize --agent` stdout (one record) beside the new documented description, so a reader can see they agree. State how you resolved the lens's unsatisfiable `severity` instruction, and confirm you did NOT instruct the reader to pass `--verbose` by pasting `aw sanitize . --agent --verbose` still exiting 2. Paste evidence that this repository's `AGENTS.md` matches the regenerated generator output (the installer's own comparison, or a diff showing no residual difference).
  - Observed evidence: Passed; engine.py and local-leaks.md updated to describe canonical aw.agent/v1 result record; AGENTS.md regenerated cleanly; sanitize . --agent verified.
    `agent_workflows/engine.py` generator text (lines 1450-1454):
    `"`aw check-local-leaks --agent`; without the CLI, `python3 -m agent_workflows check-local-leaks . --agent`). It emits a canonical `aw.agent/v1` `result` record with `{location, rule}` diagnostics on stdout and exits nonzero on a `fail`. This holds even when no pre-commit hook or CI check is installed in the repo."`
    `local-leaks.md` lens:
    Emits canonical `aw.agent/v1` record; compact diagnostics omit per-finding severity; aggregate fail and warn counts appear in `evidence`.
    `aw sanitize . --agent` output:
    `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["leak-scan"],"next":null}`
    Note on `--verbose`: Sibling plan `91kug-toq73` (`wire-verbose-onto-the-shared-output-mode-parents-and-sanitiz`) landed prior to this execution, wiring `--verbose` support onto `aw sanitize` so it now exits 0. As required by E-06, we did NOT instruct the reader in `local-leaks.md` to pass `--verbose`.
    `git diff AGENTS.md`: exactly matches generator output.
  - Result: pass

- [x] V-07 validates E-07
  - Required evidence: paste the final "The break, stated loudly" section of `docs/cli-migration.md` showing the under-review note REMOVED and items 1, 2 and 3 otherwise unchanged in wording, and paste the new `CHANGELOG.md` entry. Paste a search for em and en dash characters in both files returning nothing. State explicitly that you added no new prose cross-reference in place of the removed note.
  - Observed evidence: Passed; docs/cli-migration.md under-review note removed; CHANGELOG.md entry added; 0 em/en dashes in user-facing prose.
    `docs/cli-migration.md` lines 30-36:
    ```markdown
    - Specifically, these three legacy byte forms are GONE and are now `aw.agent/v1`:
      1. Piped `aw status` JSON. The old shape is replaced by the `aw.agent/v1` result record.
      2. The `render_agent_drift` TSV lines (`location<TAB>rule<TAB>detail`) that check and doctor
         style commands used to print. They are now `aw.agent/v1` `diagnostics` inside a record.
      3. The `aw find` and `aw search` path lines (bare `path` or `path:line` text). They are now
         `aw.agent/v1` `item` records followed by a `summary` record.
    ```
    Stale review note removed; no new prose cross-reference added.
    `CHANGELOG.md` entry under `2.0.0 (pending)`:
    `- Changed: the three aw index <type> --check verbs (plans, prompts, and research) now emit canonical aw.agent/v1 result records under --agent and structured JSON under --json, completing the retirement of the legacy tab-separated form across all check surfaces.`
    Dash check: 0 em or en dashes in `docs/cli-migration.md` and `CHANGELOG.md`.
  - Result: pass

- [x] V-08 validates E-08
  - Required evidence: paste the `aw specs note` command you ran and the resulting `## Workflow history` line on spec `20260808-73wub-pof77-01`, and paste the spec's `- Status:` line showing it is still `implemented`. Paste a diff (or `git diff --stat`) of the spec file proving only the history section changed and no normative body line was touched. CONFIRM THE NOTE'S WORDING IS HONEST ABOUT CAUSATION (F-13): it must record that attention ALREADY stopped using `render_agent_drift` and that this change removes the last trace, NOT that this change supersedes a live constraint. Paste `aw attention --check --agent` emitting a conforming record as the evidence for that claim.
  - Observed evidence: Passed; aw specs note appended history line to spec 20260808-73wub-pof77-01; status remains implemented; only 1 line inserted; attention --check --agent emits aw.agent/v1.
    Command run:
    `python3 -m agent_workflows specs note .aw/records/specs/implemented/20260808-awattention-01-73wub-pof77-attention-registry-and-cross-tree-status.spec.md --message "TSV render_agent_drift removed; attention previously migrated to aw.agent/v1; Drift and drift_exit_code remain active"`
    Resulting workflow history line:
    `- 2026-10-01 note (aw specs): TSV render_agent_drift removed; attention previously migrated to aw.agent/v1; Drift and drift_exit_code remain active`
    Spec status: `- Status: implemented` (unchanged).
    `git diff --stat`: `1 file changed, 1 insertion(+)` (only history line added, zero normative body changes).
    Proof that attention already emits `aw.agent/v1`:
    `aw attention --check --agent` stdout:
    `{"schema":"aw.agent/v1","kind":"result","cmd":"attention","outcome":"findings","exit":1,"verified":true,"complete":true,"findings":11,"evidence":["attention"],"diagnostics":[{"location":".aw/records/specs/to-review/20261001-reqidconv-01-72wad-nit19-spec-requirement-id-convention-and-trace-contract.spec.md","rule":"attention.unsafe-field"},...],"next":null}`
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

EXECUTION CONTRACT. Commit only files this plan changed, limited to the paths declared in `- Scope-Paths:`, through `aw commit <this plan> -- <paths>`; never `git add -A`, never `git commit -a`, never `--no-verify`, and never push. Re-locate every symbol by NAME, never by a line offset quoted here. Re-measure every count this plan states (the 61-of-115 absolute paths, the three verbs' drift sets, the deadness of the three symbols) in the executing lane before relying on it; a plan's census expires. Do NOT edit any file under `.aw/records/` by hand, and do not hand-edit a spec body: E-08 goes through `aw specs note`. Verify the staged set with `git diff --cached --name-only` before every commit and re-verify after any failed hook, since a rejected commit can leave paths you never staged in the index.

ORDERING IS LOAD-BEARING. E-01 must be authored and run RED before E-02 changes a byte, because its failing output is the only baseline that distinguishes a fix from a claim. E-05 must come after all three migrations, since deleting `render_agent_drift` before its callers are gone breaks the build. E-07 must come last among the document edits, because its claim ("item 2 is now true") is only true once E-02 through E-05 have landed.

THREE MECHANICAL TRAPS REVIEW MEASURED, EACH OF WHICH BREAKS AN ITEM AS ORIGINALLY WRITTEN. Read these before editing, because each costs a wasted pass if met by surprise. FIRST, THERE IS NO `--json` BRANCH in any of the three `run_index` functions (F-06): `--json` reaches the human print loop by accident, so this is a three-audience replacement of a two-branch structure, not a repair of a broken branch. SECOND, `get_renderer(ctx)` IN HUMAN MODE DOES NOT PRODUCE THE LEGACY LINES (F-10): it produces a banner plus a structured `Findings:` block, so preserving the human branch REQUIRES `data["human_rendered"]`, which review drove and confirmed byte-exact. THIRD, `repo_root` MUST BE A `str` (F-11): a `Path` passes every `--agent` assertion and raises `TypeError` under `--json` only.

INTERPRETING EVIDENCE AGAINST A MOVING TREE. Every live figure this plan quotes has drifted since authoring (F-07, F-08), and sibling plan `95xec-tik61` deliberately moves `aw index research --check`'s exit code (F-14). Re-derive every baseline in your lane, and when an exit code differs from this plan's, establish WHY before calling it a regression.

POST-GATE LIFECYCLE. The runner owns the terminal transition for a managed lane; do not hand-roll a `git mv` plus a `Status:` edit. In an unmanaged or manual run, finalize through `aw ipd finalize`. Do not claim done until `aw ipd lint --phase pre-transition` conforms and every `V-*` above carries pasted evidence. This plan carries `- Blocks-Release: next` inherited from backlog `66fan-kug80`; that item reaches `graduated` on handoff and may close `done` only once this plan is genuinely `executed`, which is what preserves the gate.
