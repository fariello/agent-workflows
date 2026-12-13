---
subject: 16nes-rov31
subject_type: ipd
ref: .aw/records/reviews/20261212-engine-install-01-16nes-rov31-name-aw-setup-repo-and-other-aw-verb-commands-in-install-out.review.md
---
<!-- aw-managed: review metadata lives in .aw/records/meta/16nes-rov31.jsonl; use `aw show 16nes-rov31`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 16nes-rov31

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01` step 1 | Catalog rows return the literal form `/aw-<family> <name>` | Catalog rows return `"/" + shim_command_name(<family>) + " " + <name>` | Plan's own convention says build every command from `shim_command_name`, not a new `"/aw-"` literal (`PR-004`) |
| `E-02`, `E-03` step 1, `E-03` Depends on | E-02 built the command inline; E-03 offered "for example" a constant; E-03 had no dependency | E-02 defines the single `_SETUP_REPO_COMMAND` constant after `shim_command_name`; E-03 reuses it and depends on E-02 | One source for the setup command string; removes an executor choice (`PR-004`) |
| `E-05` case 2 | Checked only that each listed first word has a shim | Also asserts the entry count equals `len(workflows)` and that each catalog argument resolves to an existing lens or persona file | A parse that matches nothing passed vacuously; a wrong argument split was not caught (`PR-002`) |
| `E-05` case 4 | "no `/setup-repo` token that is not part of `/aw-setup-repo` or a path segment" | Names the exact regular expression `(?<![\w./-])/setup-repo(?![\w-])` and the strings it must not match | Make the assertion verifiable and deterministic (`PR-003`) |
| `E-05` case 5 | `python -m agent_workflows install` | `sys.executable -m agent_workflows install` | Match the cited model test and avoid a different interpreter |
| `V-01`, `V-02` | Live install run from `/tmp/opencode/` with only `HOME`, `AW_HOME`, `AW_NO_REEXEC` | Adds `PYTHONPATH` set to the changed checkout and a pasted `agent_workflows.__file__` proof | Without it the run imports the installed package from another checkout and shows unchanged code (`PR-001`) |
| `V-04` | Sweep alternation omitted ten non-catalog commands (`verify`, `spec`, `handoff`, `research`, and others) | Alternation lists every non-catalog manifest command | The sweep could miss a stale mention it claims to rule out (`PR-005`) |
| `V-05` | `<base-commit>` undefined; failure kind unspecified | Defines `<base-commit>`; requires each case to fail on an assertion; requires `AW_NO_REEXEC=1` in the pre-fix worktree | Executor could not tell which commit to use, and an import error would pass as "fails" (`PR-006`) |
| `OQ-01`, `OQ-02` | `Owner: maintainer` | `Owner: plan author`, with a sentence that no maintainer answered | No maintainer answered; S5 rule 5 (`PR-007`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. Yes. It changes user-visible installer output (the post-install summary and the `.aw/setup-repo-needed.md` reminder text). No spec governs that wording and no code parses it.
2. No. `agent_workflows/engine.py` is the installer; the plan touches only print strings, a template, a new pure helper, and comments. None of the guarded modules are touched.
3. No. Six E-items in two task groups, three files.
4. Yes. `scope_paths` is `["agent_workflows/engine.py", "tests/test_install_command_hints.py", "CHANGELOG.md"]` (`.aw/records/meta/16nes-rov31.jsonl`).
5. Low. Wrong output text is visible and reverts with one commit. The one non-obvious risk is changing the historical `is_stale_shim_customized` prefix, which E-04 step 2 forbids and V-04 checks.
- Selected tier: `standard`. Question 1 is yes and the plan closes a release-gating bug.

AW-TIER: standard

### Step R1

- Checked: `agent_workflows/engine.py` symbols `SHIM_COMMAND_PREFIX` (line 1134), `shim_command_name` (1137), `shim_body` `lens_note` (1171-1198), `CATALOG_ROW_PREFIXES` (1347), `CATALOG_PREFIX_EXCEPTIONS` (1352), `is_concern_catalog_row` (1355), `generate_shim_members` (1369, shim name at 1400), `Workflow` (466), `InstallPlan` (480, required fields `source_root`, `repo_root`, `dry_run`, `backup`, `prune`, `no_color` default), `print_summary` (5951; `"  - /{workflow.command}  ->"` at 6036; `"run  /setup-repo"` at 6059), comment above `SETUP_MARKER_PATH` (7329-7337), `_SETUP_MARKER_TEMPLATE` (7338, no `{` characters so interpolation is safe), `setup_marker_path` (9136), `write_setup_marker` (9147, unconditional `write_text`), `run` (9727; `"Setup artifacts created"` at 9904), `is_stale_shim_customized` historical prefix (4965), and the six comment or docstring mentions at 416, 1346, 1359, 4055, 7038, 7677, 8719. `agent_workflows/cli.py::_install_one_impl` calls `engine.print_summary` (12720) and `engine.write_setup_marker` (12773). `agent_workflows/cli.py` already says `/aw-setup-repo` (lines 8, 9, 14629, 16120). `DECISIONS.md` D178 (line 2823). Backlog `53vav-jun20`: `graduated`, `blocks_release: next`, `work_kind: bug`. Plan metadata: `from_backlog: 53vav-jun20`, `blocks_release: next`, `work_kind: bug`, `item_dependencies: none`. `tests/support.py::init_repo`, `REPO_ROOT`, `SOURCE_WORKFLOWS` exist. `tests/test_install_report_truth.py::_make_temp_target_repo` exists and sets `PYTHONPATH`. Spec `22moq-row81` quoted text exists. Authoring commit `e808dc601` exists and is an ancestor of `HEAD`.
- Reviewer demonstration: calling `engine.print_summary` on the current tree printed `  - /setup-repo  ->`, `  - /assess-security  ->`, `  - /advise-skeptic  ->`, `  - /assess-all  ->`, and `  - OpenCode or Claude Code: run  /setup-repo`. `engine.write_setup_marker` on a temp directory wrote `.aw/setup-repo-needed.md` containing `` `/setup-repo` ``. `engine.parse_manifest` returned 64 rows, 38 catalog rows. Every catalog row's `lens` field matches `<family>/{lenses|personas}/<name>.md`. Every claim in F-01 to F-06 holds.
- `grep` of `tests/` for the defective strings found no assertion on them, which confirms F-05.

### Step R2

- Checked: E/V bijection (E-01..E-06 to V-01..V-06), `scope_paths`, `item_dependencies: none`, each `V-*` evidence demand, the reachability of each runtime observation, the gate, and `## Open questions`.
- Bijection holds. `item_dependencies: none` is correct: no other plan is a prerequisite. `71pew-xoq57` (to-review) edits `collect_target_framework_files` and `prune_stale` in the same file and `CHANGELOG.md`; approved `33neb-cev11` edits `CHANGELOG.md` and docs. The runner isolates each lane and integrates through the merge gate, so overlap is not a hazard.
- Reachability: V-01 and V-03 name `cli._install_one_impl` -> `engine.print_summary` / `engine.write_setup_marker`; V-02 names `engine.run`. All exist.
- V-01 and V-02 ran the live install from `/tmp/opencode/` without `PYTHONPATH`. The reviewer measured that `python3 -c "import agent_workflows"` from `/tmp` resolves to a different checkout's package, so the pasted output would show unchanged code (`PR-001`).
- E-05 case 2 could pass with zero parsed entries (`PR-002`). E-05 case 4's exclusion rule was prose, not a check (`PR-003`).
- V-04's alternation omitted ten commands (`PR-005`). V-05 left `<base-commit>` undefined (`PR-006`).
- No disguised human precondition (`IPD-Q502`). The gate states conditional runner or standalone finalize ownership and forbids a hand-run `git mv`. The scope fence asks for `--scope-reason` rather than a stop.
- Lint: `aw ipd lint --phase author --agent` before edits returned `outcome: clean`, exit 0, one `IPD-Z603` info advisory. A first post-edit run returned `IPD-I305` (a parenthetical in E-03 `Depends on`); the reviewer removed it. Final `aw ipd lint --phase review-finalize --agent` returned `outcome: clean`, exit 0, 0 errors, 0 warnings, one `IPD-Z603` advisory (6 E-items against a guidance of 5).

### Step R3

- Checked (full form): the change edits printed strings, a template written into the target repository's gitignored `.aw/` directory, a pure helper, and comments. No identity, authorization, secret, trust-boundary input, outbound call, or sensitive data path is involved. The tests run in temporary directories with `HOME` and `AW_HOME` isolated. The commit goes through `aw commit` with paths; no push. No finding.

### Step R4

- Checked: correctness (helper returns installed names; reminder is rewritten on every install, so existing repositories get the fix), architecture (reuses `shim_command_name` and `is_concern_catalog_row`; no new dependency), anti-regression (the `is_stale_shim_customized` historical prefix stays unchanged and is covered by `tests/test_engine_restored_behavior.py::test_is_shim_customized_predicates` and `tests/test_askme_command_delivery.py`; no existing test asserts the changed strings), tests (core-tier unit cases plus two slow end-to-end cases, with a pre-fix failure check), KISS (two literals in E-01 step 1 and E-02/E-03 bypassed the single source, `PR-004`), right-sizing (each E-item is one concern; `IPD-Z603` is advisory and the six items are small and in one file plus tests and changelog, so no split is needed), and spec sync (no spec governs this wording; the `22moq-row81` mention is a recorded residual about marker clearing, not about the command name).
- Release gate: `blocks_release: next` and `work_kind: bug` are inherited from `53vav-jun20` through `from_backlog`. No finding.
- Ownership: the plan does not edit docs, workflow bodies, shims, or skills owned by approved plan `33neb-cev11`, and it does not run `aw install .` in this repository. No finding.

### Step S5

- Checked: `OQ-01`, `OQ-02`, and questions raised by findings.
- Both questions are resolved and non-blocking. Both recorded `Owner: maintainer` although no maintainer answered (`PR-007`); now `plan author`. Both decisions are reversible and recorded as `D-1` and `D-2`.
- No finding remains `OPEN` or `DEFERRED`, so no escalation is needed.
- No question needs a human decision. Nothing was recorded in the outcome `questions[]`.

### Step S6

- Checked: review edits changed wording and evidence demands inside existing items, and added one intra-plan dependency (E-03 on E-02). No `E-*` or `V-*` item was added or removed; `scope_paths` and `item_dependencies` are unchanged. No new question arose. One pass is sufficient.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | Evidence validity (V-01, V-02) | Plan `V-01` (old text "with `HOME` and `AW_HOME` set to temporary directories and `AW_NO_REEXEC=1`, run `python3 -m agent_workflows install`"); reviewer check: `python3 -c "import agent_workflows"` from `/tmp` resolved outside this checkout | The live install runs from `/tmp/opencode/` without `PYTHONPATH`, so they import the installed package, not the changed code. The pasted output could show the old text or a different tree and still be pasted as evidence. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | V-01 and V-02 now set `PYTHONPATH` to the changed checkout and require a pasted `agent_workflows.__file__` proof. |
| PR-002 | MEDIUM | IN-SCOPE | Test rigor (E-05 case 2) | Plan `E-05` case 2 (old text "collect each `  - /<command>  ->` entry") | If the parse matched no entries, the "every entry has a shim" loop passed with nothing checked. A wrong argument split for catalog rows was not caught. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Case 2 asserts the entry count equals `len(workflows)` and that each catalog argument resolves to an existing lens or persona file. |
| PR-003 | LOW | IN-SCOPE | Test rigor (E-05 case 4) | Plan `E-05` case 4 (old text "no `/setup-repo` token that is not part of `/aw-setup-repo` or a path segment") | The exclusion rule was prose, so the executor had to invent the check. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Case 4 names the regular expression `(?<![\w./-])/setup-repo(?![\w-])`. The reviewer confirmed it matches the three pre-fix strings and none of seven post-fix strings, including `.aw/setup-repo-needed.md` and `.agents/skills/setup-repo/SKILL.md`. |
| PR-004 | LOW | IN-SCOPE | KISS, single source (R4 F) | `agent_workflows/engine.py::shim_command_name`; plan `## Project conventions discovered` ("rather than a new `\"/aw-\"` literal"); plan `E-01` step 1 and `E-03` step 1 (old text "for example a module constant") | E-01 step 1 gave a literal `/aw-<family>` form, and E-02 and E-03 could each build the setup command separately. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 builds the family through `shim_command_name`. E-02 defines one `_SETUP_REPO_COMMAND` constant; E-03 reuses it and depends on E-02. |
| PR-005 | LOW | IN-SCOPE | Evidence completeness (V-04) | Plan `V-04` grep alternation; `engine.parse_manifest(SOURCE_WORKFLOWS)` non-catalog commands | The sweep omitted `verify`, `spec`, `handoff`, `research`, `incident`, `migrate`, `benchmark`, `scaffold`, `getting-started`, `release-notes`, `ipd-lifecycle`, `assess-all`, and `release-review-plan`, so it could not rule out those stale mentions. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | The alternation lists every non-catalog manifest command. The reviewer ran it on the current tree: it matches the same 14 lines as the narrower pattern. |
| PR-006 | LOW | IN-SCOPE | Executability (V-05) | Plan `V-05` (old text "at the plan's base commit") | `<base-commit>` was undefined, and a collection or import error would count as "fails". | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | V-05 defines `<base-commit>`, requires assertion failures, and sets `AW_NO_REEXEC=1` inside the pre-fix worktree. |
| PR-007 | LOW | IN-SCOPE | Open-question ownership (S5 rule 5) | Plan `OQ-01`, `OQ-02` (old text `- Owner: maintainer`) | No maintainer answered either question; the plan author resolved both from evidence. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Owner is `plan author`, with a sentence that no maintainer answered. Recorded as `D-1` and `D-2`. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should the summary list assess concerns and advise personas, which have no shim? | As `/aw-assess <concern>` and `/aw-advise <persona>`. | Drop the 38 catalog rows from the list; list only the parent commands. | `agent_workflows/engine.py::generate_shim_members` skips catalog rows; `agent_workflows/engine.py::shim_body` `lens_note` takes the concern or persona as the first argument; `agent_workflows/cli.py:16120` already prints `/aw-assess <concern>, /aw-advise <persona>`. | yes |
| D-2 | Should the plan fix the `Workflows available:` list, which the backlog item does not name? | Yes. | Fix only the three strings the backlog item names. | Same function `engine.print_summary` and the same defect (reviewer reproduced bare names in the list); backlog `53vav-jun20` fix rule "via engine.shim_command_name". | yes |
