---
id: 84tic-jej38
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/84tic-jej38.jsonl; use `aw show 84tic-jej38`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Align askme and documentation and run whole-Set validation

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Finish Set `runneroq` by aligning the question-writing workflow and user documentation with what children 01 to 09 shipped, and by running the validation that covers the whole Set. `.aw/system/workflows/askme/askme.md` (the single instruction set every agent follows when it asks a human a question) already states the writing rules of spec `95cah-bic45` R-01 and the live-versus-runner split of R-08, and tells agents to keep using Markdown `## Open questions` until `aw oq` exists. After this child, `askme.md` tells agents to record new artifact questions with `aw oq add` and answers with `aw oq resolve`, its regression test pins every R-08 rule, `docs/cli-human-guide.md` and `CHANGELOG.md` describe `aw oq` and `aw migrate questions`, and the thorough test tier passes on the combined result.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Workflow text

- [ ] E-01 Update `.aw/system/workflows/askme/askme.md` so its recording instructions match the shipped tools, keeping every writing rule of spec `95cah-bic45` R-01 (`95cah-bic45` R-01, R-08).
  - Depends on: none
  - Expected outcome:
    - The "Record project decisions" section says that a new artifact question is created with `aw oq add <artifact-id> --from-json <file|->` as an `aw.question/v2` payload, and that an answer to a structured question is recorded with `aw oq resolve <artifact-id> <qid> --answer <text> [--reason <text>] --by user --source askme`, which writes `"No reason was given."` when no reason is passed.
    - The Markdown `## Open questions` instructions stay and are marked as the path for existing legacy entries (and for repositories where `aw oq` is not installed). The text names `aw migrate questions` as the opt-in way to convert legacy entries.
    - The ASD-STE100 rule with its clarity-only vocabulary exception, the naive-user restatement rule, the "Establish facts before asking" rules, the rule that a clarification request is a rewrite request, the live-agent-versus-runner-box rule, and every rule asserted by `tests/test_askme_command_delivery.py` are unchanged in meaning.
    - The edit follows `.aw/system/workflows/technical-writing/technical-writing.md`.
  - Execution state: pending
- [ ] E-02 Extend `tests/test_askme_command_delivery.py::test_installer_delivers_askme_ste100_and_runner_format_separation` to pin each R-08 rule in the installed copy (`95cah-bic45` R-08).
  - Depends on: E-01
  - Expected outcome:
    - After `engine.install_into_repo` into a temporary repository, the test asserts the installed `askme.md` contains the fact-checking rule (`never repeat an unchecked premise`), the measurement rule (`can reasonably be measured`), the clarification-as-rewrite rule, `aw oq add`, `aw oq resolve`, and `"No reason was given."`, in addition to its current assertions.
    - Every other test in the module still passes unchanged.
  - Execution state: pending

### Task group 2: User documentation

- [ ] E-03 Add an "Open questions" section and quick-reference rows to `docs/cli-human-guide.md` (`95cah-bic45` R-06, R-07).
  - Depends on: E-02
  - Expected outcome:
    - The section explains in plain language what an open question is, where it is stored (the artifact's metadata log), how to list, show, add, resolve, and defer one with the seven `aw oq` leaves, how runners display it (the box, with one shortened example), and how `aw migrate questions` previews and applies with a `--preview-token`.
    - The Quick reference table gains rows for `aw oq list --blocking`, `aw oq show <id>`, and `aw migrate questions`.
    - The text contains no em or en dashes, because the file is user-facing (repository execution contract).
  - Execution state: pending
- [ ] E-04 Add `2.0.0 (pending)` entries to `CHANGELOG.md` for the Set (`95cah-bic45` R-02 to R-07).
  - Depends on: E-03
  - Expected outcome:
    - `Added:` bullets cover the `aw.question/v2` schema for artifact and run questions, `oq_*` metadata-log events, the `open_questions` cache table, the runner question box (including the timeout notice and the free-text hint), `aw oq`, structured-question support in the lint, approval, and carrier gates and in runner preflight, and `aw migrate questions`.
    - A `Changed:` bullet states that runner question prompts no longer show `g-<hash>` group ids, and that the local cache rebuilds once because its loader version changed.
    - The bullets contain no em or en dashes.
  - Execution state: pending

### Task group 3: Whole-Set validation

- [ ] E-05 Run the whole-Set validation on the combined tree after children 01 to 09 are executed (`95cah-bic45` R-01 to R-08).
  - Depends on: E-04
  - Expected outcome:
    - The thorough tier (`make test-all`, or `aw suite --thorough`) passes.
    - `aw check`, `aw check meta`, `aw specs check`, `aw oq check`, `aw index rebuild`, and `aw attention --format json` exit 0 on this repository.
    - `aw migrate questions` (preview only) exits 0 and changes no file.
    - `aw sanitize --agent` reports no failure for the files this Set changed.
    - `production_checks.spec_uncited_trace_ids(Path("."), "95cah-bic45")` returns `[]`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `.aw/system/workflows/askme/askme.md` already contains: the ASD-STE100 rule ("with the sole exception of vocabulary where deviating increases clarity without introducing jargon"), the naive-user rule ("Restate briefly what the artifact is"), "## Establish facts before asking", the live-versus-runner rule ("Live interactive agents must not emit the runner's box-drawing prompt format"), and an `aw oq resolve` paragraph.
- `tests/test_askme_command_delivery.py` installs the workflows into a temporary repository with `engine.install_into_repo` and asserts on the installed text. Its tests include `test_installer_delivers_askme_no_scan_rule`, `test_installer_delivers_askme_recorded_answers_and_premise_rules`, `test_installer_delivers_askme_write_before_ask_rule`, and `test_installer_delivers_askme_ste100_and_runner_format_separation`.
- `.agents/skills/askme/reference/canonical-body.md` is a pointer to `askme.md`, so editing `askme.md` updates every host.
- `CHANGELOG.md` has a `## 2.0.0 (pending)` section with `Added:`/`Fixed:` bullets. `docs/cli-human-guide.md` has a "Quick reference" table.
- The repository execution contract forbids em and en dashes in user-facing prose (READMEs, CHANGELOG, user docs).
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | `askme.md` was aligned with spec `95cah-bic45` before implementation, in commit `74fd8587`. | Only the recording instructions change; the writing rules are kept and pinned by a test. |
| F-2 | Spec `95cah-bic45` R-08 makes Markdown recording the rule only "until the `aw oq` CLI verbs ... are implemented". | After children 03 and 06 ship, `askme.md` must point at `aw oq add` and `aw oq resolve`. |
| F-3 | No earlier child runs the thorough tier on the combined result. | This child owns the whole-Set validation. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    C["children 01 to 09 executed"] --> A["askme.md: aw oq add / resolve; legacy path kept"]
    A --> T["test_askme_command_delivery: pin R-08 rules"]
    C --> D["docs/cli-human-guide.md: Open questions section"]
    C --> CH["CHANGELOG.md: 2.0.0 (pending) bullets"]
    T --> V["whole-Set validation: thorough tier, aw check, aw oq check, trace check"]
    D --> V
    CH --> V
```

1. Update the askme recording instructions (E-01).
2. Pin the R-08 rules in the delivery test (E-02).
3. Document `aw oq` and `aw migrate questions` (E-03).
4. Add the changelog entries (E-04).
5. Run the whole-Set validation (E-05).

## Deferred / out of scope (with reason)

- Applying `aw migrate questions` to this repository is a maintainer decision.
  - Carrier-Declined: spec `95cah-bic45` R-07 makes the migration opt-in; no plan applies it.
- Making `/askme` mandatory for every substantive human question is backlog `34xiw-boc63`.
  - Carrier-Declined: outside spec `95cah-bic45`; tracked by backlog `34xiw-boc63`.

## Scope check

- Over-scope: none.
- Under-scope: none. Spec `95cah-bic45` R-01 and R-08 and the Set's documentation and combined validation are covered.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q tests/test_askme_command_delivery.py`
- `make test-all`
- `aw check`, `aw check meta`, `aw specs check`, `aw oq check`, `aw index rebuild`, `aw attention --format json`, `aw migrate questions`, `aw sanitize --agent`

## Spec / documentation sync

N/A. This child implements spec `95cah-bic45` R-01 and R-08 as written; `askme.md` is the workflow the spec names, not the spec itself.

## Open questions

### OQ-01: Should `askme.md` drop the Markdown recording instructions?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No. Spec `95cah-bic45` D-6 keeps legacy Markdown questions readable and migration opt-in, so agents still meet and resolve legacy entries, and an installed target repository may run an older `aw` without `aw oq`. The Markdown instructions stay, labeled as the legacy path. RESOLVED 2026-12-06 by evidence: spec `95cah-bic45` D-6 and section 8.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Covers `95cah-bic45` AC-07 (askme text). Paste the `git diff` of `.aw/system/workflows/askme/askme.md` showing the new `aw oq add` and `aw oq resolve` instructions, the legacy label on the Markdown path, and no removed sentence from the ASD-STE100, naive-user, "Establish facts before asking", clarification, or live-versus-runner rules.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Covers `95cah-bic45` AC-07 (regression test and installer round trip). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_askme_command_delivery.py` output with its `N passed` line, showing `test_installer_delivers_askme_ste100_and_runner_format_separation` passing with the new assertions for the fact-checking rule, the measurement rule, the clarification rule, `aw oq add`, `aw oq resolve`, and `"No reason was given."`, and every other test in the module passing.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Covers `95cah-bic45` AC-05 and AC-06 (user documentation). Paste the `git diff` of `docs/cli-human-guide.md` showing the Open questions section and the three Quick reference rows, and the output of `grep -nP '[\x{2013}\x{2014}]' docs/cli-human-guide.md` printing nothing for the added lines.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Covers `95cah-bic45` AC-01 to AC-06 (changelog). Paste the `git diff` of `CHANGELOG.md` showing the `Added:` and `Changed:` bullets under `## 2.0.0 (pending)`, one per shipped surface listed in E-04, and the output of `grep -nP '[\x{2013}\x{2014}]'` over the added lines printing nothing.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Covers `95cah-bic45` AC-01 to AC-07 (whole Set). Paste the actual `make test-all` (or `aw suite --thorough`) summary with its pass count and exit 0; the exit codes and summary lines of `aw check`, `aw check meta`, `aw specs check`, `aw oq check`, `aw index rebuild`, and `aw attention --format json`; `aw migrate questions` output with `git status --porcelain` unchanged; `aw sanitize --agent` output with no `fail`; and the printed result of `production_checks.spec_uncited_trace_ids(Path("."), "95cah-bic45")` showing `[]`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval and after children `26mew-ziv99`, `41vow-paz55`, `95dor-gud91`, `93gim-xeb44`, `41yev-hew25`, `15dat-bor18`, `20zur-yer96`, `38mas-yip75`, and `84qum-vin29` reach `executed` (recorded in `item_dependencies`). Scope fence (declared in `.aw/records/meta/84tic-jej38.jsonl`): `.aw/system/workflows/askme/askme.md`, `docs/cli-human-guide.md`, `CHANGELOG.md`, `tests/test_askme_command_delivery.py`; justify any edit outside these paths with `--scope-reason` at finalize. Hard-MUST honesty rule: paste the actual command output for every test and check claimed in the `V-*` items; never claim success you did not run. Commit only scoped changes with `aw commit 84tic-jej38 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 84tic-jej38 --actor <agent/model> --message <summary> --apply` after every validation item passes.
