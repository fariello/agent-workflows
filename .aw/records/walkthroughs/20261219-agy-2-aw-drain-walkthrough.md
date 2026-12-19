# AW Drain Walkthrough (`agy-2`)

## 1. Run Metadata

- **Agent tag:** `agy-2`
- **Repository:** `agent-workflows`
- **Toolkit version:** `1.3.0rc2.dev17184+g532e58add`
- **Start date (UTC):** `2026-12-19`
- **Baseline commit:** `532e58add`
- **Status:** `in-progress`
- **Slice / shard filter:** none (full repository queue drain)
- **Prompt and research-prompt posture:** operational prompts enabled; research prompts triaged only (no research roster configured in `aw research roster list`, so actionable research prompts are recorded as `needs-research-roster-or-confirm`)
- **Last processed unit:** baseline initialized (following prior pass `agy-1` in `24coc-xen29` and four maintainer decisions recorded in `86089923a`, `9b686532d`, `d519093c2`, and `532e58add`)
- **Active peers observed:** none (`aw runs --active` returned 0 active runs; 4 non-lane external worktrees preserved untouched: `backlog-triage`, `oc-2680-drain`, `oc-2680-records6`, `question-box-style`)
- **Unpushed commits at start:** `286` (push not authorized)

## 2. Queue Progress Snapshots

| Timestamp (UTC) | Phase | Specs (app/imp/def) | Backlog (open/grad/blk) | Plans (app/rev/to-rev/draft) | Research (ready/todo) | Stranded/Awaiting Lanes | Skipped (peer/human/att/res) |
|---|---|---|---|---|---|---|---|
| 2026-12-19T20:32Z | Baseline | 1 / 5 / 1 | 2 / 23 / 6 | 21 / 27 / 28 / 0 | 5 / 5 | 6 (5 stranded, 1 awaiting-human) | 0 / 0 / 1 (`41jud-vog96`) / 5 research |

## 3. Unit Ledger Table

| Timestamp | ID / Set | Type | Initial Status | Relevance Verdict | Actions Taken | Final Status | Auto-Closeout OK? | Commits / Run IDs | Notes |
|---|---|---|---|---|---|---|---|---|---|
| 2026-12-19T20:32Z | `agy-2` | drain-init | - | relevant | Initialized per-agent drain walkthrough log and recorded Step 0 baseline snapshot | in-progress | n/a | baseline `532e58add` | Ready to recover stranded lanes and drain queue |

## 4. Worktree, Stranded-Lane, and Missed Auto-Closeout Audit

| ID / Branch | Type | Expected State | Observed State | Resolution | aw Defect / Repro Notes |
|---|---|---|---|---|---|
| `backlog-triage`, `oc-2680-drain`, `oc-2680-records6`, `question-box-style` | non-lane worktrees | Untouched (other-party worktrees) | Present on disk | Left untouched | External/other-party worktrees preserved per shared-checkout policy |

## 5. Defects and Improvement Notes

| Entry | Scope | Observed Behavior | Expected Behavior | Severity | Disposition |
|---|---|---|---|---|---|
| D-01 | `aw check meta` | Pre-existing 2 `meta.review-rounds-drift` errors on `62qez-yen27` (round-2 event has `ref=None`; `aw meta repair 62qez-yen27` proposes no repair) | `aw meta repair` handles or reconciles `ref=None` review events | low | Logged (carried from `agy-1`; immutable history preserved) |

## 6. Push Checkpoints

| Timestamp (UTC) | Unpushed Commits | Range | Pre-Push Check Summary | Result |
|---|---|---|---|---|
| 2026-12-19T20:32Z | 286 | `origin/main..532e58add` | Baseline snapshot | `not-authorized` |
