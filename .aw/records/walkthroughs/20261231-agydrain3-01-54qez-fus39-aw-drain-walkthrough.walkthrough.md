---
id: 54qez-fus39
---
<!-- aw-managed: metadata lives in .aw/records/meta/54qez-fus39.jsonl; use `aw show 54qez-fus39`; agents read .aw/AGENT_QUICKSTART.md -->
# Walkthrough: aw drain walkthrough

Status: `complete`

## 1. Run Context and Baseline
- Date: 2026-12-30 / 2026-12-31
- Host / Agent: antigravity (`gemini-4-neon-high`)
- Final HEAD: `0cafb4263` (plus this walkthrough commit)
- Unpushed commits: 24+ commits ahead of upstream (`not-authorized` to push)
- External CI status: `FAILING` since 2026-12-21 on external commit `b7f617c17d` (1,050+ commits since green `7dee908ec7`)
- Untouched external worktrees: `backlog-triage`, `oc-2680-drain`, `oc-2680-records6`, `question-box-style`
- Untracked working tree directories (left untouched; tracked as `83qiv-hup47`): five `.aw/system/workflows/*/tools/__pycache__/` directories

## 2. Work Completed and Integrated
- **Set `turnrecord`:** Completed remaining 4/4 plans (`41ziz-tup75`, `66cut-mow28`, `87xec-raz90`, orchestrator `44tuz-sef46`); spec `11dih-koc76` reached `implemented`.
- **Set `testeff7` (Wave 7):** Executed 8/8 plans (`16noj-qer52`, `25piv-vox42`, `79xen-quc97`, `78yif-jej82`, `88nek-naj78`, `79xez-nug49`, `57vex-wix23`, orchestrator `42tus-fij77`); closed `46fuz-mey44` `done`.
- **Thorough-tier regression fixes:** Landed `9a8b4776a` and `facd81f92` (fixing all 55 failures across 18 test files plus `26mug-qic47`); closed `21duy-hey40`, `89cov-cat41`, `77fax-joh91`, `48nej-nif97`, `26puj-bew94`, `26mug-qic47`, `77yuk-hum46`.
- **Spec & release-gate closeouts:** Closed cross-repo federation spec `13yeb-tub67` -> `implementing` (`ae882c3da`) -> `implemented` (`272413a65`). Per maintainer `/askme` ruling, retired `41jud-vog96` (`cab18d60d`) and `69nih-xed58` (`c019683ea`) as `not-executed` and closed `34xiw-boc63` `done` (`76dc42331`). Parked `11zid-pom80` (Wave 8) for after `2.0.0` (`9498e7288`).
- **Set `execevidence` (`98vek-hot86`):** Graduated (`run-20261231T024631Z-3239481`), reviewed 4/4 (`run-20261231T030641Z-3258139`), auto-approved (`8e2d20300`), and executed (`run-20261231T033156Z-3285159`). `81poq-zav89` and `99qaf-buc52` merged in-run; `25moy-rex59` (`086d6c4dd`) hit `fail-merge` only because `main` held a byte-for-byte identical dirty copy of `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`. Restored that identical file to `HEAD`, integrated `25moy-rex59` with zero agent turns (`4068 passed, 1 skipped, 7 warnings in 28.62s`), retired orchestrator `98gas-xek31` (`run-20261231T050338Z-515269`, 0 turns/tokens), and verified `98vek-hot86` auto-closed `done`.
- **CLI alias (`8c3f2169c`):** Added thin `aw <host> plan` alias for `oc`, `agy`, `kiro`, and `codex` (and full-name aliases).
- **`Item-Dependencies: unresolved` fixes (`0cafb4263`):** Gated `aw ipd set to-review|reviewed|approved|auto-approved` on resolved `Item-Dependencies`; added `--dependencies` on `aw ipd scaffold` and `aw ipd set`; made `check.ipd-dependency-unresolved` always visible on `draft` and blocking on non-`draft` in `aw ipd lint`; added orchestrator `unresolved` refusal in `orchestrator_readiness.py`; added comma-separated selectors, `--edges`, `--no-commit`, and single batched commits in `aw ipd dependencies set|remove`; updated `engine.py` (regenerating `AGENTS.md` under 8192 bytes and recording retired `plans-README.md` hash), `plans-README.md`, and `assess.md`. Added `tests/test_ipd_dep_unresolved_gates.py`.
- **Backlog items filed during session:**
  - `28wet-toy35` (`474cd447c`, `bug`, `high`, `Blocks-Release: next`): stop scaffolding legacy v1 Open Questions, enforce `aw.question/v2`, document `aw oq add`, and skip non-human/non-blocking preflight prompts.
  - `48toj-sex23` (`230bd6680`, `bug`, `medium`, `Blocks-Release: next`): install `.aw/records/reviews/README.md` template into target repositories during `aw install`.
  - `83qiv-hup47` (filed by `25moy-rex59`, `bug`, `Blocks-Release: next`): `.aw/.gitignore !/system/**` un-ignoring `__pycache__/`.

## 3. Lanes Cleaned and Worktrees Removed
- Removed merged lane worktree `.aw/worktrees/25moy-rex59` and deleted branch `aw/lane/25moy-rex59`.
- Removed temp worktree `.aw/worktrees/fix-ipd-dep-unresolved` and deleted merged branch `fix/ipd-dep-unresolved-gates`.
- `aw lanes list` reports 0 active or stranded lanes.

## 4. Verification Summary
- `aw agy integrate 25moy-rex59`: `4068 passed, 1 skipped, 7 warnings in 28.62s`
- Rebased `fix/ipd-dep-unresolved-gates` core pytest: `4068 passed, 1 skipped, 7 warnings in 31.90s` (0 unlisted slow; 1.90s over 30s budget at host load 4.73 on 12 CPUs)
- `tests/test_ipd_dep_unresolved_gates.py`: `5 passed in 2.27s`
- `mypy` on 6 modified Python files: `Success: no issues found in 6 source files`
- `aw check --agent`: `conforms` (`0` errors, `0` warnings, `47` info)
- `aw check meta`: `0 metadata drift findings across 4304 record(s)`
- `aw attention --check`: `valid. 4265 items checked, 0 violations.`
- `aw sanitize --agent --verbose`: `clean` (`13069` checked, `0` findings)

## 5. Remaining `aw attention` Items (6 of 4265)
- `60zop-sep21` (`releases`, `planned`): release `2.0.0`
- `76hik-sih74` (`specs`, `approved`): living runner contract spec
- `24qim-bev60` (`backlog`, `blocked` on `60zop-sep21`): prompt-run contract deferred past `2.0.0`
- `83qiv-hup47` (`backlog`, `open`, `Blocks-Release: next`): `.aw/.gitignore !/system/**` un-ignoring `__pycache__/`
- `28wet-toy35` (`backlog`, `open`, `Blocks-Release: next`): legacy v1 Open Questions scaffold, gates, docs, and preflight prompts
- `48toj-sex23` (`backlog`, `open`, `Blocks-Release: next`): missing `reviews/README.md` template in `aw install`

## 6. Push Checkpoints
- 2026-12-31: `not-authorized` (push was not requested; commits remain local on `main`).
