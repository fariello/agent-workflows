---
subject: 83pem-tug85
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/83pem-tug85.jsonl; use `aw show 83pem-tug85`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 83pem-tug85

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `Goal`, `E-01`..`E-03` | 95-word `Goal` sentence with bare `CLI`, dense multi-contract sentences in `E-01` and `E-02`, and overloaded `outdated` label in `E-03(b)` | Split `Goal` into short complete sentences, expanded `command-line interface (CLI)` on first use, tightened `E-01`..`E-03`, and separated `outdated` (retired stock READMEs) from `partial` (customized drifted READMEs) | Satisfies `.aw/system/workflows/technical-writing/technical-writing.md` requirements 1, 2, 7, and 8 (`PR-005`) |
| `E-01(b)`, `E-04(a)`, `E-04(d)` | Read current template text directly from `.aw/system/workflows/templates/` (fails on inline-generated `comms/README.md`), lacked skip-current-template-line / active-vs-negated boilerplate discrimination from reviewed sibling `95yaz-jec51`, and mapped `.aw/records/docs/prompts/` via generic `<tree>` rule | Consumed `spec.expected_bytes` and `probe_installed_doc_parity` from `95yaz-jec51`, mapped `.aw/records/docs/prompts/...` to `.aw/records/prompt-library/...`, kept `.aw/inbox/README.md` under `repo_root`, and added healthy-customized-README (including `comms/README.md`) no-op test coverage | Aligns with reviewed sibling `95yaz-jec51` (`PR-001`, `PR-003`) and prevents corrupting healthy customized READMEs (`PR-002`) |
| `E-01(d)`, `E-04(f)` | Ran `git status --porcelain -- <target_paths>` only in `repo_root` and did not address untracked (`??`) or external-backend targets | Required per-target owning git-root lookup (`repo_root` or companion repo), fail-closed refusal on non-git, untracked (`??`), or dirty targets, and portable relative `dirty_paths` | Prevents exit-128 crashes on companion or home backends and guarantees git-tracked diff review (`PR-003`) |
| `E-02`, `Step 0`, `Findings`, `Proposed changes` | Declared family root `docs` (`command_class="family"`) in `COMMAND_INVENTORY` (breaks conformance tests), omitted `_show_family_help` and `_DESCRIPTIONS`, and omitted Section 11.3 preview/applied and F-08 path-leak rules | Declared only leaf `docs cleanup` in `COMMAND_INVENTORY`, routed bare `aw docs` through `agent_workflows/cli.py::_show_family_help` with `_DESCRIPTIONS` entries, and specified Section 11.3 preview/applied fields and zero raw absolute paths in stdout | Prevents guaranteed CLI conformance failures (`PR-001`) |
| `E-03(a)`, `E-03(c)` | Did not guard `.aw/setup-repo-needed.md` against deletion during targeted `/aw-setup-repo docs` or clarify unstaged working-tree diff review vs `setup-repo.md` staging | Stated explicitly that targeted `/aw-setup-repo docs` never removes `.aw/setup-repo-needed.md` and leaves edits unstaged for `git diff` review (staging only if asked) | Prevents targeted doc cleanup from falsely dismissing full repo setup reminder (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 83pem-tug85`, `.aw/records/meta/83pem-tug85.jsonl`, `.aw/records/plans/pending/20261224-doccleanup-02-83pem-tug85-add-aw-docs-cleanup-engine-and-guided-setup-repo-docs-workfl.ipd.md`, backlog `39voj-gaj99`, orchestrator `20qaj-qit32`, reviewed sibling `95yaz-jec51`, and `.aw/config/project.json` (5 `E-*` items, 2 task groups, 7 `scope_paths`; `from_backlog: 39voj-gaj99`, `item_dependencies: executed:95yaz-jec51`, no `.spec.md` edits).

1. Yes: introduces a new public CLI family `aw docs`, new mutation leaf `aw docs cleanup`, new module `agent_workflows/doc_cleanup.py`, and targeted `/aw-setup-repo docs` workflow mode.
2. No: touches none of the seven guarded modules in `.aw/config/project.json` `quickpipe.excluded_paths`.
3. Yes (moderate): five execution items across seven files spanning core engine, CLI wiring, conformance matrix, workflow documentation, and tests, depending on prerequisite child `95yaz-jec51`.
4. Yes: all seven target files are explicitly declared in `scope_paths`.
5. Yes: `aw docs cleanup --apply` mutates user-owned repository READMEs in place; a faulty boilerplate matcher or git-cleanliness guard could corrupt user prose, and a broken `COMMAND_INVENTORY` declaration fails CLI conformance gates.

AW-TIER: complex

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261224-doccleanup-02-83pem-tug85-add-aw-docs-cleanup-engine-and-guided-setup-repo-docs-workfl.ipd.md` (0 unresolved across 55 pre-edit citations), backlog `39voj-gaj99`, orchestrator `20qaj-qit32`, reviewed sibling `95yaz-jec51` and its review record `.aw/records/reviews/20261224-doccleanup-01-95yaz-jec51-classify-installed-doc-parity-drift-in-engine-and-aw-doctor.review.md`, `agent_workflows/command_surface.py::COMMAND_INVENTORY` (verified 0 `command_class="family"` entries), `agent_workflows/cli.py::_show_family_help` and `agent_workflows/cli.py::_DESCRIPTIONS`, `agent_workflows/doctor.py::probe_installed_doc_references`, `agent_workflows/engine.py::git_available`, `agent_workflows/renderers.py::get_renderer`, `.aw/system/workflows/setup-repo/setup-repo.md`, `.aw/system/workflows/setup-repo/README.md`, `.opencode/commands/aw-setup-repo.md`, `.claude/commands/aw-setup-repo.md`, `.agents/skills/setup-repo/SKILL.md`, `.aw/system/workflows/templates/`, `tests/conformance_matrix.py`, `tests/test_command_surface_declarations.py`, `tests/test_conformance_matrix_structure.py`, `tests/test_family_root_agent_conformance.py`, and `tests/test_agent_surface_conformance.py`.

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, 0 findings), 1:1 `E-*`/`V-*` bijection (`E-01`/`V-01` through `E-05`/`V-05`), `scope_paths` (7 files, disjoint from sibling `95yaz-jec51`), `item_dependencies: executed:95yaz-jec51`, `## Deferred / out of scope (with reason)` carriers (`- Carrier: 95yaz-jec51` with discharge step in `E-05`/`V-05`, and `- Carrier-Declined:` for standalone `/aw-cleanup-docs`), `## Approval and execution gate` (all five execution-contract clauses present), and runtime-demonstration reachability.
- Found and fixed `PR-001` (removed invalid `family` entry from `COMMAND_INVENTORY`, added `_show_family_help`, `_DESCRIPTIONS`, Section 11.3 preview/applied fields, and F-08 portable path rule).

### Step R3

- Checked: Security and privacy posture against `steps/r3-security.md` (full form).
- Preview-by-default (`--apply` required to write, `--yes` required under `--agent`/`--json`, exit `2` refusal without `--yes`), non-destructive separation of `known-stale` vs `user-owned` files, fail-closed git-tracked cleanliness check across owning git roots including untracked/non-git targets (`PR-003`), zero raw absolute host/project paths in stdout (`PR-001`), and never auto-committing or pushing. Zero remaining security or privacy findings.

### Step R4

- Checked: CLI conformance contracts (`PR-001`), boilerplate false-positive avoidance and inline `comms/README.md` template handling (`PR-002`), companion, home, and untracked git-cleanliness edge cases (`PR-003`), `setup-repo-needed.md` preservation on targeted mode (`PR-004`), behavioral-only testing (`GEMINI.md` Rule 6), right-sizing (5 focused E-items across 7 scope paths), and `## Spec / documentation sync` (`setup-repo.md` and `setup-repo/README.md` updated in `E-03`; shims already pass `$ARGUMENTS`).

### Step R5

- Checked: All eight reviewer personas from `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas` (QA/QC, testing/regression, UI/UX, architect, software engineer, power user, novice, stakeholder).
- QA/QC and Testing surfaced `PR-001` (broken `COMMAND_INVENTORY` family declaration and Section 11.3/F-08 conformance), `PR-002` (inline `comms/README.md` and healthy customized template regression), and `PR-003` (untracked/external-backend git guard). UI/UX, Novice, and Power User surfaced `PR-004` (targeted `/aw-setup-repo docs` must not clear `.aw/setup-repo-needed.md` and must clearly leave unstaged `git diff` review). Stakeholder and Architect verified full coverage of `39voj-gaj99` Requirements 1-3 and Acceptance Criteria 2-4 without duplicating hash tables or expanding the slash-command surface.

### Step R6

- Checked: Scope and conceptual density of `83pem-tug85` (5 `E-*` items across 2 task groups and 7 declared `scope_paths`) within Set `doccleanup` (already decomposed into Order 01 `95yaz-jec51` for detection/doctor and Order 02 `83pem-tug85` for cleanup engine + CLI + guided workflow + combined-HEAD verification). Each E-item owns one focused deliverable, and the engine, CLI surface, workflow prose, and tests form one indivisible vertical slice.
- Split-Recommended: no

### Step R7

- Checked: Cross-plan consistency across Set `doccleanup` (`20qaj-qit32` Order 00, `95yaz-jec51` Order 01, `83pem-tug85` Order 02) and source backlog `39voj-gaj99`.
- Scope partitions are strictly disjoint (`95yaz-jec51` owns `engine.py`, `check_engine.py`, `doctor.py`, `test_doctor_doc_parity.py`; `83pem-tug85` owns `doc_cleanup.py`, `cli.py`, `command_surface.py`, `setup-repo.md`, `setup-repo/README.md`, `conformance_matrix.py`, `test_doc_cleanup.py`); `item_dependencies: executed:95yaz-jec51` matches `20qaj-qit32`; `- Carrier: 95yaz-jec51` has an explicit discharge step in `E-05`/`V-05`. Reconciled `83pem-tug85` `E-01(b)` with `95yaz-jec51`'s Round 1 revisions (`template_name == ""` / `spec.expected_bytes` for inline `comms/README.md`, and skip-current-template-lines / active-vs-negated boilerplate discrimination) in `PR-002`.

### Step S5

- Checked: `## Open questions`, `## Deferred / out of scope (with reason)`, and `## Approval and execution gate`.
- Zero open questions, zero disguised human preconditions (`IPD-Q502`), zero irreversible reviewer decisions, and all five findings (`PR-001` through `PR-005`) carry `Overall: Low` remediation risk and were fixed in place.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | R2 & R4-A / CLI Conformance (`COMMAND_INVENTORY`, `_show_family_help`, Section 11.3, F-08) | `agent_workflows/command_surface.py::COMMAND_INVENTORY` (0 `command_class="family"` entries); `tests/test_conformance_matrix_structure.py:63-75` (`test_declared_absent_leaves_matches_pinned_set`); `tests/test_command_surface_declarations.py:62-115`; `tests/test_agent_surface_conformance.py:290-346`; `agent_workflows/cli.py:226,31036` (`_DESCRIPTIONS`, `_show_family_help`); `.aw/records/plans/pending/20261224-doccleanup-02-83pem-tug85-add-aw-docs-cleanup-engine-and-guided-setup-repo-docs-workfl.ipd.md:45-46` (`E-02`) | `E-02` instructed declaring family root `docs` (`command_class="family"`) in `COMMAND_INVENTORY`, which holds leaves only and fails `test_declared_absent_leaves_matches_pinned_set` and `test_zero_unreachable_command_declarations`; `E-02` also omitted `_show_family_help`, `_DESCRIPTIONS` entries, Section 11.3 preview/applied rules (`applied=False`, `"--apply"` in `next`, `complete=True` on apply), and F-08 no-absolute-path output rules. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` to declare only leaf `docs cleanup` in `COMMAND_INVENTORY`, route bare `aw docs` through `agent_workflows/cli.py::_show_family_help` with `_DESCRIPTIONS` entries for `"docs"` and `"docs cleanup"`, enforce Section 11.3 preview/applied contract fields, and require portable relative paths with zero raw absolute paths in stdout (recommendation strength: very strong). |
| PR-002 | HIGH | IN-SCOPE | R7 & R4-A / Cross-Plan Contract with Reviewed Sibling `95yaz-jec51` | `.aw/records/plans/pending/20261224-doccleanup-01-95yaz-jec51-classify-installed-doc-parity-drift-in-engine-and-aw-doctor.ipd.md` (`E-01`, `E-03(c)`); `.aw/records/reviews/20261224-doccleanup-01-95yaz-jec51-classify-installed-doc-parity-drift-in-engine-and-aw-doctor.review.md` (`PR-001`, `PR-003`); `.aw/records/plans/pending/20261224-doccleanup-02-83pem-tug85-add-aw-docs-cleanup-engine-and-guided-setup-repo-docs-workfl.ipd.md:37-40` (`E-01(b)`) | `E-01(b)` read current template paragraphs from `.aw/system/workflows/templates/` (which fails on inline-generated `comms/README.md` with `template_name == ""`), omitted `95yaz-jec51`'s skip-current-template-line and active-vs-negated boilerplate discrimination (risking corruption of healthy customized copies of current templates), and mapped `.aw/records/docs/prompts/...` via generic `<tree>` instead of `.aw/records/prompt-library/...`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01(b)` to read canonical template text from `spec.expected_bytes` returned by `iter_scaffold_readme_specs`, reuse `probe_installed_doc_parity` and `doctor._fence_step`, skip lines in `spec.expected_bytes` and negated/retirement wording, map `.aw/records/docs/prompts/...` to `.aw/records/prompt-library/...`, keep `.aw/inbox/README.md` under `repo_root`, and added a healthy-customized-README (including `comms/README.md`) no-op test in `E-04(d)` (recommendation strength: very strong). |
| PR-003 | HIGH | IN-SCOPE | R4-A & R3 / Git-Tracked Guard for External Backends and Untracked Files | `.aw/records/plans/pending/20261224-doccleanup-02-83pem-tug85-add-aw-docs-cleanup-engine-and-guided-setup-repo-docs-workfl.ipd.md:40` (`E-01(d)`); `agent_workflows/engine.py::git_available` | `E-01(d)` checked `git status --porcelain -- <target_paths>` only in `repo_root` (which exits 128 on companion or home records paths outside `repo_root`) and did not explicitly fail closed on untracked (`??`) target files that have no git diff baseline. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01(d)` and `E-04(f)` to resolve each scheduled target's owning git repository root (`repo_root` or companion repo), fail closed without modifying any file if any target is outside a git work tree, is untracked (`??`), or has uncommitted modifications, and report portable relative `dirty_paths` (recommendation strength: very strong). |
| PR-004 | MEDIUM | IN-SCOPE | R4-F & R5 / Targeted `/aw-setup-repo docs` Reminder Guard and Diff Clarity | `.aw/system/workflows/setup-repo/setup-repo.md:32,254-258` ("Stage, do not commit", "Clear the setup reminder"); `.aw/records/plans/pending/20261224-doccleanup-02-83pem-tug85-add-aw-docs-cleanup-engine-and-guided-setup-repo-docs-workfl.ipd.md:52-58` (`E-03`) | `setup-repo.md` Finish removes `.aw/setup-repo-needed.md` on completion; without an explicit exclusion in `E-03`, targeted `/aw-setup-repo docs` would delete `.aw/setup-repo-needed.md` even though secret scanning, `.gitignore`, CI, and pre-commit steps were skipped, and `E-03(c)` did not clarify leaving edits unstaged for `git diff` vs `setup-repo.md`'s default staging rule. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03(a)` and `E-03(c)` to specify that targeted `/aw-setup-repo docs` never removes `.aw/setup-repo-needed.md` and leaves edits in the working tree for `git diff` review (staging only if requested, never auto-committing or pushing) (recommendation strength: very strong). |
| PR-005 | LOW | IN-SCOPE | Check P / Technical Writing Standard | `.aw/records/plans/pending/20261224-doccleanup-02-83pem-tug85-add-aw-docs-cleanup-engine-and-guided-setup-repo-docs-workfl.ipd.md:10,37-58` (`Goal`, `E-01`..`E-03`); `.aw/system/workflows/technical-writing/technical-writing.md` (requirements 1, 2, 7, 8) | `Goal` was a 95-word sentence using bare `CLI`, `E-01`..`E-02` had overly long sentences, and `E-03(b)` used `outdated` for both retired stock READMEs and customized drifted READMEs. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split `Goal` into short complete sentences, expanded `command-line interface (CLI)` on first use, tightened `E-01`..`E-03`, and distinguished `outdated` (retired stock READMEs) from `partial` (customized drifted READMEs) in `E-03(b)` (recommendation strength: strong). |
