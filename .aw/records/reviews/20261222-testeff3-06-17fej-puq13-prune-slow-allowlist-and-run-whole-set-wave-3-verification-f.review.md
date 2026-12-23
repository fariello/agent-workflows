---
subject: 17fej-puq13
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/17fej-puq13.jsonl; use `aw show 17fej-puq13`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 17fej-puq13

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-02`, `V-02`, `## Findings` (`F-01`) | Hardcoded `total collected count (>= 15194)` as a validation bar in `V-02` and cited stale `550 entries at authoring` in `F-01` | Required execution-time re-derivation of collected test counts confirming zero deleted tests (`15,194` kept as historical context only) and updated `F-01` to `571 non-comment entries at review; re-derived at execution` | Follows R2 live-artifact/test-count re-derivation convention and fixes stale allowlist count (`PR-001`) |
| `E-01`, `E-02`, `## Project conventions`, `## Proposed changes`, `V-01` | Told executor to run plain `make test-all` with duration reporting before pruning and verify `0 unlisted slow tests` in `E-01` | Specified capturing per-test call durations via `python3 -m pytest tests/ -m "" --durations=0 --durations-min=0.5` (or `--junitxml`) before pruning, committing `tests/slow_allowlist.txt`, and verifying post-prune `0 unlisted slow tests` in `E-02` | `Makefile` `test-all` and `pyproject.toml` `addopts` omit `--durations`, and `0 unlisted slow tests` must be confirmed after pruning (`PR-002`) |
| `E-02`, `## Project conventions`, `## Required tests`, `V-02` | Demanded bare `python3 -m pytest` under 30.00s without stating `conftest.py`'s oversubscribed-host (`load_avg > cpu_count`) handling | Added explicit CPU/load recording before bare `python3 -m pytest` and one unloaded retry if `load_avg > cpu_count` triggers `conftest.py`'s warning without passing `AW_CORE_BUDGET_ENFORCE=0` | Matches `conftest.py::pytest_sessionfinish` behavior on loaded hosts (`PR-003`) |
| `E-03`, `## Project conventions`, `## Proposed changes`, `## Deferred`, `## Required tests`, `V-03` | Demanded `aw sanitize --agent` `findings: 0` and invoked `aw backlog new` without `--apply` or required flags | Updated `aw sanitize --agent` criterion to exit 0, `outcome: "clean"`, and `data.fails == 0` (noting advisory `warns`), specified `aw backlog new --apply --set ... --priority ... --work-kind ... --slug ... --summary ...`, and noted standalone vs runner scope-reason reconciliation | `leak_sanitizer.py` includes advisory `warns` in `findings` while `outcome` is `"clean"`, and `aw backlog new` is dry-run by default (`PR-004`) |
| `E-01`..`E-03`, `## Spec / documentation sync` | Left `CPU` and `CLI` unexpanded on first use and packed `E-01`..`E-03` into dense single paragraphs | Expanded `central processing unit (CPU)` and `command-line interface (CLI)` on first use, structured `E-01`..`E-03` into numbered steps, and kept the Mermaid flowchart aligned | Meets `technical-writing.md` requirements 1, 2, and 12 (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. No. The plan modifies `tests/slow_allowlist.txt` (and conditionally files a follow-up backlog item via `aw backlog new --apply`); it changes no spec, CLI option, output format, file format, or configuration key.
2. No. `scope_paths` contains only `tests/slow_allowlist.txt`; zero production files (`agent_workflows/` or `quickpipe.excluded_paths`) are modified.
3. No. Three E-items across 2 task groups with 1 declared scope path.
4. Yes. `.aw/records/meta/17fej-puq13.jsonl` declares `scope_paths: ['tests/slow_allowlist.txt']` and `item_dependencies: executed:30tep-pev34, executed:45yiv-pej81, executed:48nes-neh55, executed:78vih-vim66, executed:88kaq-zur69`, plus explicit conditional `--scope-reason` documentation for a Wave 4 backlog item.
5. Yes (whole-Set closeout verification gate). Because `17fej-puq13` is the final verification gate for all five upstream plans in Set `testeff3`, an unsatisfiable validation bar (stale hardcoded test count, uncaptured durations, or `aw sanitize` advisory-warning mismatch) would falsely fail or block Set retirement.
- Selected tier: `standard` (question 5 is "yes"; questions 1 through 3 are "no"; full `R1` through `R4` checks applied).

AW-TIER: standard

### Step R1

- Checked: `aw check citations` on the plan (0 unresolved hits across 57 checked before edits; 0 unresolved after edits), `.aw/records/meta/17fej-puq13.jsonl`, orchestrator `77meg-kiq16`, backlog `38fax-dub38`, completed backlog `90kuc-tit99`, executed `47fes-tid84` (verified `20.84s`, `506.15s`, `15194`, `550`), executed `57nig-ven20`, `80jiy-yox90`, `71dum-mag86`, `91juq-daf71`, sibling pending plans `45yiv-pej81`, `48nes-neh55`, `30tep-pev34`, `88kaq-zur69`, `78vih-vim66`, `Makefile:24-34` (`test`, `test-all`), `pyproject.toml:220` (`addopts`), `conftest.py` (`pytest_collection_modifyitems:140`, `pytest_sessionfinish:216`, `pytest_terminal_summary:290`), `tests/slow_allowlist.txt` (575 lines, 571 non-comment entries on HEAD), `agent_workflows/cli.py` (`sanitize:12075,33234`, `_run_check_local_leaks:19229`), `agent_workflows/leak_sanitizer.py::main:1154,1368-1410`, `agent_workflows/lifecycle_policy.py` (`C-5` `automated_scope_reason`), and CLI `--help` for `aw sanitize`, `aw backlog new`, `aw attention`, and `aw check`.

### Step R2

- Checked: `E-01`..`E-03` to `V-01`..`V-03` 1:1 bijection, `scope_paths` (`['tests/slow_allowlist.txt']`, strictly disjoint from Set `testeff3` Orders 01-05), `item_dependencies` (all 5 upstream Set `testeff3` children at `executed:`), `from_backlog: 38fax-dub38`, `aw ipd lint --phase author --agent` (clean, exit 0, 0 findings), `IPD-Q502` (zero disguised human preconditions), live-artifact/test-count re-derivation convention (`PR-001`), runtime-demonstration reachability (`PR-002`, `PR-003`, `PR-004`), `## Deferred / out of scope (with reason)` (`Carrier-Declined` valid for conditional E-03 Wave 4 filing), and `## Approval and execution gate` execution contract (all 5 required elements present and conformant).

### Step R3

- Checked: full security and privacy rubric.
- Zero production files are edited. `E-03` runs `aw sanitize --agent` (`check-local-leaks`) to confirm zero local-identity leak failures (`data.fails == 0`), and commits stay path-scoped via `aw commit 17fej-puq13 -- <paths>` with never-push enforced.

### Step R4

- Checked: correctness and operability (`PR-002` explicit `--durations=0 --durations-min=0.5` capture and post-prune verification order; `PR-003` `conftest.py` oversubscribed-host handling without `AW_CORE_BUDGET_ENFORCE=0`; `PR-004` `leak_sanitizer.py` `data.fails == 0` criterion and `aw backlog new --apply` flags), architecture and KISS (reuses `Makefile`, `conftest.py`, `aw suite`, `aw check`, `aw attention`, `aw sanitize`, and `aw backlog new`), anti-regression and domain invariants (preserves non-weakening 120s measurement rule from `80jiy-yox90` and `57nig-ven20`, preserves `90kuc-tit99` core-tier 30s budget, preserves `0 unlisted slow tests` and zero deleted tests), testing and verification (pasted command outputs for every `V-*`), right-sizing (3 focused E-items, 1 scope path), Mermaid `flowchart TD` alignment (`technical-writing.md` requirement 12), and `## Spec / documentation sync` (`N/A` verified).

### Step S5

- Checked: `## Open questions` (`No open questions`), `IPD-Q502` (zero disguised human preconditions), `## Deferred / out of scope (with reason)` (valid `Carrier-Declined`), and Round 1 findings (`PR-001` through `PR-005`).
- All five findings had `Overall: Low` remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, zero human decisions are needed (`questions: []` in the outcome JSON), and no open questions were autonomously resolved from evidence (`### Decisions` omitted).

### Step S6

- Checked: No `E-*` or `V-*` items were added or removed, `scope_paths` and `item_dependencies` did not change, all five findings were fixed cleanly in place without introducing new ambiguities or questions, and `aw ipd lint --phase review-finalize --agent` plus `aw check citations` pass cleanly.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R2 Executability / Re-derivation | `.aw/system/workflows/plan-review/steps/r2-executability.md#G. Plan executability`; `tests/slow_allowlist.txt` (571 non-comment entries); plan `E-02`, `V-02`, `F-01` | `V-02` hardcoded `total collected count (>= 15194)` from executed `47fes-tid84` instead of requiring execution-time re-derivation of zero deleted tests, and `F-01` cited a stale `550 entries at authoring` allowlist count (571 on HEAD). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` and `V-02` to require execution-time re-derivation of collected test counts confirming zero deleted tests (`15,194` kept as historical context) and updated `F-01` to `571 non-comment entries at review; re-derived at execution`. Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R2 Executability / R4 Correctness | `Makefile:32` (`test-all`); `pyproject.toml:220` (`addopts`); `conftest.py::pytest_terminal_summary:290`; plan `E-01`, `E-02`, `V-01` | `Makefile`'s `test-all` target omits `--durations`, so running it alone does not expose sub-2s allowlist entries or per-file `>= 0.5s` sums for `E-01` and `E-03`; additionally `E-01` demanded `0 unlisted slow tests` before committing the pruned allowlist. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `E-02`, `## Project conventions`, `## Proposed changes`, and `V-01` to capture per-test durations via `python3 -m pytest tests/ -m "" --durations=0 --durations-min=0.5` (or `--junitxml`), commit the pruned allowlist, and verify `0 unlisted slow tests` in the post-prune `make test-all` run. Recommendation strength: strong. |
| PR-003 | MEDIUM | IN-SCOPE | R4 Correctness & Operability | `conftest.py::pytest_sessionfinish:216-267`; plan `E-02`, `V-02` | `E-02` and `V-02` required bare `python3 -m pytest` under 30.00s without handling `conftest.py`'s oversubscribed-host branch (`load_avg > cpu_count`) when concurrent lanes load the machine. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified `E-02`, `## Project conventions`, and `V-02` to record host CPU/load immediately before bare `python3 -m pytest`, verify `< 30.00s` on an unloaded `>= 12`-CPU host, and retry once if transient oversubscription occurs without passing `AW_CORE_BUDGET_ENFORCE=0`. Recommendation strength: strong. |
| PR-004 | MEDIUM | IN-SCOPE | R1 References / R2 Executability | `agent_workflows/leak_sanitizer.py::main:1368-1410`; `aw backlog new --help`; `agent_workflows/lifecycle_policy.py` (`C-5`); plan `E-03`, `V-03` | `E-03` and `V-03` demanded `aw sanitize --agent` `findings: 0` even though `leak_sanitizer.py` includes advisory `warns` in `findings` when `outcome` is `"clean"` (`fails == 0`), and omitted `--apply` and required metadata flags on `aw backlog new` plus runner vs standalone `--scope-reason` ownership. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`, `## Required tests`, and `V-03` to check `aw sanitize --agent` exit 0, `outcome: "clean"`, and `data.fails == 0`, added `--apply` and required flags to `aw backlog new`, and clarified standalone vs runner `--scope-reason` reconciliation. Recommendation strength: strong. |
| PR-005 | LOW | IN-SCOPE | Check P / Technical Writing | `.aw/system/workflows/technical-writing/technical-writing.md`; plan `E-01`..`E-03`, `## Spec / documentation sync` | `CPU` and `CLI` were unexpanded on first use and `E-01`..`E-03` packed multiple sequential actions into single long paragraphs. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded `central processing unit (CPU)` and `command-line interface (CLI)` on first use, structured `E-01`..`E-03` into numbered steps, and kept the Mermaid flowchart aligned. Recommendation strength: strong. |
