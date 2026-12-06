---
subject: 25gob-ceh80
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/25gob-ceh80.jsonl; use `aw show 25gob-ceh80`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 25gob-ceh80

## Subject-Path

.aw/records/plans/pending/20261127-artifact-ids-02-25gob-ceh80-add-dual-format-artifact-id-support-to-checks-lint-runners-a.ipd.md

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Concern` | Used `MNCuVCu-CuVCuMN` without defining its character classes | Defined `M` (`1-9`), `N` (`0-9`), `Cu` (lowercase ASCII consonant excluding `l`), and `V` (`aeiou`) with example `43bim-tox82` and spec `76yeh-wib20` R1 | Technical writing standard requirement 1 (explain unfamiliar terms on first use) |
| `## Validation and cross-check` | Contained two em dashes (`U+2014`) in the reachability rule boilerplate | Replaced both em dashes with plain punctuation (commas and parentheses) | Cleared both `IPD-C802` advisories |
| `## Proposed changes` | Generic flowchart labels mentioning "research grammar" and "plan ID matching" | Aligned Mermaid labels and numbered steps with verified module responsibilities (`check_engine`, `research_contract`, `ipd_schema`, `ipd_lint`, `runner_shared`, `git_commit_helper`, `completion`) | Technical writing standard requirement 12(d)-(e) (diagram must match text accurately) |
| `## Approval and execution gate` | Used legacy `Scope-Paths` wording and unconditional `aw ipd finalize 25gob-ceh80 --apply` | Replaced with five-clause execution contract using post-cutover `scope_paths`, approval/spec/prerequisite gates, worktree isolation, never-push hygiene, and conditional runner vs. standalone finalize ownership | `steps/r2-executability.md` and `steps/s7-finalize.md` execution-contract rules |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| P-01 | `## Scope`, `E-01`, `## Scope check`, `OQ-01` | Plan claims `aw check` passes on mixed-format repos and states `Under-scope: none`, while direct callees (`review_findings.py`, `reviews.py`, `ipd_set_plan.py`, `releases.py`, `attention.py`, `plans.py`, plus read sites in `specs.py`/`backlog.py`/`ipd_authoring.py`) and ~20 other modules still enforce six-character `id6` only | Maintainer decision on how Set `artifact-ids` should cover the ~28 unowned modules and whether to split `25gob-ceh80` (see `F-06` and `OQ-01`) | Keep `25gob-ceh80` scoped to its declared modules (or split into checks/lint vs. runners/commit), narrow `25gob-ceh80`'s tests to owned paths, and add sibling child plan(s) before `57wuc-fon53` covering direct callees and remaining consumer modules | medium |

### Step T

1. Yes: changes artifact ID validation, dependency/carrier/orchestrator parsing, manifest/selector handling, commit trailer validation, and completion verification across core contracts relied on by downstream plans (`57wuc-fon53`, `62tim-vaj20`) and repository gates.
2. Yes: directly modifies `agent_workflows/git_commit_helper.py` (commit identity/trailer boundary) and `agent_workflows/runner_shared.py` (runner queue, manifest, lane, and receipt logic).
3. Yes: spans 7 declared modules (including 13k-line `check_engine.py` and 63k-line `runner_shared.py`) across 5 subsystems inside Set `artifact-ids`.
4. Yes: `scope_paths` in `.aw/records/meta/25gob-ceh80.jsonl` lists 9 paths (7 production modules, 1 test file, 1 plan file); static audit revealed ~28 additional unowned consumer modules outside `scope_paths` (escalated as `F-06` / `OQ-01`).
5. Yes: defects in `check_engine.py`, `ipd_lint.py`, `runner_shared.py`, or `git_commit_helper.py` can silently bypass metadata logs, reject valid legacy records, break dependency gating, or accept malformed/newline-bearing env tokens.

AW-TIER: complex

### Step R1

- Checked: `agent_workflows/check_engine.py`, `agent_workflows/research_contract.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/runner_shared.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/completion.py`, `agent_workflows/worktree_lease.py`, governing spec `76yeh-wib20`, sibling plans `12cub-gaj65`/`93day-tot39`/`57wuc-fon53`/`62tim-vaj20`, review record for `93day-tot39`, and existing test files under `tests/`.
- Found and fixed `F-01`: `research_contract._CORE_RE` (`agent_workflows/research_contract.py::_CORE_RE:297`) already aliases `artifact_naming._CORE_RE` (updated by Order 01 `93day-tot39`), contradicting `25gob-ceh80`'s claim that `research_contract.py` owns a separate filename regex; meanwhile `25gob-ceh80` omitted `research_contract.py::_CITE_RSCH_RE:52` (`\bRSCH-([0-9a-z]{6})\b`) and `research_contract.py::validate_frontmatter:537` (`is_valid_id6`).
- Found and fixed `F-02`: `ipd_schema.py::CARRIER_ID6_RE:1817` and `parse_carrier_ids:1820` were misattributed to `check_engine.py` (`E-01`) and omitted from `E-02`; `ipd_lint.py::ORCH_ROW_GRAMMAR:294` embeds a literal regex fragment `([0-9a-z]{6})` compiled into `_ORCH_ROW_RE:325` (requiring `ARTIFACT_ID_PATTERN` + `re.ASCII`, not just `is_valid_artifact_id`), and `check_engine.py::_CITED_SPEC_TOKEN_RE:10466` (`parse_cited_spec_ids`), `_staged_meta_logs:4148`, `_resolve_staged_item_id:4370`, and `resolve_gate_ref:10073` were omitted.
- Found and fixed `F-03`: `git_commit_helper.py` explicitly does not resolve plan IDs (`git_commit_helper.py:121-122`); its only ID6 regex is `_ENV_ITEM_ID6_RE:540` (`^[a-z0-9]{6}$`, allowing trailing newline before `$`). `completion.py` contains zero local six-character regexes (`_id6_of_path:1335` already delegates to `artifact_naming.parse_clustered`). `runner_shared.py` contains hyphen-splitting fallbacks (`resolved.name.split("-")` at `17240` and `17415`), `len(sel_str) == 6` guards (`18711`, `18720`), `ID6_RE = re.compile(r"^[a-z0-9]{6}$")` (`242`, re-exported by `oc_runipd.py:292` and `agy_runipd.py:286`), `_BOARD_ID6_CTX_RE:21416`, `_BACKLOG_ID6_FROM_NAME_RE:40633` (`re.IGNORECASE` + `\d{2}`), and `_extract_carrier_ids:60529`.

### Step R2

- Checked: `E-01..E-05` / `V-01..V-05` bijection, `scope_paths` and `item_dependencies` in `.aw/records/meta/25gob-ceh80.jsonl`, `aw ipd lint --phase author`, spec `76yeh-wib20` requirement/AC trace qualification, and execution-contract rules (`steps/r2-executability.md`, `steps/s7-finalize.md`).
- Found and fixed `F-04`: Execution contract unconditionally instructed `aw ipd finalize 25gob-ceh80 --apply` (conflicting with runner ownership under `aw oc run`/`aw agy run`), used legacy `Scope-Paths`, and omitted approval, `OQ-01` resolution, governing spec `76yeh-wib20` approval, prerequisite `executed:93day-tot39`, worktree isolation, and never-push hygiene.
- Found and fixed `F-05`: Added qualified `76yeh-wib20` requirement/AC citations (`76yeh-wib20 R1`, `R4.1`, `R4.3`, `R5.1-R5.3`, `AC-1..AC-3`) across `E-01..E-05` and `V-01..V-05`, added missing targeted test files (`test_check_engine.py`, `test_ipd_schema.py`, `test_runner_shared.py`, `test_git_commit_helper.py`, `test_agent_commit_identity.py`), named concrete units in `V-05` (clearing `IPD-Z603`), scoped `ruff` to the declared work files, and removed two em dashes (clearing both `IPD-C802` advisories).

### Step R3

- Checked: Trust-boundary validation, regex anchoring (`\A...\Z` + `re.ASCII` vs. `^...$`), case sensitivity, path confinement, and non-artifact six-character exclusions across all 7 target modules.
- Verified and fixed in `F-02`/`F-03`: closed trailing-newline `$` bypasses in `runner_shared.py::ID6_RE:242` and `git_commit_helper.py::_ENV_ITEM_ID6_RE:540`, prevented case-insensitive ID acceptance in `runner_shared.py::_BACKLOG_ID6_FROM_NAME_RE:40633`, required `re.ASCII` on `ipd_lint.py::_ORCH_ROW_RE:325` and `research_contract.py::_CITE_RSCH_RE:52`, and explicitly protected `runner_shared.py:45888-45916` (`\d{6}` `YYYYMM` archive shards) from unintended modification.

### Step R4

- Checked: Correctness/data integrity, architecture/single source of truth (`GUIDING_PRINCIPLES.md` P8, spec `76yeh-wib20` R1), anti-regression, testing (`GUIDING_PRINCIPLES.md` P16), conceptual density, and `## Spec / documentation sync`.
- Confirmed `worktree_lease.py::_lane_dirname:113` only replaces `:` and `/` with `_`, so hyphenated IDs like `43bim-tox82` preserve `aw/lane/43bim-tox82` and `aw/lane/43bim-tox82_attempt2` cleanly without modifying `worktree_lease.py`.
- Confirmed `check_engine.py::_is_real_id6:2186` checks `token in declared_ids or bool(_HAS_DIGIT_RE.search(token))`, which naturally accepts every `id10` because `id10` begins with `[1-9][0-9]`.
- Identified high conceptual density (bundling 63k-line `runner_shared.py`, 13k-line `check_engine.py`, `ipd_lint.py`, `ipd_schema.py`, `research_contract.py`, and `git_commit_helper.py` into 3 E-items) alongside the ~28 unowned modules gap (`F-06`, escalated via `OQ-01`).

### Step R5

- Checked: All eight reviewer personas (QA/QC, testing/regression, UI/UX, architect, software engineer, power user, novice, stakeholder) per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`.
- Architect and QA/QC personas caught the Set-wide call-chain defect (`F-06`): running `aw check` on mixed-format specs, backlog items, reviews, and releases calls `specs.read_spec_state` (`specs.py:405`), `backlog.read_item_state` (`backlog.py:469`), `review_findings.py:948,963,1181`, `reviews.py:230,655`, `releases.py:72,163`, `attention.py:3114,3182,3192`, `plans.py:144`, and `ipd_set_plan.py:315`, all of which currently reject `43bim-tox82` because `93day-tot39` keeps `artifact_core.is_valid_id6` / `ID6_RE` strictly six-character.
- Power user and UI/UX personas verified that `runner_shared.py:18711,18720` (`len(sel_str) == 6`) and `announce_run_order:61395` must accept explicit compact lookups (`43BIMTOX82` -> `43bim-tox82`) per spec `76yeh-wib20` R4.1.

### Step R6

- Checked: Plan size, module count, conceptual density, and Set `artifact-ids` decomposition boundaries (`steps/r6-decomposition.md`).
- `25gob-ceh80` currently bundles 6 production files (including `check_engine.py` at 13.2k lines and `runner_shared.py` at 63.2k lines) into 3 implementation E-items (`E-01..E-03`), while ~28 additional consumer modules remain unowned across Set `artifact-ids`.
- Proposed Set breakdown recorded in `F-06` and `OQ-01` (Option 1: keep `25gob-ceh80` scoped to its declared modules and add 2-3 sibling child plans before `57wuc-fon53` for direct callees, lifecycle/CLI/hooks/diagnostics, and runner companions; Option 2: split `25gob-ceh80` into checks/lint vs. runners/commit alongside those sibling child plans; Option 3: widen `artifact_core.is_valid_id6` in `93day-tot39`/spec `76yeh-wib20` and update only the ~10 custom hardcoded regexes). Left to human maintainer decision via `OQ-01` and `questions[]` (`gates_verdict: true`).

### Step R7

- Checked: Cross-plan consistency across Set `artifact-ids`: orchestrator `12cub-gaj65`, reviewed Order 01 `93day-tot39`, Order 03 `57wuc-fon53`, Order 04 `62tim-vaj20`, and governing spec `76yeh-wib20`.
- Verified `25gob-ceh80` cleanly consumes `ID10_PATTERN`, `ARTIFACT_ID_PATTERN`, `is_valid_artifact_id`, `normalize_artifact_id_lookup`, and `iter_artifact_ids_in_text` exported by `93day-tot39` `E-01`, and owns `ipd_schema.parse_item_dependencies` as agreed in `93day-tot39` `F-03`/`D-02`.
- Identified a Set-wide ownership gap (`F-06`): Order 04 (`62tim-vaj20`) runs `aw attention`, `aw check`, `aw find`, and `aw index rebuild` on mixed-format records, yet neither `93day-tot39`, `25gob-ceh80`, `57wuc-fon53`, nor `62tim-vaj20` updates `attention.py`, `reviews.py`, `review_findings.py`, `ipd_set_plan.py`, `releases.py`, `plans.py`, `plans_index.py`, `ipd_lifecycle.py`, `status_set.py`, `meta_cli.py`, `hooks/*`, or the read sites in `specs.py`/`backlog.py`/`ipd_authoring.py`/`cli.py`. Escalated in `OQ-01`.

### Step S5

- Checked: All six findings (`F-01` through `F-06`), reversibility of decisions (`D-01` through `D-03`), `askme.md` three-way sort, and non-interactive parking rules.
- Resolved `F-01` through `F-05` deterministically from verified code and spec `76yeh-wib20` with reversible plan edits.
- Escalated `F-06` (HIGH, UNDER-SCOPE, Medium-High remediation risk) as `OQ-01` (`- Blocking: yes`, `- Status: open`, `- Finding: F-06`) in `25gob-ceh80` and recorded it in `outcomes/02-25gob-ceh80.json` `questions[]` (`gates_verdict: true`) so the runner parks this review as `awaiting-human` before recording a gate review event or transitioning status.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| F-01 | HIGH | IN-SCOPE | references | `agent_workflows/research_contract.py::_CORE_RE:297`, `_CITE_RSCH_RE:52`, `validate_frontmatter:537` | Falsely claimed `research_contract.py` owns its own `_CORE_RE` regex (it already aliases `artifact_naming._CORE_RE` from `93day-tot39`) while omitting the real six-character sites `_CITE_RSCH_RE` (`RSCH-<id>`) and `validate_frontmatter` (`is_valid_id6`) | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Corrected `## Project conventions discovered`, `## Findings`, and `E-01`/`V-01` to target `_CITE_RSCH_RE` (`ARTIFACT_ID_PATTERN` with `(?<!\w)`/`(?!\w)` + `re.ASCII`) and `validate_frontmatter` (`is_valid_artifact_id`) |
| F-02 | HIGH | IN-SCOPE | contracts | `agent_workflows/ipd_schema.py::CARRIER_ID6_RE:1817`, `agent_workflows/ipd_lint.py::ORCH_ROW_GRAMMAR:294`, `agent_workflows/check_engine.py::_CITED_SPEC_TOKEN_RE:10466`, `_staged_meta_logs:4148`, `resolve_gate_ref:10073` | Misattributed `Carrier:` parsing to `check_engine.py` instead of `ipd_schema.py`, omitted regex-fragment updating for `ipd_lint.ORCH_ROW_GRAMMAR`/`_ORCH_ROW_RE` (`re.ASCII`), and omitted `check_engine` direct `_core.ID6_RE` and `_CITED_SPEC_TOKEN_RE` (`parse_cited_spec_ids`) sites | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Enumerated every exact symbol across `check_engine.py` (`E-01`), `ipd_schema.py` (`E-02`), and `ipd_lint.py` (`E-02`) and aligned `V-01`/`V-02` |
| F-03 | HIGH | IN-SCOPE | security | `agent_workflows/runner_shared.py::ID6_RE:242`, `17240`, `17415`, `18711`, `18720`, `21416`, `40633`, `60529`; `agent_workflows/git_commit_helper.py::_ENV_ITEM_ID6_RE:540`; `agent_workflows/completion.py::_id6_of_path:1335` | Omitted hyphen-splitting traps (`resolved.name.split("-")`), `len(sel_str) == 6` guards, `$` trailing-newline bugs in `runner_shared.ID6_RE` and `git_commit_helper._ENV_ITEM_ID6_RE`, `re.IGNORECASE` in `_BACKLOG_ID6_FROM_NAME_RE`, and non-artifact `\d{6}` shard guard; misdescribed `git_commit_helper` as doing plan-ID resolution and implied `completion.py` had local 6-char regexes | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified exact fixes for `runner_shared.py` and `git_commit_helper.py` in `E-03`/`V-03`, protected `\d{6}` archive shards, and documented `completion.py` as behavioral verification with `--scope-ack` if unmodified |
| F-04 | HIGH | IN-SCOPE | executability | `steps/r2-executability.md`, `steps/s7-finalize.md`, `25gob-ceh80` `## Approval and execution gate` | Execution contract unconditionally instructed `aw ipd finalize 25gob-ceh80 --apply`, used legacy `Scope-Paths`, and omitted approval, `OQ-01`, spec `76yeh-wib20` approval, `executed:93day-tot39`, worktree isolation, and never-push hygiene | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced with five-clause execution contract with conditional runner vs. standalone finalize ownership and post-cutover `scope_paths` |
| F-05 | MEDIUM | IN-SCOPE | traceability | `aw ipd lint --phase author` (`IPD-Z603` on `V-05`, two `IPD-C802` em-dash advisories on line 115), `steps/r2-executability.md` spec trace rule | Missing qualified `76yeh-wib20` R/AC citations across `E-*`/`V-*`, suite-only `V-05` (`IPD-Z603`), unscoped `ruff`, missing existing unit test files in `## Required tests / validation`, and two em dashes in validation boilerplate (`IPD-C802`) | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added qualified `76yeh-wib20` citations, named all modified/new files and targeted test modules in `V-05`, scoped `ruff`, and removed em dashes; verified 0 errors/warnings/advisories except `IPD-Q501` for `OQ-01` |
| F-06 | HIGH | UNDER-SCOPE | scope | `agent_workflows/review_findings.py:948,1181`, `reviews.py:230,655`, `ipd_set_plan.py:315`, `releases.py:72,163`, `attention.py:3114,3182`, `plans.py:144`, `specs.py:373,405`, `backlog.py:440,469`, `ipd_authoring.py:363`, plus ~20 unowned consumer modules (`ipd_lifecycle.py`, `plans_index/archive/refs.py`, `prompts*.py`, `research_cmd/index.py`, `set_records.py`, `status_set.py`, `meta_cli.py`, `artifact_rename.py`, `cli.py`, `hooks/*`, `doctor.py`, `production_checks.py`, `spec_citations.py`, `work_cmd.py`, `agy_run.py`, `review_sequence.py`, `question_inbox.py`, `run_dashboard/viewer/analytics`, `aw_profile.py`, `partition.py`) | Direct runtime callees of `check_engine.py`, `ipd_lint.py`, and `completion.py` plus ~20 other modules across `agent_workflows/` still reject `43bim-tox82` because `93day-tot39` keeps `is_valid_id6`/`ID6_RE` six-character only and no plan in Set `artifact-ids` owns these modules; `25gob-ceh80` also bundles 63k-line `runner_shared.py` and 13k-line `check_engine.py` with four other modules in 3 E-items | C:Medium-High; U:Medium; S:Low; F:Medium-High; Overall:Medium-High | OPEN | Escalated to maintainer via `OQ-01` (`Blocking: yes`, `Finding: F-06`) and `outcomes/02-25gob-ceh80.json` `questions[]` (`gates_verdict: true`). Recommendation (strength: medium): keep `25gob-ceh80` scoped (or split into checks/lint vs. runners/commit), narrow its tests to owned paths, and add sibling child plan(s) before `57wuc-fon53` for direct callees and remaining consumers |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-01 | Should `runner_shared.ID6_RE` accept both canonical forms (`\A<ARTIFACT_ID_PATTERN>\Z`, `re.ASCII`) while keeping its compatibility symbol name? | Update `runner_shared.ID6_RE` to match `ARTIFACT_ID_PATTERN` with `\A...\Z` and `re.ASCII` | Keep `runner_shared.ID6_RE` 6-char only and introduce a second symbol (leaves re-exports in `oc_runipd.py:292` and `agy_runipd.py:286` rejecting `id10`) | spec `76yeh-wib20` R1 compatibility preservation + `oc_runipd.py:292` / `agy_runipd.py:286` re-exports | yes |
| D-02 | How should `25gob-ceh80` handle `agent_workflows/completion.py` given it has zero local six-character regexes? | Keep `completion.py` verified behaviorally in `E-04`/`V-03` and note `--scope-ack` at finalize if no production edit is needed | Remove `completion.py` from `scope_paths` now (changes plan metadata before `OQ-01` is settled) | `agent_workflows/completion.py::_id6_of_path:1335`, `plan_id6_candidates:1408`, `entity_id6_candidates:1512` | yes |
| D-03 | How should `25gob-ceh80` handle the ~28 unowned modules across `agent_workflows/` and high conceptual density (`F-06`)? | Escalate to human via `OQ-01` (`Blocking: yes`, `Finding: F-06`) and park review (`gates_verdict: true`) rather than silently rewriting Set `artifact-ids` or widening `25gob-ceh80` to 35 files | Silently narrow `25gob-ceh80` and file a backlog item without asking (risks shipping Set `artifact-ids` with `62tim-vaj20` and `aw check` broken on `id10` specs/backlog/reviews/attention) or silently rewrite `93day-tot39`/`76yeh-wib20` | `askme.md` three-way sort + `steps/r6-decomposition.md` + `steps/s5-questions.md` | yes |

## Round 2

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Scope check`, `## Open questions` (`OQ-01`), `## Approval and execution gate` | `OQ-01` marked `Status: open` awaiting maintainer decision on `F-06` | Recorded maintainer's 2026-12-04 Option 2 answer on `OQ-01` (`Status: resolved`, preserving `Blocking: yes`) and marked `25gob-ceh80` `REPLAN` / `NO-GO` pending split into two replacement child plans plus sibling child plans before `57wuc-fon53` | `askme.md` decision recording rule + `steps/r6-decomposition.md` split rule |

#### Issues

None remaining.

### Step R6

- Checked: Maintainer decision on `02-25gob-ceh80-a1-artifact-ids-unowned-modules-and-sizing` (`Option 2`, 2026-12-04) and `steps/r6-decomposition.md` decomposition contract.
- Proposed Set breakdown (for maintainer execution per `steps/r6-decomposition.md`, replacing `25gob-ceh80` inside Set `artifact-ids` coordinated by orchestrator `12cub-gaj65`):
  - **Proposed Set id**: `artifact-ids` (existing Set, orchestrator `12cub-gaj65`).
  - **Orchestrator scope (`12cub-gaj65`)**: Replace row `02` (`25gob-ceh80`) with the split and sibling child rows below, re-gate `57wuc-fon53` on all reader/consumer children, and supersede `25gob-ceh80` (`aw ipd set superseded 25gob-ceh80`) once replacement children are authored.
  - **Order 01 (existing, reviewed): `93day-tot39`** - `artifact_core.py`, `artifact_naming.py`, `artifact_adopt.py`, `artifact_meta.py`, `artifact_refs.py`, `selectors.py`, `tests/test_artifact_id_readers.py`. Depends on: `executed:49hok-bak49`, `executed:58saq-qas76`, `executed:12fed-fuf45`.
  - **Order 02a (replaces `25gob-ceh80` first half): Dual-format check engine, research contract, and IPD schema/lint** - `agent_workflows/check_engine.py`, `agent_workflows/research_contract.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`, `tests/test_artifact_id_checks_and_lint.py`. Depends on: `executed:93day-tot39`.
  - **Order 02b (replaces `25gob-ceh80` second half): Dual-format runner core, commit identity, and completion verification** - `agent_workflows/runner_shared.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/completion.py` (behavioral verification), `tests/test_artifact_id_runners_and_commit.py`. Depends on: `executed:<02a>`.
  - **Order 02c (new sibling child): Direct check/lint/attention/review/release/spec/backlog read callees** - `agent_workflows/review_findings.py`, `agent_workflows/reviews.py`, `agent_workflows/ipd_set_plan.py`, `agent_workflows/releases.py`, `agent_workflows/attention.py`, `agent_workflows/plans.py`, plus read-only `is_valid_id6`/`ID6_RE` paths in `agent_workflows/specs.py`, `agent_workflows/backlog.py`, and `agent_workflows/ipd_authoring.py` (with end-to-end mixed-format `aw check` and `aw attention` tests). Depends on: `executed:<02a>`.
  - **Order 02d (new sibling child; split into two ~8-file children if needed for `IPD-Z603`): Lifecycle, index, archive, rename, status, prompts, research CLI, hooks, and diagnostics** - `agent_workflows/ipd_lifecycle.py`, `agent_workflows/plans_index.py`, `agent_workflows/plans_archive.py`, `agent_workflows/plans_refs.py`, `agent_workflows/prompts.py`, `agent_workflows/prompts_index.py`, `agent_workflows/research_cmd.py`, `agent_workflows/research_index.py`, `agent_workflows/set_records.py`, `agent_workflows/status_set.py`, `agent_workflows/meta_cli.py`, `agent_workflows/artifact_rename.py`, `agent_workflows/cli.py` (read sites), `agent_workflows/hooks/executed_transition_gate.py`, `agent_workflows/hooks/meta_log_append_gate.py`, `agent_workflows/hooks/ipd_dependency_statement_gate.py`, `agent_workflows/doctor.py`, `agent_workflows/production_checks.py`, `agent_workflows/spec_citations.py`. Depends on: `executed:<02c>`.
  - **Order 02e (new sibling child): Runner companion, question inbox, and observability/dashboard readers** - `agent_workflows/work_cmd.py`, `agent_workflows/agy_run.py`, `agent_workflows/review_sequence.py`, `agent_workflows/question_inbox.py`, `agent_workflows/run_dashboard.py`, `agent_workflows/run_viewer.py`, `agent_workflows/run_analytics_telemetry.py`, `agent_workflows/aw_profile.py`, `agent_workflows/partition.py`. Depends on: `executed:<02b>`.
  - **Order 03 (existing, re-gated): `57wuc-fon53`** - `MNCuVCu-CuVCuMN` allocator, issuance gate, mnemonic `<setid>` enforcement. Depends on: `executed:<02d>`, `executed:<02e>` (plus any decision from `12cub-gaj65` on the 5 additional minting modules).
  - **Order 04 (existing): `62tim-vaj20`** - opt-in enablement preflight, mixed-format rehearsal, docs/spec sync. Depends on: `executed:57wuc-fon53`.

### Step S5

- Checked: `OQ-01` resolved by maintainer (`Option 2`, 2026-12-04); zero open questions remain on `25gob-ceh80`. `F-06` transitioned from `OPEN` to `REPLAN`, which forces verdict `REJECT - NEEDS REPLAN` and readiness `no-go` per `steps/r6-decomposition.md` and `steps/s7-finalize.md`.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| F-01 | HIGH | IN-SCOPE | references | `agent_workflows/research_contract.py::_CORE_RE:297`, `_CITE_RSCH_RE:52`, `validate_frontmatter:537` | Falsely claimed `research_contract.py` owns its own `_CORE_RE` regex while omitting `_CITE_RSCH_RE` and `validate_frontmatter` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Fixed in Round 1 |
| F-02 | HIGH | IN-SCOPE | contracts | `agent_workflows/ipd_schema.py::CARRIER_ID6_RE:1817`, `agent_workflows/ipd_lint.py::ORCH_ROW_GRAMMAR:294`, `agent_workflows/check_engine.py::_CITED_SPEC_TOKEN_RE:10466` | Misattributed `Carrier:` to `check_engine.py`, omitted `ORCH_ROW_GRAMMAR` regex-fragment update, and omitted `check_engine` direct `_core.ID6_RE` / `_CITED_SPEC_TOKEN_RE` sites | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Fixed in Round 1 |
| F-03 | HIGH | IN-SCOPE | security | `agent_workflows/runner_shared.py::ID6_RE:242`, `17240`, `17415`, `18711`, `18720`, `21416`, `40633`, `60529`; `agent_workflows/git_commit_helper.py::_ENV_ITEM_ID6_RE:540`; `agent_workflows/completion.py::_id6_of_path:1335` | Omitted hyphen-splitting traps, `len == 6` guards, `$` trailing-newline bugs, `re.IGNORECASE` trap, non-artifact `\d{6}` shard guard, and accurate `git_commit_helper`/`completion` roles | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Fixed in Round 1 |
| F-04 | HIGH | IN-SCOPE | executability | `steps/r2-executability.md`, `steps/s7-finalize.md`, `25gob-ceh80` `## Approval and execution gate` | Execution contract unconditionally instructed `aw ipd finalize` and omitted approval, prerequisite, isolation, and never-push clauses | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Fixed in Round 1 and updated in Round 2 with `REPLAN` / `NO-GO` gate note |
| F-05 | MEDIUM | IN-SCOPE | traceability | `aw ipd lint --phase author` (`IPD-Z603`, `IPD-C802`), `steps/r2-executability.md` | Missing qualified `76yeh-wib20` citations, suite-only `V-05`, unscoped `ruff`, missing targeted test files, and two em dashes | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Fixed in Round 1 |
| F-06 | HIGH | UNDER-SCOPE | decomposition | Maintainer decision 2026-12-04 on `OQ-01` (`Option 2`); `agent_workflows/review_findings.py:948,1181`, `reviews.py:230`, `ipd_set_plan.py:315`, `releases.py:72`, `attention.py:3114`, `plans.py:144`, `specs.py:405`, `backlog.py:469`, `ipd_authoring.py:363`, plus ~19 unowned consumer modules; `runner_shared.py` (63.2k lines) + `check_engine.py` (13.2k lines) | Direct runtime callees and ~19 additional consumer modules across `agent_workflows/` still reject `43bim-tox82`, and `25gob-ceh80` bundles 63k-line `runner_shared.py` and 13k-line `check_engine.py` with four other modules in 3 E-items | C:Medium-High; U:Medium; S:Low; F:Medium-High; Overall:Medium-High | REPLAN | Maintainer chose Option 2 on `OQ-01` (2026-12-04): split `25gob-ceh80` into two replacement child plans (`02a` checks/research/schema/lint and `02b` runner_shared/git_commit_helper/completion) and add sibling child plans (`02c`-`02e`) before `57wuc-fon53` for the ~28 unowned consumer modules, update orchestrator `12cub-gaj65`, and supersede `25gob-ceh80`. Verdict: `REJECT - NEEDS REPLAN`; readiness: `no-go` (strength: very strong, directly instructed by maintainer) |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-04 | How to finalize `25gob-ceh80` after the maintainer chose Option 2 on `OQ-01` (`02-25gob-ceh80-a1-artifact-ids-unowned-modules-and-sizing`)? | Mark `OQ-01` `resolved`, mark `F-06` `REPLAN`, record the full Set split breakdown in Round 2, and record gate verdict `REJECT - NEEDS REPLAN` with `--readiness no-go` and status `reviewed` | Mark `APPROVE WITH REVISIONS APPLIED` / `go-pending-approval` (would authorize executing the unsplit 7-module plan, violating maintainer's Option 2 decision and `steps/r6-decomposition.md`) | Maintainer answer 2026-12-04 (`Option 2`) + `steps/r6-decomposition.md` + `steps/s7-finalize.md` | yes |
