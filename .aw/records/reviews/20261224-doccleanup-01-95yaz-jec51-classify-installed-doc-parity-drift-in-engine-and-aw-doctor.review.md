---
subject: 95yaz-jec51
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/95yaz-jec51.jsonl; use `aw show 95yaz-jec51`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 95yaz-jec51

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01` | Did not enumerate the exact scaffold READMEs included in `iter_scaffold_readme_specs` or the `template_name` value for inline-generated `comms/README.md` | Enumerated all scaffolded records/inbox READMEs matching `collect_scaffold_members`, specified `template_name=""` for inline-generated `comms/README.md`, and specified `retired_hashes=frozenset()` for READMEs without retired hashes (`plans/executed/README.md`, `.aw/inbox/README.md`) | Prevents `FileNotFoundError` in sibling `83pem-tug85` and clarifies the shared `engine.py` contract (`PR-003`) |
| `E-03(c)`, `E-04(d)` | Checked `boilerplate_signals` with raw substring tokens (`INDEX.md`, `INDEX.json`, `STATUS.md`, `YYYYMMDD-HHMM-NN-`, `## Workflow history`) that already appear as retirement/grandfathering explanations in current shipped templates | Required skipping stripped lines already present in `spec.expected_bytes`, distinguishing active legacy claims from negative retirement/grandfathering prose, reusing `doctor._fence_step`, keeping `.aw/inbox/README.md` under `repo_root`, and adding a fresh-install + custom-note invariant test across every scaffold README | Prevents guaranteed false-positive `doctor.doc-customized-drift` on healthy customized copies of `plans/README.md`, `research/README.md`, `specs/README.md`, `prompts/README.md`, and `prompts/pending/README.md` (`PR-001`) |
| `E-03(e)`, `E-04(d)` | Enriched `build_remediation` for `doctor.dangling-doc-reference` without specifying fallback behavior for `AGENTS.md`, missing/synthetic locations, or single-path lookup | Specified single-path lookup against `iter_scaffold_readme_specs` for existing on-disk scaffold READMEs, with safe fallback to generic guidance (or `aw install` for `AGENTS.md`) on non-scaffold or missing paths, plus a test assertion in `E-04(d)` | Prevents misdirected cleanup advice on `AGENTS.md` and `OSError` on synthetic test locations like `loc/registered_info` (`PR-002`) |
| `E-04(c)`, `V-02` | Checked only `rule_spec(rule_id).severity == "info"` without the contrastive `drift_exit_code` gate-consequence limb | Added the contrastive `artifact_core.drift_exit_code` pair (`0` at `info` vs `1` at `warning`) to `E-04(c)` and `V-02` | Satisfies the canonical two-limb advisory proof shape in `steps/r2-executability.md` (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 95yaz-jec51`, `.aw/records/meta/95yaz-jec51.jsonl`, `.aw/records/plans/pending/20261224-doccleanup-01-95yaz-jec51-classify-installed-doc-parity-drift-in-engine-and-aw-doctor.ipd.md`, and sibling plans in Set `doccleanup` (`20qaj-qit32` Order 00, `83pem-tug85` Order 02) (4 `E-*` items, 2 task groups, 4 `scope_paths`: `agent_workflows/engine.py`, `agent_workflows/check_engine.py`, `agent_workflows/doctor.py`, `tests/test_doctor_doc_parity.py`; `from_backlog: 39voj-gaj99`, no `.spec.md` edits).

1. Yes: adds `"doc_parity"` to `DoctorReport.to_dict()` (`aw doctor --json`), adds `Evidence(key="doc_parity", ...)` in `doctor.inspect_repo`, registers two new rules in `check_engine.RULE_REGISTRY`, and defines `engine.iter_scaffold_readme_specs` and `doctor.probe_installed_doc_parity` consumed by sibling child plan `83pem-tug85`.
2. No: touches none of the seven guarded modules in `.aw/config/project.json` `quickpipe.excluded_paths`.
3. No: four cohesive execution items across two task groups spanning three tightly related modules and one new test file.
4. Yes: all four target files are explicitly declared in `scope_paths`.
5. Yes (bounded): refactoring retired-hash lookups in `agent_workflows/engine.py` touches `aw install`'s no-clobber README repair path, and a flawed boilerplate heuristic in `doctor.py` would false-flag healthy customized READMEs.

AW-TIER: standard

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261224-doccleanup-01-95yaz-jec51-classify-installed-doc-parity-drift-in-engine-and-aw-doctor.ipd.md` (0 unresolved across 63 checked), `.aw/records/backlog/graduated/20261224-doccleanup-01-39voj-gaj99-add-agent-driven-cleanup-workflow-for-customized-or-legacy-docs-in-e.backlog.md`, sibling child plan `83pem-tug85`, `agent_workflows/engine.py` (`RETIRED_*`, `classify_records_root_readme`, `collect_scaffold_members`, `_repair_or_skip_existing_readme`, `ensure_plans_readmes`, `ensure_docs_readmes`, `ensure_prompts_readmes`, `create_setup_artifacts`), `agent_workflows/check_engine.py::RULE_REGISTRY`, `agent_workflows/doctor.py` (`DoctorReport`, `extract_inline_code_spans`, `_extract_dangling_references`, `probe_installed_doc_references`, `collect_doctor_report`, `build_remediation`, `inspect_repo`), `.aw/system/workflows/templates/*README*`, `tests/test_doctor.py`, `tests/test_doctor_diagnostic_severity.py`, `tests/test_fresh_target_install_regression.py`, and live `aw check --agent` (verified exit 0: `outcome: "conforms"`, `error: 0`, `warning: 0`).
- Verified that five current templates (`agents-docs-research-README.md`, `plans-README.md`, `prompts-README.md`, `prompts-pending-README.md`, and `agents-docs-specs-README.md`) contain retirement/grandfathering mentions of `INDEX.json`/`INDEX.md`, `## Workflow history`, and `YYYYMMDD-HHMM-NN-` (`PR-001`), and that `comms/README.md` has no file under `.aw/system/workflows/templates/` (`PR-003`).

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, 0 findings), 1:1 `E-*`/`V-*` bijection (`E-01`/`V-01` through `E-04`/`V-04`), `scope_paths`, `item_dependencies: none`, `## Deferred / out of scope (with reason)` carrier (`- Carrier: 83pem-tug85`, live pending sibling), `## Approval and execution gate` (all five execution-contract clauses present, including declarative scope fence, pasted runner output, path-scoped `aw commit 95yaz-jec51`, never-push, and conditional runner/executor `aw ipd finalize` ownership), and `V-04(d)` `aw check --agent` exit 0.
- Found and fixed `PR-004` (added the contrastive `artifact_core.drift_exit_code` gate-consequence limb to `V-02` and `E-04(c)` per `steps/r2-executability.md`).

### Step R3

- Checked: Security and privacy posture against `steps/r3-security.md` (full form).
- `iter_scaffold_readme_specs` and `probe_installed_doc_parity` are strictly read-only; `aw install` preserves `user-owned` files untouched; `build_remediation` sets `command=None` for all advisory doc-parity rules (preserving `test_remediation_family_guard` and `resolve_next_actions`); no credentials, network calls, or privilege bypasses. Zero security or privacy findings.

### Step R4

- Checked: Correctness of boilerplate detection (`PR-001`), `build_remediation` edge cases on `AGENTS.md` and missing synthetic paths (`PR-002`), cross-plan `ScaffoldReadmeSpec` contract with sibling `83pem-tug85` (`PR-003`), behavioral-only testing (`GEMINI.md` Rule 6), right-sizing (4 `E-*` items across 2 task groups, 4 files), and `## Spec / documentation sync` (deferred to sibling `83pem-tug85`, verified accurate).

### Step S5

- Checked: `## Open questions`, `## Deferred / out of scope (with reason)`, and `## Approval and execution gate`.
- Zero open questions, zero disguised human preconditions (`IPD-Q502`), zero irreversible reviewer decisions, and all four findings (`PR-001` through `PR-004`) carry `Overall: Low` remediation risk and were fixed in place.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R4-A / Correctness (Boilerplate False Positives) | `.aw/system/workflows/templates/agents-docs-research-README.md` (`INDEX.json`/`INDEX.md`), `.aw/system/workflows/templates/plans-README.md` (`## Workflow history`), `.aw/system/workflows/templates/prompts-README.md`, `.aw/system/workflows/templates/prompts-pending-README.md`, `.aw/system/workflows/templates/agents-docs-specs-README.md` (`YYYYMMDD-HHMM-NN-`); `.aw/records/plans/pending/20261224-doccleanup-01-95yaz-jec51-classify-installed-doc-parity-drift-in-engine-and-aw-doctor.ipd.md#Detailed Implementation Checklist (TODO)` | Current shipped README templates already mention `INDEX.json`/`INDEX.md`, `## Workflow history`, and `YYYYMMDD-HHMM-NN-` in retirement/grandfathering explanations; naive token scanning in `probe_installed_doc_parity` would false-flag healthy customized copies of those five templates with `doctor.doc-customized-drift`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Required `E-03(c)` to skip stripped lines already present in `spec.expected_bytes`, reuse `doctor._fence_step`, discriminate active legacy claims from negative retirement/grandfathering wording, and added an invariant test in `E-04(d)` appending custom notes to every freshly installed scaffold README (recommendation strength: very strong). |
| PR-002 | HIGH | IN-SCOPE | R4-A / Correctness (`build_remediation` Edge Cases) | `agent_workflows/doctor.py::probe_installed_doc_references`; `agent_workflows/doctor.py::build_remediation`; `tests/test_doctor_diagnostic_severity.py::test_doctor_inspect_repo_preserves_diagnostic_severity_seam`; `.aw/records/plans/pending/20261224-doccleanup-01-95yaz-jec51-classify-installed-doc-parity-drift-in-engine-and-aw-doctor.ipd.md#Detailed Implementation Checklist (TODO)` | `E-03(e)` enriched `build_remediation` for `doctor.dangling-doc-reference` without specifying fallback handling for `AGENTS.md` (not a scaffold README) or nonexistent synthetic test paths (such as `loc/registered_info`), risking misdirected `/aw-setup-repo docs` advice or `OSError`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified a single-path lookup in `E-03(e)` classifying only existing on-disk scaffold READMEs matching `iter_scaffold_readme_specs`, with safe fallback for `AGENTS.md`, missing/synthetic paths, and `current` files, plus a behavioral check in `E-04(d)` (recommendation strength: strong). |
| PR-003 | MEDIUM | IN-SCOPE | R1 / R4-C Cross-Plan Interface (`engine.py` -> `83pem-tug85`) | `agent_workflows/engine.py::collect_scaffold_members`; `.aw/records/plans/pending/20261224-doccleanup-02-83pem-tug85-add-aw-docs-cleanup-engine-and-guided-setup-repo-docs-workfl.ipd.md`; `.aw/records/plans/pending/20261224-doccleanup-01-95yaz-jec51-classify-installed-doc-parity-drift-in-engine-and-aw-doctor.ipd.md#Detailed Implementation Checklist (TODO)` | `E-01` did not enumerate the exact README set returned by `iter_scaffold_readme_specs` or specify `template_name` for inline-generated `comms/README.md` (which has no file in `.aw/system/workflows/templates/`) or `retired_hashes=frozenset()` for `plans/executed/README.md` and `.aw/inbox/README.md`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Enumerated every scaffolded records/inbox README in `E-01`, specified `template_name=""` for inline-generated `comms/README.md` and `retired_hashes=frozenset()` where no retired hashes exist, and clarified `.aw/inbox/README.md` stays under `repo_root` in `E-03(c)` (recommendation strength: strong). |
| PR-004 | MEDIUM | IN-SCOPE | R2 / Canonical Advisory Proof (`V-02`) | `.aw/records/plans/pending/20261224-doccleanup-01-95yaz-jec51-classify-installed-doc-parity-drift-in-engine-and-aw-doctor.ipd.md#Validation and cross-check (verify before reporting done)` | `V-02` checked only `check_engine.rule_spec` severity (`"info"`) without the contrastive `artifact_core.drift_exit_code` gate-consequence pair (`0` at `info` vs `1` at `warning`) required by `steps/r2-executability.md`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added the contrastive `artifact_core.drift_exit_code` check to `E-04(c)` and `V-02` (recommendation strength: strong). |
