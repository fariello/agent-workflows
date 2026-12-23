---
subject: 46ter-bib29
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/46ter-bib29.jsonl; use `aw show 46ter-bib29`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 46ter-bib29

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Referred to specification `37jip-mej96` without explaining its purpose and described backlog `50vas-ric52` as "open" that this plan "graduates" | Named multi-participant synthesis specification `37jip-mej96` and stated that this plan implements graduated backlog item `50vas-ric52` | Aligns with verified backlog status (`graduated`) and technical writing requirement 1/5 (`PR-003`) |
| `E-03`, `E-04`, `V-03`, `V-04`, `## Project conventions discovered (Step 0)`, `## Findings`, `## Proposed changes (ordered, validatable)` | Updated only the four literal `/spec-review` strings and omitted `auto_advance` forwarding in `agent_workflows/synth_engine.py::run_findings` | Added passing `auto_advance=run_doc.get("auto_advance")` to `build_next_actions` in `agent_workflows/synth_engine.py::run_findings` and added `run_findings` behavioral coverage alongside `run_status` | Ensures `aw synth findings <run>` on a `finalized-clean` spec run emits `/aw-spec-review <id6>` instead of `aw specs set to-review <id6>` (`PR-001`) |
| `E-04` step 3, `V-04`, `## Proposed changes (ordered, validatable)` | Stated `render_human_record` "prints" `Next  /aw-spec-review m8kd4s` without specifying color-disabled output | Clarified `render_human_record` returns text containing `Next  /aw-spec-review m8kd4s` with `Term(color=False)` (or human CLI `--no-color`) | `render_human_record` returns a string and ANSI escapes split the substring when color is enabled (`PR-002`) |
| `V-05`(d) | Demanded `aw check --agent` "(0 errors, 0 warnings)" without clarifying advisory `info` items | Clarified `exit: 0`, `outcome: "conforms"`, and `findings_by_severity` with `error: 0` and `warning: 0` (advisory `info` items allowed) | Matches live `aw check --agent` output (`findings: 48` info-only) and removes ambiguity (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 46ter-bib29`, `.aw/records/meta/46ter-bib29.jsonl`, `.aw/records/plans/pending/20261222-synthhint-01-46ter-bib29-align-aw-synth-finalize-next-hint-to-aw-spec-review-per-deci.ipd.md` (5 `E-*` items, 3 task groups, 8 declared `scope_paths`, `plan_role: child`, `set: synthhint`, `from_backlog: 50vas-ric52`, edits specification `.aw/records/specs/**/20261024-specflow-30-37jip-mej96-synth-merged.spec.md` and `aw synth` CLI/JSONL `next` hints).

1. Yes: modifies specification `37jip-mej96` (`R-67`, `AC-69`, and seven related references) and user-facing `aw synth` CLI / `--agent` JSONL `next` / `next_actions` output.
2. No: touches none of the guarded modules in `.aw/config/project.json` `quickpipe.excluded_paths` (`leak_sanitizer.py`, `local_leaks.py`, `git_commit_helper.py`, `commit_lock.py`, `lane_containment.py`, `egress_policy.py`, `host_sandbox_profile.py`).
3. No: focused five-item change across three task groups and eight tightly coupled files implementing one Decision D178 alignment.
4. Yes: all eight target files/globs are explicitly declared in `scope_paths`.
5. No: string-level `Next` hint and specification updates cannot lose data and are easily reversible.

AW-TIER: standard

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261222-synthhint-01-46ter-bib29-align-aw-synth-finalize-next-hint-to-aw-spec-review-per-deci.ipd.md` (0 unresolved across 113 checked), `aw show 46ter-bib29`, `aw show 50vas-ric52` (`status: graduated`), `aw show 37jip-mej96` (`status: implementing`), `DECISIONS.md` D178 (lines 2825-2837), all nine `/spec-review` locations in `.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md` (lines 82, 92, 104, 647, 1279, 1479, 1633, 1675, 1986), `docs/synth.md` (lines 255, 266), `agent_workflows/synth_finalize.py` (lines 1676, 1708, 2500, 2572), `agent_workflows/synth_engine.py` (`build_next_actions` line 440, `_invoke_finalize_seam` line 1945, `run_status` line 8609, `run_findings` line 8920), `agent_workflows/synth_cli.py` (`render_human_record` line 931, `run_finalize_cmd` line 1714), `agent_workflows/term.py` (`Term.format_next_action` line 1899), `tests/test_synth_finalize.py` (lines 1199, 1550-1551, 1818), `tests/test_synth_engine_spec.py` (lines 1978-1979), `tests/test_synth_cli_and_protocol.py` (lines 597-598), and repository-wide grep for `/spec-review` across `agent_workflows/`, `docs/`, `tests/`, root Markdown docs, and `.aw/system/`.
- Verified `agent_workflows/synth_engine.py::run_findings` (line 8920) calls `build_next_actions` without `auto_advance=run_doc.get("auto_advance")` (`PR-001`), `render_human_record` returns a string formatted via `Term.format_next_action` which injects ANSI color escapes unless `color=False` (`PR-002`), and `50vas-ric52` is already `graduated` while `aw check --agent` reports 48 advisory `info` findings with 0 errors and 0 warnings (`PR-003`).
- Verified all deferred legacy `/spec-review` parsers/redactors (`plan_readiness.py`, `lane_containment.py`, `agy_clean_sessions.py`, `render_stream.py`) and immutable receipt replay (`agent_workflows/synth_finalize.py::_result_from_receipt`) match repository reality.

### Step R2

- Checked: `aw ipd lint --phase author --agent` (exit 0, clean), `aw ipd lint --phase review-finalize --agent` (re-run after revisions), E/V 1:1 bijection (`E-01`..`E-05` <-> `V-01`..`V-05`), `scope_paths` (8 paths, including status-agnostic spec glob and `.aw/records/meta/37jip-mej96.jsonl`), `item_dependencies: none`, `aw specs note --help` (exact `--message` flag confirmed), `aw specs check 37jip-mej96` (exit 0), `aw attention --check` (exit 0), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), and `tests/test_synth*.py` skip/xfail scan (0 skips/xfails).
- Confirmed execution contract in `## Approval and execution gate` carries all five required elements, uses declaration-not-stop scope-fence wording, and assigns conditional runner/executor ownership for `aw ipd finalize` without hand-rolled `git mv`.
- Confirmed zero hardcoded live-artifact counts, zero unsatisfiable exit-0 demands, zero unreachable runtime-demonstration demands, and zero disguised prose preconditions (`IPD-Q502`).

### Step R3

- Checked: full security and privacy rubric across `agent_workflows/synth_finalize.py`, `agent_workflows/synth_engine.py`, and `agent_workflows/synth_cli.py`.
- Identity/authorization unchanged: `--by-human` attestation on `--accept-limitations` and `R-62` prohibition on `aw synth` writing `reviews/` or advancing specs past `to-review` remain intact.
- Trust boundaries and privacy preserved: `working_doc_id6` is an internal validated identifier; `Next` hints are rendered text/JSON fields only (never shell-executed); `R-88` redaction in `agent_workflows/synth_cli.py::sanitize_machine_payload` and `agent_workflows/synth_finalize.py::_check_text_for_leaks` remain intact, and `E-05`/`V-05` run `aw sanitize --agent`.

### Step R4

- Checked: correctness and data integrity (A), architecture and operability (C), anti-regression and domain invariants (D), testing and verification (E), KISS/principles/UX (F), right-sizing and conceptual density, and spec/documentation sync.
- Data integrity and anti-regression: immutable `R-63a` receipt replay (`_result_from_receipt`), `not-multi-model` and `kept-draft` `aw specs set to-review <id6>` hints, `finalized-with-limitations` `--accept-limitations` guidance, and research final-path output are all explicitly preserved; `run_findings` omission of `auto_advance` was fixed in `E-03`/`E-04`/`V-03`/`V-04` (`PR-001`).
- Testing and verification: observable behavioral assertions only (compliant with `GEMINI.md` Rule 6); `render_human_record` color-off requirement clarified (`PR-002`); bare `python3 -m pytest` + `mypy` + `aw` checks aligned with live repo baseline (`PR-003`).
- Right-sizing: 5 small, focused `E-*` items across 8 cohesive `scope_paths`; each `E-*` item is a single focused concern executable by a modest executor without splitting.
- Spec and documentation sync: `37jip-mej96` (with `aw specs note`) and `docs/synth.md` are both covered; no other doc or template in the repository emits bare `/spec-review` for `aw synth`.

### Step S5

- Checked: `## Open questions`, `## Deferred / out of scope (with reason)`, `## Approval and execution gate`, and findings `PR-001`..`PR-003`.
- All three findings carry `Overall: Low` remediation risk and were fixed in place. Zero open questions, zero disguised prose preconditions (`IPD-Q502`), zero reviewer-resolved open questions, and both deferred items carry valid `Carrier-Declined` rationales.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | UNDER-SCOPE | R4 Correctness / R1 References | `agent_workflows/synth_engine.py:8920` (`agent_workflows/synth_engine.py::run_findings`) | `run_findings` calls `build_next_actions` without `auto_advance=run_doc.get("auto_advance")` (unlike `run_status` at line 8623 and `_invoke_finalize_seam` at line 1950), so `aw synth findings <run>` on a `finalized-clean` spec run that auto-advanced to `to-review` emits `aw specs set to-review <id6>` instead of `/aw-spec-review <id6>`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`, `E-04`, `V-03`, `V-04`, Step 0 conventions, Findings, and Proposed changes in place to pass `auto_advance=run_doc.get("auto_advance")` in `run_findings` and cover `run_findings` in `tests/test_synth_engine_spec.py` (within existing `scope_paths`). |
| PR-002 | LOW | IN-SCOPE | R2 Executability / E Testing | `.aw/records/plans/pending/20261222-synthhint-01-46ter-bib29-align-aw-synth-finalize-next-hint-to-aw-spec-review-per-deci.ipd.md:62` (`E-04` step 3) and `agent_workflows/term.py:1899` (`Term.format_next_action`) | `E-04` step 3 says `render_human_record` "prints" `Next  /aw-spec-review m8kd4s` without specifying `Term(color=False)` (or `--no-color`); `render_human_record` returns a string and inserts ANSI color codes when `color=True`, which would break a plain substring assertion. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified `E-04` step 3, `V-04`, and Proposed changes to assert that `render_human_record` with `Term(color=False)` (or human CLI `--no-color`) returns text containing `Next  /aw-spec-review m8kd4s`. |
| PR-003 | LOW | IN-SCOPE | Check P Proofread / R1 References | `.aw/records/plans/pending/20261222-synthhint-01-46ter-bib29-align-aw-synth-finalize-next-hint-to-aw-spec-review-per-deci.ipd.md:12` (`## Goal`) and `:178` (`V-05`(d)) | `## Goal` called backlog `50vas-ric52` "open" (it is already `graduated`) and named `37jip-mej96` without stating what it specifies; `V-05`(d) demanded `aw check --agent` "(0 errors, 0 warnings)" without clarifying that `outcome: "conforms"` with `exit: 0` and advisory `info` items passes. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to describe multi-participant synthesis specification `37jip-mej96` and graduated backlog item `50vas-ric52`; clarified `V-05`(d) to expect `exit: 0`, `outcome: "conforms"`, and `error: 0` / `warning: 0` in `findings_by_severity`. |
