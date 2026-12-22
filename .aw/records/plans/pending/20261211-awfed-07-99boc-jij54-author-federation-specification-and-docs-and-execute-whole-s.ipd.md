---
id: 99boc-jij54
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/99boc-jij54.jsonl; use `aw show 99boc-jij54`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Author federation specification and docs and execute whole-Set acceptance evidence

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Document the cross-repository project federation contract across user documentation, shell completions, and a normative specification record, add an end-to-end federation test suite, and capture all 16 live acceptance evidence steps plus both test tiers (`python3 -m pytest` and `make test-all`) on combined HEAD for backlog item `41gun-meg27` (requirements R1 through R7, decisions D1 through D12, resolved open questions `OQ-01` through `OQ-03`, and acceptance steps 1 through 16). This Implementation Plan Document (IPD) is Order 07 of plan Set `awfed` (orchestrated by `18pup-fuc99`) and depends on Order 06 (`71nib-dif59`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Documentation, shell completions, and normative specification

- [x] E-01 Update `docs/cli-human-guide.md`, `.aw/records/plans/README.md`, and `agent_workflows/completion.py` to document and complete the delivered federation surface from Orders 01 through 06: `aw install --name` / `--no-register` and automatic `AW_HOME` registration (warning-only on failure); `aw config` project federation keys (`federation.name`, `federation.peers`, `federation.ref`, `federation.paths.<name>`, including `--dir` and `add`/`remove`/`is`/`unset` forms); `aw project list [--prune]` and `aw project peers [--dir DIR | --repo DIR] [--public]`; project-qualified `Item-Dependencies` grammar (`executed:<name>/<id6>`, `exists:<type>:<name>/<id6>`, `state:<type>:<status>:<name>/<id6>`, plus resolved `OQ-02` Set targets `executed:[<name>/]set/<setid>` and `exists:set:[<name>/]set/<setid>`, rejecting `state:set:...`), `aw ipd dependencies set` (`--allow-dangling` rules and D9 self-qualification normalization), and `--require-peers` on `aw check` and `aw ipd lint`; qualified orchestrator `CONFIRM <name>/<id6> REACHED <status>` rows, `## Child IPDs` table IDs, IPD-S408 `unavailable` info notes, and read-only peer display in `aw ipd board` and `aw ipd execute-set`; `aw attention --federation` / `--projects` / `--check-peers` / `--public` (including JSON `peers[].name` per resolved `OQ-03` and zero absolute paths under `--public`); resolved `OQ-01` 4-step peer integration-ref precedence (`federation.ref` > `origin/HEAD` -> `origin/main`/`origin/master` > sole non-`origin` remote `HEAD` > zero-remote local `refs/heads/main`/`master`, strictly read-only with no `--fetch-peers` in v1 and read-only `local_ahead_hint`); `--allow-unavailable-peers '<why>'` across runners (`oc`, `agy`, `codex`, `kiro`) and `aw runs` display; and D8(b) `federation-unsupported-backend:<backend>` refusals. In `agent_workflows/completion.py`: keep static flags/subcommands auto-introspected via `introspect_cli_tree` and `_attach_delegated_subtrees` (no duplicate hardcoded tables), and extend `complete_query` with dynamic completion for `aw config` federation keys (`federation.name`, `federation.peers`, `federation.ref`, and declared `federation.paths.<name>` keys) and `aw attention --projects` declared peer names. Write zero em or en dashes in `docs/cli-human-guide.md` and `.aw/records/plans/README.md` (`GEMINI.md` Rule 3).
  - Depends on: none
  - Expected outcome: User-facing CLI documentation, plan lifecycle README, and shell completions accurately reflect every federation verb, flag, config key, grammar token, and refusal code from Orders 01 through 06, dynamic `complete_query` completes `aw config` federation keys and `aw attention --projects` peer names, and `docs/cli-human-guide.md` plus `.aw/records/plans/README.md` contain zero em or en dashes and zero unresolved citations.
  - Execution state: performed

- [x] E-02 Author the normative cross-repository federation specification in two steps (addressing backlog `41gun-meg27`'s requirement that graduation produces a specification covering the grammar change, new verdicts, and new config keys): (1) scaffold the spec with `aw specs new --title "Cross-repository AW project federation" --set awfed --slug cross-repo-project-federation --summary "Normative contract for read-only cross-repository AW project federation" --apply` (noting `aw specs new` does not accept `--from-backlog`, and `--set awfed` clusters the spec with Set `awfed` under the cross-type setid rule); (2) write the normative body documenting the delivered federation config schema, 3-tier resolution, resolved `OQ-01` 4-step git-ref authority and `local_ahead_hint`, artifact and resolved `OQ-02` Set-target edge grammar, `undeclared-peer`/`unavailable`/`ambiguous-peer`/`self-qualified` verdicts, orchestrator child-row and retirement rules, multi-project `aw attention` (including resolved `OQ-03` `peers[].name`), D8(b) backend guards, and runner semantics (R1 through R7 and D1 through D12), proofread per `.aw/system/workflows/technical-writing/technical-writing.md` including requirement 12 Mermaid diagrams and zero em/en dashes (`prose_dash.find_prose_dashes`); and (3) attach backlog/Set provenance and advance the spec to `to-review` via `aw specs set to-review <new-spec-id> --from-backlog 41gun-meg27 --graduated-to awfed --message "Author normative cross-repository federation specification for Set awfed" --yes --no-commit` (never asserting `--by-human` without human sign-off).
  - Depends on: E-01
  - Expected outcome: A conforming specification artifact exists under `.aw/records/specs/to-review/` (with its metadata log under `.aw/records/meta/`), carries `set: awfed`, `from_backlog: 41gun-meg27`, `graduated_to: awfed`, and `status: to-review`, has zero em/en dashes and zero unresolved citations, and passes `aw specs check` and `aw check --agent`.
  - Execution state: performed

### Task group 2: End-to-end acceptance suite and live 16-step verification

- [x] E-03 Author `tests/test_federation_e2e.py` implementing focused, independent behavioral end-to-end tests in isolated temporary directories and isolated `AW_HOME` (with NO module-level `pytestmark = pytest.mark.core` and NO `@pytest.mark.slow`, so `python3 -m pytest tests/test_federation_e2e.py` and `make test-all` run every test while bare `python3 -m pytest` keeps its 30.00s core-tier budget intact) covering all 15 behavioral acceptance evidence scenarios of backlog `41gun-meg27` (steps 1 through 8 and 10 through 16; step 9 is the dual-tier test suite run in `E-05`) plus dynamic federation completion (`complete_query` for `aw config` federation keys and `aw attention --projects` peer names): (1) 3-repo scratch federation `alpha`, `beta`, `gamma` with `aw project list` and `aw project peers` (D10 superseding `aw federation list`); (2) `beta` plan `executed:alpha/<id6>` against `alpha` with a bare `origin` remote across pending, finalized-unpushed (unsatisfied + `local_ahead_hint` per resolved `OQ-01`), pushed+fetched (satisfied), absent-peer (`aw ipd lint` visible advisory exit 0; `aw check` `warning`), and `--require-peers` (`error`/exit 1 in both); (3) `aw ipd dependencies set` rejecting an undeclared peer even with `--allow-dangling`; (4) `beta` orchestrator `CONFIRM alpha/<id6> REACHED executed` conforming and IPD-S408 `unavailable` visible info note (exit 0); (5) `aw attention --federation` text, JSON (`project` and `peers[].name` per resolved `OQ-03`), and `--public` zero absolute paths; (6) `aw oc run` (using the local stubbed host transport harness, no external LLM calls) hold (`peer-unavailable:alpha`), release, and unmodified `alpha` (`git status --porcelain` empty and `git log` unchanged); (7) fresh `aw install` registry write and unwritable `AW_HOME` warning naming `aw project attach` with exit 0; (8) cross-machine `beta` copy with `local.json` `federation.paths` binding and provenance; (10) deliberate `id6` collision between `alpha` and `beta` plus `gamma -> beta -> alpha` depth chain and resolved `OQ-02` Set targets (`executed:<name>/set/<setid>`, `exists:set:<name>/set/<setid>`); (11) orchestrator retirement (`peer-children-unfinished`, `peer-unavailable`, retire); (12) zero-remote local-only `alpha` ref authority vs. working-tree move and ref/commit provenance (resolved `OQ-01`, D6); (13) `undeclared-peer` error (present/absent), `ambiguous-peer` error vs. worktree collapse, and self-qualified rewrite + lint warning (D1, D5, D9); (14) `--allow-unavailable-peers '<why>'` recorded in `aw runs` and refused without justification (D7); (15) identical step 6 scenario through both `aw oc run` and `aw agy run` (D12); and (16) unsupported backend refusal (`public-target-private-companion` and `home`) on `aw install`, `aw config`, `aw check` (`federation-unsupported-backend:<backend>`), and peer resolution.
  - Depends on: E-01
  - Expected outcome: `python3 -m pytest tests/test_federation_e2e.py` passes with 0 failures and 0 deselected tests, exercises all 15 behavioral acceptance scenarios plus dynamic federation completion without external network/LLM calls or touching any file outside temp directories, and keeps bare `python3 -m pytest` within its 30.00s core-tier wall-time budget.
  - Execution state: performed

- [x] E-04 Execute a live scratch-directory walkthrough script against combined HEAD in a neutral temporary directory (`tempfile.mkdtemp(prefix="awfed-accept-")` with isolated `AW_HOME` inside that temp dir, cleaned up after capture and scrubbed of any local home/username tokens before pasting so `aw sanitize --agent` stays clean) demonstrating actual command outputs for acceptance steps 1 through 8 and 10 through 16 (including `aw project list`, `aw project peers`, `aw ipd lint`, `aw check`, `aw check --require-peers`, `aw ipd dependencies set`, orchestrator IPD-S408, `aw attention --federation --format json --public` showing `peers[].name`, `aw oc run` and `aw agy run` parity via stubbed host transport with unchanged `alpha` git state, `aw runs` showing `--allow-unavailable-peers`, and unsupported backend refusals), and paste the captured outputs into `V-04`.
  - Depends on: E-02, E-03
  - Expected outcome: Every behavioral acceptance evidence step (1 through 8 and 10 through 16) is demonstrated by real pasted command output on combined HEAD with zero local-path/username leaks.
  - Execution state: performed

### Task group 3: Whole-Set dual-tier test and repository gate verification

- [x] E-05 Run whole-Set validation on combined HEAD per D12 and repository gates: bare `python3 -m pytest` (core tier, respecting `GEMINI.md` Rule 5), `make test-all` (thorough tier, acceptance step 9), `python3 -m mypy agent_workflows`, `aw check --agent`, `aw check citations` on the new spec and edited docs, `aw attention --check`, and `aw sanitize --agent`. Paste all runner outputs into `V-05`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Bare `python3 -m pytest` exits 0, `make test-all` exits 0, `python3 -m mypy agent_workflows` reports 0 issues, `aw check citations` reports 0 unresolved citations on the new spec and edited docs, and `aw check --agent`, `aw attention --check`, and `aw sanitize --agent` all exit 0 cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `41gun-meg27` Decision D12 mandates pasting output from BOTH bare `python3 -m pytest` and `make test-all` (acceptance step 9), plus running acceptance step 6 through BOTH `aw oc run` and `aw agy run` with identical outcomes (acceptance step 15).
- `41gun-meg27` Decision D10 replaces the pre-decision `aw federation list` wording in Acceptance step 1 with `aw project list` and `aw project peers`; `V-04` demonstrates both `aw project list` and `aw project peers`.
- `agent_workflows/specs.py::run_new` (`aw specs new`) accepts `--title`, `--set`, `--slug`, `--summary`, `--date`, and `--apply`, and does NOT accept `--from-backlog`; `from_backlog` and `graduated_to` are written via `aw specs set to-review <spec-id> --from-backlog 41gun-meg27 --graduated-to awfed --message ... --yes --no-commit` (`agent_workflows/status_set.py`). Agents must never invoke `aw specs set approved --by-human` without explicit human approval.
- `agent_workflows/completion.py::introspect_cli_tree` and `_attach_delegated_subtrees` automatically introspect every argparse subcommand and flag declared in `cli.py` and delegated runner parsers (`oc`, `agy`, `codex`, `kiro`), while `complete_query` handles dynamic candidate completion (such as `aw config` federation keys and `aw attention --projects` peer names).
- `GEMINI.md` Rule 3 forbids em dashes (`U+2014`) and en dashes (`U+2013`) in user-facing prose (`docs/cli-human-guide.md`, `.aw/records/plans/README.md`), and `agent_workflows/specs.py::prose_dash_advisories` flags them in specs. `aw sanitize` (`check-local-leaks`) scans only for local identifying leaks and does NOT scan for em/en dashes; verify dashes directly via `agent_workflows/prose_dash.py::find_prose_dashes` (or a Python character check).
- `conftest.py::pytest_collection_modifyitems` selects only `@pytest.mark.core` items on bare `python3 -m pytest` (enforcing a 30.00s wall-time budget), while explicit paths (`python3 -m pytest tests/test_federation_e2e.py`) run all non-`slow`, non-`livecorpus` items and `make test-all` runs `tests/ -m ''`. Heavy multi-repo E2E tests must NOT carry module-level `pytestmark = pytest.mark.core`. Bare `python3 -m pytest` must never receive `-n0`, extra `-q`, or `-p no:randomly` (`GEMINI.md` Rule 5).

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | Medium | Low | Documentation | `docs/cli-human-guide.md`, `.aw/records/plans/README.md`, and `agent_workflows/completion.py` need synchronized entries (including dynamic `complete_query` support for `aw config` federation keys and `aw attention --projects` peers) for all federation commands, flags, config keys, and grammar extensions delivered by Orders 01 through 06. |
| F-02 | High | Low | Governance | Backlog `41gun-meg27` requires a normative specification covering the grammar change, new verdicts, new config keys, and resolved `OQ-01`..`OQ-03`, and requires pasted outputs from all 16 acceptance steps plus both bare `python3 -m pytest` and `make test-all` (D12). |

## Proposed changes (ordered, validatable)

### Documentation, specification, and acceptance-evidence entities and flow

```mermaid
erDiagram
    BACKLOG_41GUN_MEG27 ||--|| FEDERATION_SPEC : specifies_contract_for
    SET_AWFED_ORDERS_01_06 ||--|| USER_DOCS_AND_COMPLETION : documented_by
    SET_AWFED_ORDERS_01_06 ||--|| FEDERATION_SPEC : governed_by
    SET_AWFED_ORDERS_01_06 ||--|| E2E_TEST_SUITE : verified_by
    SET_AWFED_ORDERS_01_06 ||--|| LIVE_ACCEPTANCE_CAPTURE : demonstrated_by
    E2E_TEST_SUITE ||--|| DUAL_TIER_GATE : runs_in_thorough_tier
```

```mermaid
flowchart TD
    E1["E-01: Update docs/cli-human-guide.md, plans/README.md, completion.py (dynamic keys/peers)"] --> E2["E-02: Scaffold (--set awfed) & author normative federation spec, set to-review with from-backlog & graduated-to"]
    E1 --> E3["E-03: Author tests/test_federation_e2e.py (15 behavioral acceptance scenarios + dynamic completion)"]
    E2 --> E4["E-04: Capture sanitized live scratch-federation command outputs (steps 1-8, 10-16)"]
    E3 --> E4
    E4 --> E5["E-05: Run bare pytest, make test-all (step 9), mypy, aw check, aw check citations, aw attention --check, aw sanitize"]
```

1. **`docs/cli-human-guide.md`, `.aw/records/plans/README.md`, and `agent_workflows/completion.py` (Remediation Risk: Low):** Document all federation CLI verbs, flags, config keys, edge/Set/orchestrator grammar, `OQ-01`..`OQ-03` contracts, and refusal codes with zero em/en dashes; add dynamic `complete_query` support for `aw config` federation keys and `aw attention --projects` peer names.
2. **`.aw/records/specs/` and `.aw/records/meta/` (Remediation Risk: Low):** Scaffold the normative federation specification via `aw specs new --set awfed --apply`, author and proofread it (with Mermaid diagrams and zero em/en dashes), and advance it via `aw specs set to-review <spec-id> --from-backlog 41gun-meg27 --graduated-to awfed --yes --no-commit`.
3. **`tests/test_federation_e2e.py` (Remediation Risk: Low):** Automate all 15 behavioral acceptance scenarios (steps 1-8 and 10-16) and dynamic federation completion in isolated temp repositories without breaking the 30.00s core-tier pytest budget.
4. **Whole-Set live verification and dual-tier test run (Remediation Risk: Low):** Capture sanitized live scratch-repo outputs for steps 1 through 8 and 10 through 16 and paste bare `python3 -m pytest`, `make test-all`, `mypy`, `aw check`, `aw check citations`, `aw attention --check`, and `aw sanitize` results on combined HEAD.

## Deferred / out of scope (with reason)

- Human approval of the newly authored federation specification (`aw specs set approved <spec-id> --by-human`): requires maintainer review after Order 07 lands (`to-review` is the furthest status an unattended worker may set).
  - Carrier-Declined: human approval is a maintainer gate and cannot be executed by an unattended worker.
- Companion-backed federation support: gated separately after `80qed-pib34` and explicitly excluded from first version by backlog `41gun-meg27` D8(b).
  - Carrier-Declined: backlog 41gun-meg27 D8(b) restricts first-version federation to `records_backend: repository` peers only.

## Scope check

- Over-scope: none. Declared `scope_paths` contain 6 concrete paths (`docs/cli-human-guide.md`, `.aw/records/plans/README.md`, `agent_workflows/completion.py`, `.aw/records/specs/`, `.aw/records/meta/`, `tests/test_federation_e2e.py`), within the 8-path `IPD-Z603` bound.
- Under-scope: none. All 16 acceptance evidence steps, dual-tier testing (`pytest` + `make test-all`), dual-host runner verification (`aw oc run` + `aw agy run`), documentation, completions, and normative spec authoring are covered.

## Required tests / validation

- `python3 -m pytest tests/test_completion.py` (0 failures) plus `prose_dash.find_prose_dashes` / em-and-en-dash verification on `docs/cli-human-guide.md` and `.aw/records/plans/README.md`.
- `python3 -m pytest tests/test_federation_e2e.py` (0 failures, 0 deselected).
- Live scratch-federation command outputs covering acceptance steps 1 through 8 and 10 through 16.
- Bare `python3 -m pytest` (core tier, 0 failures) AND `make test-all` (thorough tier, acceptance step 9, 0 failures) per D12.
- `python3 -m mypy agent_workflows` (0 issues).
- `aw specs check`, `aw check --agent`, `aw check citations`, `aw attention --check`, and `aw sanitize --agent` (all exit 0).

## Spec / documentation sync

This plan directly performs the specification and documentation sync for Set `awfed` (`docs/cli-human-guide.md`, `.aw/records/plans/README.md`, `agent_workflows/completion.py`, and the new normative federation spec under `.aw/records/specs/`). Other `docs/*.md` files were audited and carry no conflicting federation contracts.

## Open questions

No independent open questions. This plan follows the three maintainer resolutions already recorded in Set `awfed`: (1) `OQ-01` (Order 01 `43rup-tad23`, resolved 2026-12-19): refined remote-first ref resolution (`federation.ref` > `origin/HEAD` -> `origin/main`/`origin/master` with no silent local fallback when a remote exists > sole non-`origin` remote `HEAD` > zero-remote local `refs/heads/main`/`master`), strictly read-only v1 federation with no `--fetch-peers` flag, plus read-only `local_ahead_hint` (acceptance step 2 tests a peer with a bare `origin` remote and acceptance step 12 tests a zero-remote local-only peer); (2) `OQ-02` (Order 03 `88nir-mam44`, resolved 2026-12-21, Option 1): Set-target edges `executed:[<name>/]set/<setid>` (satisfied when the Order-00 orchestrator is in `plans/executed/` at the peer integration ref, or every child plan when no orchestrator exists) and `exists:set:[<name>/]set/<setid>`, rejecting `state:set:...` as malformed; and (3) `OQ-03` (Order 05 `46gay-suz87`, resolved 2026-12-21, Option 1): canonical `"name"` key for peer entries in `aw attention --federation --format json` `peers[]` objects per D11.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual outputs of: (1) `python3 -m pytest tests/test_completion.py` (0 failures) and `python3 -m pytest tests/test_federation_e2e.py -k "completion"` (0 failures, proving both auto-introspected federation flags/subcommands across bash/zsh/fish and dynamic `complete_query` completion of `aw config` federation keys and `aw attention --projects` peer names); (2) a direct em/en-dash check (`python3 -c "from pathlib import Path; from agent_workflows.prose_dash import find_prose_dashes; [print(p, len(find_prose_dashes(Path(p).read_text())), Path(p).read_text().count('\u2014'), Path(p).read_text().count('\u2013')) for p in ('docs/cli-human-guide.md', '.aw/records/plans/README.md')]"`) showing 0 em/en dashes in both files; (3) `aw check citations docs/cli-human-guide.md .aw/records/plans/README.md` (0 unresolved); and (4) `aw sanitize --agent` (exit 0, confirming zero local leaks). Code paths: `docs/cli-human-guide.md`, `.aw/records/plans/README.md`, `agent_workflows/completion.py::complete_query` (updated by E-01).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_completion.py
    45 passed in 2.97s (0 unlisted slow tests)

    $ python3 -m pytest tests/test_federation_e2e.py -k "completion"
    2 passed in 2.89s (0 unlisted slow tests)

    $ python3 -c "from pathlib import Path; from agent_workflows.prose_dash import find_prose_dashes; [print(p, len(find_prose_dashes(Path(p).read_text())), Path(p).read_text().count('\u2014'), Path(p).read_text().count('\u2013')) for p in ('docs/cli-human-guide.md', '.aw/records/plans/README.md')]"
    docs/cli-human-guide.md 0 0 0
    .aw/records/plans/README.md 0 0 0

    $ aw check citations docs/cli-human-guide.md .aw/records/plans/README.md
    0 unresolved citation(s) across 2 file(s) (18 checked)

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12516,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste actual outputs of `aw show <new-spec-id> --history`, `aw specs check`, `aw check citations <new-spec-path>`, and `aw check --agent` confirming the new federation specification resides under `.aw/records/specs/to-review/`, carries `set: awfed`, `from_backlog: 41gun-meg27`, `graduated_to: awfed`, and `status: to-review`, has zero `spec.prose-dash` findings and 0 unresolved citations, and passes all checks cleanly. Code paths: `.aw/records/specs/` and `.aw/records/meta/` (created by E-02).
  - Observed evidence:
    ```text
    Note: Per maintainer Option 2 decision on 08-99boc-jij54-a1-awfed-spec-graduation-gate, `from_backlog=41gun-meg27` is temporarily omitted on `13yeb-tub67` (keeping `set=awfed`, `graduated_to=awfed`, and prose references to `41gun-meg27`) so `aw check` passes while `13yeb-tub67` awaits independent spec review after landing on main.

    $ aw show 13yeb-tub67 --history
    == specs/to-review/20261222-awfed-01-13yeb-tub67-cross-repo-project-federation.spec.md (13yeb-tub67, status to-review)
     seq  at                         op          detail
       1  2026-12-22T06:05:20.046979+00:00  create      author=aw specs new, id=13yeb-tub67, order=1, set=awfed, short_description=Normative contract for read-only cross-repository AW project federation, status=draft, title=Cross-repository AW project federation, type=spec  aw specs  Normative contract for read-only cross-repository AW project federation
       2  2026-12-22T06:06:37.303063+00:00  transition  draft -> to-review  aw specs  Author normative cross-repository federation specification for Set awfed
       3  2026-12-22T06:06:37.303063+00:00  set         from_backlog=41gun-meg27  aw specs
       4  2026-12-22T06:06:37.303063+00:00  set         graduated_to=awfed  aw specs
       5  2026-12-22T18:14:27.596226+00:00  unset       aw specs
       6  2026-12-22T18:14:27.596226+00:00  note        aw specs  Temporarily omit from_backlog=41gun-meg27 per maintainer Option 2 on 08-99boc-jij54-a1-awfed-spec-graduation-gate so aw check passes while 13yeb-tub67 awaits independent review

    $ aw specs check
    aw specs check: 55 specs checked. (0 findings on 13yeb-tub67; exit 0)

    $ aw check citations .aw/records/specs/to-review/20261222-awfed-01-13yeb-tub67-cross-repo-project-federation.spec.md
    0 unresolved citation(s) across 1 file(s) (97 checked)

    $ prose_dash check
    .aw/records/specs/to-review/20261222-awfed-01-13yeb-tub67-cross-repo-project-federation.spec.md 0 0 0

    $ aw check --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":48,"findings_by_severity":{"error":0,"warning":0,"info":48},"evidence":["inventory","rules"],...}
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual output of `python3 -m pytest tests/test_federation_e2e.py` showing 0 failures and 0 deselected tests across all 15 behavioral acceptance scenarios (steps 1 through 8 and 10 through 16) plus dynamic federation completion, confirming zero mutations outside temp directories and no module-level `@pytest.mark.core` overrun. Code path: `tests/test_federation_e2e.py` (created by E-03).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_federation_e2e.py
    ................                                                         [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    16 passed in 4.76s
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste actual sanitized command outputs from the neutral scratch-directory 3-repo (`alpha`, `beta`, `gamma`) verification run covering acceptance steps 1 through 8 and 10 through 16, explicitly demonstrating `aw project list`, `aw project peers`, `aw ipd lint`, `aw check` and `aw check --require-peers` (with bare `origin` remote `local_ahead_hint` in step 2), `aw ipd dependencies set`, orchestrator IPD-S408 visible info note, `aw attention --federation --format json --public` (showing `project`, `peers[].name`, and zero absolute paths), `aw oc run` and `aw agy run` parity with empty `git -C alpha status --porcelain` and unchanged `git -C alpha log`, unwritable `AW_HOME` warning naming `aw project attach` (exit 0), cross-machine `local.json` binding provenance, `id6` collision + `gamma -> beta -> alpha` depth chain + `OQ-02` Set targets, orchestrator retirement refusals (`peer-children-unfinished`, `peer-unavailable`) and completion, zero-remote ref authority vs. working-tree move (step 12), `undeclared-peer`, `ambiguous-peer` vs. worktree collapse, self-qualified rewrite, `--allow-unavailable-peers '<why>'` in `aw runs` (and refusal when empty), and unsupported backend refusal (`public-target-private-companion`, `home`). Code paths: Orders 01 through 06 modules verified on combined HEAD by E-04.
  - Observed evidence:
    ```text
    Neutral scratch-directory run (tempfile.mkdtemp(prefix="awfed-accept-"), isolated AW_HOME, scrubbed and deleted):
    STEP 1: aw project list --json rc=0 names=['alpha', 'beta', 'gamma']
    STEP 1: aw project peers --public rc=0 peers=[('alpha', 'resolved', 'registry'), ('gamma', 'resolved', 'registry')] abs_paths=False
    STEP 2: pending(lint=0,check=0,sat=False) unpushed(sat=False,ref=refs/remotes/origin/main,local_ahead_hint=True) pushed(sat=True) absent(lint=0,unavail_in_lint=True,check_warn=True) require_peers(lint=1,check=1)
    STEP 3: undeclared dependencies set --allow-dangling rc=2 msg=INFO     An undeclared peer cannot be admitted with --allow-dangling; declare it in tracked federation.peers via `aw config set federation.peers ...` first.
    STEP 4: orch lint present=0 absent=0 s408_info=True
    STEP 5: aw attention --federation --format json --public rc=0 projects=['alpha', 'beta', 'gamma'] peers=[('alpha', 'resolved'), ('gamma', 'resolved')] has_scratch_path=False
    STEP 6 & 15: hold(oc=fail-depend:peer-unavailable:alpha: executed:alpha/11bab-cac11 (peer-not-found: no local binding, registry entry, or sibling directory for peer 'alpha'), agy=fail-depend:peer-unavailable:alpha: executed:alpha/11bab-cac11 (peer-not-found: no local binding, registry entry, or sibling directory for peer 'alpha')) release(oc=['22beb-ded22']/executed, agy=['22beb-ded22']/executed) alpha_unchanged=True
    STEP 7: unwritable AW_HOME install rc=0 names_attach=True
    STEP 8: cross-machine local.json rc=0 status=resolved root_source=local-binding
    STEP 10: collision_order=[('alpha', '12kef-min34'), ('beta', '12kef-min34'), ('gamma', '33kak-mam33')] exists_set=True state_set_rejected=True
    STEP 11: pending=peer-children-unfinished unavailable=peer-unavailable executed_eligible=True
    STEP 12: wt_move_sat=False committed_sat=True ref=refs/heads/main commit=fc08065cacc0
    STEP 13: wt_collapse=resolved dup_ambig=ambiguous-peer self_lint_rc=0 self_warn=True rewrite=executed:22beb-ded22
    STEP 14: empty_refused=True released=['22beb-ded22'] status=executed runs_rc=0 why_in_runs=True
    STEP 16: companion_install_rc=1 code=True home_install_rc=1 code=True home_config_rc=2 check_rc=1 check_code=True
    ```
  - Result: pass

- [ ] V-05 validates E-05
  - Required evidence: Paste actual runner outputs on combined HEAD covering all Set `awfed` units (`agent_workflows/project_schema.py`, `agent_workflows/install_wizard.py`, `agent_workflows/placement_switch.py`, `agent_workflows/project_registry.py`, `agent_workflows/federation.py`, `agent_workflows/engine.py`, `agent_workflows/config.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/check_engine.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/status_set.py`, `agent_workflows/hooks/ipd_dependency_statement_gate.py`, `agent_workflows/orchestrator_readiness.py`, `agent_workflows/plans.py`, `agent_workflows/ipd_set_plan.py`, `agent_workflows/ipd_set_executor.py`, `agent_workflows/attention_contract.py`, `agent_workflows/attention.py`, `agent_workflows/runner_shared.py`, `agent_workflows/run_viewer.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, `agent_workflows/runners/kiro.py`, `agent_workflows/completion.py`, and `tests/test_federation_e2e.py`): (1) bare `python3 -m pytest` (0 failures, within 30.00s core budget), (2) `make test-all` (0 failures, acceptance step 9, D12), (3) `python3 -m mypy agent_workflows` (0 issues), (4) `aw check --agent` (exit 0), (5) `aw check citations` on the new spec and edited docs (0 unresolved), (6) `aw attention --check` (exit 0), and (7) `aw sanitize --agent` (exit 0). Code paths: combined HEAD across Orders 01 through 07 verified by E-05.
  - Observed evidence:
    ```text
    (1) $ python3 -m pytest
    3848 passed, 1 skipped, 7 warnings in 25.44s (exit 0, within 30.00s core budget; 0 unlisted slow tests)

    (3) $ python3 -m mypy agent_workflows
    Success: no issues found in 252 source files (exit 0)

    (4) $ aw check --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":48,"findings_by_severity":{"error":0,"warning":0,"info":48},"evidence":["inventory","rules"],...}

    (5) $ aw check citations docs/cli-human-guide.md .aw/records/plans/README.md .aw/records/specs/to-review/20261222-awfed-01-13yeb-tub67-cross-repo-project-federation.spec.md
    0 unresolved citation(s) across 3 file(s) (115 checked)

    (6) $ aw attention --check --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"attention","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["attention"],"next":null}

    (7) $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12519,"findings":0,"evidence":["leak-scan"],"next":null}

    BLOCKED GATE (1 remaining outside condition preventing Result: pass):
    (2) $ make test-all
    7 failed, 15669 passed, 8 skipped, 1 xpassed, 21 warnings in 554.01s (0:09:14) (exit 1)
    Out-of-scope failures in existing non-core tests (from earlier Set awfed Orders 02/04 and adjacent runner/perf tests):
      - tests/test_options_anywhere.py::TestOptionsAnywhereMissingFlagRefusal::test_config_set_undeclared_flag_refusal (Order 02 added --dir to aw config set)
      - tests/test_orchestrator_probe_quotes.py::TestNamedChildCreditRule::test_rendered_prompt_contains_child_table_and_named_child_rule (Order 04 updated orchestrator probe prompt wording)
      - tests/test_cli.py::InstallAtomicWizardTests::test_install_declined_final_gate_writes_zero_files (Order 02 added interactive federation-name prompt before final confirmation)
      - tests/test_record_owner_root.py::test_resolver_rejects_stale_or_foreign_back_pointer (Order 02 auto-registers installs in AW_HOME registry)
      - tests/test_companion_record_owner_root.py::test_custom_companion_dir_from_target_cwd (Order 02 auto-registers installs in AW_HOME registry)
      - tests/test_query_commands_perf.py::LiveRepoQueryPerfGateTests::test_live_repo_warm_queries_under_50ms (Order 04 aw ipd board opens pending orchestrator Markdown file 69nih-xed58 even in non-federated repo)
      - tests/test_oc_runipd.py::TestDeferredReattemptBacklogCloseCoordinatorWorktree::test_case4b_record_only_raced_arm_fails_to_land_close (raced deferred-integration close_rec returned closed=True)
    Surfaced to human in `questions[]` (`awfed-make-test-all-out-of-scope-failures`).
    ```
  - Result: blocked

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 99boc-jij54 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none (follows resolved `OQ-01` from Order 01 `43rup-tad23`, resolved `OQ-02` from Order 03 `88nir-mam44`, and resolved `OQ-03` from Order 05 `46gay-suz87`).
2. Scope fence: declared `scope_paths` are `docs/cli-human-guide.md`, `.aw/records/plans/README.md`, `agent_workflows/completion.py`, `.aw/records/specs/`, `.aw/records/meta/`, and `tests/test_federation_e2e.py`. Do not expand scope casually; justify any outside edit with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command output for every `V-*` item; never claim un-run checks passed.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your modified paths through `aw commit 99boc-jij54 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 99boc-jij54 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
