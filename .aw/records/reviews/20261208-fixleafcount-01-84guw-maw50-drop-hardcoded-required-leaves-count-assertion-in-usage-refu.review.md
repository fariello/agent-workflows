---
subject: 84guw-maw50
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/84guw-maw50.jsonl; use `aw show 84guw-maw50`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 84guw-maw50

## Subject-Path

.aw/records/plans/pending/20261208-fixleafcount-01-84guw-maw50-drop-hardcoded-required-leaves-count-assertion-in-usage-refu.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-08 at `simple` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited files, symbols, records, and live parser invariants (`tests/test_usage_refusal_agent_record.py`, `tests/test_shared_flag_honored.py`, `agent_workflows/command_surface.py`, `agent_workflows/cli.py`, `agent_workflows/ipd_lifecycle.py`, backlog `22way-fir25`, executed plan `12xoj-nar57`, and pending plan `42kuw-rib95`) were verified directly from repository files and a narrow live probe of `command_surface.discover_parser_leaves` and `get_declared_leaves`. Three findings (`PR-001`..`PR-003`) were identified, all with `Low` overall Remediation Risk, and fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` passed cleanly (exit 0, `outcome: clean`, 0 findings). Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `OQ-01` (`L109`) | Recorded `- Owner: none` on a resolved open question | Changed to `- Owner: plan author` per `steps/s5-questions.md` | Check S5 open-question ownership accuracy (`PR-001`) |
| `## Findings` (`F-01`, `L61`) | Cited stale backlog path `.aw/records/backlog/open/20261123-fixleafcount-01-22way-fir25-...` | Updated to the current path `.aw/records/backlog/graduated/20261123-fixleafcount-01-22way-fir25-...` | Check P & Q reference accuracy (`PR-002`) |
| `## Findings` (`F-03`, `L63`), `## Required tests / validation` (`L91`), `OQ-01` (`L111-112`), `V-02` (`L126`), `## Approval and execution gate` (`L135-141`) | Used unqualified `command_surface.*`/`cli.*` symbols, pinned `2 passed` count alone in `V-02`, and omitted resolved-OQs prerequisite, `--scope-reason`/`--scope-ack` justification rule, and hard-`MUST` Honesty rule in the gate | Qualified `path::Symbol` citations, required both named tests `PASSED` with `0` failures in `V-02`, and completed the execution contract with resolved-OQs prerequisite, scope-fence justification rule, and hard-`MUST` Honesty rule | Check P technical writing and S7 execution contract completeness (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/84guw-maw50.jsonl` (`plan_role: child`, `order: 1`, `set: fixleafcount`, `from_backlog: 22way-fir25`, `item_dependencies: none`, `work_kind: followup`, 1 `scope_paths` entry `tests/test_usage_refusal_agent_record.py`), plan file (2 `E-*` items across 2 task groups, 2 `V-*` items, 1 pre-resolved non-blocking open question).

1. No - modifies only one test file (`tests/test_usage_refusal_agent_record.py`) with no spec, CLI option, output format, file format, or configuration contract change, while preserving its module-level exports (`REQUIRED_LEAVES` and `_capture_cli`) imported by `tests/test_shared_flag_honored.py`.
2. No - does not touch leak sanitization, commit helpers, commit locks, lane containment, egress policy, or sandbox profiles.
3. No - small, focused 2-item test maintenance plan touching a single test file.
4. Yes - `scope_paths` in `.aw/records/meta/84guw-maw50.jsonl` declares the sole modified file (`tests/test_usage_refusal_agent_record.py`).
5. No - a mistake in this test file would surface immediately in pytest (including `tests/test_shared_flag_honored.py`), cannot lose data, and is trivial to revert or fix.

Tier: `simple`.

### Step Q

- Checked: `tests/test_usage_refusal_agent_record.py` (`_capture_cli` L25, `_discover_required_arg_leaves` L37-72, `EXCLUDED_LEAVES` L75-77, `REQUIRED_LEAVES` L79-81, `test_exclusion_set_size_and_members` L84-103, `test_required_arg_leaf_modes` L106-186), `tests/test_shared_flag_honored.py` (imports `REQUIRED_LEAVES` and `_capture_cli` L47, parametrizes `test_parser_usage_refusal_fields_honored_required_leaves` L768-771), `git grep REQUIRED_LEAVES` across `tests/`, `agent_workflows/`, and `docs/` (confirming no other consumers), `agent_workflows/command_surface.py` (`CommandDeclaration` L21, `COMMAND_INVENTORY` L105, `get_declared_leaves` L3483, `discover_parser_leaves` L3493), `agent_workflows/ipd_lifecycle.py` (`_is_implicitly_allowed` L3657), live probe confirming `cli._build_parser()` returns fresh instances, `len(parser_leaves) == 226`, `len(declared_leaves) == 237`, `len(REQUIRED_LEAVES) == 93`, zero required leaves outside `discover_parser_leaves` or `get_declared_leaves`, all four anchor leaves present, and `CommandDeclaration` has no required-argument field; backlog `22way-fir25` (at `.aw/records/backlog/graduated/...`), executed plan `12xoj-nar57`, and pending concurrent plan `42kuw-rib95` (which edits `tests/test_usage_refusal_agent_record.py` to bump `93 -> 96`, explicitly accounted for by `E-01` item 4 removing whatever literal count and tally comments exist at execution time). No production code, private-data guards, commit helpers, worktree isolation, or sandbox code is touched. Preserving `REQUIRED_LEAVES`, `_capture_cli`, zero-arg `_discover_required_arg_leaves()`, and `assert len(EXCLUDED_LEAVES) == 0` eliminates breakage risk for `tests/test_shared_flag_honored.py` and keeps sweep non-vacuity and exclusion-set visibility enforced.

### Step S5

- Checked: `OQ-01` (Option 1 vs. Option 2 from backlog `22way-fir25`) is `Blocking: no`, `Status: resolved`, and factually settled by repository evidence (`CommandDeclaration` has no required-argument field, so Option 2 would duplicate argparse declarations across 237 entries and still break when arguments flip between required and optional, while Option 1 satisfies `22way-fir25` and `12xoj-nar57` `E-05` cleanly and is easily reversible). Fixed `OQ-01`'s `- Owner: none` to `- Owner: plan author` (`PR-001`). All three findings (`PR-001`..`PR-003`) have `Low` overall Remediation Risk and were fixed in place. Zero deferred or open findings remain, zero irreversible autonomous decisions were made, and zero human decisions are required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | S5 Open Questions | `.aw/system/workflows/plan-review/steps/s5-questions.md:21`, `.aw/records/plans/pending/20261208-fixleafcount-01-84guw-maw50-drop-hardcoded-required-leaves-count-assertion-in-usage-refu.ipd.md:105-115` | `OQ-01` is marked `- Status: resolved` with `- Owner: none`. Per `steps/s5-questions.md`, a resolved question must identify its real owner (`plan author` when settled by the author from evidence, or `maintainer` only when the maintainer answered) rather than `none`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `OQ-01` `- Owner:` from `none` to `plan author` (recommendation strength: very strong). |
| PR-002 | LOW | IN-SCOPE | Check P and Q References | `.aw/records/backlog/graduated/20261123-fixleafcount-01-22way-fir25-every-new-required-argument-cli-leaf-must-edit-the.backlog.md`, `.aw/records/plans/pending/20261208-fixleafcount-01-84guw-maw50-drop-hardcoded-required-leaves-count-assertion-in-usage-refu.ipd.md:61` | `F-01` cited the pre-graduation path `.aw/records/backlog/open/20261123-fixleafcount-01-22way-fir25-...`, which moved to `.aw/records/backlog/graduated/` when `22way-fir25` graduated. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated the `F-01` evidence path to `.aw/records/backlog/graduated/20261123-fixleafcount-01-22way-fir25-every-new-required-argument-cli-leaf-must-edit-the.backlog.md` (recommendation strength: very strong). |
| PR-003 | LOW | IN-SCOPE | Check P Technical Writing and S7 Execution Contract | `.aw/system/workflows/plan-review/steps/r2-executability.md:59-67`, `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-46`, `.aw/system/workflows/plan-review/steps/p-proofread.md:19-28`, `.aw/records/plans/pending/20261208-fixleafcount-01-84guw-maw50-drop-hardcoded-required-leaves-count-assertion-in-usage-refu.ipd.md:63,91,111-112,126,135-141` | `## Approval and execution gate` omitted the resolved-OQs prerequisite, `--scope-reason`/`--scope-ack` justification rule, and explicit hard-`MUST` Honesty wording; `V-02` and `## Required tests / validation` relied on a bare `2 passed` count rather than asserting both named tests `PASSED`; and `F-03`/`OQ-01` used unqualified `command_surface.*`/`cli.*` symbols. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Completed the execution contract in `## Approval and execution gate`, updated `V-02` and `## Required tests / validation` to require both named tests `PASSED` with `0` failures, and qualified `path::Symbol` citations in `F-03` and `OQ-01` (recommendation strength: strong). |
