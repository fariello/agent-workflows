---
subject: 60rub-foq30
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/60rub-foq30.jsonl; use `aw show 60rub-foq30`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 60rub-foq30

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` and Mermaid diagram | Single 58-word sentence; node `A` said `"Build or inspect"` and node `G` omitted `--preset completely-clean-target` | Split `## Goal` into two concise sentences; updated diagram nodes `A`, `B`, `C`, `E`, `F`, and `G` to match `python3 -m build --wheel`, `register=False`, and `--preset completely-clean-target` | Aligns prose and diagram with `technical-writing.md` requirements 2 and 12(d)-(e) (`PR-002`, `PR-004`) |
| `E-01` (1)-(2) | Suggested marking the wheel-build test `@pytest.mark.slow` or falling back loosely; omitted `register=False` + `AW_HOME`/`HOME` isolation and R1/A2 byte alignment | Aligned with `tests/test_packaging.py` (`python3 -m build --wheel` once in `setUpClass`, loud `AssertionError` on real build failure, not marked `@pytest.mark.slow`), added `register=False` + `AW_HOME`/`HOME` isolation, and aligned R1/A2 byte checks | Prevents dropping packaging regression gate from bare `pytest` and prevents host-registry mutation (`PR-002`, `PR-003`) |
| `E-02` (1)-(4) and `F-01`..`F-02` | Implied `engine.install_into_repo` had a `clean_delta` kwarg; omitted `doctor.probe_installed_doc_references` on legacy/companion, zero stray target-local `.aw/records/`, `git status --porcelain --ignored`, P16/D138, and `tests/slow_allowlist.txt` TAB format / `--scope-ack`; `F-01` lacked `::packaged_source_root` | Aligned clean-delta with `aw install <target> --preset completely-clean-target -y --no-interactive` (`tests/test_system_root_accessor.py::test_write_side_clean_delta_install`), added `doctor.probe_installed_doc_references` and zero stray `.aw/records/`, added P16/D138 and `<node_id><TAB><reason>` / `--scope-ack`, and normalized `F-01`/`F-02` citations | Fixes nonexistent API assumption and closes layout verification gaps (`PR-002`, `PR-003`, `PR-004`) |
| `## Required tests / validation` and `V-01`..`V-02` | Omitted `tests/test_packaging.py`, R1/A2 budget check in `V-01`, and zero stray target-local `.aw/records/` in `V-02` | Added `tests/test_packaging.py`, aligned `V-01` with R1/A2 byte checks, and aligned `V-02` with companion and `completely-clean-target` assertions | Keeps verification evidence complete and aligned (`PR-003`) |
| `## Approval and execution gate` | Omitted open-questions status, scope fence, pasted-output honesty rule, and isolated-worktree path-scoped commit/never-push; unconditionally directed `aw ipd finalize 60rub-foq30` | Added complete five-element execution contract naming `tests/test_instrdiscovery_packaging_layouts.py` and `tests/slow_allowlist.txt` (with `--scope-ack` guidance), hard-MUST pasted-output rule, path-scoped `aw commit`/never-push, and conditional runner/executor `aw ipd finalize` ownership | Conforms gate to `.aw/records/plans/README.md` and `steps/s7-finalize.md` (`PR-001`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 60rub-foq30`, `.aw/records/meta/60rub-foq30.jsonl`, `.aw/records/plans/pending/20261221-instrdiscovery-12-60rub-foq30-verify-packaged-distribution-and-legacy-companion-and-clean.ipd.md` (2 `E-*` items, 2 task groups, 2 `scope_paths`, no `.spec.md` edits), and Set `instrdiscovery` siblings (`44zaw-pav94`, `33qap-xaz73`, `98zin-fuy39`, `97zud-mew53`).

1. No: adds only `tests/test_instrdiscovery_packaging_layouts.py` and optionally `tests/slow_allowlist.txt` without changing specs, CLI contracts, or runtime code.
2. No: touches no guarded security, commit, worktree-isolation, or sandbox module.
3. No: bounded to 2 `E-*` items across 2 task groups and 2 files.
4. Yes: `scope_paths` explicitly lists `tests/test_instrdiscovery_packaging_layouts.py` and `tests/slow_allowlist.txt`.
5. Yes: marking the wheel-packaging guard `@pytest.mark.slow` removes it from bare `pytest` and CI; omitting `register=False` and `AW_HOME` isolation mutates host `$AW_HOME/config/registry.json`; and Orders 13 and 14 rely on `60rub-foq30` for acceptance item A4.

Assigned tier: `standard`.

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261221-instrdiscovery-12-60rub-foq30-verify-packaged-distribution-and-legacy-companion-and-clean.ipd.md` (0 unresolved across 18 checked pre-edit; re-checked post-edit), `pyproject.toml`, `agent_workflows/_compat.py::packaged_source_root`, `agent_workflows/engine.py::install_into_repo`, `agent_workflows/project_schema.py`, `agent_workflows/reporting_contract.py::contract_text` (verified zero `.aw/` references), `tests/test_packaging.py`, `tests/test_packaging_distribution.py`, `tests/test_slow_report.py`, `tests/slow_allowlist.txt`, `tests/test_system_root_accessor.py::test_write_side_clean_delta_install`, and backlog `40web-nos22` R3/A4.
- Caught wheel-build `setUpClass` / non-`slow` precedent, `install_into_repo` lacking a `clean_delta` parameter (real CLI preset is `--preset completely-clean-target`), and `register=False` isolation (`PR-002`).

### Step R2

- Checked: `E-01`..`E-02` to `V-01`..`V-02` 1:1 bijection, `scope_paths` (2 files, unchanged), `item_dependencies: executed:44zaw-pav94` (guarantees compacted 8 KiB block and relocated destinations exist before verification), `from_backlog: 40web-nos22`, `blocks_release: next`, `priority: high`, `work_kind: bug`, `aw ipd lint --phase author --agent` (clean, exit 0, 0 findings), `IPD-Q502` (no disguised human preconditions; no `attended: required` needed), durable carriers in `## Deferred / out of scope (with reason)` (`33qap-xaz73` and `98zin-fuy39` resolve to pending plans depending on `executed:60rub-foq30`), and `## Approval and execution gate` execution contract.
- Repaired missing execution-contract elements and unconditional `aw ipd finalize` (`PR-001`).

### Step R3

- Checked: full security and privacy rubric over test isolation (`register=False` + isolated `AW_HOME`/`HOME` so host `$AW_HOME/config/registry.json` is never mutated), clean-delta zero-target-write invariant (`git status --porcelain --ignored` + file-tree diff), companion isolation (no target-local `.aw/records/`), and zero external network calls during offline tests.

### Step R4

- Checked: correctness and data integrity (real built wheel via `python3 -m build --wheel`, zero dev-checkout dependency, R1 trailing-newline boundary, legacy zero-`.aw/` check, companion headroom + zero stray `.aw/records/`, clean-delta zero-write invariant), architecture and KISS (reusing `tests/test_packaging.py` and `tests/test_system_root_accessor.py` patterns with zero new runtime dependencies per `DECISIONS.md` D138), anti-regression and domain invariants (keeping wheel packaging guard blocking in bare `pytest` rather than hiding behind `@pytest.mark.slow`), testing and verification (behavioral tests per `GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`, `< 2.0 s` `call` durations, `0 unlisted slow tests`, plus `tests/test_packaging.py` and `tests/test_slow_report.py`), right-sizing (2 focused E-items, 2 scope paths), Mermaid diagram alignment (`technical-writing.md` requirement 12), and `## Spec / documentation sync` (accurate and verified).

### Step S5

- Checked: `## Open questions` (none pre-existing), `IPD-Q502` disguised preconditions (none), and gating findings (`PR-001`..`PR-004` all carry Low remediation risk and are `FIXED` in place; zero unfixed `HIGH` or `BLOCKER` findings remain; zero self-resolved open questions requiring a `### Decisions` row).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | UNDER-SCOPE | R2 / S7 execution contract | `.aw/records/plans/pending/20261221-instrdiscovery-12-60rub-foq30-verify-packaged-distribution-and-legacy-companion-and-clean.ipd.md#Approval and execution gate` | Gate omitted four mandatory execution-contract elements (open-questions status, scope fence with 2026-09-01 `--scope-reason`/`--scope-ack` wording, pasted-output honesty rule, and isolated-worktree path-scoped commit/never-push) and unconditionally directed `aw ipd finalize 60rub-foq30` instead of specifying conditional runner/executor ownership. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added the complete five-element execution contract to `## Approval and execution gate` naming both `scope_paths`, `--scope-ack` guidance for `tests/slow_allowlist.txt`, hard-MUST pasted-output rule, path-scoped `aw commit`/never-push, and conditional runner/executor `aw ipd finalize` ownership (recommendation strength: very strong). |
| PR-002 | HIGH | IN-SCOPE | R1 / R2 / R4 wheel-build pattern, non-`slow` guard, clean-delta CLI preset, and `register=False` | `tests/test_packaging.py:13-22,72-104`; `tests/test_system_root_accessor.py::test_write_side_clean_delta_install:252`; `agent_workflows/engine.py::install_into_repo:10077`; `agent_workflows/project_schema.py:187` | `E-01` (1) suggested marking the wheel test `@pytest.mark.slow` (which deselects it from bare `pytest` and makes CI advisory, contradicting `tests/test_packaging.py` OQ-01); `E-02` (3) and `F-02` implied `install_into_repo` has a `clean_delta` parameter rather than `--preset completely-clean-target`; and `E-01`/`E-02` omitted `register=False` + `AW_HOME`/`HOME` isolation. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Aligned `E-01` with `tests/test_packaging.py` (`python3 -m build --wheel` in `setUpClass`, unmarked by `@pytest.mark.slow`, loud failure on real build errors), aligned `E-02` (3) and `F-02` with `--preset completely-clean-target` + isolated `HOME`/`AW_HOME`, and required `register=False` + `AW_HOME`/`HOME` isolation across all test installs (recommendation strength: very strong). |
| PR-003 | MEDIUM | UNDER-SCOPE | R1 / R4 layout checks, R1/A2 alignment, P16, and `V-01`/`V-02` | `agent_workflows/doctor.py::probe_installed_doc_references`; `GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`; `DECISIONS.md` D138; `.aw/records/plans/pending/20261221-instrdiscovery-12-60rub-foq30-verify-packaged-distribution-and-legacy-companion-and-clean.ipd.md` `E-01`, `E-02`, `V-01`, `V-02` | `E-01`/`E-02` omitted R1 trailing-newline exclusion and A2 alignment, omitted `doctor.probe_installed_doc_references` on legacy and companion installs, omitted zero stray target-local `.aw/records/` check in companion mode, omitted `git status --porcelain --ignored` in clean-delta mode, omitted P16/D138 conventions, and omitted `tests/test_packaging.py` from `Required tests / validation` and `V-02`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added R1/A2 byte alignment, `doctor.probe_installed_doc_references` checks, zero stray `.aw/records/` check, `git status --porcelain --ignored`, P16/D138 conventions, and `tests/test_packaging.py` in `Required tests / validation` and `V-02` (recommendation strength: strong). |
| PR-004 | LOW | IN-SCOPE | Check P technical writing, diagram alignment, and `F-01` citation | `.aw/records/plans/pending/20261221-instrdiscovery-12-60rub-foq30-verify-packaged-distribution-and-legacy-companion-and-clean.ipd.md` `## Goal`, `F-01` | `## Goal` was a 58-word single sentence, Mermaid diagram nodes `A` and `G` were vague, and `F-01`'s source column omitted `::packaged_source_root` (`technical-writing.md` requirements 2 and 12(d)-(e)). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split `## Goal` into two concise sentences, aligned diagram nodes `A`-`G` with normative steps, and normalized `F-01`'s source citation to `agent_workflows/_compat.py::packaged_source_root` (recommendation strength: strong). |
