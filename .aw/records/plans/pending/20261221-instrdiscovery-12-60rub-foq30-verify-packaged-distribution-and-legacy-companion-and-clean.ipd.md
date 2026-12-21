---
id: 60rub-foq30
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/60rub-foq30.jsonl; use `aw show 60rub-foq30`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Verify packaged distribution and legacy, companion, and clean-delta layouts

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Verify that every relocated instruction destination referenced by the shortened `aw:block` ships inside the built wheel distribution (independent of the AW development checkout) and resolves cleanly across all alternate layouts and storage modes: legacy `.agents/` layout, `public-target-private-companion` companion records mode, and clean-delta zero-target-write mode (backlog `40web-nos22` R3 and A4).

```mermaid
flowchart TD
    A["Build or inspect packaged wheel data (agent_workflows/_data/.aw/system)"] --> B["Install from packaged source root into isolated temp repo outside AW checkout"]
    B --> C["Verify every path referenced in aw:block resolves without dev checkout"]
    D["Run alternate-layout installs"] --> E["Legacy .agents/ layout (--keep-legacy)"]
    D --> F["Companion records mode (public-target-private-companion)"]
    D --> G["Clean-delta mode (zero writes to target repo)"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Verify packaged wheel distribution resource resolution

- [ ] E-01 Create `tests/test_instrdiscovery_packaging_layouts.py` with behavioral tests proving every relocated destination ships in the built distribution and resolves without the AW development checkout.
  1. Build a wheel (or verify the hatchling wheel archive produced from `pyproject.toml` into a temporary directory, falling back cleanly or marking the wheel-build test `@pytest.mark.slow` with an entry in `tests/slow_allowlist.txt` if build time exceeds 2.0 seconds) and extract `agent_workflows/_data/.aw/system/` into an isolated temp directory completely separate from the AW source checkout.
  2. Install into a fresh temporary target repository using ONLY the extracted packaged `.aw/system/workflows` tree as the source root, and verify: (a) `AGENTS.md` `aw:block` is <= 8,192 UTF-8 bytes, (b) every workflow, template, and README path referenced inside `aw:block` resolves to an existing non-empty file in the installed target repo, and (c) `doctor.probe_installed_doc_references(target)` returns zero dangling-reference findings.
  - Depends on: none
  - Expected outcome: Packaged wheel verification proves zero reliance on files present only in the AW development checkout.
  - Execution state: pending

### Task group 2: Verify legacy, companion, and clean-delta install modes

- [ ] E-02 Add behavioral tests in `tests/test_instrdiscovery_packaging_layouts.py` covering legacy `.agents/` layout, companion records storage, and clean-delta zero-target-write mode.
  1. **Legacy layout (`--keep-legacy` / `target_layout="legacy"`):** install into a legacy `.agents/workflows/` repo, assert `AGENTS.md` `aw:block` is <= 8,192 bytes, contains `.agents/workflows/...` paths (zero `.aw/` leaks), and every referenced path resolves in the target repo.
  2. **Companion records storage (`public-target-private-companion`):** install into a target + external companion repo pair, assert the target's `AGENTS.md` retains the companion storage rule (`aw path records`, no target-local `.aw/records/` writes), remains compact (verifying byte count and 32,768-byte headroom), and all referenced workflow paths resolve cleanly.
  3. **Clean-delta mode (`clean_delta` / zero target writes):** run installation in clean-delta mode with an isolated `AW_HOME`, capture target-repo file tree and `git status --porcelain` before and after, and assert ZERO bytes are written to or created inside the target repository while framework files land cleanly in `AW_HOME`.
  4. If any test method exceeds 2.0 seconds, mark it `@pytest.mark.slow` and record its node ID and reason in `tests/slow_allowlist.txt`. Run targeted tests, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, and `aw check`.
  - Depends on: E-01
  - Expected outcome: All packaged-distribution, legacy, companion, and clean-delta tests pass with zero unlisted slow tests, and `mypy`, bare `pytest`, and `aw check` exit 0.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `pyproject.toml` packages `.aw/system` into `agent_workflows/_data/.aw/system` via `[tool.hatch.build.targets.wheel.force-include]`.
- Any test exceeding 2.0 seconds (`AW_SLOW_REPORT_SECONDS`) must be marked `@pytest.mark.slow` and documented in `tests/slow_allowlist.txt`.
- Run tests bare with `python3 -m pytest`; commit through `aw commit 60rub-foq30 -- <paths>`.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | `pyproject.toml` force-includes `.aw/system` into `agent_workflows/_data/.aw/system`, and `agent_workflows/_compat.py::packaged_source_root` resolves workflows from that bundled directory when installed from a wheel. | `pyproject.toml`, `agent_workflows/_compat.py` | Extracting and installing from a built wheel into an isolated temp directory catches any reference that accidentally points at a dev-only file such as `docs/` or `tools/`. |
| F-02 | `engine.py` supports three non-default layout/storage modes: `legacy` (`.agents/`), `companion` (`records_backend="companion"`), and `clean_delta` (zero target writes under `$AW_HOME`). | `agent_workflows/engine.py::install_into_repo` | All three modes must be verified explicitly after shortening `agents_pointer_prose` to meet backlog `40web-nos22` R3 and A4. |

## Proposed changes (ordered, validatable)

1. Add packaged wheel build/extraction and isolated-install verification tests in `tests/test_instrdiscovery_packaging_layouts.py` (E-01).
2. Add legacy, companion, and clean-delta behavioral tests in `tests/test_instrdiscovery_packaging_layouts.py` and register any `@pytest.mark.slow` wheel-build test in `tests/slow_allowlist.txt` (E-02).

## Deferred / out of scope (with reason)

- Running the paired live candidate-vs-control walk-test comparison is owned by Order 13 (`33qap-xaz73`).
  - Carrier: 33qap-xaz73
- Reconciling A1-A9 acceptance evidence and operator docs is owned by Order 14 (`98zin-fuy39`).
  - Carrier: 98zin-fuy39

## Scope check

- Over-scope: none. This plan adds only `tests/test_instrdiscovery_packaging_layouts.py` and, if needed for a `@pytest.mark.slow` wheel-build test, an allowlist line in `tests/slow_allowlist.txt`.
- Under-scope: none for R3 packaged distribution and alternate layout verification.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_instrdiscovery_packaging_layouts.py tests/test_slow_report.py -v`
- Type check: `python3 -m mypy agent_workflows`
- Full core suite: bare `python3 -m pytest`
- Repo check: `aw check`

## Spec / documentation sync

N/A with reason: this plan adds packaging and layout verification tests; operator docs are updated in Order 14 (`98zin-fuy39`).

## Open questions

None open. Every packaging and alternate-layout requirement is specified in backlog `40web-nos22` R3 and A4.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste passing output of the packaged-wheel isolated-install test in `tests/test_instrdiscovery_packaging_layouts.py` confirming every moved reference resolves from the wheel bundle and `probe_installed_doc_references` returns zero findings.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_instrdiscovery_packaging_layouts.py tests/test_slow_report.py -v` covering legacy, companion, and clean-delta modes with 0 unlisted slow tests, plus `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, and `aw check` exit code 0.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan must be reviewed and approved before execution. After all `E-*` items are `performed` and all `V-*` items are `pass` with pasted evidence, commit through `aw commit 60rub-foq30 -- <paths>` and finalize via `aw ipd finalize 60rub-foq30`.
