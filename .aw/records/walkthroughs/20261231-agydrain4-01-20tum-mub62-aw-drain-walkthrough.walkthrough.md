---
id: 20tum-mub62
---
<!-- aw-managed: metadata lives in .aw/records/meta/20tum-mub62.jsonl; use `aw show 20tum-mub62`; agents read .aw/AGENT_QUICKSTART.md -->
# Walkthrough: aw drain walkthrough

Status: `complete`

## 1. Run Metadata
- Agent tag: `agy-2` (`gemini-4-neon-high`)
- Date: 2026-12-31
- `aw --version`: `agent-workflows 1.3.0rc2.dev18448+gaffa837ef` (baseline `affa837ef`)
- Unpushed commits: `87` (`not-authorized` to push; plus this walkthrough commit)
- CI status: `PASSING` (`spec pointers: 0 stale`)
- Active peers observed: none
- Prompts / research prompts: 0 pending operational prompts, 0 unrun research prompts, `.aw/inbox/` empty (only `README.md`)
- External non-lane worktrees left untouched: `backlog-triage`, `oc-2680-drain`, `oc-2680-records6`, `question-box-style`

## 2. Queue Progress Snapshots
- Start: `6` items shown in `aw att` (`3` open release-blocker bugs: `83qiv-hup47`, `48toj-sex23`, `28wet-toy35`; `3` standing/blocked: `60zop-sep21`, `76hik-sih74`, `24qim-bev60`), `4085` done, `174` parked (`4265` total).
- End: `3` items shown in `aw att` (`0` open backlog items, `0` pending plans, `0` release blockers for `2.0.0`), `4095` done, `174` parked (`4272` total).

## 3. Unit Ledger Table
| Timestamp | ID / Set | Type | Initial Status | Relevance Verdict | Actions Taken | Final Status | Auto-Closeout OK? | Commits / Run IDs | Notes |
|---|---|---|---|---|---|---|---|---|---|
| 2026-12-31 | `83qiv-hup47` (`awgitignore`: `15jat-tos96`) | backlog / plan | open | relevant | Graduated, reviewed (`APPROVE WITH REVISIONS APPLIED` / `go-pending-approval`), auto-approved, executed and verified | done / executed | yes | `run-20261231T151720Z-842805`, `run-20261231T154746Z-869697`, `8bd08440b`, `run-20261231T162104Z-902532` | Re-ignored `__pycache__/` and `*.pyc` under `.aw/system/`; the 5 untracked `__pycache__/` dirs vanished cleanly |
| 2026-12-31 | `48toj-sex23` (`revreadme`: `90jok-sir45`) | backlog / plan | open | relevant | Graduated, reviewed (`APPROVE WITH REVISIONS APPLIED` / `go-pending-approval`), auto-approved, executed and verified | done / executed | yes | `run-20261231T151720Z-842805`, `run-20261231T154746Z-869697`, `8bd08440b`, `run-20261231T162104Z-902532` | Added target-neutral `reviews-README.md` template and `ensure_reviews_readmes` installer step |
| 2026-12-31 | `28wet-toy35` (`oqv2scaffold`: `27xiw-poc23`, `86zaq-fez18`, `54suy-gox90`, `79mab-keg49`, `22ses-kos92`) | backlog / Set | open | relevant | Graduated (5 plans, orchestrator `coverage: pass`), reviewed 5/5, auto-approved, executed 4/4 children and retired orchestrator; amended `21bis-mex58` R1.2 | done / executed | yes | `run-20261231T151720Z-842805`, `run-20261231T154746Z-869697`, `8bd08440b`, `run-20261231T162104Z-902532` | Replaced legacy v1 OQ scaffold, enforced `aw.question/v2` and human owners post-cutover, documented `aw oq add`, filtered non-human/non-blocking preflight prompts |

## 4. Worktree, Stranded-Lane, and Missed Auto-Closeout Audit
- `aw lanes list` reports 0 active or stranded lanes before and after the run.
- All 3 backlog items and orchestrator `27xiw-poc23` closed automatically with zero manual closeouts required.
- All 4 external non-lane worktrees (`backlog-triage`, `oc-2680-drain`, `oc-2680-records6`, `question-box-style`) left untouched.

## 5. Defects and Improvement Notes
- During `run-20261231T162104Z-902532`, runner safety discarded 1 write that `90jok-sir45` made to its private per-run `AW_HOME` copy (`config/registry.json` key `projects.r-40df30`); real `AW_HOME` was untouched. Low severity; recorded for awareness.
- `aw att` continues to emit the advisory `TODO: Run /aw-setup-repo` line (no action taken in this drain).

## 6. Push Checkpoints
- 2026-12-31: `87` commits ahead of upstream (`not-authorized` to push; all commits remain local on `main`).

## Final Verification
- `aw check --agent`: `conforms` (`0` errors, `0` warnings, `47` info)
- `aw check meta`: `0 metadata drift findings across 4313 record(s)`
- `aw attention --check`: `valid. 4272 items checked, 0 violations.`
- `aw sanitize --agent --verbose`: `clean` (`13094` checked, `0` findings)
