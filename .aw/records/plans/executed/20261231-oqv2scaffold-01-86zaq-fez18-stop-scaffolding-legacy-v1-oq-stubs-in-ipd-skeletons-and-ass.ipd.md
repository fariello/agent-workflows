---
id: 86zaq-fez18
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/86zaq-fez18.jsonl; use `aw show 86zaq-fez18`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Stop scaffolding legacy v1 OQ stubs in IPD skeletons and assess templates

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Update Implementation Plan Document (IPD) scaffolding in `agent_workflows/ipd_authoring.py::build_skeleton` and the `/aw-assess` IPD templates so newly created plans emit `None.` plus an HTML comment pointing to `aw oq add <id6> --from-json <FILE|->` (`aw.question/v2`) instead of the legacy version 1 (v1) Markdown `### OQ-01: TODO` stub. Keep the legacy OQ-01 stub entry in `agent_workflows/ipd_authoring.py::_AUTHORING_PLACEHOLDERS` so untouched pre-cutover drafts remain detectable, regenerate `tests/fixtures/record_builder/ready_plan_text_golden.json`, and update the IPD authoring tests.

```mermaid
flowchart LR
    Skel["agent_workflows/ipd_authoring.py::build_skeleton"] --> Child["Child and orchestrator scaffolds"]
    Skel --> Golden["tests/fixtures/record_builder/ready_plan_text_golden.json"]
    Skel --> Tmpl["assess/templates/ipd.md and orchestrator-ipd.md"]
    Tmpl --> Manifest[".aw/system/managed-sections.json (manifest.hash_content)"]
    Tmpl --> TmplTests["tests/test_ipd_templates.py"]
    Golden --> RbTests["tests/test_record_builder.py"]
    Child --> Tests["tests/test_ipd_authoring.py and tests/test_ipd_scope_cli.py"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Replace legacy v1 Open Question stubs in scaffolds and templates

- [x] E-01 Update `agent_workflows/ipd_authoring.py::build_skeleton` so the `h == S.H_OPEN_QUESTIONS` branch emits `None.` followed by an HTML comment directing authors to add structured `aw.question/v2` open questions with `aw oq add <id6> --from-json <FILE|->` (and stops emitting the legacy `### OQ-01: TODO` heading and its four legacy bullets). Keep the legacy OQ-01 placeholder string in `agent_workflows/ipd_authoring.py::_AUTHORING_PLACEHOLDERS` so untouched pre-cutover drafts still register as unfinished stubs and `agent_workflows/check_engine.py::_question_obligations` continues skipping them.
  - Depends on: none
  - Expected outcome: `agent_workflows/ipd_authoring.py::build_skeleton` for both `child` and `orchestrator` roles emits `None.` and an HTML comment naming `aw oq add <id6> --from-json <FILE|->` (`aw.question/v2`) under `## Open questions`, with no `### OQ-01:` heading or legacy bullets; `agent_workflows/ipd_authoring.py::_AUTHORING_PLACEHOLDERS` retains its existing legacy OQ-01 entry.
  - Action receipt: commit:572dac63604dcb5d0addc432251259778d18894d, agent_workflows/ipd_authoring.py
  - Execution state: performed

- [x] E-02 Regenerate `.aw/system/workflows/assess/templates/ipd.md` and `.aw/system/workflows/assess/templates/orchestrator-ipd.md` from `agent_workflows/artifact_meta.py::render_in_file_mirror` plus the updated `agent_workflows/ipd_authoring.py::build_skeleton` (matching the parameters verified by `tests/test_ipd_templates.py::TemplateParityTests`) so their `## Open questions` sections match the new `build_skeleton` output (`None.` plus the `aw oq add <id6> --from-json <FILE|->` HTML comment), and update the normalized SHA-256 entries for both template files in `.aw/system/managed-sections.json` using `agent_workflows/manifest.py::hash_content` (not raw `hashlib.sha256`).
  - Depends on: E-01
  - Expected outcome: Neither assess template contains a legacy `### OQ-01:` heading or legacy v1 bullets; both match `render_in_file_mirror + build_skeleton` byte-for-byte and pass `tests/test_ipd_templates.py`; and `.aw/system/managed-sections.json` stores the matching `agent_workflows/manifest.py::hash_content` digests for `.aw/system/workflows/assess/templates/ipd.md` and `.aw/system/workflows/assess/templates/orchestrator-ipd.md`.
  - Action receipt: commit:572dac63604dcb5d0addc432251259778d18894d, .aw/system/workflows/assess/templates/ipd.md, .aw/system/workflows/assess/templates/orchestrator-ipd.md, .aw/system/managed-sections.json
  - Execution state: performed

- [x] E-03 Regenerate `tests/fixtures/record_builder/ready_plan_text_golden.json` from the updated `agent_workflows/ipd_authoring.py::build_skeleton` output so all 64 golden parameter sets match the new `## Open questions` section byte-for-byte.
  - Depends on: E-01
  - Expected outcome: Every entry in `tests/fixtures/record_builder/ready_plan_text_golden.json` reflects the new `## Open questions` body without the legacy `### OQ-01:` stub, and `python3 -m pytest tests/test_record_builder.py` passes with zero failures.
  - Action receipt: commit:572dac63604dcb5d0addc432251259778d18894d, tests/fixtures/record_builder/ready_plan_text_golden.json
  - Execution state: performed

- [x] E-04 Update existing tests in `tests/test_ipd_authoring.py` and `tests/test_ipd_scope_cli.py` that replaced the removed legacy `### OQ-01:` scaffold block, and add behavioral tests verifying that freshly scaffolded child and orchestrator plans emit `None.` plus the `aw oq add <id6> --from-json <FILE|->` HTML comment, contain no legacy `### OQ-01` heading, and lint `conforming` via `aw ipd lint`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `tests/test_ipd_authoring.py`, `tests/test_ipd_scope_cli.py`, and `tests/test_record_builder.py` pass with new behavioral coverage for the v2-guided `## Open questions` scaffold output on child and orchestrator plans.
  - Action receipt: commit:572dac63604dcb5d0addc432251259778d18894d, tests/test_ipd_authoring.py, tests/test_ipd_scope_cli.py
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/ipd_authoring.py::build_skeleton` is the single generator used by `aw ipd scaffold` and `tests/record_builder.py::RecordBuilder`; changing its output also changes the 64 golden entries verified byte-for-byte in `tests/test_record_builder.py` against `tests/fixtures/record_builder/ready_plan_text_golden.json`.
- `agent_workflows/check_engine.py::_question_obligations` imports `agent_workflows/ipd_authoring.py::_AUTHORING_PLACEHOLDERS` to ignore untouched legacy `### OQ-01:` placeholders in older drafts. Retaining that entry in `_AUTHORING_PLACEHOLDERS` keeps legacy drafts safe while new scaffolds never emit it.
- `.aw/system/managed-sections.json` tracks normalized SHA-256 digests computed by `agent_workflows/manifest.py::hash_content` (not raw `hashlib.sha256`) for `.aw/system/workflows/assess/templates/ipd.md` and `.aw/system/workflows/assess/templates/orchestrator-ipd.md`. `tests/test_ipd_templates.py::TemplateParityTests` enforces byte-for-byte parity between those templates and `render_in_file_mirror + build_skeleton`.
- Run tests bare with `python3 -m pytest` (never `-n0`, extra `-q`, or `-p no:randomly`). Test observable behavior only (no `inspect`, `ast`, regex, or source-pinning tests).
- Cite code by durable anchors (`path::Symbol`, `path#Heading`, or `path` "text") and verify with `aw check citations`.

## Findings

| ID | Severity | Area | Evidence | Impact |
|---|---|---|---|---|
| F-01 | High | `agent_workflows/ipd_authoring.py::build_skeleton` | The `h == S.H_OPEN_QUESTIONS` branch emits the legacy `### OQ-01:` TODO heading with `- Blocking: no`, `- Status: open`, `- Owner: none`, and `- Resolution or deferral rationale: TODO.`. | Authors fill in the legacy v1 Markdown stub instead of calling `aw oq add`, bypassing `aw.question/v2` schema validation. |
| F-02 | Medium | `.aw/system/workflows/assess/templates/ipd.md`, `.aw/system/workflows/assess/templates/orchestrator-ipd.md` | Both templates contain the same legacy `### OQ-01:` TODO block under `## Open questions`. | Plans drafted from assess templates reproduce the legacy v1 Markdown open-question shape. |
| F-03 | Low | `tests/fixtures/record_builder/ready_plan_text_golden.json`, `tests/test_ipd_authoring.py`, `tests/test_ipd_scope_cli.py` | Existing golden fixture entries and helper replacements expect the old legacy `### OQ-01:` block in freshly scaffolded text. | Changing `build_skeleton` requires updating the golden fixture and test helpers in the same plan so the suite stays green. |

## Proposed changes (ordered, validatable)

1. Edit `agent_workflows/ipd_authoring.py::build_skeleton` to emit:
   ```markdown
   None.

   <!-- To add an open question that requires a human decision, run:
        aw oq add <id6> --from-json <FILE|->
        (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->
   ```
   under `## Open questions` for both child and orchestrator plans. Keep the legacy OQ-01 placeholder entry in `_AUTHORING_PLACEHOLDERS` for backward compatibility with older drafts.
2. Regenerate `.aw/system/workflows/assess/templates/ipd.md` and `.aw/system/workflows/assess/templates/orchestrator-ipd.md` from `agent_workflows/artifact_meta.py::render_in_file_mirror` + `agent_workflows/ipd_authoring.py::build_skeleton` so `tests/test_ipd_templates.py` passes byte-for-byte, and refresh their normalized SHA-256 digests in `.aw/system/managed-sections.json` using `agent_workflows/manifest.py::hash_content`.
3. Regenerate `tests/fixtures/record_builder/ready_plan_text_golden.json` using `tests/record_builder.py` / `tests/support.py::ready_plan_text` so `tests/test_record_builder.py` passes byte-for-byte.
4. Update `tests/test_ipd_authoring.py` (in the durable-carrier test, insert a real uncarried `### OQ-01:` block under `## Open questions` instead of replacing the removed `### OQ-01: TODO a question` stub so `check.ipd-uncarried-obligation` remains exercised, and remove the old `### OQ-01:` replacement from the action-receipt placeholder test) and `tests/test_ipd_scope_cli.py::_fill_plan_body`, and add behavioral tests asserting the new scaffold output for both `child` and `orchestrator` roles.

## Deferred / out of scope (with reason)

- Enforcing `aw.question/v2` via cutover in `config.py`, `ipd_lint.py`, and `status_set.py` (owned by sibling plan `54suy-gox90`).
  - Carrier: 54suy-gox90
- Documenting `aw oq` across `engine.py`, `AGENTS.md`, `GEMINI.md`, `.aw/AGENT_QUICKSTART.md`, `plans-README.md`, and `assess.md` (owned by sibling plan `79mab-keg49`).
  - Carrier: 79mab-keg49
- Filtering non-human and non-blocking open questions from runner preflight (owned by sibling plan `22ses-kos92`).
  - Carrier: 22ses-kos92

## Scope check

- Over-scope: none. Every file in `Scope-Paths` directly owns IPD scaffold output, assess IPD templates, their manifest hashes, or tests pinned to the scaffold output.
- Under-scope: none. Both child and orchestrator scaffolds, both assess templates, the golden fixture, and all authoring tests referencing the legacy `### OQ-01:` stub are included.

## Required tests / validation

- Run targeted tests: `python3 -m pytest tests/test_ipd_authoring.py tests/test_ipd_scope_cli.py tests/test_ipd_templates.py tests/test_ipd_log_format.py tests/test_record_builder.py tests/test_generators_writing_standard_pointer.py`.
- Run the core test suite bare: `python3 -m pytest`.
- Run `aw check citations` and verify zero errors on modified files.

## Spec / documentation sync

- Updates `.aw/system/workflows/assess/templates/ipd.md` and `.aw/system/workflows/assess/templates/orchestrator-ipd.md` (plus `.aw/system/managed-sections.json`) so assess templates match `build_skeleton`. No `.spec.md` changes are needed because specification `95cah-bic45` already defines `aw.question/v2` and `aw oq add`.

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste output from a Python invocation of `agent_workflows/ipd_authoring.py::build_skeleton` for both `kind="child"` and `kind="orchestrator"` showing `## Open questions` contains `None.` and the `aw oq add <id6> --from-json <FILE|->` HTML comment with zero `### OQ-01:` headings, plus confirmation that `agent_workflows/ipd_authoring.py::_AUTHORING_PLACEHOLDERS` still retains its legacy OQ-01 entry.
  - Observed evidence: Python invocation of `agent_workflows/ipd_authoring.py::build_skeleton` exited 0 and printed for both `kind=child` and `kind=orchestrator`: `None.` followed by `<!-- To add an open question that requires a human decision, run: aw oq add <id6> --from-json <FILE|-> (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->`, with `has_legacy_oq01_heading: False` for both roles and `legacy_oq01_in_placeholders: True` for `"### OQ-01: TODO a question" in A._AUTHORING_PLACEHOLDERS` (commit:572dac63604dcb5d0addc432251259778d18894d).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste `git show HEAD -- .aw/system/workflows/assess/templates/ipd.md .aw/system/workflows/assess/templates/orchestrator-ipd.md .aw/system/managed-sections.json` (or `git diff` on those three paths before committing), actual runner output from `python3 -m pytest tests/test_ipd_templates.py tests/test_ipd_log_format.py`, and Python verification using `agent_workflows/manifest.py::hash_content` confirming both template files match their `"sha256"` entries in `.aw/system/managed-sections.json` and contain zero `### OQ-01:` headings.
  - Observed evidence: `git show HEAD -- .aw/system/workflows/assess/templates/ipd.md .aw/system/workflows/assess/templates/orchestrator-ipd.md .aw/system/managed-sections.json` (commit:572dac63604dcb5d0addc432251259778d18894d) replaced `### OQ-01: TODO a question` + 4 legacy bullets with `None.` + the `aw oq add <id6> --from-json <FILE|->` HTML comment in both templates and updated their SHA-256 entries in `.aw/system/managed-sections.json`; `python3 -m pytest tests/test_ipd_templates.py tests/test_ipd_log_format.py` exited 0 (`22 passed in 2.01s`); `agent_workflows/manifest.py::hash_content` check exited 0 printing `.aw/system/workflows/assess/templates/ipd.md: match=True sha256=a2582aab6f74767863535dbdfb2071b85409457b905c59831a24940597c64b34 has_legacy_oq01=False` and `.aw/system/workflows/assess/templates/orchestrator-ipd.md: match=True sha256=169a108dbcd23269456ebba8709a0c40505755d0ebe91ea3ae7cf29110f90d93 has_legacy_oq01=False`.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste actual runner output of `python3 -m pytest tests/test_record_builder.py` showing all tests pass with zero failures and zero skipped golden comparisons.
  - Observed evidence: `python3 -m pytest tests/test_record_builder.py` exited 0 (`15 passed in 1.93s`, 0 failures, 0 skipped; all 64 entries in `tests/fixtures/record_builder/ready_plan_text_golden.json` verified byte-for-byte on commit:572dac63604dcb5d0addc432251259778d18894d).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste actual runner output of `python3 -m pytest tests/test_ipd_authoring.py tests/test_ipd_scope_cli.py tests/test_ipd_templates.py tests/test_ipd_log_format.py tests/test_record_builder.py tests/test_generators_writing_standard_pointer.py`, bare `python3 -m pytest`, and `aw check citations` showing all tests and checks pass.
  - Observed evidence: `python3 -m pytest tests/test_ipd_authoring.py tests/test_ipd_scope_cli.py tests/test_ipd_templates.py tests/test_ipd_log_format.py tests/test_record_builder.py tests/test_generators_writing_standard_pointer.py` exited 0 (`82 passed in 4.00s`); bare `python3 -m pytest` exited 0 (`4068 passed, 1 skipped, 7 warnings in 28.20s`, within 30.00s core tier budget); `aw check citations` exited 0 (`0 unresolved citation(s) across 5 file(s) (239 checked)`).
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (do not execute before explicit human approval):

1. **Open questions:** No open questions remain.
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/ipd_authoring.py`, `.aw/system/workflows/assess/templates/ipd.md`, `.aw/system/workflows/assess/templates/orchestrator-ipd.md`, `.aw/system/managed-sections.json`, `tests/fixtures/record_builder/ready_plan_text_golden.json`, `tests/test_ipd_authoring.py`, and `tests/test_ipd_scope_cli.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. **Honesty rule:** Paste actual runner output for every test and verification command reported in `Observed evidence`; never claim un-run tests passed.
4. **Path-scoped commits:** Commit only this plan's changed files via `aw commit 86zaq-fez18 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request or directive.
5. **Lifecycle transition:** In a managed lane (`AW_EXECUTION_ROLE=worker`), report results and let the runner finalize. Outside a managed lane, run `aw ipd finalize 86zaq-fez18 --actor <agent/model> --message "<summary>" --apply` after all validation passes; never hand-move this file with `git mv`.
