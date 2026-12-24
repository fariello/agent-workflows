---
subject: 20pox-cox59
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/20pox-cox59.jsonl; use `aw show 20pox-cox59`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 20pox-cox59

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-02`, `E-04`, `Step 0`, `Required tests / validation`, `V-02` | Invoked `check_docs_dir(Path('.'))` with `assert not errs, errs`, which scans the whole repository (including `.aw/records/backlog/` and `.aw/AGENT_QUICKSTART.md`) and fails with 3,506 findings on HEAD | Scoped documentation validation to `check_docs_dir(Path('docs')) + check_doc(Path('.aw/records/research/README.md'))` (verified returning `[]` on HEAD) | Fixes an unsatisfiable BLOCKER verification command (`PR-001`) |
| `E-01(1,3,4)`, `E-03(1)`, `Proposed changes`, `V-01` | Omitted updating `p_synth_decide`'s `target` `metavar`/`help` and `--choose` help; omitted explicitly removing `common_kw.pop("synthesizers", None)` in `run_import_cmd`; grouped waiting reason `synthesis-selection-needed` with exit-2 error codes in `_next_for_error_code` while omitting `invalid-selection-mode` and `alternative_syntheses`/`synthesis_selection` rendering in `render_human_record`; omitted core-tier marker budget guidance in `E-03` | Specified `p_synth_decide` `metavar`/help updates, removing both guard and `common_kw.pop("synthesizers", None)` in `run_import_cmd`, separating `render_human_record` (`synthesis-selection-needed` + `alternative_syntheses`/`synthesis_selection`) from `_next_for_error_code` (adding `invalid-selection-mode`), and keeping heavy git-backed tests outside `@pytest.mark.core` | Closes CLI wiring, protocol, human-rendering, and core-tier budget gaps (`PR-002`) |
| `Approval and execution gate` clause 5 | Unconditionally instructed the executor to run `aw ipd finalize 20pox-cox59 ... --apply` on completion | Stated the unconditional finalize obligation (never a hand-rolled `git mv` to `executed/`) with conditional runner/executor ownership | Satisfies the execution-contract rule in `steps/r2-executability.md` and `steps/s7-finalize.md` (`PR-003`) |
| `E-02`, `E-03(2)(d)`, `Step 0`, `Findings`, `V-04` | Unqualified `R-44`, omitted `R-45` reference in `Findings`, informal heading citations (`**Release-1 boundary**`, `aw synth` table), and generic `aw sanitize --agent` wording | Qualified `37jip-mej96` `R-44` and `R-45`, named exact headings (`## Release-1 boundary`, `## Metadata Store fields and relations (aw synth)`), and noted `outcome: "clean"` / `findings: 0` on `aw sanitize --agent` | Improves citation precision and technical writing clarity (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 20pox-cox59 --format json`, `.aw/records/meta/20pox-cox59.jsonl`, `.aw/records/plans/pending/20261224-synth-multisyn-04-20pox-cox59-wire-multi-synthesizer-cli-flags-update-docs-and-run-end-to.ipd.md`, backlog `12sej-sef30`, orchestrator `76cus-faj15`, and reviewed sibling children (`37ker-jap79`, `38sey-cez63`, `71cer-pic18`) (4 `E-*` items, 1 task group, 6 `scope_paths`: `agent_workflows/cli.py`, `agent_workflows/synth_cli.py`, `docs/synth.md`, `.aw/records/research/README.md`, `tests/test_synth_cli_and_protocol.py`, `tests/test_synth_e2e.py`; `from_backlog: 12sej-sef30`, `item_dependencies: executed:71cer-pic18`, no `.spec.md` edits).

1. Yes: adds `--selection-mode` to `aw synth spec`, `aw synth research`, and `aw synth import`, updates `--synthesizers`, `--role`, and `aw synth decide` CLI surface and human/agent rendering, and updates `docs/synth.md` and `.aw/records/research/README.md`.
2. No: touches none of the seven guarded modules in `.aw/config/project.json` `quickpipe.excluded_paths`.
3. No: four cohesive execution items in one task group across six files (CLI wiring, docs, E2E tests, and whole-Set verification).
4. Yes: all six target files are explicitly declared in `scope_paths`.
5. Yes (bounded): parser option conflicts, dropped `run_import_cmd` forwarding, or broken doc checks would break CLI conformance gates or leave `aw synth import` unable to use `--synthesizers`.

AW-TIER: standard

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261224-synth-multisyn-04-20pox-cox59-wire-multi-synthesizer-cli-flags-update-docs-and-run-end-to.ipd.md` (0 unresolved pre-edit and post-edit), backlog `12sej-sef30`, orchestrator `76cus-faj15`, reviewed sibling plans (`37ker-jap79`, `38sey-cez63`, `71cer-pic18`), `agent_workflows/cli.py` (`_build_parser_impl`, `_add_synth_run_options`, `p_synth_decide`, `p_synth_roster_set`), `agent_workflows/synth_cli.py` (`_next_for_error_code`, `render_human_record`, `_extract_common_start_kwargs`, `run_import_cmd`, `run_decide_cmd`), `agent_workflows/completion.py`, `agent_workflows/docs_check.py` (`check_docs_dir`, `check_doc` — verified empirically `check_docs_dir(Path('.'))` returns 3,506 findings while `check_docs_dir(Path('docs'))` and `check_doc(Path('.aw/records/research/README.md'))` both return `[]`), `docs/synth.md` (`## Release-1 boundary`), `.aw/records/research/README.md` (`## Metadata Store fields and relations (aw synth)`), `tests/test_synth_cli_and_protocol.py`, and `tests/test_synth_e2e.py`.

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, 0 findings), post-edit `aw ipd lint --phase review-finalize --agent`, 1:1 `E-*`/`V-*` bijection (`E-01`/`V-01` through `E-04`/`V-04`), 6 declared `scope_paths`, `item_dependencies: executed:71cer-pic18`, `## Approval and execution gate`, and runtime-demonstration reachability (all four `V-*` items demand pytest, mypy, docs_check, and `aw` command outputs, reachable by construction after fixing `PR-001`).
- Found and fixed `PR-001` (unsatisfiable `check_docs_dir(Path('.'))` command) and `PR-003` (rewrote gate clause 5 from unconditional `aw ipd finalize` to conditional runner/executor ownership).

### Step R3

- Checked: Security and privacy posture against `steps/r3-security.md` (full form).
- `synth_cli.py` preserves `sanitize_machine_payload` redaction, `--by-human` and `--message` validation through `run_decide_cmd`, interactive TTY `W > 40` confirmation guard in both `_run_start_kind` and `run_import_cmd`, exit-code clamping in `{0, 1, 2}`, and `aw sanitize --agent` cleanliness verification in `E-03`/`E-04`. Zero security or privacy findings.

### Step R4

- Checked: CLI parser completeness (`PR-002`), `run_import_cmd` `common_kw.pop("synthesizers", None)` removal (`PR-002`), human rendering and `_next_for_error_code` coverage including `invalid-selection-mode` (`PR-002`), core-tier 30s budget preservation (`PR-002`), cross-plan alignment with reviewed siblings `37ker-jap79`, `38sey-cez63`, and `71cer-pic18` (all error codes, `run_import_candidates(synthesizers=..., selection_mode=...)`, and `76cus-faj15` `V-04` expectations match exactly), behavioral-only testing (`GEMINI.md` Rule 6), right-sizing (4 focused E-items, 6 scope paths), and `## Spec / documentation sync` (`docs/synth.md` and `.aw/records/research/README.md` updated in `E-02`).

### Step S5

- Checked: `## Open questions`, `## Deferred / out of scope (with reason)`, and `## Approval and execution gate`.
- Zero open questions, zero disguised human preconditions (`IPD-Q502`), zero irreversible reviewer decisions, and all four findings (`PR-001` through `PR-004`) carry `Overall: Low` remediation risk and were fixed in place.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | R2 / Unsatisfiable Verification Command (`check_docs_dir(Path('.'))`) | `agent_workflows/docs_check.py::check_docs_dir` (`agent_workflows/docs_check.py:186-200`); `.aw/records/plans/pending/20261224-synth-multisyn-04-20pox-cox59-wire-multi-synthesizer-cli-flags-update-docs-and-run-end-to.ipd.md#Validation and cross-check (verify before reporting done)` (`V-02`, `Required tests / validation`) | `Required tests / validation` and `V-02` ran `check_docs_dir(Path('.'))` with `assert not errs, errs`; empirically on HEAD `Path('.')` scans `.aw/records/backlog/` and `.aw/AGENT_QUICKSTART.md` and fails with 3,506 findings, making `V-02` unsatisfiable, whereas `check_docs_dir(Path('docs'))` and `check_doc(Path('.aw/records/research/README.md'))` both return `[]`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `check_docs_dir(Path('.'))` with `check_docs_dir(Path('docs')) + check_doc(Path('.aw/records/research/README.md'))` across `E-02`, `E-04`, `Step 0`, `Required tests / validation`, and `V-02` (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | R4-A / Correctness & R7 / CLI, Forwarding, Rendering, and Core-Budget Parity | `agent_workflows/cli.py:13067-13077` (`p_synth_decide` `target` and `--choose`); `agent_workflows/synth_cli.py:1365-1371` (`run_import_cmd`); `agent_workflows/synth_cli.py:613,806` (`_next_for_error_code`, `render_human_record`); `tests/test_synth_cli_and_protocol.py:35-40`; sibling `37ker-jap79` (`E-02(3)`) | `E-01(1)` omitted `p_synth_decide`'s `target` `metavar`/`help` and `--choose` help; `E-01(3)` did not explicitly call out removing `common_kw.pop("synthesizers", None)` alongside the `deferred-feature` guard; `E-01(4)` mixed waiting reason `synthesis-selection-needed` into `_next_for_error_code` while omitting `invalid-selection-mode` and `alternative_syntheses`/`synthesis_selection` rendering in `render_human_record`; and `E-03` did not note keeping heavy git-backed tests out of `@pytest.mark.core`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01(1,3,4)`, `E-03`, `Proposed changes`, and `V-01` to cover all four details cleanly (recommendation strength: very strong). |
| PR-003 | MEDIUM | IN-SCOPE | R2 / Execution Contract (Gate Finalize Ownership) | `.aw/records/plans/pending/20261224-synth-multisyn-04-20pox-cox59-wire-multi-synthesizer-cli-flags-update-docs-and-run-end-to.ipd.md#Approval and execution gate` (clause 5); `.aw/system/workflows/plan-review/steps/r2-executability.md`; `.aw/system/workflows/plan-review/steps/s7-finalize.md` | Gate clause 5 unconditionally instructed the executor to run `aw ipd finalize 20pox-cox59 ... --apply` on completion, omitting conditional runner/executor ownership required for `--no-self-finalize` runner lanes. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote gate clause 5 to state the unconditional finalize obligation (never a hand-rolled `git mv` to `executed/`) with conditional runner/executor ownership (recommendation strength: very strong). |
| PR-004 | LOW | IN-SCOPE | P / Technical Writing and Citation Precision | `docs/synth.md:294` (`## Release-1 boundary`); `.aw/records/research/README.md:49` (`## Metadata Store fields and relations (aw synth)`); `.aw/records/plans/pending/20261224-synth-multisyn-04-20pox-cox59-wire-multi-synthesizer-cli-flags-update-docs-and-run-end-to.ipd.md` (`E-02`, `E-03`, `Findings`, `V-04`) | `R-44` was unqualified in `E-03(2)(d)`, `R-45` was omitted in `Findings`, target doc headings used informal bold names rather than exact headings, and `V-04` omitted the `aw sanitize --agent` compact result fields (`outcome: "clean"`, `findings: 0`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Qualified `37jip-mej96` `R-44`/`R-45`, cited exact target doc headings, and clarified `aw sanitize --agent` result fields in `V-04` (recommendation strength: strong). |
