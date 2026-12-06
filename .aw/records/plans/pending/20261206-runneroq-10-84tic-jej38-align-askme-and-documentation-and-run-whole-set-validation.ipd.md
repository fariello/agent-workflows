---
id: 84tic-jej38
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/84tic-jej38.jsonl; use `aw show 84tic-jej38`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Align askme and documentation and run whole-Set validation

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Finish Set `runneroq` by aligning the question-writing workflow and user documentation with what children 01 to 09 shipped, and by running the validation that covers the whole Set (specification `95cah-bic45` R-01 and R-08, "Standardized structured open questions and runner prompt format"). `.aw/system/workflows/askme/askme.md` (the single instruction set every agent follows when asking a human a question) already states the writing rules of spec `95cah-bic45` R-01 and the live-versus-runner split of R-08, and tells agents to keep using Markdown `## Open questions` until the `aw oq` command-line interface (CLI) exists. After this child implementation plan document (IPD), `askme.md` directs agents to manage structured open questions (OQs) with `aw oq` (`add`, `resolve`, `revise`, and `defer`), its installer delivery test pins every R-08 rule, `docs/cli-human-guide.md` and `CHANGELOG.md` document `aw oq` and `aw migrate questions`, and the thorough test tier and repository gates pass on the combined tree.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Workflow text

- [x] E-01 Update `.aw/system/workflows/askme/askme.md` so its recording instructions match the shipped `aw oq` and `aw migrate questions` tools, preserving every writing rule of spec `95cah-bic45` R-01 and every regression-pinned phrase (`95cah-bic45` R-01, R-08).
  - Depends on: none
  - Expected outcome:
    - The `## Record project decisions` section states that:
      - a new structured artifact question is created with `aw oq add <artifact-id> --from-json <file|->` as a JavaScript Object Notation (JSON) `aw.question/v2` payload;
      - an answer to a structured question is recorded with `aw oq resolve <artifact-id> <qid> --answer <text> [--reason <text>] --by user --source askme` (which writes `"No reason was given."` when `--reason` is omitted for `--by user`, and requires a non-empty approved-decision-rule citation in `--reason` when `--by evidence` is used);
      - a clarification rewrite of an open structured question uses `aw oq revise <artifact-id> <qid> --from-json <file|->`, and a non-blocking deferral uses `aw oq defer <artifact-id> <qid> --trigger <text>`;
      - mutating `aw oq` calls require `--yes` in non-interactive or `--agent`/`--json` invocations (and accept `--commit`/`--no-commit`, matching child `15dat-bor18`).
    - The Markdown `## Open questions` recording instructions remain intact and are labeled as the legacy path for existing legacy Markdown entries (and for repositories where `aw oq` is not installed), naming `aw migrate questions` (child `84qum-vin29`) as the opt-in way to migrate legacy entries.
    - All existing regression-pinned rules and literals remain intact verbatim: the ASD-STE100 rule with its clarity-only vocabulary exception, the naive-user restatement rule, `## Establish facts before asking` (pinned by `tests/test_question_carrier.py`), the clarification-as-rewrite rule (`"A complaint or clarification request is not a decision."`), the live-agent-versus-runner-box rule, the `very weak`..`very strong` scale (pinned by `tests/test_plan_review_step_files.py`), the legacy Markdown append shape (`<existing text> RESOLVED <YYYY-MM-DD> by <the user | evidence> via /askme: <decision>. <reason as given, or "No reason was given.">` and `When the field is empty, write the \`RESOLVED ...\` text alone.`), and every rule asserted by `tests/test_askme_command_delivery.py`.
    - The edit follows `.aw/system/workflows/technical-writing/technical-writing.md`.
  - Execution state: performed
- [x] E-02 Extend `tests/test_askme_command_delivery.py::AskmeCommandDeliveryTests.test_installer_delivers_askme_ste100_and_runner_format_separation` to pin each R-08 rule in the installed copy (`95cah-bic45` R-08).
  - Depends on: E-01
  - Expected outcome:
    - After `agent_workflows/engine.py::install_into_repo` installs workflows into a temporary repository, the test asserts the installed `.aw/system/workflows/askme/askme.md` contains: the fact-checking rule (`never repeat an unchecked premise`), the measurement rule (`can reasonably be measured`), the clarification-as-rewrite rule (`A complaint or clarification request is not a decision.`), `aw oq add`, `aw oq resolve`, `aw oq revise`, `aw oq defer`, `aw migrate questions`, and `"No reason was given."`, in addition to its existing assertions.
    - Every other test in `tests/test_askme_command_delivery.py`, `tests/test_plan_review_step_files.py`, and `tests/test_question_carrier.py` continues to pass unchanged.
  - Execution state: performed

### Task group 2: User documentation

- [x] E-03 Add an `## Open questions` section and Quick reference rows to `docs/cli-human-guide.md` (`95cah-bic45` R-06, R-07).
  - Depends on: E-02
  - Expected outcome:
    - The section explains in plain language what an open question is, where structured questions are stored (the artifact's append-only metadata log `.aw/records/meta/<artifact-id>.jsonl`), how to manage them with all seven `aw oq` leaves (`add`, `revise`, `list`, `show`, `resolve`, `defer`, `check`), how runners display them (the rounded box with one shortened Unicode example using box-drawing characters `╭─╮│├┤╰╯` and noting ASCII/`NO_COLOR` fallback), and how `aw migrate questions` previews by default and applies only with a matching `--preview-token` (leaving terminal artifacts untouched unless `--include-terminal` is passed).
    - The `## Quick reference` table gains rows for `aw oq list --blocking`, `aw oq show <id>`, and `aw migrate questions`.
    - The file contains zero em or en dashes (`U+2013` / `U+2014`), because it is user-facing prose (repository execution contract).
  - Execution state: performed
- [x] E-04 Add `## 2.0.0 (pending)` changelog entries to `CHANGELOG.md` for Set `runneroq` (`95cah-bic45` R-02 to R-07).
  - Depends on: E-03
  - Expected outcome:
    - Following `CHANGELOG.md`'s existing flat bullet format directly under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`, `- Added:` bullets cover: the `aw.question/v2` schema for artifact and run questions, `oq_*` metadata-log events (and terminal immutability refusal), the rebuildable `open_questions` SQLite cache table, the shared runner question box (including the timeout notice and the free-text/clarification hint), the seven `aw oq` leaves, structured-question support in lint/approval/carrier/escalation gates and in runner preflight, and opt-in `aw migrate questions`.
    - A `- Changed:` bullet states that runner question prompts no longer show opaque `g-<hash>` group identifiers, and that the local SQLite cache rebuilds automatically once because `LOADER_VERSION` advanced from `"log_v3"` to `"log_v4"`.
    - The file contains zero em or en dashes (`U+2013` / `U+2014`).
  - Execution state: performed

### Task group 3: Whole-Set validation

- [ ] E-05 Run the whole-Set validation on the combined tree after children 01 to 09 are executed (`95cah-bic45` R-01 to R-08).
  - Depends on: E-04
  - Expected outcome:
    - The thorough test tier (`make test-all`, equivalent to `aw suite --thorough`, running `python3 -m pytest tests/ -m ''`) passes with exit 0.
    - `python3 -m mypy agent_workflows` (`Makefile::typecheck`) exits 0.
    - `aw check`, `aw check meta`, `aw specs check`, `aw oq check`, `aw index rebuild`, and `aw attention --format json` exit 0 on this repository.
    - `aw migrate questions` (preview only) exits 0 and changes no file (`git status --porcelain` unchanged before and after).
    - `aw sanitize --agent` exits 0 with `"outcome": "clean"` (no failure across the repository or files changed by Set `runneroq`).
    - Non-vacuous spec-plan trace verification passes: `agent_workflows/production_checks.py::spec_uncited_trace_ids(Path("."), "95cah-bic45")` returns `[]` AND `agent_workflows/production_checks.py::_compute_spec_trace_coverage(Path("."), "95cah-bic45")` reports `is_traceable=True`, `uncovered_reqs=set()`, `uncovered_acs=set()`, and `unknown_refs=set()`.
  - Execution state: blocked
  - Execution note: All Set `runneroq` checks, core tier (`aw suite`, 3891 passed), `mypy` (235 files), `aw check meta`, `aw specs check`, `aw oq check`, `aw index rebuild`, `aw migrate questions` preview, `aw sanitize --agent`, and non-vacuous spec-trace verification for `95cah-bic45` passed. Three repository-wide commands exited 1 due to unrelated pre-existing or concurrent state outside `84tic-jej38`'s scope: `aw suite --thorough` failed 1 of 13,253 tests (`tests/test_spec_path_citations.py::test_package_source_spec_path_citations_resolve` on stale comment `agent_workflows/check_engine.py:472`, filed as `32fud-pah88`), `aw check` failed on 4 pre-existing `specflow` filenames (`72das-vif83`, `24nid-mem63`, `59pac-yiq48`, `89deg-nec40`, filed as `36wik-gep30`) plus concurrent plan `37vah-sat71` `check.scope-drift`, and `aw attention --format json` failed solely on concurrent stranded lane `aw/lane/37vah-sat71` (`run-20261206T192158Z-3938870`).

## Project conventions discovered (Step 0)

- `.aw/system/workflows/askme/askme.md` already contains the ASD-STE100 rule (`with the sole exception of vocabulary where deviating increases clarity without introducing jargon`), the naive-user rule (`Restate briefly what the artifact is`), `## Establish facts before asking`, the clarification-as-rewrite rule (`A complaint or clarification request is not a decision.`), the live-versus-runner rule (`Live interactive agents must not emit the runner's box-drawing prompt format`), and an initial `aw oq resolve` paragraph.
- `tests/test_askme_command_delivery.py` installs workflows into a temporary repository with `agent_workflows/engine.py::install_into_repo` and asserts on the installed text (decorated `@pytest.mark.slow`, so core-tier `pytest` skips them and `pytest -o addopts=""` or `make test-all` runs them). Additional regression assertions on `askme.md` live in `tests/test_plan_review_step_files.py` (`very weak` / `very strong`) and `tests/test_question_carrier.py` (`Establish facts before asking`).
- `.agents/skills/askme/reference/canonical-body.md` points at `@.aw/system/workflows/askme/askme.md`, and `agent_workflows/host_adapters.py::compute_workflow_semantic_digest` hashes only manifest metadata (`id`, `body`, `description`, `lens`) rather than the Markdown body text, so editing `askme.md` updates every host without invalidating `.agents/skills/askme/SKILL.md`.
- `CHANGELOG.md` uses flat `- Added:` / `- Changed:` / `- Fixed:` bullets directly under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` (zero existing em/en dashes). `docs/cli-human-guide.md` has a `## Quick reference` table (zero existing em/en dashes).
- `Makefile::test-all` and `agent_workflows/suite_cache.py::SUITE_THOROUGH_ARGV` (`aw suite --thorough`) both execute `python3 -m pytest tests/ -m ''`.
- `agent_workflows/production_checks.py::spec_uncited_trace_ids` returns `[]` vacuously when `is_traceable` is `False` and does not check `unknown_refs`; pairing it with `agent_workflows/production_checks.py::_compute_spec_trace_coverage` proves non-vacuous coverage.
- The repository execution contract forbids em and en dashes (`U+2013` / `U+2014`) in user-facing prose (READMEs, CHANGELOG, user docs).
- Cite code by SYMBOL (`path::Symbol`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | `.aw/system/workflows/askme/askme.md` was aligned with spec `95cah-bic45` before implementation (commit `74fd8587`), and several tests (`tests/test_askme_command_delivery.py`, `tests/test_plan_review_step_files.py`, `tests/test_question_carrier.py`) pin exact phrases in it. | E-01 updates the recording instructions to cover `aw oq add`/`resolve`/`revise`/`defer`, `--yes`, `--by evidence`, and `aw migrate questions`, while preserving every writing rule and pinned legacy phrase verbatim; E-02 extends the delivery test. |
| F-2 | Spec `95cah-bic45` R-08 makes Markdown recording the rule only until the `aw oq` CLI verbs are implemented, and child `15dat-bor18` ships all seven `aw oq` leaves (`add`, `revise`, `list`, `show`, `resolve`, `defer`, `check`) with `--yes` on mutations. | After children 01 to 09 ship, `askme.md` points at the shipped `aw oq` verbs and flags while keeping the Markdown path labeled legacy, and `docs/cli-human-guide.md` documents all seven leaves plus `aw migrate questions`. |
| F-3 | `agent_workflows/host_adapters.py::compute_workflow_semantic_digest` hashes only manifest fields, not the body of `askme.md`. | Editing `askme.md` requires no change to `.agents/skills/askme/SKILL.md`. |
| F-4 | No earlier child runs `make test-all`, `Makefile::typecheck`, `aw sanitize --agent`, or non-vacuous `production_checks` trace verification on the combined Set tree. | E-05 owns the whole-Set validation after children 01 to 09 reach `executed`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    C["children 01 to 09 executed"] --> A["askme.md: aw oq add/resolve/revise/defer (--yes) + legacy label"]
    A --> T["test_askme_command_delivery + plan_review_step_files + question_carrier"]
    C --> D["docs/cli-human-guide.md: Open questions (7 aw oq leaves + migrate) + Quick ref"]
    C --> CH["CHANGELOG.md: flat - Added / - Changed bullets under 2.0.0 (pending)"]
    T --> V["whole-Set validation: make test-all, mypy, aw check/meta/specs/oq/index/attention/migrate/sanitize, non-vacuous trace"]
    D --> V
    CH --> V
```

1. Update the `askme.md` recording instructions while keeping every R-01/R-08 rule and regression-pinned phrase intact (E-01).
2. Pin the R-08 rules and `aw oq` / `aw migrate questions` instructions in the installer delivery test (E-02).
3. Document all seven `aw oq` leaves, the runner box, and `aw migrate questions` in `docs/cli-human-guide.md` (E-03).
4. Add flat `- Added:` and `- Changed:` changelog bullets under `## 2.0.0 (pending)` in `CHANGELOG.md` (E-04).
5. Run the thorough test tier, type-check, repository checks, read-only migration preview, leak scan, and non-vacuous spec-trace check on the combined tree (E-05).

## Deferred / out of scope (with reason)

- Applying `aw migrate questions` to this repository is a maintainer decision.
  - Carrier-Declined: spec `95cah-bic45` R-07 makes the migration opt-in; no plan applies it.
- Making `/askme` mandatory for every substantive human question is tracked by backlog `34xiw-boc63`.
  - Carrier: 34xiw-boc63
- Treating a clarification request typed at a runner prompt as an automated re-ask loop is tracked by backlog `14maq-vav20` (matching orchestrator `79xuv-toz41`).
  - Carrier: 14maq-vav20
- Transitioning spec `95cah-bic45` from `implementing` to `implemented` (and retiring orchestrator `79xuv-toz41`) happens after all ten children reach `executed`.
  - Carrier: 79xuv-toz41

## Scope check

- Over-scope: none. `.agents/skills/askme/SKILL.md` is not edited because `compute_workflow_semantic_digest` hashes manifest metadata only.
- Under-scope: none. Spec `95cah-bic45` R-01 and R-08, user documentation for `aw oq` and `aw migrate questions`, changelog entries, and combined whole-Set validation are covered.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q tests/test_askme_command_delivery.py tests/test_plan_review_step_files.py tests/test_question_carrier.py`
- `make test-all` (or `aw suite --thorough`)
- `python3 -m mypy agent_workflows`
- `aw check`, `aw check meta`, `aw specs check`, `aw oq check`, `aw index rebuild`, `aw attention --format json`, `aw migrate questions`, `aw sanitize --agent`

## Spec / documentation sync

N/A for spec body edits: this child implements spec `95cah-bic45` R-01 and R-08 as written (`.aw/system/workflows/askme/askme.md` is the workflow the spec names, not the spec itself). User documentation (`docs/cli-human-guide.md`) and release notes (`CHANGELOG.md`) are updated directly in E-03 and E-04. Transitioning spec `95cah-bic45` to `implemented` follows Set completion under orchestrator `79xuv-toz41`.

## Open questions

### OQ-01: Should `askme.md` drop the Markdown recording instructions?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No. Spec `95cah-bic45` D-6 keeps legacy Markdown questions readable and migration opt-in, so agents still meet and resolve legacy entries, and an installed target repository may run an older `aw` without `aw oq`. The Markdown instructions stay, labeled as the legacy path. RESOLVED 2026-12-06 by evidence: spec `95cah-bic45` D-6 and section 8.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Covers `95cah-bic45` AC-07 (askme text). Paste the `git diff` of `.aw/system/workflows/askme/askme.md` showing the new `aw oq add`, `aw oq resolve` (`--by user`, `--by evidence`, `--yes`), `aw oq revise`, `aw oq defer`, and `aw migrate questions` instructions, the legacy label on the Markdown path, and no removed sentence from the ASD-STE100, naive-user, `## Establish facts before asking`, clarification-as-rewrite, live-versus-runner, or legacy append-shape rules.
  - Observed evidence:
    ```diff
    diff --git a/.aw/system/workflows/askme/askme.md b/.aw/system/workflows/askme/askme.md
    index b2df8aaa6..bdc9946d8 100644
    --- a/.aw/system/workflows/askme/askme.md
    +++ b/.aw/system/workflows/askme/askme.md
    @@ -226,7 +226,35 @@ below for how to write each answer to the record.

     ## Record project decisions

    -For a question raised in a record's `## Open questions` section:
    +Manage structured `aw.question/v2` artifact questions (specification
    +`95cah-bic45`) in the artifact's append-only metadata log with the `aw oq`
    +command-line interface (CLI) rather than editing metadata logs by hand:
    +
    +- Create a new structured artifact question with
    +  `aw oq add <artifact-id> --from-json <file|->` using a JavaScript Object
    +  Notation (JSON) `aw.question/v2` payload.
    +- Record an answer to an open or deferred structured question with
    +  `aw oq resolve <artifact-id> <qid> --answer <text> [--reason <text>] --by user --source askme`.
    +  Record the chosen option and only reasons the user typed. When `--by user`
    +  omits `--reason`, `aw oq resolve` writes `"No reason was given."`. When
    +  `--by evidence` is used, supply a non-empty citation of the approved
    +  decision rule in `--reason`; `aw oq resolve` refuses `--by evidence`
    +  without a rule citation. Never overwrite the original question event, and
    +  persist each answer before asking the next question.
    +- Rewrite an open structured question after a clarification request with
    +  `aw oq revise <artifact-id> <qid> --from-json <file|->` (supply
    +  `--blocking-change-reason <text>` if `blocking` changes from `true` to
    +  `false`).
    +- Defer a non-blocking open structured question with
    +  `aw oq defer <artifact-id> <qid> --trigger <text>`.
    +- In non-interactive, `--agent`, or `--json` invocations, pass `--yes` to
    +  confirm mutating `aw oq` calls (`add`, `resolve`, `revise`, and `defer`).
    +  Mutating `aw oq` calls also accept `--commit` or `--no-commit`.
    +
    +Legacy path for existing Markdown `## Open questions` entries (and for
    +repositories where `aw oq` is not installed; use `aw migrate questions` as the
    +opt-in command to migrate legacy Markdown entries into structured metadata-log
    +events):

     - Set `- Status: resolved` only after a definite answer or evidence-based
       resolution.
    @@ -242,12 +270,6 @@ For a question raised in a record's `## Open questions` section:
     - Preserve the original `- Blocking:` value.
     - Record the answer before asking the next question.

    -For a structured `aw.question/v2` question stored in a record's metadata log
    -(spec `95cah-bic45`), record the resolution with `aw oq resolve` using the
    -same rules: record the chosen option and only reasons the user typed (or
    -`"No reason was given."`), never overwrite the original question event, and
    -persist each answer before asking the next question.
    -
     For a repository-wide decision, also update `DECISIONS.md` when appropriate.
     For a project decision without an existing record, use the repository's
     record conventions. Do not create a backlog task merely to store a casual
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Covers `95cah-bic45` AC-07 (regression tests and installer round trip). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_askme_command_delivery.py tests/test_plan_review_step_files.py tests/test_question_carrier.py` output with its `N passed` line, confirming `test_installer_delivers_askme_ste100_and_runner_format_separation` passes with the new assertions (`never repeat an unchecked premise`, `can reasonably be measured`, `A complaint or clarification request is not a decision.`, `aw oq add`, `aw oq resolve`, `aw oq revise`, `aw oq defer`, `aw migrate questions`, and `"No reason was given."`) and every other test in all three modules passes.
  - Observed evidence:
    Ran `python3 -m pytest -o addopts="" -q tests/test_askme_command_delivery.py tests/test_plan_review_step_files.py tests/test_question_carrier.py`:
    ```text
    ...............................................                          [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    47 passed in 6.71s
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Covers `95cah-bic45` AC-05 and AC-06 (user documentation). Paste the `git diff` of `docs/cli-human-guide.md` showing the `## Open questions` section covering all seven `aw oq` leaves, the shortened runner box example, and `aw migrate questions`, plus the three `## Quick reference` rows, and paste the output of `python3 -c 'import pathlib; t=pathlib.Path("docs/cli-human-guide.md").read_text(encoding="utf-8"); print(sum(1 for c in t if c in "\u2013\u2014"))'` printing `0`.
  - Observed evidence:
    1) `git diff -- docs/cli-human-guide.md`:
    ````diff
    diff --git a/docs/cli-human-guide.md b/docs/cli-human-guide.md
    index 742031948..39487ce60 100644
    --- a/docs/cli-human-guide.md
    +++ b/docs/cli-human-guide.md
    @@ -117,6 +117,9 @@ in your own scripts for "the command could not run at all".
     | Bounded output with a continuation hint | `aw find plans --agent --limit 20` |
     | Launch an IPD with a saved model alias | `aw run as gem <selector>` |
     | Run the test suite with tree-keyed caching (core tier by default, or --thorough) | `aw suite` |
    +| List blocking open questions across the repository | `aw oq list --blocking` |
    +| Show open questions for one artifact in the box format | `aw oq show <id>` |
    +| Preview migrating legacy Markdown open questions | `aw migrate questions` |

     ## Naming a model once instead of on every run

    @@ -137,3 +140,90 @@ By default, `aw suite` runs the core test tier (under 30s wall time budget on 6
     The cache key (`digest`) is a SHA-256 over the working-tree git tree (including tracked edits and untracked non-ignored files), the normalized argv after the interpreter (excluding `-n`), `sys.version` and `sys.executable`, the sorted `name==version` installed distributions, and behavior-changing environment variables (`PYTEST_ADDOPTS`, `PYTHONPATH`, `AW_NO_REEXEC`, `NO_COLOR`, `FORCE_COLOR`, `TERM`, and `AW_EXECUTION_ROLE`; inspect with `aw suite --explain`). Because the normalized argv is part of the key, core and thorough results never collide. State outside the key (wall clock, network, or `.aw/state`) is bounded by default marker deselection (`slow` and `livecorpus`), per-test `AW_HOME`/`XDG_CONFIG_HOME` sandboxing, and the 14-day record expiry; pass `--no-cache` to force a fresh run and update the stored entry. A cached failure is advisory for `aw suite` only and never reaches a runner gate (every gate failure and gate re-check is always an observed live run).

     Cache misses serialize across all runs on the machine using a slot lock under `AW_SUITE_LOCK_DIR` (defaults to `$XDG_RUNTIME_DIR/agent-workflows` or `/tmp/agent-workflows-<uid>`). The number of slots defaults to `max(1, cpus // 6)` and can be configured with `AW_SUITE_SLOTS`. When all slots are busy, `aw suite` prints periodic waiting lines showing holder pids and elapsed wait time. Waiting never fails a suite: if the wait exceeds `AW_SUITE_SLOT_TIMEOUT` (default 3600s), `aw suite` prints a warning and runs anyway without a slot. While waiting or running a suite inside a driver turn, `aw suite` touches a machine-wide heartbeat file every 60 seconds to signal ongoing progress to the runner stall watchdog; turns configured with a `--stall-timeout` below 60s are not protected by this heartbeat.
    +
    +## Open questions
    +
    +An open question (OQ) records an unresolved decision attached to a repository
    +artifact (plan, specification, backlog item, or research record) or raised by
    +an autonomous runner turn. Structured questions use the `aw.question/v2`
    +JavaScript Object Notation (JSON) schema and are stored as append-only events
    +in the artifact's existing metadata log (`.aw/records/meta/<artifact-id>.jsonl`),
    +with a rebuildable `open_questions` index table in `.aw/state/index.db`.
    +
    +Manage structured open questions with the seven `aw oq` subcommands (each
    +supports `--agent` and `--json`; mutating commands require `--yes` in
    +non-interactive, `--agent`, or `--json` mode and accept `--commit` or
    +`--no-commit`):
    +
    +- `aw oq add <artifact-id> --from-json <file|-> [--qid OQ-NN]`: validate an
    +  `aw.question/v2` payload and append an `oq_open` event to the artifact's
    +  metadata log.
    +- `aw oq revise <artifact-id> <qid> --from-json <file|-> [--blocking-change-reason <text>]`:
    +  append a revised `aw.question/v2` payload (`oq_revise`) for an open question
    +  while keeping the prior event intact. Changing `blocking` from `true` to
    +  `false` requires `--blocking-change-reason`.
    +- `aw oq list [--set <set-id>] [--id <artifact-id>] [--status open|resolved|deferred|all] [--blocking] [--format v2|legacy|all]`:
    +  query indexed structured (`v2`) and legacy Markdown questions directly from
    +  the SQLite `open_questions` table.
    +- `aw oq show <artifact-id> [<qid>] [--all]`: load full question details from
    +  the metadata log (or legacy Markdown) and display each question in the shared
    +  bordered box.
    +- `aw oq resolve <artifact-id> <qid> --answer <text> [--reason <text>] [--by user|evidence] [--source cli|askme|runner]`:
    +  append an `oq_resolve` event. When `--by user` omits `--reason`, the command
    +  records `"No reason was given."`. When `--by evidence` is used, `--reason`
    +  must cite an approved decision rule.
    +- `aw oq defer <artifact-id> <qid> --trigger <text> [--carrier <id>...] [--carrier-evidence <path>] [--carrier-declined <reason>]`:
    +  append an `oq_defer` event for a non-blocking open question with a revisit
    +  trigger. Blocking questions cannot be deferred.
    +- `aw oq check [<artifact-id>]`: validate structured `v2` open questions across
    +  the repository or for one artifact, exiting `0` when clean and `1` on
    +  findings.
    +
    +### Runner question box
    +
    +Runners (`aw oc run`, `aw agy run`, `aw runs answer`) and `aw oq show` display
    +structured questions in one shared rounded box:
    +
    +```text
    +╭─ Question 1 of 2: Set: billing ID: 42kef-min10 QID: OQ-01 ───────────────╮
    +│ Subject and purpose: Choose the invoice export format for the billing    │
    +│ report plan before execution starts.                                     │
    +├─ Evidence ───────────────────────────────────────────────────────────────┤
    +│ - Existing exports in src/reports/ write comma-separated values (CSV).   │
    +├─ Options ────────────────────────────────────────────────────────────────┤
    +│ Option 1: Export CSV files.                                              │
    +│     Matches existing reports and needs no new dependency.                │
    +│ Option 2: Export JSON Lines files.                                       │
    +│     Preserves nested fields but requires a new downstream parser.        │
    +├─ Recommendation (strong) ────────────────────────────────────────────────┤
    +│ Choose Option 1: Export CSV files. Existing consumers already read CSV.  │
    +╰──────────────────────────────────────────────────────────────────────────╯
    +Enter an option number, type your own decision, or ask for clarification.
    +Answer:
    +```
    +
    +When a question carries material unknowns, the box includes an `Uncertainty`
    +section before the bottom border; otherwise that section is omitted. When
    +`NO_COLOR` is set, `--no-color` is passed, `TERM=dumb`, or stdout is not a
    +terminal without `FORCE_COLOR`, ANSI styling is omitted. When the terminal
    +encoding cannot represent Unicode box-drawing characters (or `AW_ASCII_ONLY=1`
    +or `FORCE_ASCII=1` is set), the box falls back to plain ASCII borders (`+`,
    +`-`, `|`). Live interactive chat agents do not use this box format.
    +
    +### Migrating legacy Markdown open questions (`aw migrate questions`)
    +
    +Existing Markdown `## Open questions` sections remain readable as-is. To copy
    +them into structured `aw.question/v2` metadata-log events without editing
    +Markdown bodies, run the opt-in migration command:
    +
    +1. Run `aw migrate questions` (preview is the default; `--preview` and
    +   `--dry-run` are aliases) to inspect counts by active versus terminal
    +   directory and obtain a state-bound `--preview-token`.
    +2. Run `aw migrate questions --apply --preview-token <token>` (optionally with
    +   `--commit`) to append migrated events to active artifact metadata logs.
    +
    +Terminal artifacts (`executed/`, `superseded/`, `not-executed/`, `done/`,
    +`implemented/`, and terminal research records) are left untouched by default.
    +Pass `--include-terminal` only when you explicitly intend to append migrated
    +events to terminal logs. Re-running the migration after applying is an
    +idempotent no-op.
    ````
    2) Dash count check (`python3 -c 'import pathlib; t=pathlib.Path("docs/cli-human-guide.md").read_text(encoding="utf-8"); print(sum(1 for c in t if c in "\u2013\u2014"))'`):
    ```text
    0
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Covers `95cah-bic45` AC-01 to AC-06 (changelog). Paste the `git diff` of `CHANGELOG.md` showing the flat `- Added:` and `- Changed:` bullets directly under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` covering every shipped surface listed in E-04 (including `g-<hash>` removal and `LOADER_VERSION` `"log_v3"` -> `"log_v4"`), and paste the output of `python3 -c 'import pathlib; t=pathlib.Path("CHANGELOG.md").read_text(encoding="utf-8"); print(sum(1 for c in t if c in "\u2013\u2014"))'` printing `0`.
  - Observed evidence:
    1) `git diff -- CHANGELOG.md`:
    ```diff
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index f00f660fb..55e43025e 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,11 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Added: unified `aw.question/v2` structured open-question schema (`agent_workflows/question_schema.py`) shared across artifact open questions and autonomous runner worker/inbox prompts (retaining read compatibility for existing `aw.question/v1` run directories), append-only `oq_open`, `oq_revise`, `oq_resolve`, and `oq_defer` events in `.aw/records/meta/<artifact-id>.jsonl` with terminal artifact immutability refusal in both the writer and `check.meta-log-append` (spec `95cah-bic45`).
    +- Added: rebuildable `open_questions` SQLite index table in `.aw/state/index.db` indexing both structured `v2` events and read-only legacy Markdown `## Open questions` entries in parity with `body_metrics` and `aw attention`, plus unified `v2` and legacy open-question support across `aw check`, `aw check meta`, `aw ipd lint`, `aw specs check`, approval/carrier/finding-escalation/stale-finding gates, and runner preflight collection and resolution across all shared hosts.
    +- Added: shared rounded-box runner question renderer (`agent_workflows/question_render.py::render_question_box`) across active runs, preflight, parked drain, `aw runs answer`, `aw oq show`, and offline `answers.md`, including Unicode-to-ASCII and `NO_COLOR` fallbacks, free-text and clarification prompt hints, and explicit per-prompt timeout notices.
    +- Added: `aw oq` command group (`add`, `revise`, `list`, `show`, `resolve`, `defer`, `check`) with human, `--json`, and `--agent` output (`--yes` required on non-interactive/`--agent`/`--json` mutations) and opt-in, preview-token-gated `aw migrate questions` (preview by default; `--apply --preview-token <token>` copies legacy Markdown entries into structured metadata-log events without editing Markdown bodies, leaving terminal artifacts untouched unless `--include-terminal` is passed).
    +- Changed: runner question prompts no longer display opaque `g-<hash>` group identifiers as primary labels (showing 1-based position, Set, artifact ID, QID, and affected items inside the shared box instead), `.aw/system/workflows/askme/askme.md` now directs agents to `aw oq` for structured questions while keeping Markdown recording labeled as the legacy path, and `.aw/state/index.db` rebuilds automatically once because `LOADER_VERSION` advanced from `"log_v3"` to `"log_v4"`.
     - Added: capability-gated Kiro CLI V3 runner integration (`aw kiro run`, `aw kiro review`, `aw kiro runipd`, `aw kiro prompt`, `aw kiro integrate`, `aw kiro profile`, plus `aw run as <kiro-profile>` and `aw review`/`exec`/`plan --host kiro`), Kiro runner profile registration with flat native model identifiers, distinct shell-safe `effort` field (refused on `oc` and `agy`, preserved verbatim through frozen profile replay), `validate_default=True`, and Tier-5 `HOST_BINARIES` exclusion so Kiro CLI 2.x installations never break single-host `PATH` auto-detection. Promoted canonical `KIRO_HOST_LABELS` into `agent_workflows/runner_shared.py`, wired shell completion over `agent_workflows/runners/kiro.py::build_parser`, registered `kiro_runipd` across run analytics, run viewer, dashboard, live runner monitor, `AW-Runner: aw kiro run` commit attribution, and default `aw host capabilities` reporting. Live Kiro dispatch remains refused fail-closed on Kiro CLI 2.x or unprobed installations until an operator runs a live V3 qualification probe and sets `AW_KIRO_QUALIFICATION_REGISTRY`.
    ```
    2) Dash count check (`python3 -c 'import pathlib; t=pathlib.Path("CHANGELOG.md").read_text(encoding="utf-8"); print(sum(1 for c in t if c in "\u2013\u2014"))'`):
    ```text
    0
    ```
  - Result: pass
- [ ] V-05 validates E-05
  - Required evidence: Covers `95cah-bic45` AC-01 to AC-07 (whole Set). Paste the actual `make test-all` (or `aw suite --thorough`) summary with its pass count and exit 0; `python3 -m mypy agent_workflows` exiting 0; the exit codes and summary lines of `aw check`, `aw check meta`, `aw specs check`, `aw oq check`, `aw index rebuild`, and `aw attention --format json`; `aw migrate questions` preview output with `git status --porcelain` unchanged before and after; `aw sanitize --agent` JSONL output showing `"outcome":"clean"` and exit 0; and the printed Python output of `production_checks.spec_uncited_trace_ids(Path("."), "95cah-bic45")` (`[]`) alongside `production_checks._compute_spec_trace_coverage(Path("."), "95cah-bic45")` showing `is_traceable=True`, `uncovered_reqs=set()`, `uncovered_acs=set()`, and `unknown_refs=set()`.
  - Observed evidence:
    All Set `runneroq` checks and core-tier tests passed, while three repository-wide commands exited `1` due to pre-existing or concurrent unrelated repository state outside Set `runneroq` and outside `84tic-jej38`'s declared scope:
    1) `aw suite --thorough` (exit 1; 13252 passed, 1 failed on pre-existing stale spec path comment at `agent_workflows/check_engine.py:472` from commit `94c1bdc64`, filed as backlog `32fud-pah88`):
    ```text
    =========================== short test summary info ============================
    FAILED tests/test_spec_path_citations.py::test_package_source_spec_path_citations_resolve
    1 failed, 13252 passed, 7 skipped, 1 xpassed, 17 warnings in 487.59s (0:08:07)
    ```
    Core tier (`aw suite`, exit 0):
    ```text
    3891 passed, 1 skipped, 11 warnings in 61.93s (0:01:01)
    ```
    2) `python3 -m mypy agent_workflows` (exit 0):
    ```text
    Success: no issues found in 235 source files
    mypy_exit=0
    ```
    3) Repository checks:
    - `aw index rebuild` (exit 0): `✓ CONFORMS  rebuilt .aw/state/index.db: 3759 artifacts, 32 walkthroughs, 1695 review files, 22845 events; valid: 3791, invalid: 0`
    - `aw check meta` (exit 0): `0 metadata drift findings across 3791 record(s)`
    - `aw specs check` (exit 0): `aw specs check: 54 specs checked.`
    - `aw oq check` (exit 0): `OK: 0 structured open question(s) checked across 3791 artifacts; 0 findings.`
    - `aw check` (exit 1; 5 errors, 1 warning, 45 info; 0 findings in Set `runneroq` or spec `95cah-bic45`): 4 pre-existing `check.name-nonconformant` errors on `specflow` records (`72das-vif83`, `24nid-mem63`, `59pac-yiq48`, `89deg-nec40`; filed as backlog `36wik-gep30`) and 1 `check.scope-drift` error on concurrent plan `37vah-sat71`.
    - `aw attention --format json` (exit 1; `valid: false`; 0 artifact violations): single violation `attention.lane-stranded` on unrelated concurrent lane `aw/lane/37vah-sat71` (`run-20261206T192158Z-3938870`).
    4) `aw migrate questions` preview (exit 0; `git status --porcelain` unchanged before and after: `git_status_unchanged=true`):
    ```text
    AW migrate questions
    ! PREVIEW  Preview: 24 legacy open question(s) across 11 artifact(s) ready to migrate; discovered (active=24, terminal=3194); planned (ipd=5, spec=19, backlog=0, research=0; open=5, resolved=16, deferred=3). Legacy Markdown bodies are not edited or deleted.
    Evidence
      active  24   terminal  3194   planned  24   planned_artifacts  11   terminal_skipped  3194   already_v2  0   kept_open  0
      ipd  5   spec  19   backlog  0   research  0
      open  5   resolved  16   deferred  3
      preview_token  d3ed165178720d726b4cfaded25f2bbd26c9a088c985c1e90a0b4f04afd7bc63   include_terminal  False   zero_body_edits  True
    ```
    5) `aw sanitize --agent` (exit 0):
    ```text
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11439,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
    6) Non-vacuous spec-trace check on `95cah-bic45` (exit 0):
    ```text
    spec_uncited_trace_ids: []
    is_traceable: True uncovered_reqs: set() uncovered_acs: set() unknown_refs: set()
    ```
  - Result: blocked

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval and after all nine upstream children of Set `runneroq` reach `executed` (`item_dependencies: executed:15dat-bor18, executed:20zur-yer96, executed:26mew-ziv99, executed:38mas-yip75, executed:41vow-paz55, executed:41yev-hew25, executed:84qum-vin29, executed:93gim-xeb44, executed:95dor-gud91`: `26mew-ziv99` schema validator, `41vow-paz55` run inbox v2, `95dor-gud91` metadata-log `oq_*` events, `93gim-xeb44` SQLite `open_questions` table, `41yev-hew25` shared box renderer, `15dat-bor18` `aw oq` command group, `20zur-yer96` unified gate adapter, `38mas-yip75` runner preflight v2, and `84qum-vin29` `aw migrate questions`). Scope fence (declared in `.aw/records/meta/84tic-jej38.jsonl`): `.aw/system/workflows/askme/askme.md`, `docs/cli-human-guide.md`, `CHANGELOG.md`, `tests/test_askme_command_delivery.py`; justify any edit outside these paths with `--scope-reason` (and any declared-but-unmodified path with `--scope-ack`) at finalize. Hard-MUST honesty rule: paste the actual command output for every test and check claimed in the `V-*` items; never claim success you did not run. Commit only scoped changes with `aw commit 84tic-jej38 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 84tic-jej38 --actor <agent/model> --message <summary> --apply` after every validation item passes.
