---
subject: 13nor-yaz62
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/13nor-yaz62.jsonl; use aw show 13nor-yaz62; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 13nor-yaz62

## Round 1

This review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261124T195133Z-1320375`). The target plan `.aw/records/plans/pending/20261122-selectors-02-13nor-yaz62-wire-normalized-artifact-selectors-into-query-and-mutation-c.ipd.md` was committed and clean, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author` reported the plan conforming. The review read spec `12com-duv52` (R-02, R-05, R-06, AC-03, OQ-02), backlog item `46pir-taf44`, the Order 01 plan `97dup-pot89` (its `add_selector_args`/`parse_selector_namespace`/`filter_records` API and its gate) and its review record, sibling plans `58saq-qas76` (orchestrator) and `45qob-cuk24`, the overlapping plan `15vom-fum68` (Set `cliverbs`), and the code each E-item touches: `agent_workflows/cli.py` (the noun-verb loop, the `aw att`, `aw partition`, `aw specs set`, `aw ipd board`, and `aw show` parsers and handlers, `_RunStatusAction`, `_reconstruct_apply_command`, `_run_find_impl`, the search handler), `agent_workflows/status_set.py` (`ArtifactRecord`, `_spec_date_refusal`, the date readers, `_RETRY_FLAG_ALLOWLIST`, `_retry_command`, `run_set_command`), `agent_workflows/partition.py`, `agent_workflows/meta_cli.py::index_alias`, `agent_workflows/plans_index.py::query`, `agent_workflows/artifact_rename.py`, `agent_workflows/plans_refs.py`, `agent_workflows/research_refs.py`, `agent_workflows/plans_archive.py`, and `agent_workflows/research_archive.py`. Parser facts came from argparse dumps of `cli._build_parser()` under `AW_NO_REEXEC=1`; release facts came from `git grep` at tag `v1.3.0-rc.1`.

### Step T

1. Yes; the plan changes public CLI options on about a dozen commands (new selector flags, `-p`/`-S`/`-d` meaning changes, `--date` renamed to `--history-date`) and amends spec `12com-duv52`.
2. Partly; it touches the bulk-write path of `aw set` and the `--apply` retry of `aw group`/`aw rename`, which decide which artifacts a mutation writes, but no commit, worktree, merge, or sandbox code.
3. Yes; after review it has 10 E-items in 3 task groups across 5 production modules and 15 test files.
4. Yes; `- Scope-Paths:` now lists every touched file (the original omitted `selectors.py`, the spec, and 12 test files).
5. Yes; a selector dest colliding with a write dest would write a filter value into an artifact, and a retry that drops a filter would widen a bulk rename.

AW-TIER: standard

### Step R1

- Checked: every command, flag, and dest the plan names against an argparse dump; every reader of `args.date`, `args.status`, `args.status_not`, `args.priority`, and `args.set` in the touched modules; `12com-duv52` R-05 against the parsers.
- Found that top-level `aw set` has no `--date` and the real history-date override is `aw specs set --date` (`PR-001`); that the noun-verb loop already registers `--status`, `--status-not/-S`, `--set`, and `--date` on `find`/`search`/`index`/`group`/`rename`, so wiring the builder raises `ArgumentError` unless those are deleted per verb (`PR-003`); that `aw search` also has `-p/--paths`, which spec R-05 omits (`PR-005`); that `--arcive-state` is already one alias of `--active-state` in a single `_RunStatusAction` call, so the "typo fix" is hiding the spelling (`PR-010`); and that the Step 0 footprint counts were wrong (`PR-012`).

### Step R2

- Checked: E/V bijection, dependency order, `- Item-Dependencies: executed:97dup-pot89`, each V-item's test home, and the validation commands.
- Found that V-03 asked `tests/test_cli_find.py` and `tests/test_attention.py` to prove `show`/`set`/`group`/`rename`/`archive`/`index`/`ipd board`, none of which those files exercise (`PR-012`); that `tests/test_normalized_selectors.py` is created by `97dup-pot89` and is not yet on disk (`PR-013`); that no item mapped the `ValueError` from `97dup-pot89` to exit 2 (`PR-014`); that the sanitizer was bare `aw sanitize`; and that the gate was one sentence (`PR-015`). After review: `10/10` bijection, `- Highest E allocated: 10`, and every new item was numbered by `aw ipd sync --apply`.

### Step R3

- Checked: the mutation verbs. `aw set` requires a positional target (`status_set.py` line 3133) and a confirmation for bulk writes (around line 3942); `aw group`/`aw rename` print an `--apply` command rebuilt from `sys.argv` by `_reconstruct_apply_command`.
- Found that `_reconstruct_apply_command` skips `-d` and its value as if it were `--dir`, though those parsers give `--dir` no `-d`, so a selector `-d 2026` would vanish from the printed `--apply` retry and the retry would rename more than the preview showed (`PR-006`). Found that the plan never said selector flags must only narrow a positional target set (`PR-006`). Found that `status_set.py` reads `args.priority` as a value to write (lines 1269, 1915, 3263, 3554), so an unprefixed selector `-p` on `aw set` would be written into artifacts (`PR-002`).

### Step R4

- Checked: per-command reader types (`find --status` and `ipd board --status` are single strings; `att`/`search`/`partition` status flags are lists), record sources, and cost.
- Found the `find`/`ipd board` single-value readers that an append flag would break (`PR-007`); that `aw index` lists nothing, so selectors would be inert there with no stated meaning (`PR-008`); that `aw show` and `aw archive` had no stated filter point (`PR-009`); that `status_set.ArtifactRecord` carries no priority, readiness, or attention class and `attention.scan` costs about 6.27 seconds against 0.8 to 1.2 seconds for a whole `aw find`, so a per-path adapter is needed (`PR-011`); and that `aw partition -t` is a single-tree selector that `-T` cannot meaningfully extend (`PR-004`).

### Step R7

- Checked: `97dup-pot89` (Order 01, `reviewed`, `go-pending-approval`) leaves the `ValueError`-to-exit-2 mapping and the `-o` help text to this plan; `45qob-cuk24` (Order 03) owns completions, docs, and `tests/test_completion.py`, and its `- Scope-Paths:` omit `tests/test_record_builder_slow.py`, which this plan's original Deferred section had assigned to it; `15vom-fum68` (Set `cliverbs`, depends on `45qob-cuk24`) later restructures `aw show`.
- Found that `97dup-pot89`'s API has no way to keep selector dests apart from write dests (`PR-002`; resolved by E-05 adding a defaulted `dest_prefix` keyword, which leaves `97dup-pot89`'s behavior unchanged); moved `tests/test_record_builder_slow.py` into this plan (`PR-012`); recorded the `15vom-fum68` overlap in `## Spec / documentation sync` (`PR-009`).

### Step S5

- Checked: `## Open questions` read "None", but the selector `-d/--date` collides with the existing mutation `--date` (new filename date) on `aw group`/`aw rename`. Choosing between renaming a public mutation flag and leaving those two verbs without the date filter is a public-interface decision for the maintainer, so it is escalated as blocking `OQ-01` (`- Finding: PR-004`, `- Owner: maintainer`, carried by backlog `46pir-taf44`).
- Whether `aw specs set --date` keeps a hidden alias after the rename is non-blocking: the flag is absent from tag `v1.3.0-rc.1`, so no released user depends on it. It is recorded as a non-gating question in the outcome file, with the recommendation of no alias (weak strength), and the plan defaults to no alias.
- Every other finding was settled from repository evidence; design choices made at review are `D-1..D-5`.

### Pass 2

- Re-checked the complete revised plan: front matter, the common rules, `E-01..E-10`, Step 0, Findings, Proposed changes and its new Mermaid flowchart, Deferred, Scope check, Required tests, Spec sync, OQ-01, `V-01..V-10`, and the gate.
- Verified `10/10` E/V bijection, unchanged checkbox states, no `E-NEW` leaves left, no em or en dashes, and `aw ipd lint --phase review-finalize` reporting only `IPD-Q501` (the intended open blocking question) plus the advisory `IPD-Z603` size notes.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R1 / Wrong rename target | argparse dump of `aw set` (`-m`, `-y`, `args` only); agent_workflows/cli.py:7890 (`aw specs set --date`); agent_workflows/status_set.py:1618-1620, 2212, 3125, ~2314; tests/test_event_overrides.py:227-252; spec `12com-duv52` R-05 | The plan (following spec R-05) renamed `aw set --date`, a flag that does not exist; the real override is `aw specs set --date`, with three readers, a retry allow-list entry, and refusal tests. | C:Low; U:Low; S:Low; Overall:Low | fixed | E-09 retargets the rename to `aw specs set`/`aw spec set`, adds `--history-date` to `aw set`, updates readers, allow-list, refusal message, and tests; E-10 amends R-05 and AC-03. |
| PR-002 | HIGH | IN-SCOPE | R3 / Dest collision on `aw set` | agent_workflows/status_set.py:1269, 1915, 3263, 3554 (`args.priority` written), ~2314 (`args.status` echoed), 1618/2212/3125 (`args.date`) | Selector flags with the default dests would be read by the write path, so `aw set ... -p high` would write `Priority: high`. | C:Low; U:Low; S:Low; Overall:Low | fixed | E-05 adds a defaulted `dest_prefix` to the `97dup-pot89` builder; E-09 attaches selectors with `dest_prefix="sel_"` to top-level `aw set` only, never to `specs`/`backlog`/`ipd set`. |
| PR-003 | HIGH | IN-SCOPE | R1 / Argparse conflicts | agent_workflows/cli.py:5518-5745 (noun-verb loop), 6098-6262 (`aw att`), 5309 (`aw partition`); measured `ArgumentError: argument -t/--type: conflicting option strings` | Each target parser already registers several selector option strings, so calling `add_selector_args` as written fails at parser build time for every `aw` command. | C:Low; U:Low; S:Low; Overall:Low | fixed | Common rule plus per-item lists of which registrations each E-item deletes, per verb, leaving `aw check` untouched. |
| PR-004 | HIGH | IN-SCOPE | R1 / Group and rename mutation `--date` | agent_workflows/cli.py:5695 (`--date` "Date (YYYYMMDD; default preserves existing date or today)"); agent_workflows/research_refs.py:765, 866 | On `group`/`rename`, `--date` sets the new filename date, so the selector `-d/--date` cannot be added without renaming a public mutation flag or exempting those verbs. | C:Low; U:Med; S:Low; Overall:Med | open | Blocking OQ-01 (owner maintainer, carrier `46pir-taf44`); E-08 is written for either answer and V-08 checks the chosen one. |
| PR-005 | HIGH | IN-SCOPE | R1 / `aw search -p` | argparse dump (`search` has `-p/--paths`); tests/test_cli_search.py (16 uses of `-p`); spec `12com-duv52` R-05 | Spec R-05 moves only `search -S`, but `search -p` (paths) collides with selector `-p` (priority) the same way `find -p` does. | C:Low; U:Low; S:Low; Overall:Low | fixed | E-07 drops `-p` from `--paths` on search; E-04 migrates the 16 test uses; E-10 adds it to R-05. |
| PR-006 | HIGH | IN-SCOPE | R3 / Mutation narrowing and `--apply` retry | agent_workflows/cli.py:15289-15320 (`_reconstruct_apply_command` skips `-d` plus value); agent_workflows/status_set.py:3133, ~3942 | Plan never required selector flags to only narrow a positional target set, and the `--apply` retry would drop a selector `-d` value and widen the rename. | C:Low; U:Low; S:Low; Overall:Low | fixed | Task-group 2 mutation safety rule; E-08 fixes `_reconstruct_apply_command`; E-09 extends `_retry_command` for `sel_*` lists; V-08/V-09 test both. |
| PR-007 | MEDIUM | IN-SCOPE | R4 / Single-value status readers | agent_workflows/plans_index.py:316-327; agent_workflows/cli.py:15963-15966, 16020-16024, 16733, 16856, ~16980; 12989-13012 (`status_filter`, `status_not_filter`) | `find --status` and `ipd board --status` are single strings consumed as strings; an append selector makes them lists. | C:Low; U:Low; S:Low; Overall:Low | fixed | E-06 moves find filtering to `filter_records` and keeps `65neb-hiq83` validation; E-03 maps board values onto the existing `RECOGNIZED` check. |
| PR-008 | MEDIUM | IN-SCOPE | R4 / `aw index` meaning | agent_workflows/meta_cli.py:722-764 | `aw index` only rebuilds or checks the cache, so selector flags have nothing to narrow, and the plan gave them no meaning. | C:Low; U:Low; S:Low; Overall:Low | fixed | E-03 accepts and ignores them with an info notice naming `aw find`, as `--limit` is treated; E-10 records it in R-06. |
| PR-009 | MEDIUM | IN-SCOPE | R4 / `show` and `archive` filter points | agent_workflows/cli.py:14359-14440 (`_run_show`, `resolve_selectors`, zero-match refusal); agent_workflows/plans_archive.py:206, 272, 449; agent_workflows/research_archive.py:265, 669; plan `15vom-fum68` | No filter point was named, and a filter that empties `aw show` hits would hit the "token names no artifact" refusal, which would be false. | C:Low; U:Low; S:Low; Overall:Low | fixed | E-03 names the filter points and the empty-result behavior; spec-sync notes `15vom-fum68` must keep the flags. |
| PR-010 | MEDIUM | IN-SCOPE | R1 / `--arcive-state` | agent_workflows/cli.py:1372-1384, ~6248; agent_workflows/attention.py:4232, 5025; tests/test_attention.py:1876-1892, 3277-3279, 3364; tests/test_attention_excluded_tree_selector.py:87; tests/test_empty_result_convention_doc.py:117 | The misspelling is already one alias of `--active-state`; "fixing" it by renaming would break three test files that build namespaces with `arcive_state`. | C:Low; U:Low; S:Low; Overall:Low | fixed | E-01 hides the spelling with `help=SUPPRESS` and keeps all three namespace attributes. |
| PR-011 | MEDIUM | IN-SCOPE | R4 / Record source and cost | agent_workflows/status_set.py:129 (`ArtifactRecord`); `artifact_meta.State.fields`; measured `attention.scan` about 6.27 s vs `aw find` 0.8-1.2 s | `filter_records` reads priority, readiness, and attention class, which the mutation and find record types lack, and the only scan that has them is slow. | C:Low; U:Low; S:Low; Overall:Low | fixed | E-05 adds `selector_records(repo_root, paths)` reading `artifact_meta` per path; common rule skips filtering when no selector value is given. |
| PR-012 | MEDIUM | IN-SCOPE | R2 / Footprints and test homes | `grep` counts: tests/test_find_filters.py (19 `-p`), tests/test_cli_find.py (10), tests/test_cli_search.py (16 `-p`, `-S` at 198), tests/test_index_aliases.py:279, tests/test_record_builder_slow.py:56; 45qob-cuk24 Scope-Paths | Step 0 counts were wrong, `tests/test_record_builder_slow.py` was deferred to a plan that does not declare it, and V-03 named test files that do not exercise the commands it covers. | C:Low; U:Low; S:Low; Overall:Low | fixed | Corrected Step 0; E-04 lists every moved-flag user; Scope-Paths adds 12 real test homes; V-01..V-10 each name their file. |
| PR-013 | MEDIUM | IN-SCOPE | R2 / Missing test file | `ls tests/test_normalized_selectors.py` (absent); 97dup-pot89 E-04 creates it | Validation named a file that exists only after `97dup-pot89` executes. | C:Low; U:Low; S:Low; Overall:Low | fixed | Kept, because `- Item-Dependencies: executed:97dup-pot89` guarantees it; E-05 adds its tests there. |
| PR-014 | LOW | IN-SCOPE | R2 / Exit code 2 | 97dup-pot89 E-01/E-02 (`ValueError` left to callers); spec `12com-duv52` R-03; agent_workflows/cli.py:~12996; agent_workflows/partition.py:1947, 2179 | No item mapped a selector `ValueError` to exit 2 with the token named. | C:Low; U:Low; S:Low; Overall:Low | fixed | Common rule gives the human and agent shapes; V-01/V-02/V-03 test an invalid expression. |
| PR-015 | LOW | IN-SCOPE | S7 / Gate, validation, carried text | plan gate (one sentence); `aw sanitize`; 97dup-pot89 E-03 (`-o` help text left to 13nor-yaz62); core-marker facts | The gate lacked scope fence, safety, honesty, commit, and conditional lifecycle clauses; the sanitizer form, the `-o`/`m`-minutes help text, and core marking of new tests were missing. | C:Low; U:Low; S:Low; Overall:Low | fixed | Full gate added; `aw sanitize --agent`; E-01 carries the help text; common rule marks new test classes `core`. |
| PR-016 | MEDIUM | IN-SCOPE | R4 / Partition `-T` | agent_workflows/cli.py:5336-5345 (`-t` single `Store`, choices plans/backlog/specs); agent_workflows/partition.py:1891-1893 | `aw partition -t` picks the one tree a run schedules; the original plan required `-T`, which has no meaning there. | C:Low; U:Low; S:Low; Overall:Low | fixed | E-02 keeps partition's `-t` and uses `include_types=False`; E-10 records the exception in R-06. |
| PR-017 | LOW | IN-SCOPE | Plan size | `aw ipd lint` advisory `IPD-Z603` (10 E-items, 20 work Scope-Paths) | The hardened plan exceeds the size guidance. | C:Low; U:Low; S:Low; Overall:Low | deferred | Advisory only; each E-item is one surface with its own V-item. Scope check names a query/mutation split as an option for the approver. Carrier-Declined: advisory guidance, not a defect. |

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `Scope`, `Scope-Paths` | `aw set --date` rename, 7 paths | Correct rename target, `dest_prefix`, `_reconstruct_apply_command`, spec amendment, exclusions; 22 paths | PR-001, PR-002, PR-006, PR-012 |
| Task group 1 | E-01 (att+find+search) and E-02 | Common rules; E-05 builder extension; E-01 att; E-06 find; E-07 search; E-02 partition | PR-002, PR-003, PR-005, PR-007, PR-010, PR-011, PR-014, PR-016 |
| Task group 2 | One E-03 for seven commands | Mutation safety rule; E-03 read-only verbs; E-08 group/rename; E-09 set | PR-001, PR-004, PR-006, PR-008, PR-009 |
| Task group 3 | E-04 tests in three files | E-10 spec amendment; E-04 moved-flag migration and full validation | PR-001, PR-005, PR-012 |
| Step 0, Findings, Proposed changes | Wrong counts, one finding, four lines | Measured parser facts, five findings, nine steps and a Mermaid dependency flowchart | PR-003, PR-012, technical writing standard requirement 12 |
| Required tests, V-01..V-10 | Three test files, bare `aw sanitize`, V-03 in wrong files | Every test home, bare core run, `aw specs check`, `aw sanitize --agent`, one named file per V-item | PR-012, PR-015 |
| Open questions, gate | "None"; one sentence | Blocking OQ-01; full execution contract | PR-004, PR-015 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| OQ-01 | E-08, spec `12com-duv52` R-05 | Whether `-d/--date` filters or sets a date on `aw group`/`aw rename` | Maintainer choice of public flag name | Rename the mutation option to `--new-date` (keep `dest="date"`) | medium |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How do selector dests stay clear of write dests on `aw set`? | Defaulted `dest_prefix` keyword on the `97dup-pot89` builder, used only by mutation verbs | An adapter namespace in `status_set.py` (rejected: two places spell selector dests); renaming write dests (rejected: wide churn) | PR-002 evidence; `97dup-pot89` behavior unchanged with `""` | yes |
| D-2 | Where does the `--history-date` rename land? | `aw specs set`/`aw spec set`, plus a new `--history-date` on top-level `aw set`; no hidden `--date` alias | Keep a hidden alias (left as a non-gating question) | PR-001; flag absent from `v1.3.0-rc.1` | yes |
| D-3 | What does `aw index` do with selector flags? | Accept and ignore them with an info notice | Refuse them (rejected: breaks the uniform grammar R-06 asks for) | `meta_cli.index_alias` lists nothing; `--limit` precedent | yes |
| D-4 | Does `aw partition` get `-T`? | No; keep its single-tree `-t` and use `include_types=False` | Multi-tree partition (rejected: breaks Set cohesion, out of scope) | PR-016 | yes |
| D-5 | How is `--arcive-state` fixed? | Hide it with `help=SUPPRESS`, keep all dests | Delete it (rejected: unannounced removal; tests construct its dest) | PR-010 | yes |

## Round 2

This round ran in the same review-sweep lane worktree after the maintainer answered blocking `OQ-01` over the terminal channel: "A (recommended): rename the mutation option to --new-date (dest stays date); -d/--date filters uniformly". The plan was committed and clean at `809f0d5c5`, so the pre-review snapshot commit was skipped. The round folds that answer into the plan and re-checks every item it touches.

### Step T

1. Yes; the answer renames one more public CLI option (`--date` to `--new-date` on `aw group`/`aw rename`).
2. Partly; unchanged from Round 1 (the `aw set` bulk-write path and the `group`/`rename` `--apply` retry).
3. Yes; still 10 E-items in 3 task groups.
4. Yes; no new file is touched, because no test, doc, or workflow passes `--date` to the noun-verb `group`/`rename`.
5. Yes; if the selector date and the mutation date shared a `dest`, a filter value would be written as the new filename date.

AW-TIER: standard

### Step R1

- Checked: the noun-verb loop's mutation `--date` (`agent_workflows/cli.py` line 5695) and every reader of `args.date` among `agent_workflows/research_refs.py`, `agent_workflows/plans_refs.py`, `agent_workflows/artifact_rename.py`, and `agent_workflows/cli.py` (only `research_refs.py` lines 765 and 866 read it); every `"--date"` in `tests/` (87 matches, all on `research set-assign`, `research new`, `specs`, `prompts`, `backlog`, or `aw specs set`, none on noun-verb `group`/`rename`); `docs/`, `agent_workflows/`, and `.aw/system/` for `group`/`rename ... --date` (none); and `--new-date` (absent today).
- Found that `aw research set-assign --date` (`cli.py` around line 4322) is a separate parser outside spec `12com-duv52` R-06 and must not be renamed with it (`PR-018`). `aw research mv` registers no `--date`.

### Step R2

- Checked: V-08 against the new E-08 text. V-08 now demands `-d` narrowing unconditionally, `--new-date` setting the filename date, the combined `-d 2026 --new-date 20261201` case, and distinct `--new-date` and `-d/--date` entries in `aw group --help`.

### Step R3

- Checked: E-08 registers `--new-date` with `dest="date"` and the selectors with `dest_prefix="sel_"`, so the filter lands in `sel_date` and the mutation value in `date`; `_reconstruct_apply_command` skips only `--dir`, so both `-d <value>` and `--new-date <value>` survive into the printed `--apply` command. A hidden `--date` alias for the mutation value is impossible, because the selector owns `--date` on these parsers.

### Step R4

- Checked: `find`, `search`, and `index` already drop the loop's `--date` in E-06, E-07, and E-03, so `--new-date` is needed only on `group`/`rename`; `aw check` keeps the loop `--date` as Round 1 stated.

### Step R7

- Checked: `45qob-cuk24` (Order 03) owns completions and docs; `## Spec / documentation sync` now tells it to advertise `--new-date` as the `group`/`rename` mutation date and `-d/--date` as their filter. E-10 now states the `--new-date` rename in R-05 instead of deferring to OQ-01.

### Step S5

- `OQ-01` is `resolved` with the maintainer's answer and date recorded in its rationale; `- Blocking: yes`, `- Owner: maintainer`, `- Finding: PR-004`, and `- Carrier: 46pir-taf44` are kept.
- The non-gating hidden-alias question for `aw specs set --date` remains unanswered and is re-recorded in the attempt-2 outcome file; the plan still defaults to no alias.
- No new question arose.

### Pass 2

- Re-checked the whole plan: front matter (Scope bullet now names `--new-date`), E-08, E-10, Findings, Proposed changes step 6, Spec sync, OQ-01, V-08, and the gate ("Open questions: none open").
- Verified `10/10` E/V bijection, unchanged checkbox and execution states, no `OQ-01` dependency left in E-08 or V-08, and `aw ipd lint --phase review-finalize` reporting only the advisory `IPD-Z603` size notes (rc 0).
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-004 | HIGH | IN-SCOPE | R1 / Group and rename mutation `--date` | Maintainer answer to OQ-01 (option A, 2026-11-25); agent_workflows/cli.py:5695; agent_workflows/research_refs.py:765, 866 | On `group`/`rename`, `--date` set the new filename date and collided with the selector `-d/--date`. | C:Low; U:Low; S:Low; Overall:Low | fixed | E-08 registers `--new-date` (`dest="date"`) on `group`/`rename` and adds the selector date pair with `dest_prefix="sel_"`; V-08 tests both; E-10 records the rename in R-05; spec sync tells `45qob-cuk24`. |
| PR-018 | LOW | IN-SCOPE | R1 / Rename boundary | agent_workflows/cli.py:~4322 (`aw research set-assign --date`); grep of `tests/` (87 `--date` uses, none on noun-verb `group`/`rename`) | Without a stated boundary, an executor could also rename the separate `aw research set-assign --date` and break its containment tests. | C:Low; U:Low; S:Low; Overall:Low | fixed | E-08 limits `--new-date` to the noun-verb `group`/`rename` parsers and names the `research`/`specs`/`prompts` `--date` options as unchanged. |

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `Scope` | No mention of the group/rename date | Names the `--date` to `--new-date` rename, dest unchanged | PR-004 |
| E-08 | "BLOCKED ON OQ-01" with two options | The chosen `--new-date` design, reader impact, untouched parsers, no callers to migrate | PR-004, PR-018 |
| E-08 tests and V-08 | "if OQ-01 chose option A" | Unconditional `-d` narrowing, `--new-date` write, combined case, help listing | PR-004 |
| E-10, Findings, Proposed changes, Spec sync | "outcome of OQ-01" | The `--new-date` rename stated directly; `45qob-cuk24` told to advertise it | PR-004 |
| OQ-01, gate | `open`; "after OQ-01 is resolved" | `resolved` with the maintainer's answer; "none open" | PR-004 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-6 | What becomes of the `group`/`rename` mutation `--date`? | Rename the option string to `--new-date`, keep `dest="date"` (maintainer decision on OQ-01) | Keep `--date` and offer no date filter on these verbs (rejected by the maintainer) | Maintainer answer 2026-11-25; flag absent from `v1.3.0-rc.1` | yes |

## Round 3

This re-review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261204T051842Z-4142160`) after `13nor-yaz62` was demoted from `approved` to `to-review` (`stale-review` after hundreds of commits, including `metadata_schema: 2` cutover `5079765c0` on 2026-12-03, and after `97dup-pot89` Round 2 standardized canonical selector `dest` names and `parse_selector_namespace(..., include_types=...)`). The target plan `.aw/records/plans/pending/20261122-selectors-02-13nor-yaz62-wire-normalized-artifact-selectors-into-query-and-mutation-c.ipd.md` was committed and clean, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit `0`, `0` errors, `0` warnings, `2` info `IPD-Z603` advisories). The review re-checked `agent_workflows/cli.py`, `agent_workflows/attention.py`, `agent_workflows/partition.py`, `agent_workflows/status_set.py`, `agent_workflows/selectors.py`, `agent_workflows/meta_cli.py`, `agent_workflows/specs.py`, `agent_workflows/artifact_meta.py`, `.aw/config/project.json`, spec `12com-duv52`, `97dup-pot89` (post-Round 2), and all moved-flag and `status_not` callers across `tests/`. It found four `HIGH`, one `MEDIUM`, and one `LOW` findings (`PR-301..PR-306`), all fixed in place in the plan. No product code or tests were modified.

### Step T

1. Yes; the plan changes public CLI options on a dozen query and mutation commands and amends spec `12com-duv52`.
2. Partly; it touches the `aw set` bulk-write path and the `aw group`/`aw rename` `--apply` retry reconstruction, but no commit, worktree, merge, or sandbox code.
3. Yes; 10 E-items in 3 task groups across 5 production modules, 1 spec, and 16 test files.
4. Yes; `scope_paths` in `.aw/records/meta/13nor-yaz62.jsonl` lists the core files, and `E-04`, `E-05`, `E-10`, and the gate now explicitly note `--scope-reason` at finalize for the three additional files outside the migrated checkpoint (`tests/test_normalized_selectors.py`, `tests/test_cutover_log_cli_creators_and_find.py`, `.aw/records/meta/12com-duv52.jsonl`).
5. Yes; reading only markdown front matter under `metadata_schema: 2` would silently drop `-p`/`-r` across all commands, and an unmigrated `find -p` test or `status_not` dest mismatch would break existing suites.

AW-TIER: standard

### Step R1

- Checked: current HEAD across `agent_workflows/cli.py` (`_RunStatusAction:1384`, `status_not_filter:2486`, `p_partition`, noun-verb `--date:5736`, `--arcive-state:6318`, `p_backlog_note --date:7633`, `p_specs_set --date:8019`, `_run_plans:13079`, `_run_show:14505`, `_reconstruct_apply_command:15406`, `_build_find_continuation_parts:16853`, `_run_find_impl:16919`, `_run_search:17655`), `agent_workflows/status_set.py` (`_spec_date_refusal:806-815`, `args.date` readers at `1760,3391`, `_RETRY_FLAG_ALLOWLIST:2452,2475`, `_retry_command:2480`), `agent_workflows/specs.py` (`run_migrate:1142`, `run_note:1233`, `run_new:1376` - confirming `run_set` does not read `args.date`), `agent_workflows/meta_cli.py::index_alias:873-916`, `agent_workflows/selectors.py::_cached_states_by_path:860-921` and `_declares_typed_subject:1328-1344`, `.aw/config/project.json:43` (`"metadata_schema": 2`), `.aw/records/specs/to-review/20261122-specnormsel-01-12com-duv52-normalized-selectors-show-and-verb-first-cli.spec.md` (no `## Workflow history` section), `tests/test_event_overrides.py:210-223`, `tests/test_attention.py:1163-1169,1204`, `tests/test_cli_search.py:357-373`, and `git grep` of all `find -p` / `search -p` / `search -S` test callers (finding 3 new `find -p` calls in `tests/test_cutover_log_cli_creators_and_find.py:233,535,603`).
- Found `PR-301..PR-306` from post-`m0001` cutover drift and `97dup-pot89` Round 2 alignment; all fixed in place.

### Step R2

- Checked: `10/10` E/V bijection (`E-01..E-10` to `V-01..V-10`), `item_dependencies: [executed:97dup-pot89]`, V-item evidence satisfiability (`V-04`, `V-05`, `V-07`, `V-10`), and `## Approval and execution gate`.
- Found that `V-10` demanded a `## Workflow history` line in `git diff` of `12com-duv52.spec.md` (unsatisfiable under `metadata_schema: 2`, where `aw specs note` appends to `.aw/records/meta/12com-duv52.jsonl`; `PR-302`), that `V-04`'s `git grep` would fail on unmigrated `tests/test_cutover_log_cli_creators_and_find.py` (`PR-303`), and that the gate cited legacy `- Status:` / `- Scope-Paths:` bullets (`PR-306`). All fixed in place.

### Step R3

- Checked: mutation safety rule (selector flags only narrow positional targets, never widen; `dest_prefix="sel_"` and `allow_set_alias=False` on `set`, `group`, `rename`, `archive`; `_reconstruct_apply_command` preserves `-d`; `_retry_command` preserves `sel_*` lists; `aw specs set`/`backlog set`/`ipd set` never attach selectors). No new security or privacy finding.

### Step R4

- Checked: `E-05` `selector_records` metadata authority under `metadata_schema: 2` (`PR-301`), `dest="not_status"` compatibility with hand-constructed `Namespace(status_not=...)` fixtures and `tests/test_cli_search.py::test_status_not_json_metadata` (`PR-304`), `schema=1` vs `schema=2` coverage for `--history-date` in `tests/test_event_overrides.py` (`PR-305`), and `## Spec / documentation sync`. All fixed in place.

### Step R7

- Checked: `97dup-pot89` (Order 01, updated in Round 2 with canonical `dest` names including `not_status`, `parse_selector_namespace(args, *, include_types=True)`, and `SelectorSpec.is_empty`) and `45qob-cuk24` (Order 03). Aligned `13nor-yaz62` common rules (`not spec.is_empty`), `E-05` (preserving `include_types=True` alongside `dest_prefix=""` plus legacy `status_not` fallback when `dest_prefix == ""`), `E-01` (`tests/test_attention.py:1166,1169`), and `E-02`/`E-03` (`parse_selector_namespace(args, include_types=False)`).

### Step S5

- Checked: `## Open questions` (`OQ-01` already `resolved` by maintainer 2026-11-25). All six Round 3 findings (`PR-301..PR-306`) are settled by current repository code and `97dup-pot89` Round 2 with `Overall:Low` remediation risk. Two reversible Round 3 decisions (`D-7`, `D-8`) are recorded below. No human decision or blocking open question remains.

### Pass 2

- Re-read the complete revised plan from front matter through `## Approval and execution gate`, verifying structural preservation (`10/10` E/V bijection, unchanged headings, E/V IDs, checkboxes, `Execution state`/`Result` values, and `OQ-01`), reconciled `V-05`, `V-07`, `V-10`, `## Spec / documentation sync`, and `## Approval and execution gate`, and clean `aw ipd lint --phase review-finalize --agent` (`0` errors, `0` warnings).
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-301 | HIGH | IN-SCOPE | R4 / `E-05` `selector_records` under `metadata_schema: 2` | `.aw/records/plans/pending/20261122-selectors-02-13nor-yaz62-wire-normalized-artifact-selectors-into-query-and-mutation-c.ipd.md:45`; `.aw/config/project.json:43`; `agent_workflows/selectors.py::_cached_states_by_path:860-921`, `_declares_typed_subject:1328-1344`; `agent_workflows/artifact_meta.py::read:5489` | Under `metadata_schema: 2` (cutover 2026-12-03), `.md` files carry only the 2-key YAML mirror (`id`, `status`) while `priority`, `readiness`, and `set_id` live in `.aw/records/meta/<id6>.jsonl`. `E-05` built `selector_records` on `artifact_meta.read_text(text)` alone, which would return `priority=None` and `readiness=None` for every migrated record and break `-p`/`-P`/`-r`/`-R` across Orders 02 and 03. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Recommendation strength: very strong. Updated `E-05` and `V-05` so `selector_records` reads `artifact_meta` log/index state first (reusing `_cached_states_by_path` / `artifact_meta.read` under `ephemeral_if_uninitialized()` when `meta/<id6>.jsonl` exists), falling back to `read_text` for legacy inline records, and tests both formats. Recorded as `D-7`. |
| PR-302 | HIGH | IN-SCOPE | R2 / R4 / Unsatisfiable `V-10` `## Workflow history` demand under `metadata_schema: 2` | `.aw/records/plans/pending/20261122-selectors-02-13nor-yaz62-wire-normalized-artifact-selectors-into-query-and-mutation-c.ipd.md:121,262`; `.aw/records/specs/to-review/20261122-specnormsel-01-12com-duv52-normalized-selectors-show-and-verb-first-cli.spec.md`; `.aw/records/meta/12com-duv52.jsonl`; `.aw/config/project.json:43` | `E-10` and `V-10` required `aw specs note` to append a `## Workflow history` line visible in `git diff` of `12com-duv52.spec.md`. Under `metadata_schema: 2`, specs have no `## Workflow history` section and `aw specs note` appends a `note` event to `.aw/records/meta/12com-duv52.jsonl`, making `V-10` unsatisfiable as written. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Recommendation strength: very strong. Updated `E-10` and `V-10` to verify `12com-duv52.spec.md` R-05/R-06/AC-03 via `git diff` plus the `aw specs note` entry via `aw show 12com-duv52 --history` (or `git diff` of `.aw/records/meta/12com-duv52.jsonl`), noting `--scope-reason` at finalize for `.aw/records/meta/12com-duv52.jsonl`. |
| PR-303 | HIGH | IN-SCOPE | R1 / R2 / Unmigrated `find -p` caller `tests/test_cutover_log_cli_creators_and_find.py` | `git grep` matched `tests/test_cutover_log_cli_creators_and_find.py:233,535,603` (`["find", "-p"]`); `13nor-yaz62` `E-04:127`, `Required tests:189`, `V-04:232`; `.aw/records/meta/13nor-yaz62.jsonl:1` | Three `["find", "-p"]` calls added in `tests/test_cutover_log_cli_creators_and_find.py` after Round 2 were absent from `E-04` and `## Required tests / validation`, so executing `E-04` would fail `V-04`'s own `git grep` bar and break that test suite. Three touched files (`tests/test_normalized_selectors.py`, `tests/test_cutover_log_cli_creators_and_find.py`, `.aw/records/meta/12com-duv52.jsonl`) also sit outside the migrated `scope_paths` checkpoint. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Recommendation strength: very strong. Added `tests/test_cutover_log_cli_creators_and_find.py` (lines 233, 535, 603) to `E-04` and `## Required tests / validation`, and explicitly documented supplying `--scope-reason` at finalize for all three files in `E-04`, `E-05`, `E-10`, and the gate. |
| PR-304 | HIGH | IN-SCOPE | R1 / R4 / R7 / `97dup-pot89` Round 2 `dest="not_status"`, `include_types`, `is_empty`, and existing `status_not` callers | `tests/test_attention.py:1163-1169,1204`; `tests/test_cli_search.py:357-373`; `tests/test_partition.py:1724,1855`; `tests/test_cutover_log_checkers.py:77`; `tests/test_review_unreviewed_deps.py:218`; `97dup-pot89` `E-01` (Round 2) | `97dup-pot89` Round 2 fixed canonical `dest="not_status"`, `parse_selector_namespace(args, *, include_types=True)`, and `SelectorSpec.is_empty`. Without updating `13nor-yaz62`, `tests/test_attention.py:1166,1169` would fail with `AttributeError: status_not`, hand-built `Namespace(status_not=...)` fixtures in 4 test files would stop working, `E-05` would omit `include_types`, `E-07` risked dropping JSON `filters.status_not`, and `E-02`/`E-03` did not pass `include_types=False` to `parse_selector_namespace`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Recommendation strength: very strong. Updated common rules (`not spec.is_empty`), `E-05` (preserving `include_types=True` alongside `dest_prefix=""` plus legacy `status_not` fallback when `dest_prefix == ""`), `E-01` (updating `tests/test_attention.py:1166,1169` to `.not_status`), `E-07`/`V-07` (preserving JSON `filters.status_not`), and `E-02`/`E-03` (`include_types=False`). Recorded as `D-8`. |
| PR-305 | MEDIUM | IN-SCOPE | R1 / R4 / Post-`metadata-v2` `--history-date` facts and `status_set.py` / `test_event_overrides.py` drift | `.aw/config/project.json:43` (`"metadata_schema": 2`); `agent_workflows/status_set.py::_spec_date_refusal:806-815`, lines `1760,2475,3391`; `agent_workflows/cli.py:8019`; `tests/test_event_overrides.py:210-223` | Step 0 line 138 falsely stated this repository's `metadata_schema` is unset; `E-09` cited 3 `args.date` readers (only 2 remain at `status_set.py:1760,3391`) and stale lines `227-252` in `tests/test_event_overrides.py` (now `210-223`, asserting `"--date is refused once metadata_schema is 2"`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Recommendation strength: strong. Corrected Step 0 to state `metadata_schema: 2` is now active here (testing `schema=1` and `schema=2` in temp repos) and updated `E-09` with exact symbol/line citations (`status_set.py:806-815,1760,2475,3391`, `cli.py:8019`, `test_event_overrides.py:210-223`) and the updated refusal assertion string. |
| PR-306 | LOW | IN-SCOPE | Proofreading / R2 / Post-`metadata-v2` gate wording, stale `E-09` non-gating question phrase, and drifted line hints | `13nor-yaz62` lines `111,197-198,271,273`; `agent_workflows/cli.py` (`_RunStatusAction:1384`, `--arcive-state:6318`, `_run_plans:13079`, `_run_show:14505`, `_reconstruct_apply_command:15406`, `_build_find_continuation_parts:16853`, `_run_find_impl:16919`, `_run_search:17655`); `agent_workflows/meta_cli.py::index_alias:873` | Gate and spec-sync cited legacy `- Status:` / `- Scope-Paths:` bullets; `E-09` still referenced an unanswered Round 1 non-gating question on aliases (already settled as `D-2`); line hints drifted by ~100-150 lines. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Recommendation strength: strong. Updated gate and spec-sync wording to post-`metadata-v2` terms (`status: approved`, `scope_paths`), cited `D-2` directly in `E-09`, qualified `12com-duv52` AC-03, and refreshed Section 11.1 `path::Symbol:line` citations. |

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Common rules, `E-05`, `V-05` | Built `selector_records` on `artifact_meta.read_text` only; omitted `include_types`, `is_empty`, and legacy `status_not` fallback | Checks `not spec.is_empty`; preserves `include_types=True` alongside `dest_prefix=""`; reads `artifact_meta` log/index state first under `metadata_schema: 2` with `read_text` fallback; honors legacy `status_not` fallback on hand-built namespaces; tests both schema-2 and legacy records | PR-301, PR-303, PR-304 |
| `E-01`, `E-02`, `E-03`, `E-06`, `E-07`, `V-07` | Did not update `tests/test_attention.py:1166,1169` to `.not_status`, omitted `include_types=False` on `parse_selector_namespace` for `partition`/`ipd board`, omitted search JSON `filters.status_not`, drifted line hints | Updated `tests/test_attention.py` dest assertions, added `include_types=False` on `partition`/`ipd board`, preserved JSON `filters.status_not` (`V-07`), refreshed Section 11.1 citations | PR-304, PR-306 |
| `E-08`, `E-09`, Step 0 | Claimed `metadata_schema` is unset, cited 3 `args.date` readers and stale `test_event_overrides.py:227-252`, referenced unanswered non-gating alias question | Corrected `metadata_schema: 2` state, updated exact `status_set.py`/`cli.py`/`test_event_overrides.py:210-223` citations and refusal message assertion, cited `D-2` directly | PR-305, PR-306 |
| `E-10`, `V-10`, `E-04`, `## Required tests / validation` | Demanded `## Workflow history` in `12com-duv52.spec.md` `git diff`; missed `tests/test_cutover_log_cli_creators_and_find.py` | Verified `aw specs note` via `aw show 12com-duv52 --history` / `.aw/records/meta/12com-duv52.jsonl`; added `tests/test_cutover_log_cli_creators_and_find.py` (3 `-p` uses) and `--scope-reason` notes | PR-302, PR-303 |
| `## Spec / documentation sync`, `## Approval and execution gate` | Cited legacy `- Status:` / `- Scope-Paths:` bullets and unqualified `AC-03` | Updated to `status: approved`, `scope_paths`, qualified `12com-duv52 AC-03`, and listed the 3 `--scope-reason` files | PR-303, PR-306 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-7 | How should `selectors.selector_records(repo_root, paths)` read `priority` and `readiness` under `metadata_schema: 2`? | Read `artifact_meta` log/index state first (reusing `_cached_states_by_path` or `artifact_meta.read(mirror_id6, project_context=ctx)` under `ephemeral_if_uninitialized()` when `.aw/records/meta/<id6>.jsonl` exists), falling back to `artifact_meta.read_text(text, record_type=...)` for legacy inline-metadata files. | Reading only `artifact_meta.read_text(text)` (rejected: returns `priority=None` and `readiness=None` on every migrated `metadata_schema: 2` record); calling `attention.scan` (rejected: ~6.27s full-tree scan). | `.aw/config/project.json:43`; `agent_workflows/selectors.py::_cached_states_by_path:860-921`, `_declares_typed_subject:1328-1344`; `agent_workflows/artifact_meta.py::read:5489`. | yes |
| D-8 | How should `13nor-yaz62` preserve hand-constructed `Namespace(status_not=...)` test fixtures after `97dup-pot89` Round 2 standardized `dest="not_status"`? | Update parser-output assertions in `tests/test_attention.py:1166,1169` to `.not_status`, and have `parse_selector_namespace` fall back to `getattr(args, "status_not", None)` when `dest_prefix == ""` and `not_status` is absent. | Editing hand-built `Namespace(status_not=...)` across 4 unrelated test files (`test_attention.py`, `test_partition.py`, `test_cutover_log_checkers.py`, `test_review_unreviewed_deps.py`) (rejected: wider out-of-scope test churn for a one-line compatibility fallback). | `97dup-pot89` `E-01` Round 2; `tests/test_attention.py:1166,1169,1204`; `tests/test_partition.py:1724,1855`; `tests/test_cutover_log_checkers.py:77`; `tests/test_review_unreviewed_deps.py:218`. | yes |
