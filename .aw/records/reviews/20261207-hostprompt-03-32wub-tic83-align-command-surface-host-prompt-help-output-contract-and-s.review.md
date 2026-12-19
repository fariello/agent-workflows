---
subject: 32wub-tic83
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/32wub-tic83.jsonl; use `aw show 32wub-tic83`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 32wub-tic83

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal`, `E-01`..`E-05`, `## Project conventions`, `## Findings`, `## Proposed changes`, Mermaid diagram, `## Scope check`, `## Required tests`, `## Spec / documentation sync`, `V-01`..`V-05` | Covered only `oc`, `agy`, and `kiro`; omitted `"codex prompt"`, `agent_workflows/runners/codex.py::build_prompt_parser`, `tests/test_codex_cli_surface.py`, and `codex.py` in `scope_paths` and whole-Set `mypy` | Covers all four hosts (`oc`, `agy`, `kiro`, `codex`), adds `agent_workflows/runners/codex.py` to `scope_paths` and `E-02`/`V-02`/`E-05`/`V-05`, includes `aw codex prompt` in `docs/cli-output-contract.md` and the spec preamble correction, and runs `tests/test_codex_cli_surface.py` in `E-04`/`V-04` | Sibling prerequisite `23qup-qot76` enforces `EXIT_PROMPT_TRANSPORT_OK = 10` across all four hosts including `codex` and delegates `"codex prompt"` declarations/help/docs to `32wub-tic83` (`PR-001`) |
| `E-03`, `F-02`, `## Spec / documentation sync`, `V-03` | Used paraphrased heading text `"Section 3 / 3.1"` and did not address Section 3's stale `164`/`10` declaration-count sentence claiming all out-of-range declarations belong to the run-execution family | Uses exact Section 11.1 Markdown heading anchors and instructs updating Section 3's out-of-range summary sentence without hardcoded counts to name both run-execution leaves (including `kiro runipd` and `codex runipd`) and ad-hoc host prompt leaves (`aw {oc,agy,kiro,codex} prompt`) | Prevents internal contradiction in `docs/cli-output-contract.md` Section 3 (`PR-002`, `PR-005`) |
| `## Deferred / out of scope (with reason)` | Claimed `88wuz-zar83` is `"open"` with `- Carrier: 88wuz-zar83`, triggering `check.ipd-carrier-finished-unverified`, and bundled completed `--type prompt` work with out-of-scope Section 2.1 `<host>` updates | Splits into two rows: completed `--type prompt` work with `- Carrier-Evidence:` pointing to executed plan `67gir-mun66` (`88wuz-zar83` `done`), and out-of-scope normative Section 2.1 `<host>` grammar updates with `- Carrier-Declined:` | Fixes stale carrier and clears `check.ipd-carrier-finished-unverified` (`PR-003`, `D-1`) |
| `E-04`, `V-04`, `E-05`, `V-05`, `## Approval and execution gate` | Treated `test_help_forwarding_both_hosts` as a bare name, omitted `git show --stat HEAD` in `V-05`, used legacy `Status: approved` and `- Scope-Paths:` wording, omitted implicit `.aw/records/meta/32wub-tic83.jsonl`, and lacked hard-MUST honesty wording | Requires four-host behavioral checks with re-derivation in `V-04`, adds `git show --stat HEAD` to `V-05`, and updates gate wording (`status: approved`, `scope_paths`, implicit metadata log, hard-MUST honesty rule) | Complete validation and execution contract (`PR-004`) |
| `## Goal`, `E-01`, `E-02`, `E-03`, `F-03` | Long single-sentence `## Goal`, bare symbol names, and multi-line quote without unique single-line anchor for spec `76hik-sih74` lines 96-98 | Short complete sentences spelling out command-line interface (CLI) on first use, canonical `path::Symbol` and unique single-line anchor `"LIKEWISE, SEVERAL COMMANDS IN SECTION 2.1's GRAMMAR DO NOT EXIST"` (lines 96-98) | Technical writing Reqs 1-2 and Section 11.1 citation forms (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. The Mermaid `flowchart LR` matches the revised four-host plan text and steps. | None | None | strong |

### Step T

1. Yes. The plan changes public CLI exit-code declarations in `agent_workflows/command_surface.py::COMMAND_INVENTORY` for `oc prompt`, `agy prompt`, `kiro prompt`, and `codex prompt`, updates user-facing `--help` descriptions across all four hosts, updates `docs/cli-output-contract.md`, and corrects the dated preamble snapshot in approved specification `76hik-sih74`.
2. No. It touches none of the guarded security/isolation modules (`leak_sanitizer.py`, `local_leaks.py`, `git_commit_helper.py`, `commit_lock.py`, `lane_containment.py`, `egress_policy.py`, `host_sandbox_profile.py`).
3. Moderate. Five execution items across three task groups touching nine `scope_paths` (widened from eight to add `agent_workflows/runners/codex.py`) inside a three-child Set (`hostprompt`), including whole-Set validation.
4. Yes. `scope_paths` in `.aw/records/meta/32wub-tic83.jsonl` explicitly lists all nine modified work files.
5. Yes (moderate). Leaving `"codex prompt"` undeclared at `(0, 1, 2)` after prerequisite `23qup-qot76` lands would contradict runtime exit `10`, and an unbounded edit outside the preamble of approved specification `76hik-sih74` would corrupt normative requirements relied on by other plans.
- Selected tier: `complex` (public CLI contract, user-facing documentation, and approved specification preamble change inside an active Set, matching sibling `23qup-qot76` and running full R1-R7 including cross-plan R7 against Set `hostprompt`).

AW-TIER: complex

### Step R1

- Checked: `agent_workflows/command_surface.py::COMMAND_INVENTORY` (`"prompts run"` line 2233 at `(0, 1, 2)`, `"oc prompt"` line 2632, `"agy prompt"` line 3196, `"kiro prompt"` line 3216, `"codex prompt"` line 3236 — all four at `(0, 1, 2)` and no other `*prompt` host leaves), `tests/test_exit_vocabulary_boundary.py::OUT_OF_RANGE_DECLARATION_ALLOWLIST` (lines 27-69 already list `oc`/`agy`/`kiro`/`codex` `runipd` and omit all four `* prompt` leaves), `agent_workflows/runners/{oc,agy,kiro,codex}.py::build_prompt_parser` (lines 5860, 4652, 3151, 3333 — all four define `--text` and lack the transport-only exit-`10` description), `agent_workflows/runners/codex.py::main_prompt` (lines 3472-3523 pass `text_arg=args.text` and delegate to `runner_shared.run_adhoc_prompt_turn`), `docs/cli-output-contract.md` (`#1.3 Flag Availability: uniform across every subcommand` lines 118-137, `#3. Exit Code Semantics` line 172 with stale `164`/`10` counts, `#3.1 Run-Execution Exit Vocabulary` line 178), `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` (preamble paragraph lines 89-108 anchored by `"LIKEWISE, SEVERAL COMMANDS IN SECTION 2.1's GRAMMAR DO NOT EXIST"`, stale `aw <host> prompt` / `aw agy exec` text on lines 96-98, Section 1.3 line 191, Section 2.5c line 493, and prior correction notes by `54tub-yas34`, `73zub-veb62`, `33jam-xug87`), `tests/test_adhoc_prompt_runner.py` (`test_help_forwarding_both_hosts` lines 1090-1119), `tests/test_codex_cli_surface.py` (line 160 checks `codex prompt --help` for `--effort`, `--sandbox`, `--approval-policy`), `tests/test_shared_flag_honored.py` (lines 77-91 exempt all four host prompt leaves), `tests/test_command_surface_declarations.py`, `tests/test_exit_contract_conformance.py`, `tests/test_cli_agent_protocol_doc.py`, `README.md` (line 305 only lists subcommand names, no exit-code claim), backlog items `26wog-yab82` (`graduated`) and `88wuz-zar83` (`done` via executed plan `67gir-mun66`), plans `61qef-zed35` and `15ceh-vom86`, and Set `hostprompt` orchestrator `83giy-nag36`, executed Order 01 `79qed-xof87`, and reviewed Order 02 `23qup-qot76`.
- Found missing Codex host coverage (`PR-001`), stale Section 3 summary counts in `docs/cli-output-contract.md` (`PR-002`), finished carrier `88wuz-zar83` (`PR-003`), and citation/validation/gate issues (`PR-004`, `PR-005`). Fixed in place.

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` to `V-01`..`V-05`), `scope_paths` (widened via `aw ipd set to-review` to 9 files adding `agent_workflows/runners/codex.py`), `item_dependencies: executed:23qup-qot76`, every `V-*` evidence demand, `## Deferred / out of scope` carriers, `## Approval and execution gate`, `## Open questions` (none; zero disguised prose preconditions per `IPD-Q502`), and deterministic lint checkpoints.
- Initial `aw ipd lint --phase author --agent` returned `outcome: clean`, exit 0, 0 findings; initial `--phase review-finalize --agent` reported `check.ipd-carrier-finished-unverified` (info) on `- Carrier: 88wuz-zar83` (`PR-003`). After revising `## Deferred / out of scope` and all four-host sections, `aw ipd lint --phase review-finalize --agent` returned `outcome: clean`, exit 0, 0 findings.

### Step R3

- Checked (full form): the plan modifies CLI contract metadata, help strings, documentation, a bounded specification preamble note, and tests. No credentials, secrets, trust-boundary parsers, privilege boundaries, or outbound calls are modified. The bounded edit to approved specification `76hik-sih74` is isolated to the point-in-time preamble snapshot, explicitly verified by `git diff` in `V-03`, and guarded by the Section 2.5c `--ack-spec-edits <justification>` gate in unattended runs. Validation includes `aw check all --agent` and `aw sanitize --agent`, and commits use path-scoped `aw commit 32wub-tic83` inside an isolated worktree with no push. No security finding.

### Step R4

- Checked: correctness (`command_surface.py` declarations match runtime exit `10` from `23qup-qot76` across all four hosts while keeping `"prompts run"` at `(0, 1, 2)` and preserving existing `codex prompt --help` tokens), anti-regression (runs all seven CLI conformance suites plus `tests/test_codex_cli_surface.py`, whole-Set `mypy` including `codex.py`, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`), KISS (reuses existing `COMMAND_INVENTORY`, `OUT_OF_RANGE_DECLARATION_ALLOWLIST`, `build_prompt_parser`, and preamble dated-correction convention), right-sizing (5 focused E-items in 3 task groups, 9 `scope_paths`), and spec/documentation sync (all affected surfaces covered; `README.md` verified to make no exit-code claim on `prompt`).

### Step R5

- Checked (eight personas): QA/QC and testing/regression caught the missing `codex` host parity (`PR-001`), the stale `164`/`10` sentence in `docs/cli-output-contract.md` Section 3 (`PR-002`), and the missing `tests/test_codex_cli_surface.py` and `git show --stat HEAD` checks (`PR-004`); architect and software engineer confirmed alignment with `command_surface.py`, `OUT_OF_RANGE_DECLARATION_ALLOWLIST`, and spec `76hik-sih74` Section 2.5c; UI/UX, power user, novice, and stakeholder views confirmed all four hosts' `--help` descriptions and `docs/cli-output-contract.md` explain exit `10` clearly with zero em or en dashes.

### Step R6

- Checked: whether `32wub-tic83` should be split further. It is already Order 03 (final child) of the three-child Set `hostprompt`, executing one cohesive post-runtime alignment pass (declarations + allowlist, `--help` text, output contract + spec preamble snapshot, conformance tests, and whole-Set validation). Splitting declarations from allowlist or tests would fail conformance tests on intermediate commits.
- Split-Recommended: no

### Step R7

- Checked: Set `hostprompt` orchestrator `83giy-nag36` (`approved` 2026-12-12), executed Order 01 `79qed-xof87`, and reviewed Order 02 `23qup-qot76` (plus its Round 1 review record).
- Alignment: `item_dependencies: executed:23qup-qot76` is exact; `32wub-tic83` now discharges every obligation delegated to it in `23qup-qot76`'s `## Deferred / out of scope` carrier row (`32wub-tic83`), including `"codex prompt"`, `codex.py::build_prompt_parser`, `docs/cli-output-contract.md`, and the spec `76hik-sih74` preamble snapshot. Note: `83giy-nag36` (`approved`) still phrases its own summary around `oc`/`agy`/`kiro`, which is harmless because `83giy-nag36` is an orchestrator with no code edits and `32wub-tic83` strictly satisfies and completes all four hosts; `83giy-nag36` is outside this review's candidate ledger and left untouched.

### Step S5

- Checked: `## Open questions` (none open) and all five findings (`PR-001`..`PR-005`).
- All five findings had Low remediation risk across all axes and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, and zero blocking open questions remain.
- One reversible scope-boundary decision (`D-1`: splitting `## Deferred / out of scope` into `- Carrier-Evidence:` for completed `67gir-mun66` / `88wuz-zar83` and `- Carrier-Declined:` for normative Section 2.1 `<host>` grammar updates) was resolved from repository evidence and recorded in `### Decisions`. Outcome JSON records `"questions": []`.

### Step S6

- Checked: Pass 1 widened `scope_paths` to add `agent_workflows/runners/codex.py`, triggering a Pass 2 re-review of the changed sections (`R1`, `R2`, `R4`, `R7`, `S5`).

### Pass 2

- Re-checked (`R1`, `R2`, `R4`, `R7`, `S5`): verified `.aw/records/meta/32wub-tic83.jsonl` `scope_paths` lists all 9 work files (including `agent_workflows/runners/codex.py`), verified four-host consistency (`oc`, `agy`, `kiro`, `codex`) across `Goal`, `E-01`..`E-05`, `Project conventions`, `Findings`, `Proposed changes`, Mermaid diagram, `Scope check`, `Required tests`, `Spec / documentation sync`, `V-01`..`V-05`, and `Approval and execution gate`, verified `## Deferred / out of scope` carries exact `- Carrier-Evidence:` and `- Carrier-Declined:` entries with zero stale `88wuz-zar83` open wording, and verified `aw ipd lint --phase review-finalize --agent` returns `outcome: clean`, exit 0, 0 findings. No further edits required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | UNDER-SCOPE | Missing Codex host parity across declarations, help, docs, spec, tests, and `scope_paths` (R1/R2/R4/R7) | `agent_workflows/command_surface.py:3236` (`"codex prompt"`); `agent_workflows/runners/codex.py::build_prompt_parser:3333`; `tests/test_exit_vocabulary_boundary.py:67`; `.aw/records/plans/pending/20261207-hostprompt-02-23qup-qot76-enforce-distinct-transport-only-exit-code-and-unverified-con.ipd.md` `## Deferred / out of scope`; `.aw/records/meta/32wub-tic83.jsonl` `scope_paths` | Sibling prerequisite `23qup-qot76` enforces `EXIT_PROMPT_TRANSPORT_OK = 10` on all four hosts (`oc`, `agy`, `kiro`, `codex`) and assigns `"codex prompt"` declarations, allowlist, `--help`, docs, and spec alignment to `32wub-tic83`. `32wub-tic83` only covered `oc`, `agy`, and `kiro` and omitted `agent_workflows/runners/codex.py` from `scope_paths`, `E-02`/`V-02`, and `E-05`/`V-05` `mypy`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `agent_workflows/runners/codex.py` to `scope_paths` via `aw ipd set to-review`; updated `Goal`, `E-01`..`E-05`, `Project conventions`, `Findings`, `Proposed changes`, Mermaid diagram, `Scope check`, `Required tests`, `Spec / documentation sync`, and `V-01`..`V-05` to cover all four hosts (`oc`, `agy`, `kiro`, `codex`) and run `tests/test_codex_cli_surface.py`. |
| PR-002 | MEDIUM | IN-SCOPE | Stale declaration-count and family claim in `docs/cli-output-contract.md` Section 3 (R1/R4) | `docs/cli-output-contract.md:172` (`## 3. Exit Code Semantics`); `32wub-tic83` `E-03`, `F-02`, `V-03` | `docs/cli-output-contract.md:172` hardcodes stale `164`/`10` counts and asserts every out-of-range declaration belongs to the run-execution family (`oc`/`agy` only). Adding exit `10` to Section 3.1 without updating Section 3's summary sentence would leave Section 3 self-contradictory. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03` item 1, `F-02`, `## Spec / documentation sync`, and `V-03` to update Section 3's summary sentence without hardcoded counts (naming both the run-execution family including `kiro runipd`/`codex runipd` and the ad-hoc `aw {oc,agy,kiro,codex} prompt` leaves). |
| PR-003 | MEDIUM | IN-SCOPE | Stale finished carrier `88wuz-zar83` triggering `check.ipd-carrier-finished-unverified` (R1/R2) | `.aw/records/meta/88wuz-zar83.jsonl:7` (`status: done`); `.aw/records/plans/executed/20261207-runtypes-01-67gir-mun66-admit-type-prompt-on-aw-run-and-align-refusal-text-with-spec.ipd.md`; `32wub-tic83` `## Deferred / out of scope (with reason)` | `## Deferred / out of scope` called `88wuz-zar83` `"open"` and cited `- Carrier: 88wuz-zar83` even though `88wuz-zar83` closed as `done` via executed plan `67gir-mun66` on `2026-12-07` (triggering `check.ipd-carrier-finished-unverified`), and conflated that completed work with unscheduled Section 2.1 `<host>` grammar updates. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split `## Deferred / out of scope` into completed `--type prompt` work with `- Carrier-Evidence:` pointing to executed `67gir-mun66`, and out-of-scope Section 2.1 `<host>` grammar updates with `- Carrier-Declined:` (`D-1`); `aw ipd lint --phase review-finalize` now reports 0 findings. |
| PR-004 | MEDIUM | IN-SCOPE | Validation evidence and execution-gate completeness (R2/S7) | `32wub-tic83` `E-04`, `V-04`, `E-05`, `V-05`, `## Approval and execution gate`; `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed` | `V-04` lacked four-host behavioral re-derivation wording and `tests/test_codex_cli_surface.py`; `V-05` omitted `git show --stat HEAD` and `agent_workflows/runners/codex.py` in `mypy`; gate used legacy `Status: approved` and `- Scope-Paths:` wording, omitted implicit `.aw/records/meta/32wub-tic83.jsonl`, and lacked hard-MUST honesty wording. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Tightened `E-04`/`V-04` with four-host behavioral checks and `tests/test_codex_cli_surface.py`, added `codex.py` and `git show --stat HEAD` to `V-05`, and modernized `## Approval and execution gate` with `status: approved`, `scope_paths`, implicit metadata log, and hard-MUST honesty rule. |
| PR-005 | LOW | IN-SCOPE | Proofreading and Section 11.1 citation normalization (P/R1) | `32wub-tic83` `## Goal`, `E-01`, `E-02`, `E-03`, `F-03`, `## Spec / documentation sync` | `## Goal` was one long sentence without expanding CLI; `E-01`/`E-02` used bare symbol names; `E-03`/`F-03` used paraphrased doc headings and a multi-line spec quote spanning lines 96-98 without a unique single-line anchor. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split `## Goal` into short complete sentences, normalized symbols to `path::Symbol`, used exact Section 11.1 Markdown heading anchors for `docs/cli-output-contract.md`, and anchored the spec preamble paragraph with `"LIKEWISE, SEVERAL COMMANDS IN SECTION 2.1's GRAMMAR DO NOT EXIST"` (lines 96-98). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `## Deferred / out of scope` carry the normative spec `76hik-sih74` Section 2.1 `<host>` grammar update after `88wuz-zar83` closed as `done` via `67gir-mun66`? | Split the row: record completed `--type prompt` work with `- Carrier-Evidence:` pointing to executed `67gir-mun66`, and decline normative Section 2.1 `<host>` grammar updates with `- Carrier-Declined:` as outside backlog `26wog-yab82`. | Keep `- Carrier: 88wuz-zar83` (triggers `check.ipd-carrier-finished-unverified`), or file a new backlog item for Section 2.1 `<host>` grammar updates. | Backlog `88wuz-zar83` closed `done` on `2026-12-07` via executed plan `67gir-mun66`; backlog `26wog-yab82` and Set `hostprompt` orchestrator `83giy-nag36` scope only the `aw <host> prompt` gaps and the stale preamble snapshot, not normative Section 2.1 rewrites. | yes |
