---
subject: 57nig-ven20
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/57nig-ven20.jsonl; use `aw show 57nig-ven20`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 57nig-ven20

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Described `82tac-foz42` as an "open backlog item" | Noted `82tac-foz42` is `graduated` | Factual accuracy (`PR-004`) |
| `E-01`, `V-01`, `## Project conventions`, `## Proposed changes` item 1 | Listed 5 long test method names inline in `E-01`, did not guard `CitationAnchorAdvisoryTests`'s depth-1 `*/*.ipd.md` glob or mocked single-line `L.parse(text)` from caching, and hardcoded `all 92 tests` / `all 10 livecorpus tests` in `V-01` | Moved the 5 class/method names to `## Proposed changes` item 1, prohibited substituting `rglob` for `CitationAnchorAdvisoryTests`'s `*/*.ipd.md` glob, restricted `L.parse(text)` caching to unpatched default parses only (never caching mocked single-line parse, `check_readiness_attestation`, or `_has_durable_anchor`), kept `L.run_lint`/`L.lint_file` unmocked, and required matching re-derived pass counts in `V-01` | Preserve exact corpus invariants and satisfy `r2-executability.md:67` (`PR-001`, `PR-003`, `PR-004`) |
| `E-02`, `V-02`, `## Proposed changes` item 2, Mermaid flowchart | Ran `tools/mutation_probe.py` without committing `E-01` first and did not require verifying `head` or `baseline_failing: 0` | Required committing `tests/test_ipd_lint.py` via `aw commit 57nig-ven20 -- tests/test_ipd_lint.py` before probing, required pasting `git rev-parse HEAD` alongside JSON proving `head` match, `baseline_failing: 0`, `verdict: "killed"`, and `newly_failing_total > 0`, and synchronized the Mermaid diagram | Prevent probing pre-optimization `HEAD` (`PR-002`, `PR-004`) |
| `E-03`, `E-04`, `## Proposed changes` item 3 | Did not sequence `E-03` after `E-02`'s commit or specify committing `tests/slow_allowlist.txt` before `E-04` verification | Ordered `E-03` after `E-02` and required committing pruned `tests/slow_allowlist.txt` via `aw commit 57nig-ven20 -- tests/slow_allowlist.txt` before `E-04` whole-Set checks | Ensure clean committed state for `E-04` `aw suite` and `aw check` (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Public interface, spec, contract, or workflow instructions: **No** - modifies only `tests/test_ipd_lint.py` and `tests/slow_allowlist.txt` (plus a conditional Wave 3 backlog item if `make test-all` exceeds 120s).
2. Sensitive/private data, git commits, worktree isolation, merges to main, or sandbox boundaries: **No** - touches none of the seven guarded production modules.
3. Large or cross-cutting across modules or Set coordination: **No** - 4 E-items across 2 task groups touching 2 declared `scope_paths`, owning whole-Set verification after `executed:15but-vix35, executed:88sug-qox37, executed:92naf-nop94`.
4. All modified files listed in `scope_paths`: **Yes** - `scope_paths` declares `['tests/test_ipd_lint.py', 'tests/slow_allowlist.txt']` (with conditional Wave 3 backlog files documented for `--scope-reason` at finalize).
5. Risk of data loss, breaking existing behavior, or hard-to-undo mistakes: **Yes** - caching `L.parse(text)` across mocked `_CONTINUATION_SUBFIELDS=frozenset()` calls or widening `CitationAnchorAdvisoryTests`'s depth-1 `*/*.ipd.md` glob would silently corrupt regression assertions, and running `tools/mutation_probe.py` before committing `E-01` validates pre-optimization `HEAD`.
- Selected tier: `standard`

AW-TIER: standard

### Step R1

- Checked: `.aw/records/plans/pending/20261211-testeff2-04-57nig-ven20-optimize-live-corpus-lint-tests-prune-slow-allowlist-and-ver.ipd.md`, `.aw/records/meta/57nig-ven20.jsonl`, backlog `82tac-foz42` (`graduated`), backlog `90kuc-tit99` (`open`), Set `testeff2` orchestrator `91juq-daf71` and siblings (`92naf-nop94`, `88sug-qox37`, `15but-vix35`), `tests/test_ipd_lint.py` (92 tests total, 10 `@pytest.mark.livecorpus`, 0 `subprocess`/`run_cli`/`git init`, `ReadinessAttestationTests:994-1018`, `ReadinessRequiredTests:1266-1295`, `PostTransitionExecutedHistoryTests:1641-1655`, `CitationAnchorAdvisoryTests:2804-2865`, `AllRootRegressionTests:4213-4379`, `_corpus_plans:4381-4382`, `ContinuationSubfieldOutcomeTests:4689-4794`), `agent_workflows/ipd_lint.py` (`check_readiness_attestation`, `_has_durable_anchor`, `parse`), `tests/slow_allowlist.txt` (423 entries, 8 for `tests/test_ipd_lint.py`), `conftest.py` (`pytest_collection_modifyitems:130-185`, `_load_slow_allowlist:292-298`, `pytest_terminal_summary:312-345` with `2.0s` default threshold), `Makefile` (`test-all:31-32`), and `tools/mutation_probe.py::probe:223-295`.
- Found and fixed `PR-001` (corpus caching boundaries for `CitationAnchorAdvisoryTests`, mocked single-line `L.parse`, `L.run_lint`/`L.lint_file`, and probe targets), `PR-002` (commit `E-01` before `tools/mutation_probe.py`), `PR-003` (hardcoded `92`/`10` counts in `V-01` and committing `tests/slow_allowlist.txt` before `E-04`), and `PR-004` (`82tac-foz42` status, `E-01` concision, Mermaid sync).

### Step R2

- Checked: `E-01`..`E-04`, `V-01`..`V-04`, `scope_paths`, `item_dependencies: executed:15but-vix35, executed:88sug-qox37, executed:92naf-nop94`, `## Required tests / validation`, `## Deferred / out of scope`, `## Open questions`, and `## Approval and execution gate`.
- Verified `E-*`/`V-*` 1:1 bijection (`4/4`), zero hardcoded test counts as `V-*` pass bars after `PR-003`, zero disguised human preconditions (`IPD-Q502`), valid `- Carrier:` / `- Carrier-Declined:` entries on both deferred items, conditional managed-runner vs standalone finalize ownership in `## Approval and execution gate`, and runtime-demonstration reachability for all four `V-*` items (after `PR-002` ordered committing `E-01` before `tools/mutation_probe.py`).
- Verified `aw ipd lint --phase author --agent` (pre-edit, exit 0, 0 findings) and `aw ipd lint --phase review-finalize --agent` (post-edit, exit 0, 0 findings, `conforming`).

### Step R3

- Checked (full form, `standard` tier):
  - **Identity & authorization**: N/A (test file and allowlist only).
  - **Cache & process isolation (`PR-001`)**: process-local read-only cache in `tests/test_ipd_lint.py` caches only immutable file texts and unpatched default `L.parse(text)` results, never crossing into mocked parse branches or mutating tracked files.
  - **Worktree & commit hygiene (`PR-002`, `PR-003`)**: `tools/mutation_probe.py` operates in an isolated detached worktree outside the repo; `## Approval and execution gate` enforces isolated `.aw/worktrees/` execution, path-scoped `aw commit 57nig-ven20 -- <paths>`, `--scope-reason` for any conditional Wave 3 backlog files, and never-push.

### Step R4

- Checked: correctness (`PR-001`..`PR-003`), anti-regression invariants (preserving `CitationAnchorAdvisoryTests`'s depth-1 `*/*.ipd.md` glob and 5-90% discrimination band, live mocked single-line comparison in `ContinuationSubfieldOutcomeTests`, live `L.run_lint`/`L.lint_file`, `0 unlisted slow tests`, never weakening tests to hit 120s, and post-commit `tools/mutation_probe.py` proof on `check_readiness_attestation` and `_has_durable_anchor`), P16 behavioral testing compliance (zero source-inspection unit tests), right-sizing (4 focused E-items, 2 `scope_paths`, 0 `IPD-Z603` advisories), and `## Spec / documentation sync` (`N/A` verified: zero production or spec files modified).

### Step S5

- Checked: `## Open questions` (`No open questions.`), `## Deferred / out of scope` (both items carry valid `- Carrier:` / `- Carrier-Declined:`), and all four findings (`PR-001`..`PR-004`).
- Every finding has `Overall:Low` remediation risk and was fixed in place from verified repository evidence. Recorded one reversible engineering decision (`D-1`) below. Zero blocking human questions remain; wrote `{"questions": []}` to `.aw/state/lane-submissions/run-20261211T173632Z-4064555/05-57nig-ven20/attempt-1/outcomes/05-57nig-ven20.json`.

### Step S6

- No `E-*` or `V-*` items were added or removed, and neither `scope_paths` nor `item_dependencies` changed. Re-read the revised plan and verified `aw ipd lint --phase review-finalize --agent` exits `0` with 0 findings (`conforming`) and `aw check meta --agent` is clean; zero new findings or ambiguities remain.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R4 (Correctness / Anti-regression) & R1 (References) | `.aw/records/plans/pending/20261211-testeff2-04-57nig-ven20-optimize-live-corpus-lint-tests-prune-slow-allowlist-and-ver.ipd.md:20,44,70`; `tests/test_ipd_lint.py:994-1018,1266-1295,2804-2865,4358-4363,4708-4794` | `E-01` did not distinguish which `livecorpus` tests share `_corpus_plans()`/`L.parse(text)` vs `L.lint_file`/`L.run_lint` and omitted three load-bearing safety boundaries: `CitationAnchorAdvisoryTests` sweeps depth-1 `SOURCE_PLANS.glob("*/*.ipd.md")` (not `rglob`), `ContinuationSubfieldOutcomeTests._assert_corpus_shard_neutrality` runs a mocked single-line `L.parse(text)` that must never hit the default parse cache, and `AllRootRegressionTests`/`ReadinessRequiredTests` must keep driving real `L.run_lint`/`L.lint_file` unmocked (with `check_readiness_attestation` and `_has_durable_anchor` uncached). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `## Project conventions`, and `## Proposed changes` item 1 to enforce exact glob preservation for `CitationAnchorAdvisoryTests`, restrict `L.parse(text)` caching strictly to unpatched default parses, keep `check_readiness_attestation`/`_has_durable_anchor`/`L.run_lint`/`L.lint_file` uncached and unmocked, and record honest wall-clock timings (`D-1`). Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R2 (Executability / Reachability) & R4 (Verification) | `.aw/records/plans/pending/20261211-testeff2-04-57nig-ven20-optimize-live-corpus-lint-tests-prune-slow-allowlist-and-ver.ipd.md:25-28,111-114`; `tools/mutation_probe.py::probe:223-295` | `tools/mutation_probe.py::probe` checks out committed `HEAD` (`git worktree add --detach wt_dir HEAD`), ignoring uncommitted edits. `E-02` and `V-02` omitted committing `E-01`'s `tests/test_ipd_lint.py` edit before probing and did not require verifying `head` or `baseline_failing: 0`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `## Proposed changes` item 2, `## Required tests / validation`, and `V-02` to require committing `tests/test_ipd_lint.py` via `aw commit 57nig-ven20 -- tests/test_ipd_lint.py` first and pasting `git rev-parse HEAD` alongside JSON outputs proving `head` match, `baseline_failing: 0`, `verdict: "killed"`, and `newly_failing_total > 0`. Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | R2 (Executability) | `.aw/records/plans/pending/20261211-testeff2-04-57nig-ven20-optimize-live-corpus-lint-tests-prune-slow-allowlist-and-ver.ipd.md:22,32-39,107`; `.aw/system/workflows/plan-review/steps/r2-executability.md:67` | `E-01` and `V-01` hardcoded collected test counts (`all 92 tests`, `all 10 livecorpus tests`) as pass bars instead of re-deriving matching before/after pass counts at execution time per `r2-executability.md:67`, and `E-03` did not order after `E-02` or commit `tests/slow_allowlist.txt` before `E-04`'s whole-Set verification. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Moved authoring counts (`92`, `10`) to context and required matching re-derived before/after pass counts with 0 failures in `E-01`/`V-01`, ordered `E-03` after `E-02`, and required committing `tests/slow_allowlist.txt` before `E-04`. Recommendation strength: very strong. |
| PR-004 | LOW | IN-SCOPE | P (Proofreading / Tech Writing Reqs 2, 4, 8, 12) | `.aw/records/plans/pending/20261211-testeff2-04-57nig-ven20-optimize-live-corpus-lint-tests-prune-slow-allowlist-and-ver.ipd.md:12,20,59-68`; `.aw/records/backlog/graduated/20261206-testeff-01-82tac-foz42-wave2-thorough-suite-speedup.backlog.md:1-4` | `## Goal` called `82tac-foz42` "open" (it is `graduated`), `E-01` listed five long class.method names inline, and the Mermaid diagram needed sync with post-commit `E-02` and `E-02 -> E-03 -> E-04` sequencing. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `82tac-foz42` status to `graduated`, moved the five class.method names to `## Proposed changes` item 1, and synchronized the Mermaid flowchart. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Which live-corpus operations in `tests/test_ipd_lint.py` may safely share a process-local read-only cache without altering test semantics? | Cache `_corpus_plans()`, per-path file text reads (preserving `CitationAnchorAdvisoryTests`'s exact depth-1 `SOURCE_PLANS.glob("*/*.ipd.md")` path list), and unpatched default `L.parse(text)` results only; keep the mocked `_CONTINUATION_SUBFIELDS=frozenset()` parse, `L.check_readiness_attestation`, `L._has_durable_anchor`, `L.run_lint`, and `L.lint_file` uncached and live. | Cache `L.lint_file` or skip mocked single-line `L.parse` calls (rejected: would weaken regression detection and could mask mutations in `ipd_lint.py`). | `tests/test_ipd_lint.py:994-1018,1266-1295,2804-2865,4358-4363,4708-4794`. | yes |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `go-pending-approval`
- Review depth: `standard`
