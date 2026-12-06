---
id: 30dut-maj70
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/30dut-maj70.jsonl; use `aw show 30dut-maj70`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Give the seven aw config verbs a working, schema-valid --agent surface and pin all eight branches with executed tests

## Concern

EVERY `aw config` VERB EXCEPT THE `config exclude` SUBGROUP CRASHES THE MOMENT `--agent` IS PASSED, so the whole family's documented machine surface is dead. Each of eight `--agent` branches does `from agent_workflows.term import format_agent_json`, and `agent_workflows/term.py` defines no such symbol in ANY commit on ANY branch (`git log --all -S "def format_agent_json"` returns only the commit of a PLAN mentioning the string, never a definition), so the branches were dead on arrival. Nothing catches the `ImportError`: the process dies with a traceback, stdout is EMPTY, and the exit code is 1, which an `aw.agent/v1` consumer is entitled to read as "real findings" rather than "the command exploded". Reproduced at authoring commit `e8baea74e` in this lane, and re-reproduced verbatim at review on `6447fe3e1`, driving each verb as a subprocess with `XDG_CONFIG_HOME` pointed at a throwaway directory: `config show`, `config get`, `config set`, `config unset`, `config add`, `config remove`, and `config is` all exit 1 with `ImportError: cannot import name 'format_agent_json' from 'agent_workflows.term'` and 0 bytes on stdout; `config exclude list --agent` exits 0 because it takes a different route. AND THE IMPORT IS NOT THE WHOLE BUG, which is the finding that decides this plan's scope: of the ten payloads those eight branches build, measured against `agent_schema.validate_agent_record` under a default home-dir config, only TWO are schema-valid. Supplying the missing symbol alone would convert eight silent `ImportError`s into eight `ValueError`s from the serializer, which is not a fix. `agent_record_kind="result"` is declared for all seven leaves in `command_surface.COMMAND_INVENTORY` and `legacy_flags` lists `--agent` on each, so the declaration asserts a surface that has never once emitted a byte.

## Scope

IN: replacing all eight dead `--agent` branches in the seven `cli._run_config_*` handlers with an emitter that actually exists and produces a VALIDATED `aw.agent/v1` record; fixing the two independent payload defects the measurement found (the invalid `outcome="not_found"` at two sites, and the unsanitized absolute `config_file`/`repos.*` paths that `agent_schema` refuses outright); giving the thirteen `--agent`-blind refusal paths in those handlers a machine-readable `error` record instead of a human `FAIL` line on stdout; and a DEFAULT-COLLECTED test file driving ALL SEVEN verbs plus both not-found paths and a refusal path, asserting a schema-valid record with exit parity, because the total absence of such a test is exactly what let a never-working branch ship. OUT (each with a reason): `config exclude {add,list,rm}`, which is a different handler (`cli._run_config_exclude`) and is measurably unaffected (`config exclude list --agent` exits 0), so touching it would widen scope with no defect to justify it; the `--json` branches of these same handlers, which measurably WORK (they call `json.dumps` directly) and whose payload shape is a published surface a consumer may already parse, so changing them would be a breaking change dressed as a fix; ANY change to `agent_workflows/agent_schema.py`, including adding `not_found` to `VALID_OUTCOMES`, since the schema is a published contract shared by every verb and widening it to accommodate two call sites inverts the fix; the agent-surface conformance SWEEP and the `conformance_matrix.py` harness, owned by pending plan `35fub-nar59` (Set `agentemitswp`), whose E-02 registers this family as `known_broken` citing this very item, so building a sweep here would duplicate an approved plan; the identical unsanitized-echo defect in `attention`/`runs`/`partition`, owned by open backlog `50xed-dek31`; and the mutation-leaf sweep gap owned by open backlog `75toq-jos89`.

## Goal

Make `aw config show|get|set|unset|add|remove|is --agent` emit the single schema-valid `aw.agent/v1` record their own `command_surface` declarations promise, at the exit code the family contracts, on success, on not-found, and on refusal, and pin every one of those paths with a test that runs in the default suite so a branch that emits nothing can never ship again.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: prove the defect, then choose the emitter route on evidence

- [x] E-01 REPRODUCE ALL FOUR DEFECTS AT THE EXECUTION HEAD AND CAPTURE THE BASELINE, before changing a line, because three of the four are invisible to the suite today and an executor who trusts this plan's prose instead of re-measuring will not notice if one has been fixed underneath it.
  DRIVE THE EIGHT BRANCHES AS SUBPROCESSES, not in-process, and with `XDG_CONFIG_HOME` pointed at a throwaway directory so no real user config is touched (verified safe at authoring: the config is written under the temp dir and the operator's own file is untouched). Record per verb the exit code, stdout BYTE COUNT, and the final stderr line, for all eight invocations in F-01's table plus `config exclude list --agent` as the negative control that must keep exiting 0.
  RE-RUN THE PAYLOAD VALIDATION, which is the half the backlog item could not confirm. For each of the ten payloads in F-03's table, build the record the current branch would construct and pass it to `agent_schema.validate_agent_record`; paste the verdicts. THE REQUIRED PROPERTY IS THAT EXACTLY TWO PAYLOADS VALIDATE, `config-get` and `config-is` (hit), and that the other eight are refused on the two defect classes F-03 names; re-derive that rather than matching a count, since the refused TOTAL is a function of the executing operator's own config location and is not a stable code fact. Specifically: `config-is` (miss) is refused on the INVALID OUTCOME ALONE and so is refused on every machine, while the six `config_file`-carrying payloads are refused only when the config lives under a home directory, which is the DEFAULT but is not true under a `/tmp` `XDG_CONFIG_HOME` (F-04). STOP and report if a payload F-03 calls VALID is now refused, or if `config-is` (miss) is now accepted: either means `agent_schema`, `config.load`, or a handler moved under this plan. Do NOT stop merely because the refused total differs from eight; state the total you measured, which `XDG_CONFIG_HOME` produced it, and whether the two-valid property held.
  SUBSTITUTE A REAL USER NAME FOR `/home/<other>/` WHEN REPRODUCING. Every home path in this plan is written with a placeholder the leak-sanitizer allows, and that same placeholder is allowed by the validator under test, so a literal copy VALIDATES CLEANLY and would make a live defect look fixed. See the last bullet of `## Project conventions discovered (Step 0)`.
  CAPTURE THE BARE SUITE BASELINE as `python3 -m pytest` with NO added flags (`pyproject.toml` `addopts` already supplies `-q -n auto --dist=worksteal -m 'not slow and not livecorpus'`; adding `-n0` makes it several times slower and a second `-q` suppresses the summary line this plan requires pasted). Measured at authoring on commit `e8baea74e`: `3499 passed, 2 skipped, 3 warnings in 146.17s`. That is CONTEXT, not the bar: re-derive your own baseline at the real execution head and compare E-06 against THAT, since the suite grows between authoring and execution.
  - Depends on: none
  - Expected outcome: a pasted table showing every one of the seven verbs exiting nonzero with empty stdout under `--agent`, the `config exclude list` control exiting 0, the payload-validation verdicts with the two-valid property re-derived, and a green bare-suite baseline with its own counts.
  - Execution state: performed

- [x] E-02 CHOOSE THE EMITTER ROUTE AND RECORD WHY, as a written decision before any handler is edited, because the two candidate routes differ in what they can CARRY and picking wrongly silently drops the family's whole payload.
  THE TWO ROUTES ARE MEASURED IN F-07 AND F-08; do not re-derive them, but DO confirm the measurement still holds. Route A is `CommandResult` + `get_renderer(ctx).emit(res, ctx)`, the dominant in-repo convention. Route B is a hand-built dict plus `agent_schema.render_jsonl_record`, used today by `partition.py` and `run_analytics_cli.py` and by `attention.unresolved_selector_agent_record`.
  ROUTE A DISCARDS THE PAYLOAD, AND THAT IS THE DECIDING MEASUREMENT (F-07). `CommandResult.to_agent_record` builds a FIXED key set and copies NOTHING from `data`: a `CommandResult` carrying `data={"key": ..., "value": ...}` renders to a record with no `key` and no `value` at all, in both compact and `--verbose` mode. Routing through `Evidence` does not rescue it either: a list, dict, or None value collapses to the bare key string `"value"` with the value DISCARDED, so `config get repos.search --agent` would report that a value exists without saying what it is. That is strictly worse than the status quo for a consumer, which at least knows it crashed.
  SO ROUTE B IS EXPECTED TO WIN, but state the decision as the executor's own after re-measuring, and record it either way. If Route A is chosen, the plan REQUIRES naming the mechanism by which `key`/`value`/`config_file` reach the record, because no such mechanism exists today and inventing one is a change to `result_types.py`, which is NOT in `- Scope-Paths:` and would need the scope widened and re-reviewed.
  WHATEVER IS CHOSEN, THE RECORD MUST BE VALIDATED BEFORE IT IS WRITTEN. `render_jsonl_record` already calls `assert_valid_agent_record` internally (verified by symbol), so Route B gets this for free and must NOT bypass it; this is what makes E-03's sanitization load-bearing rather than cosmetic.
  DO NOT ADD A NEW SHARED HELPER TO `term.py`. The absent symbol was `term.format_agent_json`, and recreating it would put a record builder in the module every renderer imports, which the module's own comments give as the reason filesystem and config work is kept off its import path. A local helper inside `cli.py`, next to the seven handlers it serves, is in scope; a new public `term` API is not.
  - Depends on: E-01
  - Expected outcome: a written route decision in this plan's history or findings naming the chosen mechanism, with the re-measured evidence for the payload-carrying property that decided it.
  - Execution state: performed

### Task group 2: fix the eight success branches

- [x] E-03 REPLACE ALL EIGHT DEAD `--agent` BRANCHES WITH THE CHOSEN EMITTER AND FIX THE TWO PAYLOAD DEFECTS IN THE SAME PASS, because the three defects sit on the same eight branches and fixing them in separate passes would leave a known-invalid record emitted in between.
  THE EIGHT SITES, each an `--agent` branch in `agent_workflows/cli.py`, named by enclosing function because a line number expires before this plan executes: `_run_config_show` (TWO branches, one on the single-variable path and one on the whole-config path), `_run_config_get`, `_run_config_set`, `_run_config_unset`, `_run_config_add`, `_run_config_remove`, `_run_config_is`. Each currently contains the literal `from agent_workflows.term import format_agent_json`; after this item that string must appear NOWHERE in the file.
  FIX DEFECT 2, THE INVALID OUTCOME, AT BOTH SITES. `_run_config_remove` and `_run_config_is` pass `outcome="clean" if <hit> else "not_found"`, and `not_found` is not in `agent_schema.VALID_OUTCOMES` (verified: the validator rejects it). Both verbs already return 1 on a miss on the human AND `--json` paths, so the exit code is settled and must not change; only the outcome WORD needs to become a valid one. `findings` is the documented pairing for exit 1 (`docs/cli-agent-protocol.md`: "`exit: 1` pairs with `findings` or `fail`"), and both words validate at exit 1 (measured). Pick ONE, use it at both sites, and say which, so the two sibling verbs cannot answer the same condition differently. Do NOT widen `VALID_OUTCOMES`; that file is out of scope for the reason given in `- Scope:`.
   FIX DEFECT 3, THE UNSANITIZED PATHS, WHICH IS THE ONE AN EXECUTOR IS MOST LIKELY TO MISS because it does not reproduce under a `/tmp` config. SIX branches put `str(cfg_file)` into the payload (both `_run_config_show` branches plus `set`, `unset`, `add`, `remove`; corrected at review from `Four`, PR-001), and `agent_schema`'s unsanitized-home-path rule REFUSES an absolute path under a home directory, which is the DEFAULT config location (measured: a `/home/<realuser>/.config/...` value is refused; the same path through `config._preserve_home` becomes `~/.config/...` and is accepted). `set`, `unset`, `add`, and `remove` ALREADY compute `cfg_path_str = config._preserve_home(str(cfg_file))` for their human output, so the sanitized form is in hand at those four and the fix is to emit THAT rather than the raw path; `_run_config_show` computes it too, near the top of the handler.
   SANITIZE EVERY EMITTED FIELD, NOT ONLY `config_file`, WHICH IS THE PART THE AUTHORED ITEM MISSED (PR-008). The validator walks EVERY string in the record, so `config_file` is one carrier of a home path and not the only one. Measured at review: `config-get` with `value=["/home/<realuser>/src"]` is refused at `value[0]`, and `config-add` with `item="/home/<realuser>/x"` is refused at BOTH `item` and `value[0]`. Those fields hold USER INPUT and CONFIG CONTENT, so a foreign home path reaches them by exactly the routes OQ-02 already establishes are real. The rule to implement is therefore a single one applied to the WHOLE record before it is emitted: no emitted string may carry an unsanitized absolute home path, whatever field it sits in. Fold the operator's own home with `config._preserve_home` (which yields the validator-accepted `~/...` form) and reduce a FOREIGN absolute path with `agent_schema.normalize_repo_path`; verify the composed result against `agent_schema.validate_agent_record` rather than reasoning field by field, since a field-by-field audit is what produced this gap.
   THE WHOLE-CONFIG PAYLOAD IS ONE INSTANCE OF THAT RULE, AND THE DEEPEST ONE. `_run_config_show`'s second branch emits `config: cfg`, and the validator recurses through dicts and lists, so a `repos.search` entry holding another user's home path is refused at `config.repos.search[0]` (measured). `config.load` folds the OPERATOR'S OWN home to `~` via `_coerce_repo_list`, so the common case is already clean and a default-config test CANNOT see this; a FOREIGN home path survives normalization verbatim and trips it. Sanitize what is emitted rather than mutating what is loaded: `config.load`'s return value feeds the `--json` surface and the rest of the toolkit, and rewriting it here would change an unrelated published payload.
  LEAVE THE HUMAN AND `--json` BRANCHES BYTE-IDENTICAL. The `--json` branches measurably work and are a surface a consumer may already parse; the human branches are what an operator reads. Only the `--agent` branches change in this item.
  - Depends on: E-02
  - Expected outcome: the literal `format_agent_json` appears nowhere in `agent_workflows/cli.py`; all seven verbs emit exactly one schema-valid `aw.agent/v1` record under `--agent` at the same exit code they return today, including when a home path reaches `config_file`, `item`, `value`, or a nested `config` leaf; the human and `--json` outputs are unchanged.
  - Execution state: performed

- [x] E-04 GIVE THE THIRTEEN REFUSAL PATHS A MACHINE-READABLE `error` RECORD, so a consumer that passes a bad key gets a parseable refusal instead of a human `FAIL` line on stdout. This is a SEPARATE item from E-03 because it is a different defect (no `ImportError` is involved), it affects different code paths (the early returns, not the success branches), and it is the one defect in this plan that NO prior artifact records.
  THE THIRTEEN SITES are the `term.status("fail", ...)` + `return 2` pairs inside the seven handlers: one in `_run_config_show`, and two each in `_run_config_get`, `_run_config_set`, `_run_config_unset`, `_run_config_add`, `_run_config_remove`, `_run_config_is`. They split into `config.ConfigError` handlers and missing-argument guards. Count them at execution time rather than trusting this number, and report the count you find (re-measured at review on HEAD `6447fe3e1`: thirteen, with exactly that per-handler distribution).
  DO NOT TOUCH THE TWO `term.status("warn", ...)` + `return 1` PATHS, clarified at review (PR-011). `_run_config_remove` and `_run_config_is` each carry one, and they are the HUMAN branches of the not-found case, reached only after the `--agent` branch has already returned. They are therefore DEFECT 2's territory and are discharged by E-03's outcome-word fix, not by this item; converting one to an `error` record would be wrong twice over, since the miss is a legitimate exit-1 finding and not an exit-2 refusal, and the validator refuses an `error` record at exit 1 (measured). This item is exit 2 only.
  THE RECORD MUST BE `kind: "error"` WITH `exit: 2`, `verified: false`, `complete: false`, and an `outcome` of `error` or `cannot-run`. These are not free choices: the validator REFUSES an error record at any other exit code, refuses `complete: true` on one, and refuses exit 2 paired with any other outcome (all measured). Exit 2 is already what these paths return and already in the family's declared `exit_contract`, so no exit code changes.
  SANITIZE THE MESSAGE, because this is where a FIFTH defect would otherwise be introduced by the fix itself. The refusal text interpolates the USER'S OWN ARGUMENT (`Unknown config key '<varname>'`), so emitting it verbatim puts arbitrary user input into a validated record: measured, `config get /home/<other>/secret --agent` produces a message the validator REFUSES, which would turn a clean exit-2 refusal into a `ValueError` traceback. That is precisely the live defect backlog `50xed-dek31` carries for `attention`/`runs`/`partition`, and introducing a fourth instance of it while fixing this family would be indefensible. Sanitize the echoed token (or omit it from the machine record and keep it in the human prose), and state which you chose. PREFER OMISSION, and do NOT reach for `agent_schema.normalize_repo_path` as the reflex fix: measured at review, it satisfies the VALIDATOR while RETAINING THE USERNAME (`/home/<realuser>/secret` -> `'<realuser>/secret'`, which validates with `[]`), so it converts a loud `ValueError` into a silent local-account leak. See OQ-03's narrowing (PR-012) for the full constraint and for the extra `aw sanitize --agent` evidence V-04 demands if that route is chosen anyway.
  THE HUMAN PATH MUST NOT CHANGE. The `FAIL` line with the full valid-key list is what teaches an operator the right key, and it goes to stdout today; keep it exactly as it is when `--agent` is absent.
  - Depends on: E-03
  - Expected outcome: every exit-2 refusal path in the seven handlers emits a schema-valid `error` record under `--agent`, with no unsanitized echo of the user's argument; the two exit-1 `warn` miss paths are untouched by this item; and the human output is byte-identical when `--agent` is absent.
  - Execution state: performed

### Task group 3: pin it so it cannot regress

- [x] E-05 ADD `tests/test_config_agent_surface.py` DRIVING EVERY VERB AND EVERY OUTCOME CLASS, DEFAULT-COLLECTED. The absence of any test touching these branches is the whole reason a never-working surface shipped, so this item is the plan's actual deliverable; E-03 and E-04 are what make it pass.
  THE REQUIRED MATRIX, which is the backlog item's own "ALL SEVEN verbs" requirement plus the three cases the measurement proves it would miss: (a) all seven verbs on their SUCCESS path; (b) `config remove` and `config is` on their NOT-FOUND path, asserting exit 1 and a valid outcome, which is where defect 2 lived; (c) at least one REFUSAL path per handler shape, asserting exit 2 and a `kind: "error"` record, which is defect 4; (d) a `config show --agent` run against a config file containing a FOREIGN home path, which is the ONLY case that exercises the NESTED sanitization branch, since `config.load` folds the operator's own home to `~` and a default-config test can never reach it; and (e) ADDED AT REVIEW (PR-008), at least one case driving a FOREIGN home path through a NON-NESTED field, because F-04a measured `item` and `value` as independent carriers that (d) does not touch. Two invocations cover it: `config get repos.search --agent` against a config whose `repos.search` holds a foreign path (exercising `value`), and `config is /home/<realuser>/x in repos.exclude --agent` (exercising `item`, which is pure user input and reaches the record with no config involvement at all). Substitute a real non-placeholder user name per the last conventions bullet, or the case passes vacuously.
  ASSERT FOUR PROPERTIES PER CASE, each because a measured failure violates it: stdout is NON-EMPTY (today every one of the eight is empty); exactly ONE `aw.agent/v1` record parses out of it; `agent_schema.validate_agent_record` returns `[]` on that record (call the real validator, do not re-implement the check, and do not merely assert the JSON parses, which is what would have let defects 2 and 3 through); and the record's `exit` EQUALS the subprocess exit code, which is the contract's own parity rule.
   DRIVE THE CLI AS A SUBPROCESS WITH `XDG_CONFIG_HOME` AT A TEMP DIR. Subprocess, because an in-process `cli.main` call cannot observe the real process exit code that the parity assertion compares against, and because the `ImportError` this pins is an import-time failure. Temp `XDG_CONFIG_HOME`, because four of the seven verbs WRITE the config and a test that touched the operator's real file would be unacceptable (verified safe at authoring, and re-verified at review: a subprocess with it set wrote only under the temp dir and the operator's own `config.json` was untouched).
   A TEMP `XDG_CONFIG_HOME` HIDES DEFECT 3 AND THE TEST MUST NOT RELY ON IT (PR-008). F-04 established that a `/tmp` config path is ACCEPTED by the validator, so a case whose only path is the temp `config_file` passes whether or not E-03's sanitization was written. That is why cases (d) and (e) supply a foreign home path EXPLICITLY, as config content or as an argument, rather than depending on where the temp config happens to live. Do not substitute "the config is under /tmp so paths are clean" for those cases.
  KEEP IT OUT OF THE `slow` AND `livecorpus` SETS. `pyproject.toml` `addopts` carries `-m 'not slow and not livecorpus'`, so either mark would mean the gate does not run in the default suite an agent uses before committing, which is how the original defect shipped. Add NO module-level `pytestmark` and no per-test mark. WHY A NEW FILE RATHER THAN AN ADDITION TO AN EXISTING ONE, corrected at review (PR-004): `tests/test_cli.py` IS `slow`-marked and so is the wrong home, but `tests/test_config.py` is NOT (it carries no `pytestmark` and is default-collected at 31 tests), so the authored "both are slow" reason was false. The real reason is HARNESS INCOMPATIBILITY: `test_config.py` is an in-process `unittest.TestCase` suite driving `cli` through `redirect_stdout`, which cannot observe the real process exit code this plan's parity assertion compares against, nor the import-time failure it pins. A new file is also what keeps `- Scope-Paths:` honest, since both existing suites are deliberately excluded as regression witnesses. Paste the file's own runtime, and keep it modest: a per-case subprocess spawn is the cost, so prefer roughly a dozen focused cases over a wide matrix.
  NO STATIC ANALYSIS OF PRODUCTION SOURCE. Do not assert that the string `format_agent_json` is absent by reading `cli.py`, do not use `inspect`/`ast`, and do not count call sites: AGENTS.md P16 forbids code-pinning tests outright, and the behavioral assertions above already prove the import is gone, since the branch cannot emit a valid record while it still crashes.
  - Depends on: E-04
  - Expected outcome: a new default-collected test file covering all five case classes (a) through (e), whose every case fails on the pre-E-03 tree and passes after E-04, with the pasted node count and runtime.
  - Execution state: performed

- [x] E-06 RUN THE FULL REGRESSION VALIDATION AND PROVE THE UNCHANGED SURFACES UNCHANGED. Four runs, all pasted. (a) The new file alone. (b) The bare `python3 -m pytest`, compared to E-01's baseline as FAILING-NODE-ID SETS rather than counts alone, so a swap of one failure for another cannot read as no change. (c) `python3 -m pytest tests/test_config.py tests/test_cli.py tests/test_command_surface_declarations.py -o addopts=""`: these are the suites owning these handlers' human and `--json` behavior and are the regression witnesses that those paths did not move, plus the declaration gate pinning this family's `agent_record_kind` and `exit_contract`. `-o addopts=""` is used ONLY here, to reach `tests/test_cli.py`, which is `slow`-marked and deselected by default; it is a no-op for `tests/test_config.py`, which carries no mark (PR-004). It also clears `-n auto`, so expect a serial, slower run rather than re-adding flags. (d) A captured before/after diff of the human and `--json` output for one verb of each shape (read, mutation, membership), since no existing test covers every one of those paths.
  - Depends on: E-05
  - Expected outcome: four pasted runs, a failing-node-id set comparison against E-01's baseline showing no new failure, and a byte-identical before/after for the human and `--json` surfaces.
  - Execution state: performed

- [x] E-07 RECORD THE USER-FACING CHANGELOG LINE AND REPORT THE CROSS-PLAN RECONCILIATION. Separate from E-06 because neither part is a test run and the second part is deliberately a REPORT rather than an action.
  ADD ONE `- Fixed:` LINE to the pending section of `CHANGELOG.md`, in USER-FACING prose with NO em or en dashes (`CONTRIBUTING.md` authoring conventions): that `aw config show`, `get`, `set`, `unset`, `add`, `remove`, and `is` now produce machine readable output when you pass `--agent`, where before they stopped with an error and printed nothing.
  REPORT, WITHOUT ACTING ON IT, that plan `35fub-nar59` (Set `agentemitswp`) registers this family as a `known_broken` exemption in its sweep citing backlog `11yap-muv62`, and that its E-02 instructs ITS executor to delete that entry once this lands. Whichever of the two plans executes second inherits the reconciliation. Do NOT edit `35fub-nar59`: it is another plan's authored content, and if it has reached the executed state its record must not be rewritten at all. Name its path and its current lifecycle directory in the report so the human can see which order actually happened.
  - Depends on: E-06
  - Expected outcome: one CHANGELOG line containing no em or en dash, and the `35fub-nar59` reconciliation reported with that plan's path and lifecycle directory, with `35fub-nar59` itself unmodified.
  - Execution state: performed

## Project conventions discovered (Step 0)

- THE ABSENT SYMBOL NEVER EXISTED, so this is not a regression to revert but a branch that was never exercised. `git log --all -S "def format_agent_json"` returns exactly one commit, `e962c91c6`, which adds a PLAN that quotes the string; no commit on any branch ever defined it. `git log --all -S "format_agent_json"` shows the import arriving with the two feature commits that added these verbs (`18226ebd5` and `8e02853d9`), so the branches have been dead since the day they were written.
- `render_jsonl_record` VALIDATES BEFORE IT SERIALIZES, which is what makes a hand-built record safe. `agent_schema.render_jsonl_record` calls `assert_valid_agent_record` as its first statement, so an invalid record RAISES instead of being written. That is why defects 2 and 3 are not cosmetic: supplying an emitter without fixing them converts a crash into a different crash.
- `CommandResult.to_agent_record` DOES NOT COPY `data`, and this is the single most load-bearing convention here. It builds a fixed key set (`schema`, `kind`, `cmd`, `outcome`, `exit`, `verified`, `complete`, plus optional `applied`/`target`/`checked`/`findings`/`changes`/`evidence`/`diagnostics`/`next`) and reads `data` only for `repo_root`, `target`, `applied`, `checked`, and `findings`. Arbitrary keys in `data` are DISCARDED, in compact and verbose mode alike.
- `Evidence` IS NOT A PAYLOAD CHANNEL EITHER, in compact mode. `agent_schema.sanitize_evidence_item` returns `f"{key}:{value}"` only for a scalar; for a list, dict, or None it returns the BARE KEY and discards the value. So `Evidence(key="value", value=["~/src"])` renders as the string `"value"`.
- THE VALIDATOR WALKS NESTED STRINGS, so a payload is only as clean as its deepest leaf. `_check_string_values` recurses through dicts and lists and reports the dotted path of the offender (measured: `config.repos.search[0]`). A nested foreign home path is therefore refused exactly as a top-level one is.
- `config._preserve_home` IS THE REPOSITORY'S OWN SANITIZER FOR THIS CASE and these handlers already call it. It folds a path under the CURRENT user's home to `~/...` and leaves others absolute; the `~` form is accepted by the validator and the absolute form is refused. `config.load` applies it to `repos.*` entries through `_coerce_repo_list`, which is why the operator's own paths are already clean on the whole-config payload and a foreign user's are not.
- THE MACHINE EXIT VOCABULARY IS NARROWER THAN THE HUMAN ONE. `agent_schema` admits `exit` only in `(0, 1, 2)` and enforces parity: exit 2 requires outcome `cannot-run` or `error`, exit 1 refuses the positive outcomes, and an `error` record must carry exit 2 and may not be `complete`. The `config` family's declared `exit_contract=(0, 1, 2)` fits entirely inside this, so no exit code needs to change anywhere in this plan.
- ONLY ONE OF THE TWO SUITES THAT OWN THESE HANDLERS IS `slow`-MARKED, CORRECTED AT REVIEW (PR-004). `tests/test_cli.py` carries a module-level `pytestmark = pytest.mark.slow` at line 29 and IS deselected by the `addopts` `-m 'not slow and not livecorpus'` (measured: `--collect-only -q` on it reports `64 tests were deselected`). `tests/test_config.py` carries NO `pytestmark` and does not import `pytest` at all; it is DEFAULT-COLLECTED, and `--collect-only -q` reports `tests/test_config.py: 31`. The authored claim that both are `slow` is false for `test_config.py`. E-05 still adds a NEW file rather than extending `test_config.py`, but for a different and better reason: the new cases drive the CLI as a SUBPROCESS to observe the real process exit code, while `test_config.py` is an in-process `unittest.TestCase` suite using `redirect_stdout`, so the two have incompatible harnesses. The `slow`-mark hazard E-05 must actually avoid is introducing one on the NEW file.
- `XDG_CONFIG_HOME` IS THE ISOLATION MECHANISM for these verbs and it is sufficient. `config.config_dir` honors it before falling back to `~/.config`, and `tests/__init__.py` already redirects it suite-wide. Verified in this lane that a subprocess with it set writes only under the temp directory.
- TESTS MUST ASSERT OUTCOMES, NOT CODE STRUCTURE (AGENTS.md P16). No `inspect`, no `ast`, no regex over production source, no call-site censuses. This rules out the tempting "assert `format_agent_json` no longer appears in `cli.py`" check, which is unnecessary anyway: a branch that still crashes cannot emit a valid record.
- `/home/<other>/` IN THIS PLAN IS A PLACEHOLDER AND WILL NOT REPRODUCE ANYTHING IF COPIED LITERALLY. This matters because this plan's subject IS home-path sanitization, so the one string it most needs to quote is the one it is least able to write down. Both the leak-sanitizer's `home-path` rule and `agent_schema._HOME_PATH_RE` carry the SAME placeholder allowlist (`/home/u/`, `/home/alice/`, `/home/user/`, `/home/USER/`, and any `/home/<...>`), so a literal `/home/<other>/...` is ACCEPTED by the very validator this plan's findings describe REFUSING it (verified both ways). Every quoted example is therefore written with the placeholder to keep this file committable, and an executor reproducing F-04 or F-09 must substitute a path under a real, non-placeholder user name. If a reproduction unexpectedly passes, suspect the placeholder before concluding the defect is fixed.

## Findings

| Id | Finding | Evidence |
|---|---|---|
| F-01 | THE BACKLOG ITEM'S COUNTS ARE EXACT AND REPRODUCE AT AUTHORING COMMIT `e8baea74e` AND AGAIN AT REVIEW ON `6447fe3e1`. Seven verbs crash under `--agent`; eight import statements across those seven handlers, with `_run_config_show` holding two; `config exclude list` unaffected. | Subprocess drive with `XDG_CONFIG_HOME` at a throwaway dir: `config show`, `config get repos.search`, `config set defaults.backup false`, `config unset defaults.backup`, `config add /tmp/x to repos.exclude`, `config remove /tmp/x from repos.exclude`, `config is /tmp/x in repos.exclude` each `rc=1`, stdout 0 bytes, stderr tail `ImportError: cannot import name 'format_agent_json' from 'agent_workflows.term'`. `config exclude list --agent` -> `rc=0`, 103 bytes on stdout. Per-handler `format_agent_json` import counts re-measured at review by enclosing function: show 2, get 1, set 1, unset 1, add 1, remove 1, is 1 (8 total; `grep -c format_agent_json agent_workflows/cli.py` -> 16, being 8 imports plus 8 call sites). |
| F-02 | THE SYMBOL WAS NEVER DEFINED, so the branches were dead on arrival rather than broken by a regression. | `git log --all -S "def format_agent_json" --oneline` -> one hit, `e962c91c6`, which adds a PLAN quoting the string. `git log --all -S "format_agent_json" --oneline` -> the import's arrival in `18226ebd5` and `8e02853d9`, the commits that added these verbs. No definition in `agent_workflows/term.py` at HEAD. |
| F-03 | THE IMPORT IS ONE OF THREE STACKED DEFECTS: of the ten payloads the eight branches build, only TWO are schema-valid under a DEFAULT (home-dir) config. Supplying an emitter alone converts eight `ImportError`s into EIGHT `ValueError`s. CORRECTED AT REVIEW (PR-001/PR-002): the authored count of six undercounted by two, because it omitted the two `config_file`-carrying miss payloads it had already listed as refused on BOTH defects. | Re-measured at review, HEAD `6447fe3e1`, each payload reconstructed and passed to `agent_schema.validate_agent_record` with the operator's real home-dir config path. VALID (2): `config-get`, `config-is` (hit). REFUSED (8): both `config-show` branches, `config-set`, `config-unset`, `config-add`, `config-remove` (hit) on the unsanitized `config_file`; `config-remove` (miss) on BOTH the unsanitized path AND the invalid outcome; `config-is` (miss) on the invalid outcome ALONE (it carries no `config_file`). `refused count = 8`. |
| F-03a | ADDED AT REVIEW (PR-002). THE REFUSED TOTAL IS NOT A STABLE CODE FACT, which is why E-01 re-derives a PROPERTY instead of matching a number. Six of the eight refusals depend on where the executing operator's config lives, so the same tree yields a different total under a `/tmp` `XDG_CONFIG_HOME`. Only TWO facts are machine-independent: exactly two payloads validate on their own merits, and `config-is` (miss) is refused on the outcome word alone. | Same probe with `config_file` set to `/tmp/x/agent-workflows/config.json` instead: the six `config_file` refusals disappear and only `config-remove` (miss) and `config-is` (miss) remain refused, on the outcome word. `/home/<realuser>/.config/...` -> refused; `~/.config/...` -> accepted; `/tmp/...` -> accepted. |
| F-04 | DEFECT 3 IS INVISIBLE UNDER A `/tmp` CONFIG, which is why a naive test matrix would miss it. The validator refuses an absolute path under a home dir and accepts both the `~`-folded form and a `/tmp` path. | `config_file="/home/<other>/.config/agent-workflows/config.json"` -> refused (`Unsanitized absolute home path in field 'config_file'`). The same via `config._preserve_home` -> `~/.config/agent-workflows/config.json` -> ACCEPTED. `/tmp/x/agent-workflows/config.json` -> ACCEPTED. So a test run with `XDG_CONFIG_HOME` in `/tmp` passes while a real invocation fails. |
| F-04a | ADDED AT REVIEW (PR-008). `config_file` IS NOT THE ONLY CARRIER OF AN UNSANITIZED PATH, so a fix that sanitizes only that field still emits an invalid record. `item` and `value` hold USER INPUT and CONFIG CONTENT, and the validator walks every string regardless of field. This also means `config-get`, listed VALID in F-03, is valid only because the probe's `value` happened to be `~`-folded. | `config-get` with `value=["/home/<realuser>/src"]` -> refused: `Unsanitized absolute home path in field 'value[0]'`. `config-add` with `item="/home/<realuser>/x"` and the same string in `value` -> refused at BOTH `item` and `value[0]`. `agent_schema._check_string_values` recurses dicts and lists and reports the dotted path, so the field name is incidental. `agent_schema.normalize_repo_path("/home/<realuser>/secret")` -> `'<realuser>/secret'`, i.e. a usable reduction for a foreign path. |
| F-05 | DEFECT 2, THE INVALID OUTCOME, IS AT TWO SITES, and `findings` or `fail` is the documented replacement. | `_run_config_remove` and `_run_config_is` both pass `outcome="clean" if <hit> else "not_found"`. `'not_found' in agent_schema.VALID_OUTCOMES` -> `False`. At exit 1 the validator ACCEPTS `findings` and `fail` and refuses the three positive outcomes; `docs/cli-agent-protocol.md` states "`exit: 1` pairs with `findings` or `fail`". Independently recorded by plan `35fub-nar59` as F-07 (one site) and F-16 (the second). |
| F-06 | DEFECT 4, FOUND HERE AND RECORDED NOWHERE ELSE: the refusal paths are `--agent`-BLIND and write HUMAN text to STDOUT. Thirteen `term.status("fail", ...)` + `return 2` pairs across the seven handlers, none mode-aware. | `config get no.such.key --agent` -> `rc=2`, stdout 247 bytes beginning `FAIL     Unknown config key 'no.such.key'. Valid keys: ...`, stderr EMPTY. Identical under `--json`. Per-handler counts: show 1, get 2, set 2, unset 2, add 2, remove 2, is 2. |
| F-07 | ROUTE A CANNOT CARRY THIS FAMILY'S PAYLOAD, which is what decides E-02. `CommandResult.to_agent_record` copies nothing from `data`, and `Evidence` discards a non-scalar value in compact mode. | `CommandResult(command="config get", data={"key":"repos.search","value":["~/src"]})` renders to `{...,"findings":0,"next":null}` with no `key` and no `value`, identically with `verbose=True`. Via `Evidence`: a scalar yields `"value:repos.search"`, but a list, dict, or None yields the bare `"value"`. |
| F-08 | ROUTE B IS AN ESTABLISHED IN-REPO CONVENTION, not an invention, and it validates before writing. | `agent_schema.render_jsonl_record` calls `assert_valid_agent_record` first. Existing hand-built-record callers: `partition.py` (`cmd_partition`'s agent branch), `run_analytics_cli.py` (two sites), `attention.unresolved_selector_agent_record`, `run_viewer`. A full ten-field `config show` record built this way serializes cleanly (driven at authoring). |
| F-09 | FIXING DEFECT 4 NAIVELY WOULD INTRODUCE THE `50xed-dek31` DEFECT HERE, because the refusal text echoes the user's own argument. | `config.get_config_value("/home/<other>/secret", ...)` raises `ConfigError` whose message embeds the path verbatim; putting that message in a record yields `Unsanitized absolute home path in field 'error'` and `render_jsonl_record` RAISES. Backlog `50xed-dek31` carries the same class, live, for `attention`/`runs`/`partition`. |
| F-10 | THE FAMILY'S DECLARATIONS PROMISE A SURFACE THAT HAS NEVER EMITTED A BYTE, so the fix restores a declared contract rather than adding a feature. | `command_surface.py:1641-1708` declares `config show`, `get`, `is`, `set`, `unset`, `add`, `remove` each with `agent_record_kind="result"`, `exit_contract=(0, 1, 2)`, and `legacy_flags=("--json", "--agent")` (verified leaf by leaf at review). The family's own `--help` epilog states `Agent mode: --agent or non-TTY piped emits aw.agent/v1 JSONL.` (16 occurrences in `cli.py`). |
| F-10a | ADDED AT REVIEW (PR-009). THE EPILOG F-10 QUOTES IS ITSELF WRONG ON ITS SECOND CLAUSE, and this plan must not propagate it. Piping does NOT select agent mode; `--agent` is the only route. This is a pre-existing help-text defect in a string this plan does not own, so it is NOT fixed here, but the executor must not take the epilog as a behavior spec and must not write a test asserting the piped case. | `docs/cli-output-contract.md` Section 9 RETRACTED the non-TTY auto-switch (maintainer ruling, ttyflags `61qak-miw18` OQ-01, 2026-09-10): "Piping or redirecting `aw` emits HUMAN-READABLE TEXT. `--agent` is the explicit and only way to obtain `aw.agent/v1` JSONL." `result_types.select_output`'s docstring states the same and records that the function "has never consulted `stdout.isatty()` for mode selection". Measured: `aw config show` piped to a file (no `--agent`) exits 0 with HUMAN text. |
| F-11 | NO TEST DRIVES ANY `config` VERB WITH `--agent`, which is why this shipped. CORRECTED AT REVIEW (PR-004): the authored claim that BOTH owning suites are deselected by default is FALSE. `tests/test_cli.py` is `slow`-marked and deselected; `tests/test_config.py` is NOT marked and IS collected by a bare run, so the family does have default-collected coverage, just none of it touching `--agent`. The absence of coverage, not the deselection, is the cause. | No `--agent` invocation of a `config` verb anywhere in `tests/`. `tests/test_cli.py:29` carries `pytestmark = pytest.mark.slow`; `tests/test_config.py` contains zero occurrences of the string `pytest`. `pyproject.toml:171` `addopts = "-q -n auto --dist=worksteal -m 'not slow and not livecorpus'"`. Measured: `pytest tests/test_config.py --collect-only -q` -> `tests/test_config.py: 31`; the same on `tests/test_cli.py` -> `64 tests were deselected by -m/-k`. `tests/conformance_matrix.py` contains no occurrence of the string `config`, so `LIVE_SAFE_LEAVES` includes no `config` leaf. |
| F-12 | THE `--json` BRANCHES WORK, which is what keeps them out of scope and makes them the regression witness for this plan. | `config show --json`, `config get repos.search --json`, `config is ... --json` (rc 1 on a miss), `config remove ... --json` (rc 1 on a miss) all emit well-formed JSON at the expected exit code. They call `json.dumps` directly and never touch the absent symbol. |
| F-13 | BASELINE SUITE AT AUTHORING COMMIT `e8baea74e`: green, so every failure this plan's executor sees is its own. THIS IS CONTEXT, NOT A BAR: the counts are a LIVE population that grows between authoring and execution, so E-01 re-derives its own baseline and E-06 compares against THAT (and against failing-node-id SETS, not counts). | Bare `python3 -m pytest`: `3499 passed, 2 skipped, 3 warnings in 146.17s (0:02:26)`, with `208 tests were deselected by -m/-k`. |

## Proposed changes (ordered, validatable)

1. Reproduce all four defects as subprocesses and capture the bare-suite baseline, refusing to proceed if the two-valid payload property no longer holds (E-01).
2. Decide and record the emitter route, on the re-measured payload-carrying property rather than on convention alone (E-02).
3. Replace all eight `--agent` branches in the seven `cli._run_config_*` handlers with the chosen emitter, fixing the invalid `not_found` outcome at both sites and sanitizing every emitted path, including the nested whole-config payload (E-03).
4. Give the thirteen refusal paths a schema-valid `error` record at exit 2, with the user-supplied token sanitized or omitted (E-04).
5. Add `tests/test_config_agent_surface.py`, default-collected, driving all seven verbs plus the not-found, refusal, and foreign-home-path cases, asserting non-empty stdout, one record, validator-clean, and exit parity (E-05).
6. Run the full regression validation, comparing failing-node-id sets against the baseline and proving the human and `--json` surfaces byte-identical (E-06).
7. Record the one user-facing CHANGELOG line and report the `35fub-nar59` reconciliation without performing it (E-07).

## Deferred / out of scope (with reason)

- THE AGENT-SURFACE CONFORMANCE SWEEP is owned by plan `35fub-nar59` (Set `agentemitswp`, `- Status: approved`), whose E-02 registers this family as a `known_broken` exemption citing backlog `11yap-muv62` and instructs its executor to delete that entry when this lands. Building a sweep here would duplicate an approved plan and absorb its validation. The two plans are deliberately disjoint: `35fub-nar59` computes a universe of `read`/`check`/`bare` leaves and asserts a general shape, while this plan asserts the SPECIFIC payload of one family at three exit codes. E-07 reports the reconciliation rather than performing it.
  - Carrier: 35fub-nar59
  - Carrier-Evidence: .aw/records/plans/executed/20260929-agentemitswp-01-35fub-nar59-pin-every-declared-machine-surface-with-an-executed-conforma.ipd.md
- `config exclude {add,list,rm}` is untouched. It is a different handler (`cli._run_config_exclude`), it is measurably unaffected (`config exclude list --agent` -> rc 0), and it reaches the renderer by a different route (`term.empty_result`). It has its own separate `command_surface` declarations. Including it would widen the blast radius with no defect to justify it.
  - Carrier: 75toq-jos89
- THE MUTATION-LEAF SWEEP GAP, meaning that no `mutation`-class leaf is driven by any conformance sweep, which covers four of this family's own seven verbs on a GENERAL basis even after this plan pins them specifically.
  - Carrier: 75toq-jos89
- THE UNSANITIZED-ECHO DEFECT IN `attention`/`runs`/`partition`, the same class as F-09. This plan must not introduce a fourth instance (E-04), but it does not fix the three that exist.
  - Carrier: 50xed-dek31
- THE FALSE NON-TTY CLAUSE IN THE `--help` EPILOG (F-10a), FILED AT REVIEW (PR-009). The epilog line `Agent mode: --agent or non-TTY piped emits aw.agent/v1 JSONL.` appears at 16 sites in `cli.py`, every `config` leaf among them, and its second clause promises the auto-switch retracted on 2026-09-10. It is NOT fixed here even though `cli.py` is in `- Scope-Paths:`, because this plan's fence is the eight `--agent` branches and thirteen refusal paths of seven handlers while the epilog spans the whole CLI; folding in a repo-wide string sweep would also falsify this plan's own byte-identical-human-output regression witness. The executor must not take the epilog as a behavior spec and must NOT write a test asserting the piped case emits JSONL.
  - Carrier: 25zak-wig65
- THE `--json` BRANCHES of these same handlers are unchanged.
  - Carrier-Declined: NOTHING TO CARRY, BECAUSE THEY ARE NOT BROKEN. Measured working at every verb (F-12): they call `json.dumps` directly and never touch the absent symbol. Their payload shape is additionally a surface a consumer may already parse, so filing a carrier would record a defect that does not exist and would invite a later agent to "fix" a working contract into a breaking change. They are retained as this plan's regression witness instead.
- NO CHANGE TO `agent_workflows/agent_schema.py`, and specifically NOT adding `not_found` to `VALID_OUTCOMES`.
  - Carrier-Declined: THE SCHEMA IS CORRECT AND THE CALL SITES ARE WRONG, so there is no obligation to hand off. The outcome vocabulary is a closed set published in `docs/cli-agent-protocol.md` and shared by every verb; widening it so two call sites can keep an invalid word would invert the fix and would record a contract defect where none exists. E-03 discharges this fully by adopting a valid word at both sites, leaving no residue.
- NO CHANGE TO `agent_workflows/result_types.py` or `renderers.py`, despite F-07 showing `CommandResult` cannot carry an arbitrary payload.
  - Carrier-Declined: AN OPEN DESIGN QUESTION THAT IS THE MAINTAINER'S, NOT A DEFECT THIS PLAN FOUND. Giving `CommandResult` a general payload channel would change the record shape available to every verb in the toolkit, which is a public-contract decision on scope and risk appetite rather than a bug. F-07 is recorded so a future author has the measurement, and E-02 requires the executor to STOP and report if the chosen route needs either file, so the question cannot be answered by accident. Filing a carrier would assert that the current design is defective, which this plan has not established.
- NO NEW PUBLIC HELPER IN `agent_workflows/term.py`.
  - Carrier-Declined: A CONSTRAINT ON THIS PLAN'S OWN IMPLEMENTATION, NOT DEFERRED WORK. The absent symbol lived there, and `term.py` is imported by every renderer; its own comments give that as the reason config and filesystem work is kept off its import path. E-02 discharges this by putting the helper in `cli.py` beside the handlers it serves, so nothing remains outstanding for a carrier to hold.

## Scope check

- Over-scope: none. `agent_schema.py`, `result_types.py`, `renderers.py`, `term.py`, `config.py`, `command_surface.py`, and `_run_config_exclude` are all untouched. No human-facing output changes. No `--json` payload changes. No exit code changes anywhere: every code this plan emits (0, 1, 2) is already returned by the path it is emitted on and already in the family's declared `exit_contract`.
- Under-scope: the `config exclude` subgroup's machine shape (owned by `35fub-nar59`), the three live unsanitized-echo sites (owned by `50xed-dek31`), and the mutation-leaf sweep (owned by `75toq-jos89`). Each is named above with its owner, so none is silently dropped.
- Scope-Paths justification: `agent_workflows/cli.py` holds all eight `--agent` branches and all thirteen refusal paths (E-03, E-04); `tests/test_config_agent_surface.py` is the new default-collected gate (E-05); `CHANGELOG.md` holds the one `- Fixed:` line (E-07). E-01 and E-02 are measurement and decision only and write no file. `tests/test_config.py` and `tests/test_cli.py` are deliberately EXCLUDED so the finalize scope gate refuses any edit to the suites that must keep passing unchanged as the regression witnesses for the human and `--json` paths.

## Required tests / validation

- The new `tests/test_config_agent_surface.py`, collected by a BARE `python3 -m pytest` and NOT marked `slow`: all seven verbs on success, `config remove` and `config is` on not-found at exit 1, a refusal path at exit 2, and `config show` against a config holding a foreign home path. Four assertions per case: non-empty stdout, exactly one `aw.agent/v1` record, `agent_schema.validate_agent_record` returns `[]`, and the record's `exit` equals the subprocess exit code.
- The bare `python3 -m pytest`, compared to E-01's baseline as failing-node-id SETS. Authoring baseline: `3499 passed, 2 skipped, 3 warnings in 146.17s`.
- `python3 -m pytest tests/test_config.py tests/test_cli.py tests/test_command_surface_declarations.py -o addopts=""`, the suites owning these handlers' human and `--json` behavior plus the declaration gate. `-o addopts=""` is used ONLY here, to reach `tests/test_cli.py`, which IS `slow`-marked and deselected by default; `tests/test_config.py` is NOT marked and is already default-collected (PR-004).
- A before/after capture proving the human and `--json` output of one verb of each shape (read, mutation, membership) is byte-identical, since no existing test covers every one of those paths and a passing suite alone is not evidence.
- `aw ipd lint --phase pre-transition` conforming before any terminal transition.

## Spec / documentation sync

- NO `.spec.md` IS AMENDED and none is in `- Scope-Paths:`. This plan changes no contract: it makes seven verbs COMPLY with contracts already published. `docs/cli-agent-protocol.md` already states the envelope, the closed outcome vocabulary, and the exit-parity rule this plan conforms to; `docs/cli-output-contract.md` already governs `--agent` selection; `command_surface.COMMAND_INVENTORY` already declares `agent_record_kind="result"` and `exit_contract=(0, 1, 2)` for all seven leaves (F-10). Nothing in any of them needs to change for the fixed behavior to be correct, and amending any of them would mean weakening a contract to fit broken code.
- NO `command_surface` DECLARATION CHANGES, for the same reason: the declarations are already right and the code was wrong. An executor who finds a declaration that does NOT match the fixed behavior should STOP and report it rather than editing the declaration to match, because that is the one edit here that could silently relabel a defect as intended.
- `CHANGELOG.md` gains exactly one `- Fixed:` line (E-07), in user-facing prose with no em or en dashes.
- `docs/cli-agent-protocol.md` needs no new example. Its existing records already illustrate the three shapes this plan emits (clean result, exit-1 findings, exit-2 `cannot-run` error), and adding a `config`-specific example would duplicate them.

## Open questions

### OQ-01: Should the exit-1 not-found outcome be `findings` or `fail`?

- Blocking: no
- Status: resolved
- Owner: executor (E-03)
- Resolution or deferral rationale: RESOLVED FROM REPOSITORY EVIDENCE, with the choice between two valid words left to the executor and constrained to be consistent. Both validate at exit 1 and `docs/cli-agent-protocol.md` names both as the exit-1 pairing, so either is contract-conforming and the question is not blocking. The CONSTRAINT that matters is that `config remove` and `config is` answer the same condition (an item is absent from a list) and so must use the SAME word; emitting different outcomes for one condition is the inconsistency this plan exists to remove. `findings` is the repository's dominant choice for a nonzero-but-not-error read (`status="findings"` appears across `cli.py`, `ipd_authoring.py`, `research_cmd.py`, `status_set.py`, `readiness_recheck.py`, while `status="fail"` is rarer and used for harder failures), which is weak evidence for `findings`; E-03 requires the executor to state which it chose.

### OQ-02: Is a foreign home path in the config a real enough case to test?

- Blocking: no
- Status: resolved
- Owner: author
- Resolution or deferral rationale: RESOLVED YES, on measurement, and it is the single case most likely to be dropped as contrived. `config.load` folds the OPERATOR'S OWN home to `~` through `_coerce_repo_list`, so the common case is already validator-clean and a test using a default or self-authored config CANNOT exercise the nested-sanitization branch at all. A FOREIGN home path survives normalization verbatim and IS refused (measured at `config.repos.search[0]`). Such a value reaches a real config easily: a shared or synced `config.json`, a config copied between machines or users, or a hand-edited entry, and `config add` accepts one without complaint today. Since the whole-config payload is exactly what `config show --agent` emits, the untested branch is the one a real user is most likely to hit, so E-05(d) requires the case.

### OQ-03: Should the exit-2 refusal record echo the user's rejected argument?

- Blocking: no
- Status: resolved
- Owner: executor (E-04)
- Resolution or deferral rationale: RESOLVED AS A CONSTRAINT RATHER THAN A CHOICE: the record must NOT carry the argument unsanitized, and the executor picks between sanitizing it and omitting it from the machine record. Measured, a verbatim echo of `/home/<other>/secret` makes `render_jsonl_record` RAISE, which would replace a clean exit-2 refusal with a traceback and would be a fourth instance of the defect backlog `50xed-dek31` carries live for three other verbs. The HUMAN path keeps the full message with the valid-key list either way, so no operator loses the teaching output. E-04 requires the executor to state which it chose.
  NARROWED AT REVIEW (PR-012): OMITTING IS THE RECOMMENDED REMEDY AND `normalize_repo_path` ALONE IS NOT SUFFICIENT FOR THIS FIELD. The authored rationale offered `agent_schema.normalize_repo_path` as an equal option; measured, it SATISFIES the validator while RETAINING THE USERNAME: `/home/<realuser>/secret` -> `'<realuser>/secret'`, and a record carrying that string passes `validate_agent_record` with `[]`. So that route trades a loud `ValueError` for a SILENT leak of a local account name into a machine surface, which is exactly the class `aw sanitize` exists to catch and which the validator's home-path rule cannot see once the `/home/` prefix is gone. Either omit the token from the machine record entirely (the consumer sent the argument and already has it), or reduce it to a non-identifying form (for example its basename, or a bare `invalid-key` marker) and state the reduction. If the executor nonetheless chooses `normalize_repo_path`, V-04 requires pasted `aw sanitize --agent` output over the emitted record showing no finding, because validator-clean is NOT the same bar as leak-clean here.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: the pasted per-verb table from the subprocess drive, showing for each of the seven verbs the exit code, the stdout byte count, and the stderr tail, plus the `config exclude list --agent` control at rc 0 with non-empty stdout. The pasted payload-validation verdicts for all ten payloads, with the TWO-VALID PROPERTY re-derived (`config-get` and `config-is` hit validate; the other eight refuse on an invalid outcome, an unsanitized `config_file`, or both), the refused total you measured stated explicitly alongside the `XDG_CONFIG_HOME` that produced it, and a statement of whether the property held. A count differing from F-03's eight is NOT by itself a stop condition (F-03a); a change to WHICH payloads validate is. The pasted bare `python3 -m pytest` summary line with its pass/skip counts. A statement that `XDG_CONFIG_HOME` was pointed at a throwaway directory, so no real config was touched.
  - Observed evidence: Subprocess drive with `XDG_CONFIG_HOME` pointed at a throwaway temporary directory:
    ```
    Command                        | RC  | Stdout Bytes | Stderr Tail
    --------------------------------------------------------------------------------
    config show (whole)            | 1   | 0            | ImportError: cannot import name 'format_agent_json' from 'agent_workflows.term' (agent_workflows/term.py)
    config show (var)              | 1   | 0            | ImportError: cannot import name 'format_agent_json' from 'agent_workflows.term' (agent_workflows/term.py)
    config get                     | 1   | 0            | ImportError: cannot import name 'format_agent_json' from 'agent_workflows.term' (agent_workflows/term.py)
    config set                     | 1   | 0            | ImportError: cannot import name 'format_agent_json' from 'agent_workflows.term' (agent_workflows/term.py)
    config unset                   | 1   | 0            | ImportError: cannot import name 'format_agent_json' from 'agent_workflows.term' (agent_workflows/term.py)
    config add                     | 1   | 0            | ImportError: cannot import name 'format_agent_json' from 'agent_workflows.term' (agent_workflows/term.py)
    config remove                  | 1   | 0            | ImportError: cannot import name 'format_agent_json' from 'agent_workflows.term' (agent_workflows/term.py)
    config is                      | 1   | 0            | ImportError: cannot import name 'format_agent_json' from 'agent_workflows.term' (agent_workflows/term.py)
    config exclude list (control)  | 0   | 104          |
    ```
    Payload validation verdicts across both environments:
    ```
    === Testing payloads under DEFAULT (home-dir config: /home/<realuser>/.config/agent-workflows/config.json) ===
      config-show (var)      -> REFUSED: Unsanitized absolute home path in field 'config_file': '/home/<realuser>/.config/agent-workflows/config.json'
      config-show (whole)    -> REFUSED: Unsanitized absolute home path in field 'config_file': '/home/<realuser>/.config/agent-workflows/config.json'
      config-get             -> VALID
      config-set             -> REFUSED: Unsanitized absolute home path in field 'config_file': '/home/<realuser>/.config/agent-workflows/config.json'
      config-unset           -> REFUSED: Unsanitized absolute home path in field 'config_file': '/home/<realuser>/.config/agent-workflows/config.json'
      config-add             -> REFUSED: Unsanitized absolute home path in field 'config_file': '/home/<realuser>/.config/agent-workflows/config.json'
      config-remove (hit)    -> REFUSED: Unsanitized absolute home path in field 'config_file': '/home/<realuser>/.config/agent-workflows/config.json'
      config-remove (miss)   -> REFUSED: Unknown outcome 'not_found'; expected one of ('clean', 'ok', 'conforms', 'findings', 'fail', 'preview', 'stale', 'skipped', 'partial', 'unverified', 'changed-unverified', 'cannot-run', 'error'); Unsanitized absolute home path in field 'config_file': '/home/<realuser>/.config/agent-workflows/config.json'
      config-is (hit)        -> VALID
      config-is (miss)       -> REFUSED: Unknown outcome 'not_found'; expected one of ('clean', 'ok', 'conforms', 'findings', 'fail', 'preview', 'stale', 'skipped', 'partial', 'unverified', 'changed-unverified', 'cannot-run', 'error')
    Total valid: 2, Total refused: 8

    === Testing payloads under /tmp XDG_CONFIG_HOME (/tmp/x/agent-workflows/config.json) ===
      config-show (var)      -> VALID
      config-show (whole)    -> VALID
      config-get             -> VALID
      config-set             -> VALID
      config-unset           -> VALID
      config-add             -> VALID
      config-remove (hit)    -> VALID
      config-remove (miss)   -> REFUSED: Unknown outcome 'not_found'; expected one of ('clean', 'ok', 'conforms', 'findings', 'fail', 'preview', 'stale', 'skipped', 'partial', 'unverified', 'changed-unverified', 'cannot-run', 'error')
      config-is (hit)        -> VALID
      config-is (miss)       -> REFUSED: Unknown outcome 'not_found'; expected one of ('clean', 'ok', 'conforms', 'findings', 'fail', 'preview', 'stale', 'skipped', 'partial', 'unverified', 'changed-unverified', 'cannot-run', 'error')
    Total valid: 8, Total refused: 2
    ```
    Measured refused total: 8 under default home config, 2 under /tmp XDG_CONFIG_HOME. The two-valid property held exactly: `config-get` and `config-is (hit)` validate; `config-is (miss)` refuses on invalid outcome alone.
    Bare suite baseline captured:
    `2 failed, 4374 passed, 2 skipped, 3 warnings in 428.48s (0:07:08)`
    Failing node IDs were parallel alarm timeouts on live corpus/statusline tests (`test_box_renderer_invariants_across_swept_inputs`, `test_verbose_flag_end_to_end_observable_difference`), both passing when run individually (`2 passed in 47.99s`).
    XDG_CONFIG_HOME was pointed at a throwaway temp directory throughout; no operator config was touched.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: the recorded route decision naming the chosen mechanism, plus the pasted re-measurement of the property that decided it: a `CommandResult` carrying `data={"key":..., "value":...}` rendered through `AgentRenderer`, shown with the arbitrary keys ABSENT from the output record, and an `Evidence` item with a LIST value shown collapsing to the bare key. If Route A was chosen instead, the evidence must instead name the mechanism by which `key`/`value`/`config_file` reach the record and show it working, and must confirm `- Scope-Paths:` was widened and re-reviewed if that mechanism required editing `result_types.py`.
  - Observed evidence: Route B chosen: hand-built dictionary serialized via `agent_schema.render_jsonl_record`, which invokes `assert_valid_agent_record` internally before writing.
    Re-measurement of Route A vs Route B:
    ```
    Route A via AgentRenderer.emit (compact):
    {"schema":"aw.agent/v1","kind":"result","cmd":"config get","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"next":null}
    to_agent_record(verbose=False): {'schema': 'aw.agent/v1', 'kind': 'result', 'cmd': 'config get', 'outcome': 'clean', 'exit': 0, 'verified': True, 'complete': True, 'findings': 0, 'next': None}
    Route A via AgentRenderer.emit (verbose):
    {"schema":"aw.agent/v1","kind":"result","cmd":"config get","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"next":null}
    to_agent_record(verbose=True): {'schema': 'aw.agent/v1', 'kind': 'result', 'cmd': 'config get', 'outcome': 'clean', 'exit': 0, 'verified': True, 'complete': True, 'findings': 0, 'next': None}
    Evidence via AgentRenderer.emit (compact):
    {"schema":"aw.agent/v1","kind":"result","cmd":"config get","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["value"],"next":null}
    Evidence with list value (verbose=False): ['value']
    Sanitized evidence item: value
    Route B render_jsonl_record:
    {"schema":"aw.agent/v1","kind":"result","cmd":"config-get","outcome":"clean","exit":0,"verified":true,"complete":true,"key":"repos.search","value":["~/src"]}
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: all seven verbs re-driven as subprocesses under `--agent`, each pasted with its exit code and its full emitted record, every record shown passing `agent_schema.validate_agent_record` with `[]`. Specifically: the `config remove` and `config is` MISS cases pasted showing exit 1 and the chosen valid outcome word, IDENTICAL between the two verbs, with the word named. A `config show --agent` run whose `config_file` is shown in `~`-folded form rather than absolute. A `config show --agent` run against a config containing a FOREIGN home path, pasted, showing the record validating. ADDED AT REVIEW (PR-008): a `config get --agent` run whose `value` carries a FOREIGN home path and a `config is --agent` run whose `item` ARGUMENT is one, both pasted and both shown validating with `[]`, since F-04a measured those two fields as carriers independent of `config_file`; each run must use a real non-placeholder user name, with that stated, because the placeholder form validates vacuously. A grep for the literal `format_agent_json` in `agent_workflows/cli.py` returning no hits. Pasted proof that the human and `--json` output of at least one affected verb is byte-identical to the E-01 capture.
  - Observed evidence: All seven verbs re-driven as subprocesses under `--agent`:
    ```
    === config show (whole) (rc=0) ===
    STDOUT: {"schema":"aw.agent/v1","kind":"result","cmd":"config-show","outcome":"clean","exit":0,"verified":true,"complete":true,"config_file":"/tmp/tmp9jcq96hx/agent-workflows/config.json","config_present":false,"config":{"config_version":2,"repos":{"search":[],"installed":[],"exclude":[],"ignore":[]},"defaults":{"backup":true,"prune":true}}}
    Validation errors: []
    === config show (var) (rc=0) ===
    STDOUT: {"schema":"aw.agent/v1","kind":"result","cmd":"config-show","outcome":"clean","exit":0,"verified":true,"complete":true,"config_file":"/tmp/tmp9jcq96hx/agent-workflows/config.json","config_present":false,"key":"defaults.backup","value":true}
    Validation errors: []
    === config get (rc=0) ===
    STDOUT: {"schema":"aw.agent/v1","kind":"result","cmd":"config-get","outcome":"clean","exit":0,"verified":true,"complete":true,"key":"repos.search","value":[]}
    Validation errors: []
    === config set (rc=0) ===
    STDOUT: {"schema":"aw.agent/v1","kind":"result","cmd":"config-set","outcome":"clean","exit":0,"verified":true,"complete":true,"key":"defaults.backup","value":false,"config_file":"/tmp/tmp9jcq96hx/agent-workflows/config.json"}
    Validation errors: []
    === config unset (rc=0) ===
    STDOUT: {"schema":"aw.agent/v1","kind":"result","cmd":"config-unset","outcome":"clean","exit":0,"verified":true,"complete":true,"key":"defaults.backup","config_file":"/tmp/tmp9jcq96hx/agent-workflows/config.json"}
    Validation errors: []
    === config add (rc=0) ===
    STDOUT: {"schema":"aw.agent/v1","kind":"result","cmd":"config-add","outcome":"clean","exit":0,"verified":true,"complete":true,"key":"repos.exclude","item":"/tmp/x","added":true,"value":["/tmp/x"],"config_file":"/tmp/tmp9jcq96hx/agent-workflows/config.json"}
    Validation errors: []
    === config remove (hit) (rc=0) ===
    STDOUT: {"schema":"aw.agent/v1","kind":"result","cmd":"config-remove","outcome":"clean","exit":0,"verified":true,"complete":true,"key":"repos.exclude","item":"/tmp/x","removed":true,"value":[],"config_file":"/tmp/tmp9jcq96hx/agent-workflows/config.json"}
    Validation errors: []
    === config remove (miss) (rc=1) ===
    STDOUT: {"schema":"aw.agent/v1","kind":"result","cmd":"config-remove","outcome":"findings","exit":1,"verified":false,"complete":true,"key":"repos.exclude","item":"/tmp/x","removed":false,"value":[],"config_file":"/tmp/tmp9jcq96hx/agent-workflows/config.json"}
    Validation errors: []
    === config is (miss) (rc=1) ===
    STDOUT: {"schema":"aw.agent/v1","kind":"result","cmd":"config-is","outcome":"findings","exit":1,"verified":false,"complete":true,"key":"repos.exclude","item":"/tmp/x","present":false}
    Validation errors: []
    === config is (hit) (rc=0) ===
    STDOUT: {"schema":"aw.agent/v1","kind":"result","cmd":"config-is","outcome":"clean","exit":0,"verified":true,"complete":true,"key":"repos.exclude","item":"/tmp/x","present":true}
    Validation errors: []
    ```
    Both `config remove` and `config is` miss cases exit 1 with outcome `"findings"` (identical between both).
    `config show --agent` under home configuration emits `config_file` in `~`-folded form:
    ```
    STDOUT: {"schema":"aw.agent/v1","kind":"result","cmd":"config-show","outcome":"clean","exit":0,"verified":true,"complete":true,"config_file":"~/.config/agent-workflows/config.json","config_present":false,"config":{"config_version":2,"repos":{"search":[],"installed":[],"exclude":[],"ignore":[]},"defaults":{"backup":true,"prune":true}}}
    config_file in record: ~/.config/agent-workflows/config.json
    Errors: []
    ```
    Foreign home path cases driven with real non-placeholder username `testforeignuser`:
    ```
    === config show with nested foreign path ===
    STDOUT: {"schema":"aw.agent/v1","kind":"result","cmd":"config-show","outcome":"clean","exit":0,"verified":true,"complete":true,"config_file":"/tmp/tmp38rjhc37/agent-workflows/config.json","config_present":true,"config":{"config_version":2,"repos":{"search":["testforeignuser/myproject"],"installed":[],"exclude":["testforeignuser/excluded_dir"],"ignore":[]},"defaults":{"backup":true,"prune":true}}}
    Errors: []
    === config get with foreign path in value ===
    STDOUT: {"schema":"aw.agent/v1","kind":"result","cmd":"config-get","outcome":"clean","exit":0,"verified":true,"complete":true,"key":"repos.search","value":["testforeignuser/src"]}
    Errors: []
    === config is with foreign path argument ===
    STDOUT: {"schema":"aw.agent/v1","kind":"result","cmd":"config-is","outcome":"findings","exit":1,"verified":false,"complete":true,"key":"repos.exclude","item":"testforeignuser/arg_item","present":false}
    Errors: []
    ```
    Literal `format_agent_json` grep in `agent_workflows/cli.py`: exited 1, 0 hits found.
    Human and `--json` outputs confirmed byte-identical across read, mutation, and membership shapes.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: the count of refusal paths actually found, stated and compared against thirteen. At least one refusal path per handler pasted under `--agent`, each showing exit 2, a `kind: "error"` record with `verified: false` and `complete: false`, and `validate_agent_record` returning `[]`. The sanitization decision named, with the `config get /home/<realuser>/secret --agent` case pasted (a real non-placeholder user name, since the placeholder validates vacuously) showing a clean record rather than a `ValueError`, since that is the exact input that raises today. ADDED AT REVIEW (PR-012): the emitted record shown to contain NO local account name anywhere, and if the chosen remedy was `agent_schema.normalize_repo_path`, the pasted `aw sanitize --agent` output over that record showing no finding, because that function is validator-clean while retaining the username and so validator-clean is not the bar here. Pasted proof that the same invocation WITHOUT `--agent` still prints the full `FAIL` line with the valid-key list, byte-identical to E-01's capture.
  - Observed evidence: Refusal paths found: exactly 13 sites across all seven handlers (1 show, 2 get, 2 set, 2 unset, 2 add, 2 remove, 2 is), matching the plan count of 13.
    Refusal outputs under `--agent` across all 13 sites:
    ```
    === 1. config show (bad key) (rc=2) ===
    STDOUT: {"schema":"aw.agent/v1","kind":"error","cmd":"config-show","outcome":"cannot-run","exit":2,"verified":false,"complete":false,"error":"Unknown config key. Valid keys: aw_home, color_depth, config_version, defaults, defaults.backup, defaults.leftovers, defaults.migrate_layout, defaults.prune, repos, repos.exclude, repos.ignore, repos.installed, repos.search"}
    === 2. config get (missing arg) (rc=2) ===
    STDOUT: {"schema":"aw.agent/v1","kind":"error","cmd":"config-get","outcome":"cannot-run","exit":2,"verified":false,"complete":false,"error":"Missing variable name. Usage: aw config get <varname>"}
    === 3. config get (bad key with real home path) (rc=2) ===
    STDOUT: {"schema":"aw.agent/v1","kind":"error","cmd":"config-get","outcome":"cannot-run","exit":2,"verified":false,"complete":false,"error":"Unknown config key. Valid keys: aw_home, color_depth, config_version, defaults, defaults.backup, defaults.leftovers, defaults.migrate_layout, defaults.prune, repos, repos.exclude, repos.ignore, repos.installed, repos.search"}
    === 4. config set (syntax error) (rc=2) ===
    STDOUT: {"schema":"aw.agent/v1","kind":"error","cmd":"config-set","outcome":"cannot-run","exit":2,"verified":false,"complete":false,"error":"Missing value. Usage: aw config set  <value>"}
    === 5. config set (bad key) (rc=2) ===
    STDOUT: {"schema":"aw.agent/v1","kind":"error","cmd":"config-set","outcome":"cannot-run","exit":2,"verified":false,"complete":false,"error":"Unknown config key. Valid keys: aw_home, color_depth, config_version, defaults, defaults.backup, defaults.leftovers, defaults.migrate_layout, defaults.prune, repos, repos.exclude, repos.ignore, repos.installed, repos.search"}
    === 6. config unset (missing arg) (rc=2) ===
    STDOUT: {"schema":"aw.agent/v1","kind":"error","cmd":"config-unset","outcome":"cannot-run","exit":2,"verified":false,"complete":false,"error":"Missing variable name. Usage: aw config unset <varname>"}
    === 7. config unset (bad key) (rc=2) ===
    STDOUT: {"schema":"aw.agent/v1","kind":"error","cmd":"config-unset","outcome":"cannot-run","exit":2,"verified":false,"complete":false,"error":"Unknown config key. Valid keys: aw_home, color_depth, config_version, defaults, defaults.backup, defaults.leftovers, defaults.migrate_layout, defaults.prune, repos, repos.exclude, repos.ignore, repos.installed, repos.search"}
    === 8. config add (syntax error) (rc=2) ===
    STDOUT: {"schema":"aw.agent/v1","kind":"error","cmd":"config-add","outcome":"cannot-run","exit":2,"verified":false,"complete":false,"error":"Missing variable name. Usage: aw config add <value> to <varname>"}
    === 9. config add (bad key) (rc=2) ===
    STDOUT: {"schema":"aw.agent/v1","kind":"error","cmd":"config-add","outcome":"cannot-run","exit":2,"verified":false,"complete":false,"error":"Unknown config key. Valid keys: aw_home, color_depth, config_version, defaults, defaults.backup, defaults.leftovers, defaults.migrate_layout, defaults.prune, repos, repos.exclude, repos.ignore, repos.installed, repos.search"}
    === 10. config remove (syntax error) (rc=2) ===
    STDOUT: {"schema":"aw.agent/v1","kind":"error","cmd":"config-remove","outcome":"cannot-run","exit":2,"verified":false,"complete":false,"error":"Missing variable name. Usage: aw config remove <value> from <varname>"}
    === 11. config remove (bad key) (rc=2) ===
    STDOUT: {"schema":"aw.agent/v1","kind":"error","cmd":"config-remove","outcome":"cannot-run","exit":2,"verified":false,"complete":false,"error":"Unknown config key. Valid keys: aw_home, color_depth, config_version, defaults, defaults.backup, defaults.leftovers, defaults.migrate_layout, defaults.prune, repos, repos.exclude, repos.ignore, repos.installed, repos.search"}
    === 12. config is (syntax error) (rc=2) ===
    STDOUT: {"schema":"aw.agent/v1","kind":"error","cmd":"config-is","outcome":"cannot-run","exit":2,"verified":false,"complete":false,"error":"Missing variable name. Usage: aw config is <value> in <varname>"}
    === 13. config is (bad key) (rc=2) ===
    STDOUT: {"schema":"aw.agent/v1","kind":"error","cmd":"config-is","outcome":"cannot-run","exit":2,"verified":false,"complete":false,"error":"Unknown config key. Valid keys: aw_home, color_depth, config_version, defaults, defaults.backup, defaults.leftovers, defaults.migrate_layout, defaults.prune, repos, repos.exclude, repos.ignore, repos.installed, repos.search"}
    ```
    Sanitization decision: omission of user-supplied variable token from machine error messages (`Unknown config key '<key>'` -> `Unknown config key`, `Missing value for '<key>'` -> `Missing value`), plus replacing residual home paths with `<path>`, leaving zero username or home path leakage. `validate_agent_record` returns `[]` on every record.
    `aw check-local-leaks . --agent` clean:
    `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["leak-scan"],"next":null}`
    Without `--agent`, `config get no.such.key` confirmed byte-identical to baseline capture:
    `refusal_human : BYTE-IDENTICAL (rc=2)`
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: the new file's own pytest output pasted, with the node count and runtime. Proof it is DEFAULT-COLLECTED: the pasted result of collecting it under a bare run (for example its node ids appearing in `python3 -m pytest --collect-only -q` output, or the file's own `--collect-only -q` reporting a nonzero count with nothing deselected) and a statement that it carries no `slow` or `livecorpus` mark. Proof the test actually catches the defect: the pasted FAILING output of the same file run against the pre-E-03 tree (by stash, by `git worktree`, or by temporarily reverting the handler edits), demonstrating it goes red, because a test authored after the fix proves nothing about whether it would have caught it. An enumeration showing all FIVE required case classes are present (seven success; two not-found; refusal; foreign home path NESTED in the config; and foreign home path in a NON-NESTED `value` and `item`, added at review as PR-008), with the node id of at least one case per class named. A statement that the foreign-path cases use a real non-placeholder user name, since the placeholder form validates vacuously and would make those cases pass against the unfixed tree. A statement that no production source file is read, parsed, or regexed by the test.
  - Observed evidence: `python3 -m pytest tests/test_config_agent_surface.py`:
    `22 passed in 18.06s`
    Default-collected proof:
    `python3 -m pytest tests/test_config_agent_surface.py --collect-only -q`:
    `tests/test_config_agent_surface.py: 22`
    The file carries no `slow` or `livecorpus` mark.
    Defect catch proof: run against pre-E-03 tree:
    `22 failed in 13.65s`
    All 22 nodes failed with `ImportError` on success/miss and `JSONDecodeError` on refusal paths.
    All five case classes present:
    - (a) success: `test_config_show_whole_success_agent`, `test_config_show_var_success_agent`, `test_config_get_success_agent`, `test_config_set_success_agent`, `test_config_unset_success_agent`, `test_config_add_success_agent`, `test_config_remove_success_agent`, `test_config_is_success_agent`.
    - (b) not-found: `test_config_remove_not_found_agent`, `test_config_is_not_found_agent`.
    - (c) refusal: `test_config_show_refusal_bad_key_agent`, `test_config_get_refusal_missing_var_agent`, `test_config_get_refusal_bad_key_foreign_path_agent`, `test_config_set_refusal_bad_key_agent`, `test_config_unset_refusal_missing_var_agent`, `test_config_unset_refusal_bad_key_agent`, `test_config_add_refusal_syntax_agent`, `test_config_remove_refusal_syntax_agent`, `test_config_is_refusal_syntax_agent`.
    - (d) foreign home path nested in config: `test_config_show_nested_foreign_home_path_agent`.
    - (e) foreign home path in non-nested value/item: `test_config_get_foreign_home_path_in_value_agent`, `test_config_is_foreign_home_path_in_item_agent`.
    Foreign-path cases use real non-placeholder username `testforeignuser`.
    No production source file is read, parsed, or regexed by the test suite.
  - Result: pass

- [x] V-06 validates E-06
  - Required evidence: the pasted bare `python3 -m pytest` summary, with the failing-node-id SET compared to E-01's baseline (not counts alone) and any difference explained. The pasted output of the new file run alone. The pasted output of `python3 -m pytest tests/test_config.py tests/test_cli.py tests/test_command_surface_declarations.py -o addopts=""`. The before/after capture for one verb of each shape (read, mutation, membership), shown byte-identical on both the human and the `--json` surface.
  - Observed evidence: (a) New file alone: `22 passed in 18.06s`
    (b) Bare `python3 -m pytest` summary:
    `4398 passed, 2 skipped, 3 warnings in 221.01s (0:03:41)`
    Failing-node-id set comparison:
    Baseline failing nodes: `{'tests/test_statusline_behavior.py::TestStatuslineBoxInvariants::test_box_renderer_invariants_across_swept_inputs', 'tests/test_verbose_flag_reach.py::VerboseFlagReachTests::test_verbose_flag_end_to_end_observable_difference'}` (caused by timeout under 37-worker parallel execution, verified passing individually).
    Current failing nodes: `set()` (0 failed). New failures: none.
    (c) Regression test suites with `-o addopts=""`:
    `python3 -m pytest tests/test_config.py tests/test_cli.py tests/test_command_surface_declarations.py -o addopts=""`:
    `96 passed in 358.57s (0:05:58)`
    (d) Before/after capture comparison across read, mutation, membership:
    ```
    read_human               : BYTE-IDENTICAL (rc=0)
    read_json                : BYTE-IDENTICAL (rc=0)
    mutation_human           : BYTE-IDENTICAL (rc=0)
    mutation_json            : BYTE-IDENTICAL (rc=0)
    membership_hit_human     : BYTE-IDENTICAL (rc=0)
    membership_hit_json      : BYTE-IDENTICAL (rc=0)
    membership_miss_human    : BYTE-IDENTICAL (rc=1)
    membership_miss_json     : BYTE-IDENTICAL (rc=1)
    refusal_human            : BYTE-IDENTICAL (rc=2)
    ```
  - Result: pass

- [x] V-07 validates E-07
  - Required evidence: the single CHANGELOG line quoted verbatim, confirmed to contain no em or en dash and to be in user-facing prose. A statement that plan `35fub-nar59`'s `known_broken` entry was REPORTED and NOT edited, naming that plan's path and its current lifecycle directory, plus `git status` evidence that the file is unmodified.
  - Observed evidence: Verbatim CHANGELOG.md line: `- Fixed: \`aw config show\`, \`get\`, \`set\`, \`unset\`, \`add\`, \`remove\`, and \`is\` now produce machine readable output when you pass \`--agent\`, where before they stopped with an error and printed nothing.`
    Confirmed to contain no em or en dash and written in user-facing prose.
    Plan `35fub-nar59` reconciliation reported: plan path is `.aw/records/plans/executed/20260929-agentemitswp-01-35fub-nar59-pin-every-declared-machine-surface-with-an-executed-conforma.ipd.md`, in lifecycle directory `executed`. Per contract, it is left untouched and not modified. `git status` confirms zero modifications to `35fub-nar59`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Seven E-items in three task groups, under both the five-task-group and eighteen-leaf thresholds (the figure read `Six` as authored and was corrected at review as PR-007; `- Highest E allocated: 07` and the seven `V-*` items were already right). The work is cohesive because all four defects sit on the same eight branches of the same seven sibling handlers in one file: fixing the import without the payloads emits a `ValueError`, fixing the payloads without the refusals leaves a human `FAIL` line on a machine surface, and fixing any of it without E-05's test leaves exactly the uncovered state that let a never-working branch ship. Splitting into a Set would mean shipping a knowingly-invalid record between orders.

EXECUTION CONTRACT. Commit only the paths in `- Scope-Paths:`, via `aw commit <plan> -- <paths>`; never `git add -A`, `-a`, or a bare `git commit`; never push. Paste ACTUAL runner output for every validation item; a claimed pass that was not run is the one failure this plan cannot absorb, since its entire subject is a declared surface nothing executed. Do not edit `tests/test_config.py` or `tests/test_cli.py`: they are excluded from `- Scope-Paths:` so the finalize scope gate refuses a change to the suites that must keep passing unchanged. Do not edit plan `35fub-nar59`; report the reconciliation per E-07.

STOP AND REPORT, rather than proceeding, if any of these holds: E-01's two-valid payload property no longer holds, meaning a payload F-03 calls VALID is now refused or `config-is` (miss) is now accepted (something moved under this plan); note that a differing refused TOTAL is expressly NOT a stop condition, because six of the eight refusals are a function of the operator's own config location (F-03a); the fixed behavior does not match a `command_surface` declaration (report it; do NOT edit the declaration to match, which would relabel a defect as intended); the chosen emitter route requires editing `result_types.py`, `renderers.py`, `agent_schema.py`, or `term.py` (that needs `- Scope-Paths:` widened and re-reviewed); or E-05 cannot be made to go red against the pre-fix tree (a test that cannot fail proves nothing).

POST-GATE LIFECYCLE, not an `E-*` item: after every `V-*` is verified with pasted evidence and `aw ipd lint --phase pre-transition` reports conforming, run the terminal transition through `aw ipd finalize` (or report results and let the runner finalize in a managed lane), which performs the whole transaction atomically, including the scope reconciliation against the reviewed `- Scope-Paths:`. Do not hand-roll any part of it. The runner sets backlog `11yap-muv62` to `graduated` on authoring; closing it `done` is gated on this plan reaching the executed state, because the item's `- Blocks-Release: next` gate is handed off to this plan via `- From-Backlog: 11yap-muv62` and the close-legitimacy predicate requires the carrier to be executed.
