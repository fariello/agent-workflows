---
subject: 80wub-vad39
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/80wub-vad39.jsonl; use aw show 80wub-vad39; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 80wub-vad39

## Round 1

This review ran in the isolated review-sweep lane worktree `review-sweep-run-20261201T041846Z-3200633`. The target plan `.aw/records/plans/pending/20261130-metastore-341-80wub-vad39-allow-explicitly-named-records-paths-in-m0001-preflight-and.ipd.md` was committed and unchanged, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings). After edits, `aw ipd lint --phase review-finalize --agent` returned `clean` (exit 0, 0 findings). The plan is a child (`- Kind: child`), so `aw ipd coverage` does not apply.

### Step T

1. Yes; the plan amends approved spec `45xew-rij49` Section 5.2 steps 1 and 7 and changes the contract of the public `aw migrate metadata --include-paths` option and its help text.
2. Yes, partly; it changes what the migration stages into its one commit and relaxes the step-1 preflight that guards uncommitted record edits, though it touches none of the listed guard modules.
3. No; 5 execution items in 3 task groups over 3 production files, 1 spec, and 2 test files, all in the m0001 migration.
4. Yes; `- Scope-Paths:` declares the plan, spec `45xew-rij49`, `m0001_metadata_v2.py`, `m0001_preflight.py`, `cli.py`, and the two test files.
5. Yes; a wrong exemption could stage or override an operator's unrelated uncommitted record edit, and the cutover commit is hard to undo once published.

AW-TIER: standard

### Step P

- Checked: the whole plan against `.aw/system/workflows/technical-writing/technical-writing.md` requirements 1 to 12, including the plan's Mermaid flowchart (requirement 12(d) and (e)).
- Found: the flowchart omitted the `--force` branch of the uncommitted-records decision; terms varied between "listed", "unlisted", and "named"; E-04's expected outcome ("cover all allow, exempt, stage, and fail-closed paths") was not verifiable (`PR-005`, `PR-002`). Fixed in place. Front-matter values were not changed, so the front matter's "unlisted" is kept and the body now uses "unlisted" consistently, defined in E-03.

### Step R1

- Checked: `agent_workflows/migrations/m0001_preflight.py::_check_uncommitted_records` (lines 143-197: plain `git status --porcelain` with a records pathspec, any output refuses), `::check_preflight` (366-439, existing `skip_uncommitted` parameter); `agent_workflows/migrations/m0001_metadata_v2.py::normalize_include_paths` (1148-1237, blanket records-root refusal at 1194-1202, docstring at 1154-1160), `::_collect_stageable_paths` (1052-1145), `::run` (2281-2348, normalizes before preflight at 2320), `::_resume_applying_journal` (2151-2157, `skip_uncommitted=True`), `::_stage_scratch` (648-727, copies the working-tree records tree), `::_save_backup_bytes_keyed` (752-775, backs up disk bytes), `rename_rm:` op id (2066); `agent_workflows/cli.py` `--include-paths` parser (6106-6114) and dispatch (19709-19751); spec `45xew-rij49` Section 5.2 steps 1 and 7 (1807-1833, 1981-1991), AC-27 (289), diagram 4.9.6 node `P` (1728), workflow-history `49mop-nok44 E-01` note convention (2432); backlog `26nav-kun35`; both cutover patches' diff headers and `cli.py`/`m0001_metadata_v2.py` hunk positions; `tests/test_m0001_extra_paths.py` (271 asserts "inside the records root"); `tests/test_m0001_preflight.py` (147-196).
- Found: every code and spec citation resolves. The plan's claims hold: the 9 `.aw/records/` paths in `metastore-docs.cutover.patch`, the single EOF hunk for `m0001_metadata_v2.py` (`@@ -2596,3`), no `cli.py` hunk near line 6106 (nearest at 5510 and 8176), and no patch touching `m0001_preflight.py`, either test file, or spec `45xew-rij49`. Step 7's records-root refusal was authored by plan `82qaw-hav68` E-19 (commit `23fdb5d62`), not by a maintainer decision.

### Step R2

- Checked: E/V bijection (5/5, `- Highest E allocated: 05`), dependency chain E-01 -> E-02 -> E-03 -> E-04 -> E-05, `- Scope-Paths:`, `- Item-Dependencies: executed:95jip-sef30` (already satisfied: `95jip-sef30` is in `executed/`), concrete evidence in each `V-*`, no live-artifact counts used as a bar, runtime-demonstration reachability (no `V-*` demands an observation beyond diffs and test output), and the gate's execution contract.
- Found: the gate lacked the open-questions line, the scope-fence declaration with `--scope-reason`/`--scope-ack`, the paste-actual-output honesty rule, and conditional finalize ownership, and it instructed `aw ipd finalize` unconditionally (`PR-004`). V-01 to V-04 did not demand evidence for the added obligations (`PR-002`, `PR-003`). Fixed in place.

### Step R3

- Checked (full form): the trust boundary is the operator's `--include-paths` list. The allowlist stays default-deny: only explicitly named, non-directory, non-ignored files are exempt, and `meta/` paths are refused before preflight. Symlinked names resolve in `normalize_include_paths`, so a link into `meta/` is refused, and the porcelain path of a symlink does not equal its resolved target, so it fails closed. No secrets, network calls, or new subprocess inputs beyond `git status` with fixed arguments.
- Found: comparing porcelain paths as relative strings would let a companion-records-root entry match a repository path with the same text and be exempted without being named, and default untracked-file collapsing made a named new file in a new directory unmatchable (`PR-001`). Fixed in E-03. Pre-existing behavior noted, not changed: a non-zero `git status` exit is treated as clean in `_check_uncommitted_records`; the plan neither introduces nor relies on it.

### Step R4

- Checked: correctness and data integrity (named dirty edits flow through `_stage_scratch` into conversion; rollback restores disk bytes via `_save_backup_bytes_keyed`), architecture (reuses `normalize_include_paths` output and the existing `check_preflight` parameters; no new mechanism), anti-regression (AC-27 cases, existing companion-root refusal test, cutover patch guard suites), testing, KISS, right-sizing per E-item (each item is one concern; E-02 touches one help string in `cli.py` beside the main change), and `## Spec / documentation sync` (no `docs/`, `README.md`, or `CHANGELOG.md` mention of `--include-paths`).
- Found: the "named edit is not lost" invariant, the mixed named/unlisted case, the `--force` override text, rename parsing, and the untracked-directory case had no test, and the `meta/` refusal test could pass through the missing-file rule (`PR-002`). E-01 left the Section 4.9.6 diagram and AC-27 disagreeing with the new step 1, omitted the `aw specs note` record, and the docstrings of `normalize_include_paths` and `m0001_preflight` were not covered (`PR-003`). Fixed in place.

### Step S5

- Checked: `## Open questions` (`None open`), the questions raised by `PR-001` to `PR-005`, and whether amending approved spec `45xew-rij49` needs a maintainer decision. All were settled from repository evidence and recorded as decisions D-1 to D-4, each reversible. No question is the human's to decide under the askme three-way sort, so the outcome records no questions.
- Sweep (s6): no `E-*`/`V-*` item, `- Scope-Paths:`, or `- Item-Dependencies:` changed; every item, the findings table, proposed changes, diagram, scope check, spec sync section, and gate were re-read against the revised E-01 to E-04 for stale wording ("unlisted", "listed", relative comparison, plain `--porcelain -z`). `aw ipd lint --phase review-finalize --agent` returned clean.
- AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | R3 / R4 A: fail-closed path matching in the step-1 exemption | `agent_workflows/migrations/m0001_preflight.py:155-176` `_check_uncommitted_records` (companion root uses its own git root); `agent_workflows/migrations/m0001_metadata_v2.py:1187` `normalize_include_paths` (returns repository-relative paths) | E-03 said to resolve dirty paths "relative to the repository root (or companion records git root)" and compare them with the repository-relative allowlist, so a companion-root entry could match a same-text repository path and be exempted unnamed. Plain `git status --porcelain` collapses a new untracked directory to `?? dir/`, so a named new file there could never match. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 now runs `git status --porcelain -z --untracked-files=all`, compares absolute paths joined to the resolved git root, states that no companion entry is exempt, and names only unlisted entries in the failure or `--force` override. V-03 demands each. |
| PR-002 | MEDIUM | UNDER-SCOPE | R4 D/E: invariant-to-test mapping and verifiable outcome | `.aw/records/plans/pending/20261130-metastore-341-80wub-vad39-allow-explicitly-named-records-paths-in-m0001-preflight-and.ipd.md` E-04/V-04 (pre-review text); `tests/test_m0001_extra_paths.py:145-189` (committed-bytes pattern) | E-04 did not test that a named dirty edit reaches the commit unchanged (README bytes, converted record body), the mixed named/unlisted refusal, the `--force` override text, rename-entry parsing, or the untracked-directory case; its `meta/` case could pass through the missing-file rule; its expected outcome was not verifiable. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-04 now lists cases (1) to (4) with the assertion each must make, including marker `tree_id` equality via `commit=False`; V-04 demands the quoted assertion per case, with test names as pointers only. |
| PR-003 | MEDIUM | UNDER-SCOPE | R4 spec and documentation sync; technical-writing requirement 12(d) | `.aw/records/specs/approved/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md:289` (AC-27), `:1728` (4.9.6 node `P`), `:2432` (`49mop-nok44 E-01` note); `agent_workflows/migrations/m0001_metadata_v2.py:1154-1160` docstring; `agent_workflows/migrations/m0001_preflight.py:6` module docstring | E-01 amended only Section 5.2 steps 1 and 7, leaving the 4.9.6 diagram and AC-27 contradicting the new rule and no `aw specs note` record; the two docstrings still state the old rule. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 adds the 4.9.6 node `P` label, AC-27 case (1) qualification and case (5), and the `aw specs note` command; E-02 and E-03 update the docstrings; V-01 to V-03 and `## Spec / documentation sync` updated. |
| PR-004 | MEDIUM | IN-SCOPE | R2 G / S7 execution contract | `.aw/system/workflows/plan-review/steps/s7-finalize.md` (execution-contract and scope-fence rules); plan `## Approval and execution gate` (pre-review text) | The gate lacked the open-questions line, the scope-fence declaration with `--scope-reason`/`--scope-ack`, the paste-actual-output honesty rule, and conditional finalize ownership, and it told the executor to run `aw ipd finalize` unconditionally. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Gate rewritten with every element, runner-versus-hand-run finalize ownership, and a stop only for the unsafe case of a cutover patch that no longer applies. |
| PR-005 | LOW | IN-SCOPE | P: diagram and wording | Plan `## Proposed changes` Mermaid flowchart and conventions bullets (pre-review text) | The flowchart had no `--force` branch; the `meta/` refusal message was unspecified though a test must assert it; terms varied; the conventions bullet omitted `tests/test_m0001_preflight.py` and spec `45xew-rij49` from the "no patch touches" list and did not record the scratch/backup and resume facts the design relies on. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Diagram adds the `--force` override branch; E-02 fixes the substring `inside the records meta/ directory`; "unlisted" defined and used consistently; conventions bullets corrected and extended. |

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| E-01 | Amend Section 5.2 steps 1 and 7 only | Four numbered amendments (steps 7 and 1, 4.9.6 node `P`, AC-27) plus `aw specs note` | Spec consistency and record convention (PR-003) |
| E-02 | Targeted `meta/` refusal, pass `allowed_uncommitted` | Adds stable refusal substring, docstring update, resume path left unchanged | Testability and honest documentation (PR-003, PR-005) |
| E-03 | `--porcelain -z`, paths relative to git roots | `--untracked-files=all`, absolute comparison, companion entries never exempt, override text | Fail-closed correctness (PR-001) |
| E-04 | Three loosely stated test cases | Four cases with the assertion each must make | Verifiable invariant coverage (PR-002) |
| V-01 to V-04 | Diffs and pass output | Evidence for each added obligation; quoted assertions per case | E/V evidence match (PR-002, PR-003) |
| Diagram | No `--force` branch | `--force` override branch added | Requirement 12(d) (PR-005) |
| Gate | Short commit/finalize sentence | Full execution contract | PR-004 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | May this plan amend approved spec `45xew-rij49` Section 5.2 step 7 without a separate maintainer decision? | Yes; the plan's human approval covers the amendment, and the `aw specs note` line records it. | Raise a blocking question for the maintainer. | Step 7's records-root refusal came from plan `82qaw-hav68` E-19 (commit `23fdb5d62`), not a maintainer decision; the maintainer decision OQ-12 (`--force` overrides step 1) is unchanged; earlier plans amended this spec the same way (`49mop-nok44 E-01` note, spec line 2432). | yes |
| D-2 | How should the exemption compare dirty paths with the allowlist? | Absolute paths joined to the resolved git root; no companion-root entry is ever exempt. | Relative-string comparison (original text); a companion-relative allowlist. | `normalize_include_paths` refuses paths outside the repository (`m0001_metadata_v2.py:1188-1190`), so a companion file can never be named; relative strings can collide. | yes |
| D-3 | Should the status call list every untracked file? | Yes, `--untracked-files=all`. | Default mode, failing closed on new directories. | E-01's contract accepts "existing non-ignored files"; default mode reports `?? dir/`, which no named file can match and which `normalize_include_paths` refuses to accept as a name. | yes |
| D-4 | Where does the spec's acceptance criterion for the exemption go? | Extend AC-27 (qualify case 1, add case 5). | A new AC row. | AC-27 already owns the step-1 refusal tests (spec line 289) and `tests/test_m0001_preflight.py` cites it. | yes |
