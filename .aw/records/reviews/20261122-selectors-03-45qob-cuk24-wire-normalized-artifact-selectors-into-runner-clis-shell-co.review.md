---
subject: 45qob-cuk24
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/45qob-cuk24.jsonl; use aw show 45qob-cuk24; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 45qob-cuk24

## Round 1

This review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261124T195133Z-1320375`). The target plan `.aw/records/plans/pending/20261122-selectors-03-45qob-cuk24-wire-normalized-artifact-selectors-into-runner-clis-shell-co.ipd.md` was committed and clean (last touched by `f5a2c87e6`), so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author` reported the plan conforming (size `[medium]`). The review read spec `12com-duv52`, the sibling plans `97dup-pot89` and `13nor-yaz62` (both `reviewed`, `go-pending-approval`), and the code paths the plan names, and measured parser behavior with narrow `argparse` and `complete_query` checks. No test suite was run.

### Step T

1. Yes; the plan adds public selector flags to `aw oc run`/`review` and `aw agy run`/`review`, removes `-p` from `aw agy exec`, and changes completion and docs.
2. Partly; it changes which artifacts a run queues (the queue build in `runner_shared.py`), but no commit, worktree, merge, or sandbox code.
3. Yes; after review it has 5 E-items across 7 production modules, 7 test files, and 3 docs.
4. Yes; `- Scope-Paths:` now lists every touched file (the original omitted `runner_shared.py`, `selectors.py`, the spec, 6 test files, `tools/README.md`, and `CHANGELOG.md`).
5. Yes; a filter that silently fails to apply, or applies after the queue freezes, would execute artifacts the operator meant to exclude.

AW-TIER: standard

### Step R1

- Checked: how `aw oc run`/`review` and `aw agy run`/`review` reach the drivers (`cli.py` around lines 21359-21372, `expand_host_review_argv` line 21045), where the queue is built (`runner_shared._initialize_run_core_once` line 40571, `expand_selectors` line 18194), the driver `start`/`resume` parsers (oc lines 5022/5203, agy lines 4184/4358), and `agy_run.py`'s parser.
- Found that registering flags on the drivers alone would parse and then ignore them, because the queue is built in `runner_shared.py`, which the plan never named (`PR-001`); that `add_selector_args` with types fails on both drivers with `argument -t/--type/--tree: conflicting option string: --type`, because the runner already owns a run-type `--type` with a different vocabulary (spec `76hik-sih74` Section 2.1) (`PR-002`); that `agy_run.py` is the `aw agy exec` one-shot prompt runner with no queue, so E-01 wiring selectors into it was wrong (`PR-003`); and that the driver parsers use `allow_abbrev=True`, so the new long flags make `--st`, `--sta`, `--se`, `--da`, `--c`, `--mo`, and `--mod` ambiguous (`PR-004`).

### Step R2

- Checked: E/V bijection, dependency order, `- Item-Dependencies: executed:13nor-yaz62`, each V-item's test home, the validation commands, and the gate.
- Found that E-01 bundled three modules and E-04 bundled tests with validation, that no item named a file:line, test class, or test command (`PR-008`); that the validation omitted `-o addopts=""`, the bare core gate, `aw sanitize --agent`, `aw specs check`, and several test files the changes touch (`PR-009`); and that the gate lacked the full execution contract and the `aw ipd finalize 45qob-cuk24` sentence (`PR-009`).

### Step R3

- Checked: the `resume` path (`refuse_frozen_flags_on_resume`, `runner_shared.py` line 21218, called at oc line 5975 and agy line 4746) and the empty-result rules (`EmptyStatusSelection` line 309, `DriverError` exits 2).
- Found that the plan never said where the filter sits relative to the draft gate and dependency closure, what an emptied queue reports, or what happens on `resume` (`PR-005`). Measured: `resume RUN -p high` already exits 2 with `unrecognized arguments`, which is the right refusal for a frozen queue.

### Step R4

- Checked: completion for the runner leaves, `_is_status_position` (line 1084), the latency test (`tests/test_completion.py` around line 1369), and `command_surface.py` `legacy_flags`.
- Found that `complete_query` returns `[]` for `aw oc run --`, `aw agy run --`, `aw oc review --`, and `aw agy exec --` because these are REMAINDER forwarders, and that building the driver parser at completion time costs about 210 to 320 milliseconds (plus about 1.3 seconds to import `runner_shared` cold) against a 250 millisecond test bound (`PR-006`); that `_is_status_position` does not know the R-02 canonical `--not-status` (`PR-006`); and that the `legacy_flags` tuples for `specs set`, `group`, `rename`, and `set` will name flags `13nor-yaz62` renames, which two parity tests assert against the parser (`PR-007`).

### Step R7

- Checked: `13nor-yaz62` (Order 02) owns every non-runner surface, `dest_prefix`, `selector_records`, and the `find -p` change in `tests/test_record_builder_slow.py`, and tells this plan to advertise `--new-date` and `--history-date`; `97dup-pot89` (Order 01) leaves the `ValueError`-to-exit-2 mapping to callers; `17vin-nan46` (Set `cliverbs`) depends on this plan.
- Found that this plan's Scope line claimed `tests/test_record_builder_slow.py`, which `13nor-yaz62` now owns (`PR-010`), and that the completions and docs had to name the post-`13nor-yaz62` spellings (`PR-010`).

### Step S5

- Checked: `## Open questions` read "None". The runner `--type` collision is a public-interface question, but repository evidence settles it: the runner `--type` is shipped behavior of the approved spec `76hik-sih74` Section 2.1, used by `tests/test_spec_review_dispatch.py` and `tests/test_typed_queue_entries.py`, and `13nor-yaz62` D-4 already set the `include_types=False` precedent for a command owning its own type flag. It is recorded as decision `D-1` with a spec amendment in E-05, and a non-gating question in the outcome file lets the maintainer overrule it.
- Every other finding was settled from repository evidence.

### Pass 2

- Re-checked the complete revised plan: front matter (Concern, Scope, Scope-Paths, Short-Description, watermark `05`), the common rules, `E-01..E-05`, Step 0, Findings, Proposed changes and its Mermaid flowchart, Deferred, Scope check, Required tests, Spec sync, Open questions, `V-01..V-05`, and the gate.
- Verified `5/5` E/V bijection, unchanged checkbox and execution states, no `E-NEW` leaves, no em or en dashes, `aw ipd sync` reporting nothing to sync, and `aw ipd lint --phase review-finalize` reporting only the advisory `IPD-Z603` path-count note.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R1 / Missing queue seam | agent_workflows/runner_shared.py:40571, ~40647, ~40667 (`_initialize_run_core_once`, `resolve_run_types`, `expand_selectors_fn`); oc_runipd.py:1948, agy_runipd.py:2219 | The queue is built in `runner_shared.py`, absent from the plan, so driver-only wiring would parse the flags and never filter. | C:Med; U:Low; S:Med; Overall:Med | fixed | New E-01 places `filter_records` right after `expand_selectors_fn` and before the draft gate, freezes `options.selector_filter`, and adds `runner_shared.py` to Scope-Paths. |
| PR-002 | HIGH | IN-SCOPE | R1 / `--type` collision | measured `argument -t/--type/--tree: conflicting option string: --type` on both drivers; runner_shared.py:~19266 (`--type`, `RUN_TYPE_CHOICES`); spec `76hik-sih74` Section 2.1; spec `12com-duv52` R-06, AC-03 | The runner already owns a repeatable run-type `--type` with a different vocabulary, so the full builder cannot be registered. | C:Low; U:Med; S:Low; Overall:Low | fixed | E-02 uses `add_selector_args(start, include_types=False)` and keeps the runner `--type` (D-1); E-05 amends `12com-duv52` R-06/AC-03; spec added to Scope-Paths. |
| PR-003 | HIGH | IN-SCOPE | R1 / `agy_run.py` misread | agent_workflows/agy_run.py:197-200 (`--prompt`/`-p`, dest `prompt_target`), 656 (external `agy -p`); cli.py `aw agy exec` forwarder; `4579ba873` (added 2026-08-28, after `v1.3.0-rc.1`) | `agy_run.py` is the `aw agy exec` one-shot runner, not a queue runner; it needs only the `-p` release, and 17 test uses plus `tools/README.md` use `-p`. | C:Low; U:Low; S:Low; Overall:Low | fixed | E-03 drops `-p`, keeps the external `agy -p`, migrates `tests/test_agy_run.py`, `tests/test_agy_tools_graduation.py:135,154`, and `tools/README.md:35,42`; no alias (unreleased). |
| PR-004 | MEDIUM | IN-SCOPE | R1 / Abbreviation ambiguity | measured `ambiguous option: --sta could match --stall-timeout, --status`; driver `build_parser` `allow_abbrev=True` | New long flags make seven existing prefixes ambiguous on the drivers. | C:Low; U:Low; S:Low; Overall:Low | fixed | E-02 records the accepted behavior change (no test, doc, or workflow uses those prefixes) and declines `allow_abbrev=False` as out of scope (Deferred, Carrier-Declined). |
| PR-005 | MEDIUM | IN-SCOPE | R3 / Filter semantics | runner_shared.py:309 (`EmptyStatusSelection`), 19723 (`RunFlagRefusal`), 21218 (`refuse_frozen_flags_on_resume`); measured `resume RUN -p high` exit 2 | No placement relative to the draft gate and dependency closure, no empty-result rule, and no resume rule. | C:Low; U:Low; S:Med; Overall:Low | fixed | E-01 fixes placement, empty-result exit 0 for `reviews` and exit 2 otherwise with a filter summary, `ValueError` to exit 2; E-02 keeps selector flags off `resume`. |
| PR-006 | MEDIUM | IN-SCOPE | R4 / Runner completion | measured `complete_query(["aw","oc","run","--"])` returns `[]`; oc import plus `build_parser` 210-320 ms; tests/test_completion.py:~1369 (250 ms bound); completion.py:1084 (`_is_status_position`) | Runner flags cannot be introspected, building the driver parser breaks the latency bound, and `--not-status` is not a status position. | C:Low; U:Med; S:Low; Overall:Low | fixed | E-04 adds a static runner flag list from a `selectors` spellings constant, wires it into the generators, adds `--not-status`, and keeps the latency test unchanged. |
| PR-007 | MEDIUM | IN-SCOPE | R4 / Stale `legacy_flags` | agent_workflows/command_surface.py:597, 616, ~740, ~1847; tests/test_specs_evidence_gate_parity.py:724-743; tests/test_group_verb_policy.py:1036-1043 | After `13nor-yaz62`, the `specs set`, `group`, `rename`, and `set` declarations name renamed or missing option strings, and two tests assert them against the parser. | C:Low; U:Low; S:Low; Overall:Low | fixed | E-04 updates the four tuples to `--history-date` and `--new-date` and runs both parity tests. |
| PR-008 | MEDIUM | IN-SCOPE | R2 / Step granularity | original E-01 (three modules), E-04 (tests plus validation); no file:line or test names | Items were too coarse for a modest executor and named no tests. | C:Low; U:Low; S:Low; Overall:Low | fixed | Rewritten as five items with common rules, file:line anchors, named `@pytest.mark.core` test classes, and one V-item each. |
| PR-009 | LOW | IN-SCOPE | S7 / Validation and gate | original validation (no `-o addopts=""`, no bare gate, bare `aw sanitize`); one-sentence gate | Validation missed touched test files and the core gate; the gate lacked the execution contract. | C:Low; U:Low; S:Low; Overall:Low | fixed | Required tests list every touched test file, the bare `python3 -m pytest`, mypy on seven modules, `aw specs check`, `aw attention --check`, and `aw sanitize --agent`; gate copied from the Set's contract with `aw ipd finalize 45qob-cuk24`. |
| PR-010 | LOW | IN-SCOPE | R7 / Sibling alignment | `13nor-yaz62` E-04 (owns `tests/test_record_builder_slow.py`), E-08 (`--new-date`), E-09 (`--history-date`), Spec sync | Scope claimed a file `13nor-yaz62` owns, and the completions and docs did not name the post-`13nor-yaz62` spellings. | C:Low; U:Low; S:Low; Overall:Low | fixed | Dropped the file; E-04 and E-05 name `--paths`, `--short`, `--details`/`--desc`, `--new-date`, and `--history-date`. |
| PR-011 | LOW | IN-SCOPE | Docs home | docs/cli-output-contract.md Sections 1-15 (last at line 564); tests/test_docs_test_citations.py; CHANGELOG.md:7 | The docs item named no section, and the release notes had no entry for renamed public flags. | C:Low; U:Low; S:Low; Overall:Low | fixed | E-05 adds Section 16 with the flag table, grammar, exceptions, renames, and exemptions, plus one `CHANGELOG.md` bullet. |
| PR-012 | LOW | IN-SCOPE | Plan size | `aw ipd lint` advisory `IPD-Z603` (17 work Scope-Paths) | The hardened plan exceeds the path-count guidance. | C:Low; U:Low; S:Low; Overall:Low | deferred | Advisory only; each production change carries its own test file, and each E-item names its files. Scope check records it. |

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `Concern`, `Scope`, `Scope-Paths`, `Short-Description` | Selectors wired into three driver modules, 9 paths | Queue seam, `include_types=False`, `agy exec --prompt`, spec amendment, exclusions; 18 paths | PR-001, PR-002, PR-003, PR-010 |
| Task group 1 | One E-01 for three modules | Common rules; E-01 queue seam; E-02 driver registration; E-03 `agy exec --prompt` | PR-001 to PR-005, PR-008 |
| Task group 2 | E-02 completion, E-03 docs, E-04 tests and validation | E-04 completion and `legacy_flags`; E-05 spec, docs, changelog, parity tests, validation | PR-006, PR-007, PR-011 |
| Step 0, Findings, Proposed changes | Three conventions, one finding, four lines | Measured forwarding, queue, vocabulary, and sibling facts; five findings; five steps and a Mermaid dependency flowchart | PR-001, PR-002, technical writing standard requirement 12 |
| Deferred, Scope check | One carrier; "none" | Runner `-t/-T` and `allow_abbrev` declined with reasons; size advisory | PR-002, PR-004, PR-012 |
| Required tests, V-01..V-05 | Five test files, bare `aw sanitize` | Every touched test file, bare core gate, `aw specs check`, `aw sanitize --agent`, named test classes per V-item | PR-009 |
| Open questions, gate | "None"; one sentence | D-1 rationale; full execution contract | PR-002, PR-009 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How do the runners take a type selector? | Keep the runner's run-type `--type`; register selectors with `include_types=False`; amend `12com-duv52` R-06/AC-03 | Rename the runner `--type` (rejected: breaks approved spec `76hik-sih74` 2.1 and shipped tests); add only `-T`/`--not-type` (rejected: no requester, a second type vocabulary) | PR-002; `13nor-yaz62` D-4 partition precedent | yes |
| D-2 | Where is the filter applied? | In `runner_shared._initialize_run_core_once`, after `expand_selectors_fn` and before the draft gate and dependency closure | In each driver (rejected: two copies); after the closure (rejected: would drop requested prerequisites) | PR-001, PR-005 | yes |
| D-3 | How are runner flags completed? | Static list from a `selectors` spellings constant | Build the driver parser at completion time (rejected: breaks the 250 ms bound) | PR-006 measurements | yes |
| D-4 | Does `aw agy exec` keep a `-p` alias? | No | Hidden alias (rejected: unreleased flag, and it would keep the collision) | PR-003; `4579ba873` postdates `v1.3.0-rc.1` | yes |
| D-5 | Are the new prefix ambiguities on the drivers acceptable? | Yes, documented | `allow_abbrev=False` on the drivers (rejected: out of scope) | PR-004 | yes |


## Round 2

This Round 2 re-review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261204T051842Z-4142160`) after `45qob-cuk24` was demoted from `approved` to `to-review` (`[stale-review]`, hundreds of commits elapsed including the `m0001` metadata-v2 cutover `5079765c0`, delegated parser completion `d2e6a99cb`, and runner prompt flags `e8be54fe0`). The target plan `.aw/records/plans/pending/20261122-selectors-03-45qob-cuk24-wire-normalized-artifact-selectors-into-runner-clis-shell-co.ipd.md` was committed and clean at `044b7b017e`, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author` reported conforming (0 errors, 0 warnings, 1 advisory `IPD-Z603`). The review statically inspected spec `12com-duv52`, sibling plans `58saq-qas76`, `97dup-pot89` (Round-2 `reviewed`), and `13nor-yaz62` (Round-2 `reviewed`), every cited production module, doc, and test file, and ran narrow Python probes against live `cli._build_parser()`, `oc_runipd.build_parser()`, `agy_runipd.build_parser()`, `completion.complete_query()`, and `command_surface.get_all_declarations()`. No test suite was run.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `Scope`, `Goal`, Goal Mermaid | Static runner completion list via `selectors` spellings constant | Delegated `_attach_delegated_subtrees` introspection plus `_is_status_position` | PR-014, technical writing standard Req 12 |
| Common rules, `E-01`, `V-01` | `parse_selector_namespace(args)`, unspecified `selector_filter` serialization, inline `- Priority:` fixture note, stale line anchors | `parse_selector_namespace(args, include_types=False)`, `not spec.is_empty`, JSON-serializable `selector_filter`, pre-empty and `DriverError` guards, `RecordBuilder` `metadata_schema: 2` fixtures, `--type spec` non-leak test, live symbol/line anchors | PR-013, PR-016, PR-017 |
| `E-02`, `V-02` | Stale line anchors; Round 1 abbreviation list | Live symbol/line anchors; re-measured newly-ambiguous prefixes (`--c`, `--mo`, `--mod`, `--se`, `--st`, `--sta` on both drivers plus `--da` on `oc_runipd`) | PR-017, PR-019 |
| `E-03`, `V-03` | Only lines 35 and 42 in `tools/README.md`, "around 393" in `test_agy_run.py`, broad `-p` grep | All four `aw agy exec -p` lines in `tools/README.md` (35, 42, 43, 46), exact lines in `test_agy_run.py` (incl. 392, 408) and `test_agy_tools_graduation.py`, targeted `agy exec.*-p\b` grep | PR-015 |
| `E-04`, `V-04`, Proposed changes Mermaid | Duplicate static runner completion list + `selectors.SELECTOR_FLAG_SPELLINGS` | Rely on shipped `_attach_delegated_subtrees` (`--scope-ack agent_workflows/selectors.py`), extend `_is_status_position` for `--not-status`, runner leaves (excluding `agy exec`), and `13nor-yaz62` selecting verbs; run `DelegatedAndFlagCompletionTests` | PR-014, PR-017 |
| `E-05`, `V-05` | Conditional `aw specs note`, Section 15 at line 564, unspecified fixture format | Mandatory `aw specs note 12com-duv52` with `--scope-reason .aw/records/meta/12com-duv52.jsonl`, Section 15 at line 599, `RecordBuilder` `metadata_schema: 2` parity fixture, 0-match dash check | PR-017, PR-019 |
| Step 0, Findings, `Scope check`, `Spec / documentation sync`, `Approval and execution gate` | Legacy `- Scope-Paths:` / `- Status:` / `- Item-Dependencies:` references and pre-`d2e6a99cb` completion notes | `metadata_schema: 2` field names (`scope_paths`, `status: approved`, `item_dependencies`), `d2e6a99cb` delegated-completion facts, `97dup-pot89`/`13nor-yaz62` Round-2 contracts, `--scope-ack`/`--scope-reason` guidance | PR-013, PR-014, PR-017 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

1. Yes; the plan adds public selector flags to `aw oc run`/`review` and `aw agy run`/`review`, removes `-p` from `aw agy exec`, extends status completion, and updates `docs/cli-output-contract.md` and `CHANGELOG.md`.
2. Partly; it narrows runner queue construction in `agent_workflows/runner_shared.py::_initialize_run_core_once`, with no commit, worktree, merge, or sandbox edits.
3. Yes; 5 E-items spanning 6 modified production modules (plus `selectors.py` acked), 7 test files, 1 spec + metadata note, and 3 docs.
4. Yes; `scope_paths` in `.aw/records/meta/45qob-cuk24.jsonl` covers every modified file except `.aw/records/meta/12com-duv52.jsonl` (explicitly called out for `--scope-reason`), and unmodified `agent_workflows/selectors.py` is explicitly called out for `--scope-ack`.
5. Yes; omitting `include_types=False` on `parse_selector_namespace` would break every runner `--type` sweep, and failing to serialize `options["selector_filter"]` would crash queue freezing.

AW-TIER: standard

### Step R1

- Checked: live `agent_workflows/runner_shared.py::_initialize_run_core_once` (line 42354), `lookup_manifest_artifact` (line 17707), `RUN_TYPE_CHOICES` (line 18008), `register_run_policy_flags` (line 20121, `--type` at line 19641, `--prompt` at line 20275), `oc_runipd.py::build_parser` (lines 5007/5139/5188), `agy_runipd.py::build_parser` (lines 4177/4331/4351), `agy_run.py::build_parser` (lines 197-203, external `agy -p` line 660), `cli.py::expand_host_review_argv` (line 21234, verified with `-p high` -> `['reviews', '-p', 'high', ..., '--action', 'review']`), `completion.py::_attach_delegated_subtrees` (lines 266-399) and `_is_status_position` (line 1594), `command_surface.py` (all 192 declarations), `docs/cli-output-contract.md` (Section 15 ends at line 599), `CHANGELOG.md`, and `tools/README.md`.
- Found: `E-01` omitted `include_types=False` when calling `parse_selector_namespace`, which would leak the runner's `args.types` (`RUN_TYPE_CHOICES`) into `SelectorSpec.types` (`PR-013`); `E-04` prescribed a static runner candidate list and a new `selectors.SELECTOR_FLAG_SPELLINGS` constant that commit `d2e6a99cb` (`_attach_delegated_subtrees`) already superseded (`PR-014`); `E-03` missed two `aw agy exec ... -p` examples in `tools/README.md` (lines 43 and 46) and line 408 in `tests/test_agy_run.py` (`PR-015`); and line anchors plus metadata-v2 (`m0001`) conventions drifted across the plan (`PR-017`).

### Step R2

- Checked: 5/5 E/V bijection, dependency order (`E-04` now depends on `E-02, E-03` because `SelectorCompletionTests` asserts `agy exec` drops `-p`), test markers across all 16 validation suites (`tests/test_completion.py` carries `@pytest.mark.slow` on one test; `-o addopts=""` runs all named suites while bare `python3 -m pytest` runs the core/default gate), `SelectorQueueFilterTests` and parity test fixture builders (`RecordBuilder`), and `V-01..V-05` evidence demands.
- Found: `options["selector_filter"]` must be explicitly serialized to JSON-safe `dict[str, list[str]]` before `atomic_write_json` (`PR-016`), `tools/README.md` lines 469 and 561 contain pytest `-p` flags so V-03's grep must target `agy exec.*-p\b` (`PR-015`), and `SelectorQueueFilterTests` plus parity tests must build `metadata_schema: 2` fixtures via `RecordBuilder` instead of legacy `- Priority:` inline bullets (`PR-016`, `PR-019`).

### Step R3

- Checked: `resume` refusal, empty-queue vs filter-emptied-queue distinction, unresolved manifest id handling, and `aw agy exec -s` vs status completion.
- Found: `E-01` must guard its filter-emptied error on `queue_ids` having been non-empty before filtering and catch `DriverError` / empty `"file"` around `lookup_manifest_artifact` so unresolved ids remain for downstream refusal (`PR-016`); `E-04` `_is_status_position` must explicitly exclude `agy exec` (where `-s` is `--session-id`) when adding runner leaves (`PR-014`).

### Step R4

- Checked: live `complete_query` latency (`102.0ms` cold for `oc run --p`, `0.0ms` cached for subsequent queries), `DelegatedAndFlagCompletionTests` (lines 3468-3661), `_is_status_position` (line 1594), and all 192 `command_surface.py` declarations against `cli._build_parser()`.
- Found: `complete_query` already completes all delegated runner flags via `_attach_delegated_subtrees`, while `_is_status_position` fails on `--not-status` (`['88xer-zeq68']`), `oc run -s` (`['audit']`), `agy review -S` (`[]`), and `show`/`group`/`rename`/`archive`/`set` (`[]`) (`PR-014`); all 192 `command_surface.py` declarations currently match the parser, with `specs set`, `rename`, `group`, and `set` requiring post-`13nor-yaz62` updates in E-04.

### Step R5

- Checked: operator ergonomics (distinct error for filter-emptied queue, `--type` non-leak, accurate `--help` and `docs/cli-output-contract.md` Section 16), zero em/en dashes across `docs/cli-output-contract.md`, `CHANGELOG.md`, and `tools/README.md`, and `tests/test_docs_test_citations.py` / `tests/test_cli_agent_protocol_doc.py` constraints.
- Found: no additional gaps beyond `PR-013..PR-019`.

### Step R6

- Checked: 5 E-items and 17 declared work `scope_paths` (16 modified + `agent_workflows/selectors.py` acked, plus `.aw/records/meta/12com-duv52.jsonl` via `--scope-reason`). Advisory `IPD-Z603` remains accepted with cohesion rationale; each E-item owns a single concern and its matching V-item names every unit covered.

### Step R7

- Checked: sibling plans `97dup-pot89` (Order 01, Round-2 `reviewed`), `13nor-yaz62` (Order 02, Round-2 `reviewed`), and orchestrator `58saq-qas76` (Order 00, `to-review`), plus spec `12com-duv52` (`to-review`).
- Found: `97dup-pot89` Scope check explicitly required `45qob-cuk24` to pass `include_types=False` to `parse_selector_namespace` (`PR-013`, fixed in `45qob-cuk24`); `13nor-yaz62` E-08/E-09 rename `specs set --date` and `group`/`rename --date` without updating `command_surface.py` `legacy_flags` (leaving a temporary `specs set` declaration mismatch between Order 02 and Order 03 that `45qob-cuk24` E-04 closes idempotently; `PR-018` reported out-of-scope); `58saq-qas76` line 56 still says `45qob-cuk24` "adds static runner completion flags", which should be refreshed when `58saq-qas76` is re-reviewed (`PR-018` reported out-of-scope); and spec `12com-duv52` remains `to-review` (noted in `Spec / documentation sync`).

### Step S5

- Checked: `## Open questions` and every Round 2 finding under the askme three-way sort. Round 1 decision `D-1` (keeping runner `--type` with `include_types=False`) was already approved by the maintainer on 2026-11-27 and codified across `97dup-pot89` and `58saq-qas76`. Every Round 2 finding (`PR-013` through `PR-019`) is settled deterministically from live code, tests, and sibling plans; zero blocking or non-blocking human questions remain (`questions: []` in the outcome JSON).

### Pass 2

- Re-read the complete revised plan (lines 1-216): verified front matter unchanged (`id: 45qob-cuk24`, `status: to-review`), all H2 headings in original order, `5/5` E/V bijection intact with all checkboxes `- [ ]`, all `Execution state: pending`, all `Result: pending`, both Mermaid diagrams accurate to the revised architecture and dependency graph, zero em/en dashes, zero bare `path:line` citations, and `aw ipd lint --phase review-finalize` conforming (0 errors, 0 warnings, 1 advisory `IPD-Z603`).
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-013 | HIGH | IN-SCOPE | R1 / R7 `include_types=False` on parse | `97dup-pot89` E-01 & Scope check (`parse_selector_namespace(args, *, include_types=True)`); `agent_workflows/runner_shared.py::register_run_policy_flags` line 19641 (`--type` uses `dest="types"`) | E-01 called `parse_selector_namespace(args)` without `include_types=False`, which would read the runner's `args.types` (`RUN_TYPE_CHOICES`) into `SelectorSpec.types` and break `--type` sweeps. | C:Low; U:Low; S:Low; Overall:Low | fixed | E-01, common rules, Step 0, Findings, and V-01 now mandate `parse_selector_namespace(args, include_types=False)`, `not spec.is_empty`, and a `reviews --type spec` non-leak test. |
| PR-014 | HIGH | IN-SCOPE | R1 / R4 Superseded completion design | commit `d2e6a99cb`; `agent_workflows/completion.py::_attach_delegated_subtrees` (lines 266-399), `_is_status_position` (line 1594); `tests/test_completion.py::DelegatedAndFlagCompletionTests` (lines 3468-3661); live `complete_query` measurements | Delegated runner flag completion already works via `_attach_delegated_subtrees`, so adding a static runner candidate list and `selectors.SELECTOR_FLAG_SPELLINGS` would duplicate it; meanwhile `_is_status_position` lacks `--not-status`, runner leaves (excluding `agy exec -s`), and `13nor-yaz62` selecting verbs. | C:Low; U:Low; S:Low; Overall:Low | fixed | Rewrote E-04, Goal/Scope/Mermaid, Step 0, Findings, and V-04 to rely on `_attach_delegated_subtrees` (`--scope-ack agent_workflows/selectors.py`), extend `_is_status_position` across all selector-bearing leaves while excluding `agy exec`, and run `DelegatedAndFlagCompletionTests`. |
| PR-015 | MEDIUM | IN-SCOPE | R1 / R2 Missed `-p` callers & grep | `tools/README.md` lines 35, 42, 43, 46 (plus pytest `-p` on lines 469, 561); `tests/test_agy_run.py` lines 82-151, 392, 408; `tests/test_agy_tools_graduation.py` lines 135, 137, 154, 155; `agent_workflows/agy_run.py` line 660 | E-03 omitted `tools/README.md` lines 43 and 46 (which would fail V-03), misstated `test_agy_run.py` line 408, and V-03's broad `-p` grep would match pytest `-p` lines. | C:Low; U:Low; S:Low; Overall:Low | fixed | E-03 lists all four `tools/README.md` lines and exact test/source lines; V-03 greps `agy exec.*-p\b` for zero matches. |
| PR-016 | MEDIUM | IN-SCOPE | R2 / R3 JSON freeze & filter guards | `agent_workflows/runner_shared.py::_initialize_run_core_once` lines 42451, 43240, 43292 (`atomic_write_json`); `tests/record_builder.py::RecordBuilder.plan`; `tests/test_oc_runipd.py::_repo_with_statuses` line 5005 | `SelectorSpec` date/mtime/ctime hold non-JSON objects; empty-result check needed a pre-empty guard and `DriverError` catch on `lookup_manifest_artifact`; E-01 cited legacy inline `- Priority:` fixtures instead of `RecordBuilder` `metadata_schema: 2` logs. | C:Low; U:Low; S:Low; Overall:Low | fixed | E-01 and V-01 specify JSON-serializable `dict[str, list[str]]` for `options["selector_filter"]`, pre-empty and unresolved-id guards, and `RecordBuilder` `metadata_schema: 2` fixtures. |
| PR-017 | MEDIUM | IN-SCOPE | R1 / R2 / P `m0001` metadata-v2 & anchor drift | commit `5079765c0`; `.aw/records/meta/45qob-cuk24.jsonl`; `docs/cli-output-contract.md` line 599; `agent_workflows/specs.py` `aw specs note`; `tests/test_specs_evidence_gate_parity.py` lines 693-712; `tests/test_group_verb_policy.py` lines 1023-1054 | Legacy front-matter bullet names (`- Scope-Paths:`, `- Status:`, `- Item-Dependencies:`), conditional `aw specs note` without `--scope-reason .aw/records/meta/12com-duv52.jsonl`, and drifted line numbers across cited files. | C:Low; U:Low; S:Low; Overall:Low | fixed | Updated all metadata-v2 references, live symbol/line anchors, mandatory `aw specs note 12com-duv52` with `--scope-reason`, and `--scope-ack agent_workflows/selectors.py`. |
| PR-018 | MEDIUM | OUT-OF-SCOPE | R7 Sibling cross-plan notes | `13nor-yaz62` E-08/E-09; `58saq-qas76` line 56; spec `12com-duv52` (`status: to-review`) | `13nor-yaz62` leaves `command_surface.py` `specs set` `--date` -> `--history-date` to `45qob-cuk24` E-04 (temporary mismatch between Order 02 and Order 03); `58saq-qas76` line 56 still says `45qob-cuk24` adds static runner completion flags; `12com-duv52` is still `to-review`. | C:Low; U:Low; S:Low; Overall:Low | deferred | Out of scope for `45qob-cuk24` (carriers: `58saq-qas76` for orchestrator wording at its own Round 2 review, `12com-duv52` for spec review); kept E-04 `legacy_flags` updates idempotent and noted `12com-duv52` `to-review` in `Spec / documentation sync`. |
| PR-019 | LOW | IN-SCOPE | R2 Prefix re-measurement & parity fixtures | live probe of `oc_runipd`/`agy_runipd` `build_parser()` (incl. `e8be54fe0` `--prompt` flags); `docs/cli-output-contract.md`, `CHANGELOG.md`, `tools/README.md` (0 en/em dashes) | Re-measured newly-ambiguous prefixes on live HEAD (six on both drivers plus `--da` on `oc_runipd`) and updated E-05/V-05 to use `RecordBuilder` `metadata_schema: 2` parity fixtures and assert 0 en/em-dash matches. | C:Low; U:Low; S:Low; Overall:Low | fixed | Updated E-02, E-05, Step 0, and V-05 with exact re-measured prefixes, `RecordBuilder` fixture note, and 0-match dash check. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-6 | Should `45qob-cuk24` still add a static runner flag list and `selectors.SELECTOR_FLAG_SPELLINGS` in `completion.py` / `selectors.py`? | No; rely on the already-shipped `completion._attach_delegated_subtrees` (`d2e6a99cb`) for runner flag completion, acknowledge unmodified `agent_workflows/selectors.py` via `--scope-ack`, and focus `completion.py` edits on `_is_status_position` | Keep Round 1's static list + `SELECTOR_FLAG_SPELLINGS` (rejected: duplicates live `_attach_delegated_subtrees` introspection, drifts from single source of truth, and adds unnecessary churn to `selectors.py`) | PR-014; `tests/test_completion.py::DelegatedAndFlagCompletionTests`; measured `complete_query` latency `102.0ms` cold / `0.0ms` cached | yes |
