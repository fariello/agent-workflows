---
subject: 99boc-jij54
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/99boc-jij54.jsonl; use `aw show 99boc-jij54`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 99boc-jij54

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal`, `## Open questions`, `## Approval and execution gate` | Called graduated backlog `41gun-meg27` "open", omitted resolved `OQ-02` and `OQ-03`, and carried a stray `"No reason was given."` sentence under `## Open questions` | Updated to "backlog item `41gun-meg27`" (status is `graduated`), added resolved `OQ-02` Set-target and `OQ-03` `peers[].name` summaries, and removed the stray `"No reason was given."` fragment | Matches actual backlog status, aligns with Orders 03 and 05, and removes stale prose (`PR-003`, `PR-005`) |
| `E-01`, `V-01`, `## Project conventions discovered`, `## Findings`, `## Proposed changes` | Left `agent_workflows/completion.py` auto-introspection vs. dynamic `complete_query` split unspecified, omitted delivered features from Orders 02-06 (`--dir`, `OQ-02` Set targets, `aw ipd board`/`execute-set`, `OQ-03` `peers[].name`, `local_ahead_hint`, D8(b)), and falsely claimed `aw sanitize --agent` checks em/en dashes | Specified auto-introspected flags vs. dynamic `complete_query` completion for `aw config` federation keys and `aw attention --projects` peer names, listed all delivered federation surfaces from Orders 01-06, and added a direct `prose_dash.find_prose_dashes` / em-and-en-dash check plus `aw check citations` alongside `aw sanitize --agent` in `V-01` | Fixes false verification claim (`aw sanitize` checks local leaks only) and gives an actionable `completion.py` contract (`PR-002`) |
| `E-02`, `V-02`, `## Project conventions discovered`, `## Proposed changes` | Instructed running `aw specs new ... --from-backlog 41gun-meg27 --apply` (invalid flag; omitted `--set awfed`) and omitted `--from-backlog`, `--graduated-to`, `--yes`, and `--no-commit` on `aw specs set` | Replaced with the verified two-step sequence: `aw specs new --title ... --set awfed --slug ... --summary ... --apply` followed by `aw specs set to-review <new-spec-id> --from-backlog 41gun-meg27 --graduated-to awfed --message ... --yes --no-commit`, plus `aw check citations` and zero `spec.prose-dash` findings in `V-02` | Prevents exit-2 CLI failure (`aw specs new` does not accept `--from-backlog`) and clusters the spec cleanly in Set `awfed` (`PR-001`) |
| `E-03`, `V-03`, `## Project conventions discovered` | Hedged scenario (2) with pre-resolution `"(or ref-authority per OQ-01)"`, claimed "all 16" while listing 15 scenarios (step 9 is `E-05`), omitted `OQ-02`/`OQ-03` and stubbed host transport details, and omitted pytest marker guidance for the 30.00s core-tier budget | Specified 15 behavioral scenarios (steps 1-8 and 10-16; step 9 in `E-05`) plus dynamic completion, resolved `OQ-01` bare-remote step 2 vs. zero-remote step 12, `OQ-02` Set targets, `OQ-03` `peers[].name`, local stubbed host transport, and no module-level `pytestmark = pytest.mark.core` / no `@pytest.mark.slow` | Keeps bare `python3 -m pytest` within `conftest.py`'s 30.00s budget while running every test in `tests/test_federation_e2e.py` and `make test-all` (`PR-003`, `PR-004`) |
| `E-04`, `V-04`, `E-05`, `V-05`, `## Proposed changes`, `## Required tests / validation`, `## Spec / documentation sync` | Omitted neutral temp-dir leak scrubbing before pasting into `V-04`, omitted Mermaid `erDiagram`, listed only 10 of the Set `awfed` modules in `V-05`, and omitted `aw check citations` in `E-05`/`V-05` | Specified `tempfile.mkdtemp(prefix="awfed-accept-")` with leak scrubbing before pasting into `V-04`, added Mermaid `erDiagram` (Technical Writing Requirement 12(a)), listed all Set `awfed` modules in `V-05`, and added `aw check citations` to `E-05`/`V-05` | Prevents pasted local paths from tripping `aw sanitize --agent`, satisfies Requirement 12(a), and completes whole-Set coverage (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. Yes. Authors the new normative cross-repository federation specification under `.aw/records/specs/` (`to-review`, linked to `41gun-meg27` and Set `awfed`), updates public user documentation (`docs/cli-human-guide.md`, `.aw/records/plans/README.md`) and shell completions (`agent_workflows/completion.py`), and defines whole-Set acceptance evidence across all federation contracts.
2. No. Declared `scope_paths` (`docs/cli-human-guide.md`, `.aw/records/plans/README.md`, `agent_workflows/completion.py`, `.aw/records/specs/`, `.aw/records/meta/`, `tests/test_federation_e2e.py`) touch none of the `quickpipe.excluded_paths` guarded modules.
3. Yes. Five execution items across three task groups spanning user documentation, plan README, shell completions, normative specification authoring, a 15-scenario cross-repo end-to-end test suite, live scratch acceptance capture, and whole-Set dual-tier verification as Order 07 of the 7-child Set `awfed`.
4. Yes. `scope_paths` is declared in `.aw/records/meta/99boc-jij54.jsonl` (6 concrete paths, unchanged in Round 1).
5. Yes. A broken `aw specs new` command fails execution; mis-marked E2E tests in `tests/test_federation_e2e.py` can violate `conftest.py`'s 30.00s bare `pytest` budget across the repository; and unredacted pasted temp paths in `V-04` can trip `aw sanitize --agent`.
- Selected tier: `complex` (questions 1, 3, and 5 are yes, and the plan is the capstone child of a 7-child Set requiring `R7` cross-plan consistency verification).

AW-TIER: complex

### Step R1

- Checked: backlog `41gun-meg27` (`.aw/records/backlog/graduated/20261101-awfed-01-41gun-meg27-federate-projects-across-repos.backlog.md`, requirements R1-R7, decisions D1-D12, acceptance steps 1-16), `agent_workflows/cli.py` (`p_specs_new`, `p_specs_set`, `p_sanitize`), `agent_workflows/specs.py` (`run_new:1643`, `prose_dash_advisories:243`, `_validate_spec_with_state:421`, `_new_spec_body:1611`), `agent_workflows/status_set.py` (`from_backlog`, `graduated_to`, `_spec_implemented_worker_refusal:1566`), `agent_workflows/prose_dash.py` (`find_prose_dashes:24`), `agent_workflows/completion.py` (`_attach_delegated_subtrees:268`, `introspect_cli_tree:509`, `complete_query:1859`), `agent_workflows/ipd_lifecycle.py` (`_scope_match:3752`), `conftest.py` (`pytest_collection_modifyitems:134`, core-tier 30.00s budget lines 216-285), `pyproject.toml` (`[tool.pytest.ini_options]`), `Makefile`, `docs/cli-human-guide.md`, `.aw/records/plans/README.md`, `.aw/records/specs/README.md`, and Set `awfed` orchestrator `18pup-fuc99` plus reviewed children `43rup-tad23`..`71nib-dif59`.
- Pre-edit `aw check citations` reported 0 unresolved citations across 56 checked; post-edit `aw check citations` reported 0 unresolved citations across 76 checked. Manual verification caught the nonexistent `aw specs new --from-backlog` flag (`PR-001`) and the false claim that `aw sanitize --agent` checks em/en dashes (`PR-002`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` <-> `V-01`..`V-05`), `scope_paths` (6 concrete paths in `.aw/records/meta/99boc-jij54.jsonl`, verified directory matching via `ipd_lifecycle._scope_match` for `.aw/records/specs/` and `.aw/records/meta/`, within the 8-path `IPD-Z603` guideline), `item_dependencies: executed:71nib-dif59`, absence of hardcoded test or live-artifact counts, runtime-demonstration reachability of all `V-*` items (including stubbed host transport for `E-03`/`E-04` runner scenarios), `## Deferred / out of scope` carrier subfields (`Carrier-Declined` for maintainer spec approval and D8(b) companion-backend exclusion), `## Approval and execution gate` execution contract (scope fence without STOP directive, honesty rule, path-scoped `aw commit`, conditional runner/executor finalize ownership), worker-role permissions for `aw specs set to-review` (allowed under `lifecycle_policy.py` and `status_set.py`), absence of disguised human preconditions (`IPD-Q502`), and deterministic lint checkpoints.
- Lint: `aw ipd lint --phase author --agent` returned `outcome: clean`, exit 0, 0 findings; `aw ipd lint --phase review-finalize --agent` after revisions returned `outcome: clean`, exit 0, 0 findings.

### Step R3

- Checked (full form):
  - Privacy and leak prevention: `E-03` and `E-04` isolate `AW_HOME` and scratch repositories inside neutral temporary directories (`tempfile.mkdtemp(prefix="awfed-accept-")`), verify zero absolute filesystem paths under `aw project peers --public` and `aw attention --federation --public`, scrub any local home/username tokens before pasting outputs into tracked `V-04`, and gate final completion on `aw sanitize --agent` exit 0 (`PR-005`).
  - Authority boundaries: `E-02` explicitly prohibits invoking `aw specs set approved --by-human` without human sign-off, stopping at `to-review`; `E-03`/`E-04` verify read-only peer isolation (`git -C alpha status --porcelain` empty and `git -C alpha log` unchanged, R4.6) and D8(b) unsupported-backend refusals.
- No unresolved security or privacy finding remains.

### Step R4

- Checked:
  - Correctness and data integrity: fixed broken `aw specs new --from-backlog` command to the real two-step `aw specs new --set awfed --apply` + `aw specs set to-review --from-backlog 41gun-meg27 --graduated-to awfed --yes --no-commit` path (`PR-001`); replaced the false `aw sanitize --agent` dash claim with a direct `prose_dash.find_prose_dashes` / em-and-en-dash check (`PR-002`); aligned all acceptance scenarios with resolved `OQ-01`..`OQ-03` (`PR-003`).
  - Architecture and operability: separated auto-introspected parser completion (`introspect_cli_tree` / `_attach_delegated_subtrees`) from dynamic `complete_query` additions in `agent_workflows/completion.py` (`PR-002`); kept `tests/test_federation_e2e.py` free of module-level `@pytest.mark.core` and `@pytest.mark.slow` so bare `python3 -m pytest` stays under `conftest.py`'s 30.00s budget while explicit path runs and `make test-all` execute every E2E test (`PR-004`).
  - Anti-regression and domain invariants: verifies `tests/test_completion.py`, bare `python3 -m pytest`, `make test-all`, `python3 -m mypy agent_workflows`, `aw specs check`, `aw check --agent`, `aw check citations`, `aw attention --check`, and `aw sanitize --agent` on combined HEAD.
  - KISS, right-sizing, and spec/doc sync: five cohesive E-items across 6 `scope_paths`; audited `docs/*.md` confirming no other documentation files hold conflicting federation contracts (`## Spec / documentation sync` is truthful).

### Step R5

- Checked: evaluated through all eight personas per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`:
  1. **QA / QC**: caught the invalid `aw specs new --from-backlog` flag (`PR-001`), the false `aw sanitize --agent` dash-verification claim (`PR-002`), and the risk of pasting unredacted local paths into `V-04` (`PR-005`).
  2. **Testing & regression**: prevented 30.00s core-tier budget regressions in `conftest.py` (`PR-004`), pinned dynamic completion tests in `V-01`/`V-03`, clarified stubbed host transport for unattended runner E2E tests, and completed the Set `awfed` module list in `V-05` (`PR-003`, `PR-005`).
  3. **UI / UX**: ensured user-facing CLI guide, plan README, and dynamic shell completions (`aw config` federation keys and `aw attention --projects` peer names) cover every delivered flag and grammar form with zero em/en dashes.
  4. **Architect**: preserved `completion.py`'s single-source-of-truth argparse introspection instead of duplicating static flag tables, and aligned the normative federation spec with Set `awfed`'s cross-type setid (`--set awfed`, `graduated_to: awfed`).
  5. **Software engineer**: eliminated execution blockers by specifying exact `aw specs new` and `aw specs set` flags (`--yes --no-commit`), exact dash-verification command, and pytest marker rules.
  6. **Power user**: dynamic tab completion for `aw config federation.*` keys and `aw attention --projects` peers plus complete human guide documentation for all federation workflows.
  7. **Novice**: added Mermaid `erDiagram` alongside `flowchart TD` and cleaned stale `## Goal` and `## Open questions` prose (`PR-005`).
  8. **Stakeholder**: delivers every remaining obligation of backlog `41gun-meg27` (normative specification, user documentation, all 16 live acceptance evidence steps, dual-host parity, and dual-tier `pytest` + `make test-all` validation per D12).

### Step R6

- Checked: evaluated size, conceptual density, and scope (5 E-items across 3 task groups and 6 declared `scope_paths`, within the 8-path `IPD-Z603` guideline). `99boc-jij54` is already Order 07 of the 7-child Set `awfed` and cleanly groups the capstone docs, normative spec, E2E suite, live acceptance capture, and whole-Set verification.
- Split-Recommended: no

### Step R7

- Checked: Set `awfed` orchestrator `18pup-fuc99` (Order 00) and all six reviewed predecessors `43rup-tad23` (Order 01), `70qiz-veg50` (Order 02), `88nir-mam44` (Order 03), `92zed-meq66` (Order 04), `46gay-suz87` (Order 05), and `71nib-dif59` (Order 06).
- Cross-plan alignment:
  - Sequences after `executed:71nib-dif59`, which transitively depends on Orders 01 through 06, guaranteeing combined HEAD contains every federation primitive before Order 07 starts.
  - Mirrors all three maintainer open-question resolutions across the Set: `OQ-01` (Order 01 `43rup-tad23`, 4-step remote-first ref rule + `local_ahead_hint`, no `--fetch-peers`), `OQ-02` (Order 03 `88nir-mam44`, Set-target edges `executed:[<name>/]set/<setid>` and `exists:set:[<name>/]set/<setid>`), and `OQ-03` (Order 05 `46gay-suz87`, canonical JSON `peers[].name` key).
  - Covers every completion criterion assigned to `99boc-jij54` in orchestrator `18pup-fuc99` (`E-07`/`V-07`), enabling clean automated retirement of `18pup-fuc99` once Order 07 reaches `executed`.

### Step S5

- Checked: `## Open questions` (no independent open questions; follows maintainer-resolved `OQ-01`, `OQ-02`, and `OQ-03`), all five findings raised in Round 1 (`PR-001`..`PR-005`), and whether any decision requires human input.
- All five findings have `Overall: Low` remediation risk and were fixed in place from verified repository evidence and approved backlog `41gun-meg27` decisions. Zero findings remain `OPEN` or `DEFERRED`, zero `Reversible: no` reviewer decisions exist, and zero human questions are required (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, introduced zero new findings or ambiguities, passed `aw ipd lint --phase review-finalize --agent` cleanly (0 findings), and passed `aw check citations` cleanly (0 unresolved across 76 checked). No Pass 2 is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | Invalid `aw specs new --from-backlog` flag and missing `--set awfed` / `aw specs set` flags (R1/R2) | `agent_workflows/cli.py` `p_specs_new`, `agent_workflows/specs.py::run_new:1643`, `agent_workflows/cli.py` `p_specs_set:10308-10461`; `.aw/records/plans/pending/20261211-awfed-07-99boc-jij54-author-federation-specification-and-docs-and-execute-whole-s.ipd.md` `E-02` | `E-02` instructed running `aw specs new ... --from-backlog 41gun-meg27 --apply`, which fails with exit 2 because `aw specs new` accepts no `--from-backlog` flag; it also omitted `--set awfed` (cross-type setid alignment) and `--from-backlog`/`--graduated-to`/`--yes`/`--no-commit` on `aw specs set to-review`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `V-02`, `## Project conventions discovered`, and `## Proposed changes` to scaffold with `aw specs new --title ... --set awfed --slug ... --summary ... --apply` and then link/transition via `aw specs set to-review <new-spec-id> --from-backlog 41gun-meg27 --graduated-to awfed --message ... --yes --no-commit`. |
| PR-002 | HIGH | IN-SCOPE | False em/en-dash verification claim in `V-01` and underspecified `completion.py` contract in `E-01` (R2/R4) | `agent_workflows/cli.py` `p_sanitize`, `agent_workflows/prose_dash.py::find_prose_dashes:24`, `agent_workflows/completion.py::introspect_cli_tree:509`, `_attach_delegated_subtrees:268`, `complete_query:1859` | `V-01` claimed `aw sanitize --agent` confirms zero em/en dashes, whereas `aw sanitize` (`check-local-leaks`) scans only local identifying leaks and never checks `U+2014`/`U+2013`. `E-01` also did not separate auto-introspected parser flags from dynamic `complete_query` additions (`aw config` federation keys and `aw attention --projects` peers) or list all federation contracts delivered by Orders 01-06. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `V-01`, `## Project conventions discovered`, and `## Proposed changes` to preserve argparse auto-introspection, add dynamic `complete_query` support for `aw config` federation keys and `aw attention --projects` peer names, document all Orders 01-06 contracts, and add a direct `prose_dash.find_prose_dashes` / em-and-en-dash check plus `aw check citations` alongside `aw sanitize --agent`. |
| PR-003 | HIGH | IN-SCOPE | Stale `OQ-01` hedging, missing resolved `OQ-02` and `OQ-03` contracts, step-9 count mismatch, and runner test harness clarity in `E-03`/`E-04`/`V-04` (R4/R7) | `.aw/records/plans/pending/20261211-awfed-01-43rup-tad23-add-federation-config-schema-peer-resolver-and-git-ref-artif.ipd.md` `OQ-01`; `20261211-awfed-03-88nir-mam44-...ipd.md` `OQ-02`; `20261211-awfed-05-46gay-suz87-...ipd.md` `OQ-03`; `20261211-awfed-06-71nib-dif59-...ipd.md` `E-01`..`E-05` | `E-03` scenario (2) still hedged `(or ref-authority per OQ-01)` after `OQ-01` was resolved (2026-12-19), omitted `OQ-02` Set-target and `OQ-03` `peers[].name` resolutions (2026-12-21), stated "all 16" while listing 15 scenarios (step 9 is in `E-05`), and omitted stubbed host transport details for unattended `aw oc run`/`aw agy run` scenarios. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`, `E-04`, `V-04`, `## Open questions`, and `## Approval and execution gate` to mirror resolved `OQ-01`, `OQ-02`, and `OQ-03`, distinguish 15 behavioral scenarios from step 9 (`E-05`), and specify local stubbed host transport for runner scenarios. |
| PR-004 | HIGH | IN-SCOPE | Missing pytest marker guidance for `tests/test_federation_e2e.py` risking 30.00s bare `pytest` budget failure (R4) | `pyproject.toml` `[tool.pytest.ini_options]`, `conftest.py::pytest_collection_modifyitems:134`, `docs/cli-human-guide.md` "Core-tier marker authoring" | `conftest.py` enforces a 30.00s wall-time budget on bare `python3 -m pytest` (`@pytest.mark.core`), while `pyproject.toml` `addopts` deselects `@pytest.mark.slow` on explicit path runs. Without explicit marker guidance in `E-03`, adding module-level `pytestmark = pytest.mark.core` breaks bare `pytest`, while adding `@pytest.mark.slow` causes `python3 -m pytest tests/test_federation_e2e.py` to deselect tests. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`, `V-03`, and `## Project conventions discovered` to mandate no module-level `pytestmark = pytest.mark.core` and no `@pytest.mark.slow` on `tests/test_federation_e2e.py`, keeping bare `pytest` under 30.00s while running 100% of E2E tests on explicit path and `make test-all`. |
| PR-005 | MEDIUM | IN-SCOPE | Stale backlog status, stray prose, missing Mermaid `erDiagram`, incomplete Set `awfed` module list in `V-05`, and leak-scrubbing rule for pasted `V-04` scratch outputs (P/R3/R4) | `.aw/records/backlog/graduated/20261101-awfed-01-41gun-meg27-federate-projects-across-repos.backlog.md`; `.aw/records/plans/pending/20261211-awfed-07-99boc-jij54-author-federation-specification-and-docs-and-execute-whole-s.ipd.md` `## Goal`, `## Proposed changes`, `## Open questions`, `E-04`, `V-04`, `V-05` | `## Goal` called graduated backlog `41gun-meg27` "open", `## Open questions` had a stray `"No reason was given."`, `## Proposed changes` lacked a Mermaid `erDiagram` (Technical Writing Requirement 12(a)), `V-05` omitted 18 Set `awfed` modules and `aw check citations`, and `E-04` lacked neutral-temp-dir leak scrubbing before pasting command outputs into tracked `V-04`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal`, `## Open questions`, `## Proposed changes` (added `erDiagram`), `E-04`/`V-04` (neutral `tempfile.mkdtemp(prefix="awfed-accept-")` + leak scrubbing), `E-05`/`V-05` (full Set `awfed` module list + `aw check citations`), and `## Spec / documentation sync`. |
