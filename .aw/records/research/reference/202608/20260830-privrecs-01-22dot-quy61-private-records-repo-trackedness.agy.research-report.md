---
id: 22dot-quy61
status: reference
---
<!-- aw-managed: metadata lives in .aw/records/meta/22dot-quy61.jsonl; use `aw show 22dot-quy61`; agents read .aw/AGENT_QUICKSTART.md -->

> Produced by `aw research run` (`research-20261229T074448Z-537818`, 2026-12-29)
> - Participant: `agy` | Runner: `agy` | Model: `host-default`
> - Web access: `host-managed` (agy provides built-in web search when host network is enabled)
> - Originating prompt: `89sos-kep88` | Elapsed: 365.1s
# Design Analysis: Should a Private Records Repository Change What `aw` Tracks by Default?

- **Date (UTC):** 2026-12-29
- **Runner / Posture:** `agy` / host-managed web search
- **Scope:** Storage trackedness policy, privacy signaling, multi-repository topology, portability, and migration semantics for `agent-workflows` (`aw`) when durable records live in a separate private companion repository.
- **Verification baseline:** Facts labeled **verified in repository** were inspected directly in this repository checkout on 2026-12-29 (referenced by repository-relative path and symbol). Facts labeled **brief baseline** originate from `.aw-research-inputs/brief.md` (drafted 2026-08-30). Where the repository evolved between 2026-08-30 and 2026-12-29, both states are stated explicitly.

---

## Executive Summary

### One-Paragraph Recommendation

Do **not** flip any currently gitignored operational, quarantine, or runtime class to tracked-by-default simply because records move into a separate private repository. Every untracked item in the current inventory survives the move to a private repository on at least one non-privacy ground: machine-boundness across a developer's own devices, genuine ephemerality, multi-writer merge contention, credential risk, or user-driven escape-hatch semantics. Instead, make four small, surgical changes: **(1)** unify companion and target ignore generation into one canonical renderer so `agent_workflows/storage.py::COMPANION_GITIGNORE_PATTERNS` stops dropping the `aw:untracked` escape hatch, credential shapes, and non-portable state paths (and fix `Preset.PUBLIC_TARGET_PRIVATE_COMPANION`, which today contradicts D92 leak containment by marking `state_durable` as `companion-tracked` even though `state/durable/install.json` and `companion_attachment.json` embed absolute paths); **(2)** add an explicit, observable `DestinationPrivacyState` enum modeled on `DurabilityState`, binding user privacy acknowledgement to `(project_id, companion_git_common_dir_hash, normalized_remote_url)` so remote changes automatically invalidate stale trust; **(3)** key ONLY two narrow behaviors on `acknowledged-private` - a relaxed leak-sanitizer profile (downgrading personal handle and sibling-repo rules to info while keeping credentials fail-closed and home-path rewriting active for cross-machine portability) plus an opt-in, default-off `track_sanitized_handoffs` lane that writes sanitized session handoffs into a dedicated tracked bucket rather than un-ignoring `prompts/untracked/`; and **(4)** keep one private companion repository per project for durable records while extending `AW_HOME` registry and read-only federation (`agent_workflows/federation.py`) to answer cross-project queries across companion backends. Leave the six physical classes, the four presets, the seven placements, the enforced untracked floor (`config_local`, `state_runtime`), `backlog/parked/`, and the `aw:untracked` override unchanged.

### Key Repository Evolution Verified Since the Brief Snapshot (2026-08-30 to 2026-12-29)

Inspecting the live repository reveals five shipped changes that directly affect this design and validate several conclusions below:

1. **`records/history.jsonl` is retired** (verified in `agent_workflows/record_history.py` and `agent_workflows/artifact_meta.py`): per-record append-only logs (`records/meta/<id6>.jsonl`, tracked) plus a local SQLite index (`.aw/state/index.db`, untracked) replaced the single global sidecar, eliminating cross-record merge contention without needing a `merge=union` driver.
2. **`RecordsBackend.REPOSITORY_UNTRACKED` is shipped** (verified in `agent_workflows/project_schema.py::RecordsBackend` and executed plan `.aw/records/plans/executed/20260924-untrackrec-01-27sux-zeq27-add-a-repository-untracked-records-backend-git-ignored-in-tr.ipd.md`): the unelaborated backlog proposal from the brief is now a fourth backend (`target-ignored`, anchored `/records/` in `.aw/.gitignore`, honest `unversioned` durability).
3. **`state_durable` was corrected for `PRIVATE_TARGET` but NOT for `PUBLIC_TARGET_PRIVATE_COMPANION`** (verified in `agent_workflows/project_schema.py::PRESET_PLACEMENTS`): `PRIVATE_TARGET` now assigns `state_durable` to `target-ignored` because `install.json` and `installs.jsonl` embed absolute `aw_home` paths, whereas `PUBLIC_TARGET_PRIVATE_COMPANION` still sets `state_durable` to `companion-tracked`.
4. **Companion ignore rules drifted dangerously narrow** (verified in `agent_workflows/storage.py::COMPANION_GITIGNORE_PATTERNS`): companion `.gitignore` writes only four entries (`.aw/config/local.json`, `.aw/state/runtime/`, `records/*/untracked/`, `records/runs/`), omitting the `aw:untracked` block, credential shapes, `.aw/state/durable/`, `.aw/workflow-artifacts/`, `.aw/worktrees/`, `setup-repo-needed.md`, and `/inbox/*`.
5. **Cross-repo federation and artifact pruning now exist** (verified in `agent_workflows/federation.py` and `agent_workflows/workflow_artifacts_prune.py`): `federation.py` provides read-only cross-project queries over git refs (currently restricted to `RecordsBackend.REPOSITORY` via `project_schema.check_federation_backend_supported`), and `workflow_artifacts_prune.py` implements reader-safe retention pruning for `.aw/workflow-artifacts/`.

---

## Detailed Findings

### 1. General Principle and Reason Taxonomy

**General principle: Trackedness is NOT primarily a function of destination privacy.**

Tracking a file in Git asserts three properties simultaneously: (1) the file is safe to retain in the destination's permanent, append-only history; (2) the file is meaningful and non-corrupting across every clone and machine that checks out that history; and (3) the file has enough durable provenance value to justify commit noise, merge coordination, and permanent repository growth. Moving records from a public project repository to a private companion repository dissolves **only** publicity/pollution of a shared public history (Family `a`). It does **not** dissolve cross-machine brokenness (`b`), ephemerality (`c`), multi-writer merge contention (`d`), credential exposure (`e`), user-driven exclusion contracts (`f`), or attention-view signal curation (`g`).

An item becomes a candidate for default tracking in a private companion repository **if and only if every one of its untrackedness reasons belongs to Family `a`** (or every surviving reason is eliminated structurally before tracking).

#### Reason Taxonomy Definitions

- **(a) Publicity / pollution of shared project history:** Content is valid and durable, but publishing it in a public or collaborator-shared project repository exposes personal habits, candid notes, sibling-repo names, or operator identity. **Dissolves in a private repository.**
- **(b) Machine-boundness and cross-machine correctness:** Content embeds absolute local paths, hostnames, UIDs, live process IDs (PIDs), active locks, git worktree links, or machine-local setup state that is false or broken on a second machine owned by the same user. **Survives in a private repository.**
- **(c) Genuine ephemerality and low provenance value:** High-churn scratch, crash dumps, or derived outputs whose durable conclusions live elsewhere and whose retention in Git causes unbounded history growth. **Survives in a private repository.**
- **(d) Merge and contention mechanics:** Single-file append streams or auto-regenerated manifests mutated by every command or concurrent lane, producing dirty-tree noise and merge conflicts across branches or machines. **Survives (and often worsens) in a private repository.**
- **(e) Secrets and credentials:** Private keys, tokens, `.env` files, or raw transcripts with elevated probability of containing copied credentials. **Survives in a private repository** (private repositories suffer roughly 6x higher secret-sprawl rates than public repositories per GitGuardian 2026; see Prior Art).
- **(f) Mechanism-not-content (user-driven escape hatch):** Path/naming conventions whose entire purpose is letting a human override default tracking regardless of repository visibility. **Survives in a private repository.**
- **(g) Signal quality and view noise:** Visibility tiering inside tracked records (for example hiding deferred ideas from default queues) rather than Git tracking status. **Orthogonal to destination privacy.**

#### Full Inventory Classification Table

| Inventory Item | Reason Families | Reasons That Dissolve in Private Repo | Reasons That Survive in Private Repo | Verdict |
|---|---|---|---|---|
| `records/*/untracked/` | (a), (c), (f) | (a) | (c) unpromoted WIP/drafts; (f) explicit quarantine contract ("untracked" means never committed) | Keep untracked always |
| `records/runs/` | (a), (b), (c), (d) | (a) | (b) PIDs, locks, absolute worktree paths; (c) bulky ephemeral driver logs; (d) multi-machine run-state clashes | Keep untracked always |
| `records/history.jsonl` *(retired in live code; superseded by `meta/<id6>.jsonl`)* | (a), (d) | (a) | (d) single-file append contention and dirty tree on every write; multi-machine conflicts | Keep untracked always *(use tracked per-record `meta/<id6>.jsonl` instead)* |
| `setup-repo-needed.md` | (b), (c) | None | (b) per-machine install conformance state; (c) disposable reminder | Keep untracked always |
| `.aw/state/runtime/` *(enforced floor)* | (b), (c), (d) | None | (b) locks, journals, staging, caches; (c) transient; (d) concurrent mutation | Keep untracked always *(code-enforced)* |
| `.aw/state/durable/` *(partially outside enforced floor)* | (a), (b), (d) | (a) | (b) embeds absolute `aw_home`, `companion_dir`, `git_common_dir` (`install.json`, `companion_attachment.json`); (d) append-only `installs.jsonl` | Keep untracked by default *(until split into portable vs local)* |
| `.aw/config/local.json` *(enforced floor)* | (b) | None | (b) per-machine bindings and local path overrides | Keep untracked always *(code-enforced)* |
| `.aw/workflow-artifacts/` | (a), (b), (c) | (a) | (b) pervasive absolute home paths and session IDs (~8,472 findings in audit); (c) low provenance value, unbounded Git bloat | Keep untracked always *(prune via `workflow_artifacts_prune.py`)* |
| `.aw/worktrees/` | (b), (c) | None | (b) transient linked git worktrees; committing stages broken gitlinks (mode `160000`) | Keep untracked always |
| `opencode-recovery/` | (a), (b), (c), (e) | (a) | (b) machine-local paths/session IDs; (c) crash-recovery dumps; (e) raw transcript credential risk | Keep untracked always |
| `comms/untracked/` | (a), (c), (f) | (a) | (c) ephemeral routing/acks; (f) directory IS the privilege level | Keep untracked always *(use tracked `comms/shared/` for durable comms)* |
| `comms/shared/` *(already tracked)* | None (durable) | N/A | N/A | Tracked always *(gains full privacy in companion repo)* |
| `prompts/untracked/` *(notably session-handoff drafts)* | (a), (b), (c), (e), (f) | (a) | (b) raw paths/session IDs; (c) session continuity scratch; (e) high credential risk in raw conversation; (f) quarantine lane | Keep `prompts/untracked/` untracked; add opt-in sanitized promotion lane (`default: off`) |
| `prompts/` *(non-untracked staging tree; already tracked)* | None (durable) | N/A | N/A | Tracked always *(candid prompts become safe in companion repo)* |
| Credential shapes (`*.pem`, `*.key`, `.netrc`, `.pypirc`, `credentials*.json`, `.env*`) | (e) | None | (e) secret material must never enter Git history, public or private | Keep untracked always *(add to companion `.gitignore`)* |
| `aw:untracked` block (`*.untracked.*`, `*.untracked`, `**/*untracked*/`) | (f) | None | (f) user-driven per-file escape hatch; must remain invariant across all repos | Keep untracked always *(add to companion `.gitignore`)* |
| `backlog/parked/` *(non-member; already tracked)* | (g) | None | (g) attention-board signal curation | Stay tracked; no visibility change |
| *(Live-codebase additions in `.aw/.gitignore`)* `.aw/inbox/*` (except `README.md`), `system/layout*.json`, generated `INDEX.json` | (a), (c), (d) | (a) for inbox drops | (c) unvetted drops / regenerated derived files; (d) guaranteed merge conflicts on `INDEX.json` | Keep untracked always |

**Result:** Zero items in the untracked inventory have Family `(a)` as their sole reason. Consequently, zero currently-untracked classes should flip to tracked-by-default purely because the destination repository is private.

---

### 2. Concrete Per-Item Verdicts and Hard-Case Analysis

| Artifact / Class | Ruling in Private Companion Repo | Configurable? | Default | Who Flips It / How |
|---|---|---|---|---|
| Durable records (`plans/`, `specs/`, `backlog/`, `research/`, `reviews/`, `releases/`, `roadmaps/`, `prompts/` non-untracked, `comms/shared/`, `meta/<id6>.jsonl`) | **Track by default** | No (core purpose of `companion-tracked`) | Tracked | N/A |
| `records/*/untracked/` and `comms/untracked/` | **Keep untracked always** | No (directory name encodes privilege) | Untracked | Human promotes individual reviewed files via `git mv` or `aw` verb |
| `prompts/untracked/` (raw session handoffs) | **Keep untracked always**; pair with optional sanitized `prompts/handoffs/` lane | **Yes** (for sanitized handoff export only, NOT raw `prompts/untracked/`) | `track_sanitized_handoffs = false` | Human in companion `project.json` or explicit `aw handoff promote` |
| `records/runs/` | **Keep untracked always** | No (raw live run state); optional future portable run-summary export is separate | Untracked | N/A (fix tests to use fixtures; never un-ignore live runs) |
| `records/history.jsonl` (legacy) | **Keep untracked always** | No (retired in live code) | Untracked | Superseded by tracked per-record `records/meta/<id6>.jsonl` |
| `setup-repo-needed.md` | **Keep untracked always** | No | Untracked | Cleared per-machine by `/aw-setup-repo` or deletion |
| `.aw/state/runtime/` and `.aw/config/local.json` | **Keep untracked always** (enforced floor) | No (validator raises security error) | Untracked | Forbidden by `validate_placement_combination` and `validate_physical_git_policy` |
| `.aw/state/durable/` | **Keep untracked by default** | Future opt-in only AFTER splitting portable receipts from absolute-path files | Untracked | Fix `Preset.PUBLIC_TARGET_PRIVATE_COMPANION` to `home-untracked` or `companion-untracked` until split |
| `.aw/workflow-artifacts/` | **Keep untracked always** | No (unbounded scratch) | Untracked | Reclaim disk via `aw` pruning (`workflow_artifacts_prune.py`); promote individual findings to `records/` |
| `.aw/worktrees/` | **Keep untracked always** | No (gitlink corruption) | Untracked | N/A |
| `opencode-recovery/` | **Keep untracked always** | No | Untracked | N/A |
| Credential shapes (`*.pem`, `.env*`, `.netrc`, etc.) | **Keep untracked always** | No | Untracked | Always in canonical ignore floor + pre-commit secret check |
| `aw:untracked` managed block | **Keep untracked always** | No (must stay consistent across repos) | Untracked | Human names or renames individual files |
| `backlog/parked/` | **Stay tracked; unchanged visibility** | Already `--all` view toggle | Tracked, hidden from default attention | Human passes `--all` or transitions status |

#### Deep Analysis of the Six Hard Cases

1. **The Activity Sidecar (`records/history.jsonl` vs `records/meta/<id6>.jsonl`):**
   - *Why it is hard:* The brief notes mixed reasons: leaking local operational detail (dissolves in private) AND dirtying the tree / causing cross-machine merge conflicts on every `aw` status write (survives and worsens across multiple machines).
   - *Ruling:* Never track a single global append-only `history.jsonl`. Even with `.gitattributes` `merge=union`, Git's union driver does not preserve chronological ordering, silently duplicates replayed lines, and interleaves adjacent hunks unpredictably (see Prior Art). The live repository already discovered and shipped the structurally sound answer (`agent_workflows/record_history.py`, `agent_workflows/artifact_meta.py`): **shard the log per record** (`records/meta/<id6>.jsonl`). Two machines editing two different records never touch the same file; the rare conflict occurs only when two machines mutate the *same* artifact concurrently, where a real merge conflict is desirable rather than silent interleaving. Keep legacy `records/history.jsonl` untracked; track `records/meta/<id6>.jsonl`.

2. **Run Records (`records/runs/`) and Workflow Scratch (`.aw/workflow-artifacts/`):**
   - *Why it is hard:* The brief cites two concrete costs: (a) 15 tests reading run records failed in CI on a fresh clone because `records/runs/` had zero tracked files; and (b) `.aw/workflow-artifacts/` grows unboundedly because gitignoring hides disk growth.
   - *Ruling:* Keep both untracked. Tracking `records/runs/` to fix tests is an inversion of causality: unit and integration tests must own synthetic fixtures under `tests/fixtures/`, never depend on live machine-local runtime logs from the maintainer's workstation (and the repository's own executed/superseded history already points to test isolation rather than un-ignoring runs). Live `records/runs/` contains `driver.lock`, live PIDs (meaningless or colliding with unrelated processes on a second host), and absolute worktree paths. Likewise, `.aw/workflow-artifacts/` produced ~8,472 fail-severity leak findings in the brief's audit and has low long-term provenance value; tracking it in a private companion repository turns temporary scratch into permanent Git object bloat that `git rm` cannot shrink without history rewriting. The right fix for unbounded growth is local retention pruning, which the codebase already implemented in `agent_workflows/workflow_artifacts_prune.py` (keeping newest `N=5` runs and runs younger than `D=30` days with five reader-safety guards).

3. **Session-Handoff Drafts (`records/prompts/untracked/`):**
   - *Why it is hard:* This is the single genuinely compelling cross-machine private-repo use case. A developer finishes work on a desktop, generates a session handoff capturing ephemeral discussion, abandoned approaches, and tacit preferences, and wants to resume on a laptop. Yet raw session transcripts are also the highest-risk artifact for accidental credential paste (API keys, auth headers, `.env` snippets) and machine-local paths/session IDs.
   - *Ruling:* Do **not** un-ignore `prompts/untracked/`. Breaking the invariant that `untracked/` is never committed undermines trust in the quarantine lane and exposes raw unvetted transcripts to `git add -A`. Instead, keep `prompts/untracked/` as the raw capture quarantine, and support an **explicit, sanitizer-gated promotion path** (`aw handoff promote <file>`, or an opt-in config toggle `records.track_sanitized_handoffs = true`, default `false`) that runs `aw sanitize --fix` (home-path redaction + session-id redaction) AND a fail-closed secret scan before copying the scrubbed document into a tracked `records/prompts/handoffs/` (or `records/prompts/pending/`) lane inside the private companion repository.

4. **The Setup Reminder (`setup-repo-needed.md`):**
   - *Why it is hard:* It looks tiny and harmless in a private repo.
   - *Ruling:* Keep untracked always. `setup-repo-needed.md` reflects whether `/aw-setup-repo` has been run on *this checkout / machine* since the last install or update (`agent_workflows/engine.py::_SETUP_MARKER_TEMPLATE`). Tracking it causes immediate cross-machine lies: Machine A runs setup, deletes the file, and pushes; Machine B pulls and suppresses the conformance reminder even though Machine B's local adapters or environment were never checked - or vice versa, Machine B re-creates it on update and re-flags Machine A.

5. **The State Tree (`.aw/state/` - `state_runtime` vs `state_durable`):**
   - *Why it is hard:* `state_runtime` is already prohibited from tracking by the enforced floor, whereas `state_durable` is permitted by `validate_placement_combination` and is currently set to `Placement.COMPANION_TRACKED` in `Preset.PUBLIC_TARGET_PRIVATE_COMPANION` (`agent_workflows/project_schema.py::PRESET_PLACEMENTS`). Meanwhile, the brief notes that keeping execution-start and finalize receipts in gitignored `.aw/state/` limits enforcement to local pre-commit hooks rather than remote CI.
   - *Ruling:* **Keep `.aw/state/` (both `runtime` and `durable`) untracked by default**, and fix `Preset.PUBLIC_TARGET_PRIVATE_COMPANION` to stop claiming `state_durable` is `companion-tracked`. Verified in `agent_workflows/project_schema.py::RootClass` and `agent_workflows/storage.py::write_local_attachment_record`: `state/durable/install.json`, `state/durable/history/installs.jsonl`, and `state/durable/companion_attachment.json` all serialize **absolute local filesystem paths** (`aw_home`, `companion_dir`, `git_common_dir`). Tracking them in a companion repository guarantees cross-machine path corruption and merge conflicts on `installs.jsonl`. For CI-verifiable execution enforcement, do not track `.aw/state/` receipts; put portable attestations in the tracked per-record `records/meta/<id6>.jsonl` event stream (which already carries `review`, `transition`, and `checkpoint` events in `agent_workflows/artifact_meta.py::COVERED_OPS`).

6. **Backlog `parked/` and Human Question Queues (`comms/shared/`):**
   - *Why it is hard:* Both involve visibility versus trackedness.
   - *Ruling:* `backlog/parked/` stays tracked and hidden from default `aw attention` (shown with `--all`). Privacy does not change signal-to-noise economics; flooding the attention board in a private repo is just as destructive as in a public repo. For the brief's measured cost ("agent put a human question queue in untracked comms"), the fix is NOT un-ignoring `comms/untracked/`. In a private companion repo, `comms/shared/` is already tracked and private, AND `artifact_meta.py::OQ_OPS` (`oq_open`, `oq_revise`, `oq_resolve`, `oq_defer`) provides typed, tracked, attention-visible open questions directly in `records/meta/<id6>.jsonl`.

---

### 3. Machine-Boundness as the Real Blocker: Portability Techniques Evaluated

When Publicity (`a`) dissolves, Machine-Boundness (`b`) and Contention (`d`) become the dominant blockers. Below is a concrete engineering evaluation of five portability techniques for `aw`.

| Technique | Concrete Mechanism | Worth Building? | Where It Applies / Cost-Benefit |
|---|---|---|---|
| **1. Path relativization to declared roots** | Rewrite paths inside `<target>` to repo-relative (`src/foo.py`) and paths inside `<companion>` to records-relative (`records/plans/...`). | **YES (High ROI, low cost)** | Already the norm in `aw` citation rules and `agent_workflows/leak_sanitizer.py`. Zero schema expansion; makes records readable and verifiable on every OS and checkout path. |
| **2. Symbolic root tokens (`<HOME>`, `<AW_HOME>`, `<REPO>`)** | Apply deterministic prefix remapping (`agent_schema.redact_home_paths` / `aw sanitize --fix`, modeled on Reproducible Builds `BUILD_PATH_PREFIX_MAP`) when capturing any text destined for a tracked bucket. | **YES (High ROI, already partially built)** | Directly fixes home-path leaks in promoted handoffs, reviews, and durable state snapshots (`install.json` if ever split). Does not fix PIDs or host-local locks, which have no portable meaning. |
| **3. Per-record / per-unit file sharding** | One file per logical unit (e.g., `records/meta/<id6>.jsonl`, one handoff file per session ID/timestamp) instead of one global append-only file. | **YES (Already proven in `artifact_meta.py`)** | Eliminates single-file append contention cleanly without fragile Git merge drivers. Scales across machines with standard Git merges. |
| **4. Per-machine subdirectory sharding (`<dir>/<machine-id>/...`)** | Partition machine-local operational files by host/machine ID inside a tracked Git repo so Machine A and Machine B never collide on writes. | **NO (Over-engineering for `aw`)** | Solves merge conflicts ONLY for data that should not be in Git anyway (run logs, locks, setup markers). It still bloats Git history forever, still embeds host-local PIDs/paths, requires inventing and persisting a stable `machine-id`, and creates N stale subdirectories whenever a developer replaces a laptop. |
| **5. Append-only single file + Git `merge=union`** | Put `*.jsonl merge=union` in `.gitattributes` to auto-merge concurrent appends to one log. | **NO (Actively hazardous)** | Official `gitattributes(5)` warns that `merge=union` leaves added lines in unpredictable order and fails on duplicate/overlapping lines. Completely inferior to per-record sharding (#3). |

**Bottom line on portability:** Make **durable artifacts** portable via techniques #1, #2, and #3 (relativize paths, redact home prefixes with `aw sanitize --fix`, shard per record/artifact). Do **not** invent machine-ID sharding or `merge=union` tricks to force ephemeral operational state (`records/runs/`, `state_runtime`, `setup-repo-needed.md`, `.aw/workflow-artifacts/`) into Git.

---

### 4. One Private Repository or One Per Project?

**Verdict: Hybrid topology - ONE private companion repository PER PROJECT for durable records, paired with the per-human `AW_HOME` store (registry + local runtime state) and read-only cross-project aggregation (`federation` / `aw attention --all-projects`).**

```mermaid
erDiagram
    AW_HOME_REGISTRY ||--o{ PROJECT_ENTRY : registers
    PROJECT_ENTRY ||--|| TARGET_REPO : "binds local checkout"
    PROJECT_ENTRY ||--o| COMPANION_REPO : "1:1 durable records (private)"
    AW_HOME_STORE ||--o{ PROJECT_RUNTIME : "untracked local state, runs, caches"
    CROSS_REPO_QUERY ||--|| AW_HOME_REGISTRY : enumerates
    CROSS_REPO_QUERY ||--o{ COMPANION_REPO : "reads (read-only)"
    CROSS_REPO_QUERY ||--o{ TARGET_REPO : "reads (read-only)"
```

#### Why One Companion Repository Per Project Beats One Global Mono-Records Repository

1. **Blast radius and lifecycle independence:** A maintainer with ~20 projects frequently archives one project, transfers one to an employer or client, invites one collaborator to one project, or open-sources one project. In a 1:1 companion repo, granting access or archiving is a single repository operation with zero spillover. In a 20-project mono-records repo, sharing or extracting Project X exposes the other 19 projects unless you run destructive history surgery (`git filter-repo --path projects/X/`), and a single accidental public visibility flip exposes *all 20 projects at once*.
2. **Merge and lock contention across 20 active repositories:** `aw` executes concurrent autonomous lanes (`aw exec-set`, `aw drain`, multiple worktrees). In a global mono-records repo, simultaneous writes in Project A and Project B contend on the **same `.git/index.lock` and `HEAD`**, and pulling/pushing between Laptop and Desktop forces unrelated commits across 20 projects to serialize and rebase against one branch. Per-project companion repos isolate lock and push boundaries cleanly.
3. **Cross-project queries are a read-side problem, not a storage-colocation problem:** The human's real questions ("what needs attention across all 20 of my repos?", "every blocking open question waiting on me") do NOT require all 20 projects to share one `.git` directory. `AW_HOME/config/registry.json` (`agent_workflows/project_registry.py::list_registered_projects`) already indexes every registered project on the machine, and `agent_workflows/federation.py` already implements read-only cross-project artifact reading. Extending `aw attention --all-projects` (and relaxing `check_federation_backend_supported` to allow local read-only inspection of `companion` and `home` backends) solves cross-project queries with zero write contention and zero blast-radius inflation.
4. **Schema and existing code fit (KISS):** `agent_workflows/storage.py::COMPANION_IDENTITY_RELPATH` (`.aw/companion_identity.json`) and `validate_companion_preflight` already enforce a 1:1 `project_id` binding (`IdentityConflictError`). Supporting a single mono-records repo would require adding a `<project-id>/` dimension to every record path, rewriting `companion_identity.json` into a multi-project manifest, adding per-repo commit locking across unrelated workspaces, and duplicating registry metadata.
5. **The exact seam between per-project and per-human:**
   - **Per-project companion repo (private, Git-tracked, cross-machine synced):** Durable project-scoped records (`plans/`, `specs/`, `backlog/`, `research/`, `reviews/`, `releases/`, `prompts/` non-untracked, `comms/shared/`, `meta/<id6>.jsonl`), portable `.aw/companion_identity.json`, companion `.gitignore`, and companion `local-leaks-allowlist.toml`.
   - **Per-human `AW_HOME` (untracked, machine-local):** `config/registry.json`, XDG user config, `config_local`, `state_runtime`, `state_durable` (until split), `records/runs/`, `.aw/workflow-artifacts/`, `.aw/worktrees/`, `opencode-recovery/`, and derived SQLite query caches (`.aw/state/index.db`).

*(Note on repo count friction: maintaining 20 private companion repos adds one-time creation overhead of ~20 small private remotes, which `aw storage status --all` and a thin setup helper keep manageable. That one-time setup cost is far smaller than permanent cross-project blast radius and lock contention.)*

---

### 5. Privacy-Signal Design (Honesty-First Architecture)

Modeled directly on `agent_workflows/project_schema.py::DurabilityState` and `agent_workflows/storage.py::get_storage_status`: **separate observable local facts from user assertions, never promise that a remote is private, and auto-invalidate the assertion whenever the underlying remote changes.**

#### Observable Facts vs User Assertion

| Signal | Observable by `aw`? | How Checked (Pure, Side-Effect-Free) | Must NEVER Be Inferred From It |
|---|---|---|---|
| Distinct Git repository | **Yes** | Compare canonical `git rev-parse --git-common-dir` of records root vs target repo (`!=`) | Does not imply the distinct repo is private |
| Outside target working tree | **Yes** | `storage.validate_storage_boundaries` (`relative_to` raises `ValueError`) | Does not imply remote privacy |
| Has configured remote | **Yes** | `project_registry.get_git_origin_url(git_root)` (plus check all remotes via `git remote -v`) | A remote URL (even SSH `git@...` or corporate domain) NEVER proves private ACLs |
| Remote distinct from target remote | **Yes** | Compare normalized remote URLs of companion vs target (`!=` for all remotes) | Distinct URL still does not prove private ACLs; equal URL proves **misconfiguration** |
| Companion `.gitignore` floor intact | **Yes** | Check mandatory floor patterns present in `<companion>/.gitignore` | `.gitignore` is advisory (`git add -f` bypasses it) |
| Remote ACL / visibility ("is GitHub repo private?") | **No (unverifiable by Git)** | Never query remote hosting APIs silently; record `"unverifiable-by-git"` | Even an API check is point-in-time and stale seconds later if flipped in web UI |
| User privacy acknowledgement | **Yes (local assertion)** | Machine-local `<state_root>/privacy_ack.json` bound to `(project_id, companion_git_common_dir_hash, normalized_remotes_fingerprint, acknowledged_at)` | Not a proof of privacy; strictly records the user's explicit policy assertion for this exact remote set |

#### Closed Enum: `DestinationPrivacyState`

```mermaid
stateDiagram-v2
    [*] --> target_shared : "records_backend == repository"
    [*] --> local_only : "home / repository-untracked / companion with no remote"
    local_only --> unacknowledged_external_remote : "git remote added to companion"
    unacknowledged_external_remote --> acknowledged_private : "aw storage acknowledge-privacy (distinct repo & remote + floor intact)"
    acknowledged_private --> unacknowledged_external_remote : "remote URL changed or added (fingerprint mismatch) OR user revokes"
    acknowledged_private --> misconfigured : "remote matches target OR floor broken OR nested in target"
    unacknowledged_external_remote --> misconfigured : "remote matches target OR floor broken OR nested in target"
    misconfigured --> local_only : "misconfiguration fixed, no remote"
    misconfigured --> unacknowledged_external_remote : "misconfiguration fixed, remote present"
```

1. `target-shared`: `records_backend == repository`. Records share the target repository's visibility and history.
2. `local-only`: `home`, `repository-untracked`, or `companion` with **zero** configured Git remotes. Never pushed unless a remote is later added.
3. `unacknowledged-external-remote`: External Git-backed records repo (`companion` or Git-initialized `home`) has one or more configured remotes, distinct from target, with ignore floor intact, but **no valid user privacy acknowledgement** matching the current remote fingerprint. Treated conservatively (full `public-safe` sanitizer rules apply).
4. `acknowledged-private`: Distinct Git repo, outside target, all remotes distinct from target, mandatory ignore floor intact, AND a valid local `privacy_ack.json` whose `(project_id, companion_git_common_dir_hash, normalized_remotes_fingerprint)` matches current observed state. Unlocks ONLY the companion privacy-profile sanitizer rules and optional `track_sanitized_handoffs`.
5. `misconfigured`: Any invariant broken - companion remote matches target remote, companion nested inside target, or mandatory ignore floor missing. Fails closed: refuses privacy-relaxed behavior and surfaces a blocking warning in `aw doctor` and `aw storage status`.
6. `unknown`: Records path unreachable or Git probe failed. Fails closed to conservative (`public-safe`) defaults.

#### Keeping Failure Small and Recoverable When the User Is Wrong

If a developer runs `aw storage acknowledge-privacy` on a companion repo whose remote is actually public (or later flipped public):
- **Blast radius stays bounded** because **credentials, `aw:untracked`, `prompts/untracked/`, `records/runs/`, `.aw/workflow-artifacts/`, `.aw/state/`, and `config/local.json` were NEVER un-ignored**!
- **Home paths and session IDs were still caught/rewritten** by the sanitizer's portability rules.
- **Only** candid durable records (`plans/`, `specs/`, `backlog/`, `prompts/`, `comms/shared/`) and personal handle / sibling-repo mentions were tracked - which is the exact scope the user explicitly chose when placing records in a tracked companion repo.
- **Remote-change self-invalidation:** Binding `privacy_ack.json` to `normalized_remotes_fingerprint` ensures that adding a mirror remote or changing `origin` immediately revokes `acknowledged-private` without relying on human memory.

---

### 6. The Policy Mechanism

#### Evaluation of Candidate Mechanisms

| Option | Verdict | Rationale Against Project Principles |
|---|---|---|
| **A. New `Preset`** | **Reject** | `Preset.PUBLIC_TARGET_PRIVATE_COMPANION` already exists alongside `PRIVATE_TARGET`, `COMPLETELY_CLEAN_TARGET`, and `LOCAL_ONLY` (`agent_workflows/project_schema.py::Preset`). Adding a fifth preset multiplies matrix combinations without fixing the drifted companion ignore template. |
| **B. New `Placement` value** | **Reject** | The 7 `Placement` values already capture containment and Git ownership. Privacy is an observable state of the destination repo/remote, not a new filesystem containment class. |
| **C. Per-class trackedness matrix keyed by privacy** | **Reject** | Violates KISS and breaks reality: `config_local` and `state_runtime` have an unconditional floor, and sub-lanes *inside* `records` (`records/plans/` vs `records/*/untracked/` vs `records/runs/`) have opposite trackedness rules. |
| **D. Declarative trackedness tier in `agent_workflows/layout.py`** | **Adopt (Partial)** | Single Source of Truth: `layout.py` already owns logical roots, root classes, state classes, and traversal exclusions. Declaring each lane's durability/trackedness invariant there (`durable-tracked`, `quarantine-untracked`, `ephemeral-untracked`, `derived-untracked`, `enforced-untracked`) gives every renderer and checker one canonical source. |
| **E. Single-source parameterized gitignore renderer** | **Adopt (Primary)** | Replaces the drifted `COMPANION_GITIGNORE_PATTERNS` 4-line list with ONE renderer `render_aw_gitignore(surface, backend)` shared by `.aw/.gitignore` (target) and `<companion>/.gitignore` (companion). Eliminates the silent divergence where companion repos currently lack `aw:untracked` and credential ignores. |
| **F. Nothing new (existing presets + escape hatch only)** | **Reject (Close runner-up)** | Leaves three live defects unfixed: (1) `COMPANION_GITIGNORE_PATTERNS` missing `aw:untracked`, credentials, and `/state/durable/`; (2) `PUBLIC_TARGET_PRIVATE_COMPANION` contradicting D92 by setting `state_durable` to `companion-tracked`; and (3) no honest privacy acknowledgement / sanitizer profile for private companion repos. |

#### Exact Ignore Rules: Unconditional Floor vs Conditional Behavior

**Unconditional ignore floor (emitted for BOTH target `.aw/.gitignore` AND `<companion>/.gitignore` from one canonical list in `agent_workflows/engine.py` / `layout.py`):**
- Enforced floor: `.aw/config/local.json`, `.aw/state/runtime/`
- Non-portable state (until split): `.aw/state/` (covering `durable/` and `runtime/`)
- Quarantine & ephemeral lanes: `records/*/untracked/`, `records/runs/`, `records/history.jsonl` (legacy), `setup-repo-needed.md`, `/workflow-artifacts/`, `/worktrees/`, `opencode-recovery/`, `/inbox/*` with `!/inbox/README.md`
- Generated deterministic outputs: `system/layout.json`, `system/layout.schema.json`, generated `INDEX.json` manifests
- Credential shapes: `*.pem`, `*.key`, `*.p12`, `*.pfx`, `*.jks`, `*.keystore`, `.env`, `.env.*`, `.netrc`, `.npmrc`, `.pypirc`, `service-account*.json`, `credentials*.json`
- User-driven escape hatch (`aw:untracked` managed block): `*.untracked.*`, `*.untracked`, `**/*untracked*/`

**Backend-conditional ignore rule (already shipped in IPD `27sux-zeq27`):**
- Only when `records_backend == repository-untracked`: append anchored `/records/` to target `.aw/.gitignore`.

**Privacy-conditional behaviors (ONLY when `DestinationPrivacyState == acknowledged-private`; zero changes to `.gitignore` floor):**
1. **Sanitizer profile:** When `privacy_profile == "private-companion"` is configured AND `DestinationPrivacyState == acknowledged-private`, `agent_workflows/leak_sanitizer.py` evaluates:
   - Secrets / credential patterns: **FAIL (always fail-closed)**
   - Structural portability (`home-path`, `users-path`, `windows-home`, `vc-home`, `session-id`): **WARN + auto-fixable via `--fix`** (or configurable `fail` for strict multi-machine portability)
   - Identity & sibling repos (`handle`, `private-repo`, `other-account`, environment-derived `warn` tokens): **INFO / OFF** inside the companion repo only.
   - If `DestinationPrivacyState` drops to `unacknowledged-external-remote`, `target-shared`, `misconfigured`, or `unknown`, the sanitizer **automatically fails closed back to full `public-safe` mode**.
2. **Optional sanitized handoffs (opt-in, default `false`):** When `records.track_sanitized_handoffs == true` AND `DestinationPrivacyState == acknowledged-private`, `aw handoff` offers (or performs on explicit `--promote`) a sanitized copy into tracked `records/prompts/handoffs/` after running `--fix` + secret scan. `records/prompts/untracked/` remains ignored always.

#### Worked Configuration Example

Target repository `.aw/config/project.json` (tracked in target repo; portable, zero local paths):
```json
{
  "schema_version": 2,
  "delivery_mode": "tracked",
  "preset": "public-target-private-companion",
  "records_backend": "companion"
}
```

Target repository `.aw/config/local.json` (gitignored, enforced floor):
```json
{
  "schema_version": 2,
  "companion_dir": "<companion>"
}
```

Companion repository `.aw/config/companion-policy.json` (or companion `.aw/config/project.json`, tracked in companion repo):
```json
{
  "schema_version": 2,
  "sanitizer_profile": "private-companion",
  "records": {
    "track_sanitized_handoffs": false
  }
}
```

Machine-local privacy acknowledgement `<state_root>/privacy_ack.json` (gitignored under `state/`):
```json
{
  "schema_version": 1,
  "project_id": "myproj-a1b2c3",
  "companion_git_common_dir_hash": "<sha256>",
  "normalized_remotes_fingerprint": "<sha256-of-sorted-normalized-remotes>",
  "acknowledged": true,
  "acknowledged_at": "2026-12-29T00:00:00Z",
  "note": "User asserts configured companion remote(s) are private; aw cannot verify remote ACLs."
}
```

#### Relationship Between `repository-untracked` and Private `companion`

These two backends are **complementary, not competing**. They occupy distinct cells in the `(Location) x (Durability/Tracking)` design space:

| Backend | Placement | In-Target Tree? | Git-Tracked? | Survives Fresh Clone? | Primary Use Case |
|---|---|---|---|---|---|
| `repository` | `target-tracked` | Yes | Yes (target) | Yes | Team-shared or private target repo |
| `repository-untracked` *(shipped)* | `target-ignored` | Yes | No | **No** | Local editor visibility, zero target commits, disposable scratch/personal solo work on one machine |
| `home` | `home-untracked` | No (`clean-delta` OK) | Local optional | Only if user backs up `AW_HOME` | Zero target footprint, local-only personal work |
| `companion` | `companion-tracked` | No (`clean-delta` OK) | Yes (companion) | **Yes** (with acknowledged remote) | Zero public target pollution + durable Git history + multi-machine sync |

#### Behavior on Backend Changes (Both Directions)

```mermaid
flowchart TD
    Start["Backend Switch Request via placement_switch"] --> Dir{"Direction?"}
    Dir -->|"repository -> companion"| R2C["Preflight: distinct repo, distinct remote, ignore floor"]
    R2C --> CopyR2C["Move durable tracked records to companion; leave untracked/runs/state behind"]
    CopyR2C --> StageR2C["Stage git rm in target + git add in companion (two non-atomic commits)"]
    StageR2C --> HistWarn["Emit HONEST NOTICE: target history still holds old commits; ignore/rm does not scrub history"]

    Dir -->|"companion -> repository (DANGEROUS)"| C2R["Mandatory Gate: run aw sanitize --check in FULL public-safe mode + secret scan"]
    C2R --> Clean{"Zero fail findings & zero secrets?"}
    Clean -->|"No"| Block["FAIL CLOSED (exit 1): list exact findings, require --fix / manual scrub; refuse migration"]
    Clean -->|"Yes"| Export["Export CURRENT working-tree snapshot ONLY (never merge companion git history)"]
    Export --> Revoke["Revoke privacy_ack.json; switch sanitizer profile to public-safe"]
```

---

### 7. Migration Plan and the One-Way Door

#### Scenario A: Developer Running Current Defaults (`repository`) Attaches a Private Companion Repo

1. **Preflight (read-only, zero writes):**
   - Run `aw storage attach --companion-dir <companion>` / `placement_switch` preflight.
   - Verify: `<companion>` is outside `<target>`, `<companion>` is its own Git toplevel (or initialized cleanly via explicit `aw storage init`), `<companion>` has no conflicting `project_id`, and if `<companion>` has remotes, none match `<target>`'s remotes.
2. **Materialize companion ignore floor FIRST (before copying any file):**
   - Render the unified `<companion>/.gitignore` containing the complete unconditional floor (enforced untracked classes, `/state/`, credentials, `aw:untracked`, `records/*/untracked/`, `records/runs/`, `workflow-artifacts/`, `worktrees/`, `opencode-recovery/`, `/inbox/*`).
   - Write `.aw/companion_identity.json` (portable, zero absolute paths).
3. **Classify and move durable records ONLY:**
   - **Imported and tracked in companion:** `records/plans/`, `records/specs/`, `records/backlog/`, `records/research/`, `records/reviews/`, `records/releases/`, `records/roadmaps/`, `records/prompts/` (excluding `untracked/`), `records/comms/shared/`, and `records/meta/*.jsonl`.
   - **Deliberately left behind (NEVER imported into companion Git):** `records/*/untracked/` (copied only if user explicitly opts to move local scratch as *untracked* files, never staged), `records/runs/`, `records/history.jsonl`, `.aw/workflow-artifacts/`, `.aw/worktrees/`, `.aw/state/`, `.aw/config/local.json`, `setup-repo-needed.md`, `opencode-recovery/`, credentials.
4. **Pre-commit scan on companion import:**
   - Run `aw sanitize --check --profile private-companion` + secret scan on the staged companion import. Block on any credential finding; offer `--fix` for structural absolute home paths so the companion starts portable from commit 1.
5. **Two explicit, non-atomic commits (clearly reported to the user):**
   - Commit 1 (companion): commit imported durable records + `.gitignore` + `companion_identity.json`.
   - Commit 2 (target): remove `.aw/records/` from target HEAD (`git rm -r`), update `.aw/config/project.json` (`records_backend: "companion"`), and write local binding in `.aw/config/local.json`.
6. **Optional explicit privacy acknowledgement:**
   - If the user configures a private remote on `<companion>`, they explicitly run `aw storage acknowledge-privacy` (separate from `acknowledge-remote` durability or offered as an explicit second prompt in the wizard).
7. **Honest offer for an ALREADY-PUBLIC target repository:**
   - State plainly: `git rm -r .aw/records/` and `.gitignore` rules **only stop future commits**; they do **not** untrack already-committed blobs in other checkouts and do **not** remove historical records from Git history, forks, pull requests, or third-party caches.
   - Do **not** auto-rewrite history. Emit a clear manual playbook: (a) assume anything previously pushed to a public remote is already exposed; (b) rotate any credentials immediately; (c) if history scrubbing is still desired, run `git filter-repo --invert-paths --path .aw/records/` in a fresh mirror clone, coordinate force-push, and ask the hosting provider to expire cached commits/PR refs.

#### Scenario B: Reverse Move (`companion` -> `repository`) - The High-Risk One-Way Door

1. **Mandatory fail-closed gate (not an advisory warning):**
   - Execute `aw sanitize --check` in **full `public-safe` mode** (ignoring `private-companion` allowlist relaxations) plus full secret scanning over every record slated for export.
   - If any `fail` finding or secret exists, **abort with exit code 1**, listing exact paths and rule IDs. Do not provide a `--force` bypass for confirmed credentials; require scrubbing first.
2. **Snapshot-only export (NEVER import companion Git history):**
   - Copy only the current, verified, sanitized files into `<target>/.aw/records/`. Never run `git merge --allow-unrelated-histories` or `git subtree add`, because historical companion commits may contain old candid drafts, private sibling-repo references, or unredacted paths deleted in later commits.
3. **Revoke privacy acknowledgement and update config:**
   - Delete `<state_root>/privacy_ack.json`, set `records_backend: "repository"`, and restore full target `.aw/.gitignore` + `public-safe` sanitizer gate.

#### Irreversible Steps (Explicitly Flagged)

- **IRREVERSIBLE:** Pushing any commit to a public remote (or changing a private remote's visibility to public). Treat exposed content as permanently cached even after history rewrite.
- **IRREVERSIBLE:** Rewriting Git history (`git filter-repo` + force-push) invalidates commit hashes, breaks collaborator clones/forks, and cannot retract third-party copies.
- **IRREVERSIBLE (without history rewrite):** Committing a raw secret or raw session transcript to a Git repository (even a private one).
- **REVERSIBLE:** Keeping a lane untracked by default; adding a new tracked promotion later; detaching/reattaching a companion directory without deleting data.

---

## Trade-offs & Risks

### 8. Failure Modes, Guards, and Explicit NOT BUILDING List

#### Failure Modes and Specific Guards

| # | Failure Mode | Concrete Guard |
|---|---|---|
| 1 | **Developer asserts private (`acknowledged-private`) and is wrong (remote is actually public)** | Mandatory ignore floor still excludes credentials, `aw:untracked`, `prompts/untracked/`, `runs/`, `workflow-artifacts/`, and `state/`; portability sanitizer still flags/rewrites home paths and session IDs; status output always states `remote_visibility: unverifiable-by-git (user-asserted)`. |
| 2 | **Private companion repo is later flipped to public (or remote URL swapped)** | `privacy_ack.json` binds to `normalized_remotes_fingerprint`, so any URL/remote change auto-revokes `acknowledged-private`. Because credentials and raw transcripts were never tracked and home paths were normalized, flipping visibility leaks only durable project records (and a pre-publish `aw sanitize --check --profile public-safe --history` command audits history before any intentional publication). |
| 3 | **Two machines append to one file concurrently** | Retired global `history.jsonl` stays untracked; durable metadata uses per-record `records/meta/<id6>.jsonl`; `installs.jsonl` stays untracked under `/state/`; never rely on `merge=union`. |
| 4 | **Tracked record embeds a path existing on one machine only** | `aw sanitize --fix` (prefix-map home/root redaction) remains active in companion mode; `state_durable` (`install.json`, `companion_attachment.json`) is kept untracked until absolute paths are removed; `companion_identity.json` stores `git_common_dir_hash`, never raw paths. |
| 5 | **Tracked run record pins a live PID that collides on another machine** | `records/runs/` and `state_runtime` locks stay strictly untracked in all presets and backends; PIDs never enter Git. |
| 6 | **Private companion repo becomes an unbounded dumping ground nobody prunes** | Ephemeral high-churn trees (`records/runs/`, `.aw/workflow-artifacts/`, `opencode-recovery/`) stay untracked and locally prunable (`workflow_artifacts_prune.py`); companion repo tracks only deliberate durable records. |
| 7 | **Policy differs from what an agent believes, and the agent stages the wrong thing** | Unified single-source `.gitignore` renderer keeps identical ignore rules across target and companion; `aw commit` resolves git ownership via `record_producers.get_git_owner` + `validate_physical_git_policy` (extended to inspect the companion index too, not just target!); `aw:untracked` works identically everywhere. |
| 8 | **"Is it private" acknowledgement becomes a rubber-stamp oracle people blindly click** | `privacy_ack.json` is opt-in and **unnecessary for normal companion usage** (durable records ALREADY track in `companion` without it!). Because the acknowledgement unlocks only narrow conveniences (relaxed handle/sibling-repo sanitizer rules and optional sanitized handoffs), users have no incentive to click through it unless they actually want that relaxation; and changing remotes invalidates it automatically. |
| 9 | **Companion repo accidentally shares target's remote or nests inside target** | `validate_companion_preflight` enforces non-nesting (`StorageSecurityError`) and new remote-inequality check transitions `DestinationPrivacyState` to `misconfigured` (fail-closed). |
| 10 | **Cross-repository commit split-brain (target committed, companion uncommitted or vice versa)** | Explicitly non-atomic per storage spec; `aw storage status` and `aw attention` surface dirty companion working trees and unpushed companion commits alongside target status. |

#### Explicit NOT BUILDING List (Anti-Goals)

- **NOT building a new `Preset` or new `Placement` enum value:** Existing 4 presets and 7 placements already suffice once `PUBLIC_TARGET_PRIVATE_COMPANION`'s `state_durable` drift is corrected.
- **NOT building a per-class privacy-keyed trackedness matrix:** Over-engineered; violates KISS and blurs the unconditional safety floor.
- **NOT building a multi-project global mono-records companion repository:** Avoids `.git/index.lock` cross-project contention, history-extraction surgery, and 20x blast-radius amplification.
- **NOT building silent GitHub/GitLab/Bitbucket API visibility probes:** Adds network coupling, auth token handling, and false-security point-in-time promises; raw Git + explicit remote-fingerprinted acknowledgement is honest and offline-first.
- **NOT building in-repo encryption (`git-crypt`/SOPS/age) for public repos or raw transcripts:** Exposes filenames/commit cadence, adds key-management failure modes, and was already explicitly rejected in the storage design.
- **NOT building per-machine subdirectory sharding (`<dir>/<machine-id>/`) or `.gitattributes` `merge=union` drivers:** Solves contention for files that do not belong in Git.
- **NOT building automatic Git history rewriting (`git filter-repo` / force-push):** Destructive and irreversible; always a human-executed playbook.

---

### 9. Prior Art With Citations and Transferability Verdicts

*(All external URLs verified via web search; accessed 2026-12-29.)*

| Domain & System | What It Does & What It Proves Works | What Does NOT Transfer to `aw` (Single-Maintainer, Agent-Authored, File-Based, No Server/Daemon) | Sources |
|---|---|---|---|
| **1. Dotfile managers: `chezmoi` & `yadm`** | Separate canonical personal config repo from `$HOME`. `chezmoi` uses Go templates + untracked local `chezmoi.toml` variables + external password-manager lookups; `yadm` uses bare Git repo + OS/host alternate suffixes (`##os.Darwin`) and GPG archives (`yadm encrypt`). Proves that multi-machine personal sync requires separating **portable templates** from **untracked machine-local config** and keeping secrets out of plaintext Git. | `chezmoi` template-render/apply indirection adds friction for autonomous coding agents reading/editing markdown records in place; `yadm` bare-repo `$HOME` working trees confuse Git-aware tools and require GPG key management (`aw` deliberately avoids encryption-in-Git). | https://www.chezmoi.io/ (accessed 2026-12-29); https://yadm.io/ (accessed 2026-12-29) |
| **2. Per-repo local vs tracked Git ignores (`.gitignore`, `.git/info/exclude`, `core.excludesFile`)** | `gitignore(5)` defines strict precedence: tracked `.gitignore` (project-wide shared) > local `.git/info/exclude` (single clone, never shared) > `core.excludesFile` (user global). Proves that ignore scope should mirror sharing scope, and that `.gitignore` is advisory and never untracks already-committed paths. | `.git/info/exclude` is NOT synced across a developer's own machines and is invisible to fresh clones, so putting safety-critical companion ignore rules in `.git/info/exclude` fails on Machine B. Safety floors must live in tracked `<companion>/.gitignore`. | https://git-scm.com/docs/gitignore (accessed 2026-12-29) |
| **3. Sidecar Git storage (`git-bug`, `git-appraise`, `git notes`, orphan branches)** | Store issues, reviews, and annotations inside Git without polluting the main code tree: `git-bug` uses operation-based CRDTs in custom refs; `git-appraise` uses `refs/notes/*`; orphan branches keep a disconnected history inside the same `.git` database. Proves metadata can live in Git with zero code-tree diff noise. | Custom refs (`refs/notes/*`, CRDT objects) are invisible to ordinary file editors, `rg`, and LLM coding agents without a CLI translation layer; orphan branches live in the **same repository and push ACL** as the public code, failing the private-vs-public isolation requirement completely. | https://github.com/git-bug/git-bug (accessed 2026-12-29); https://github.com/google/git-appraise (accessed 2026-12-29) |
| **4. Editor & IDE local-vs-shared state (JetBrains `.idea/` vs VS Code `.vscode/`)** | JetBrains splits `.idea/`: structural project rules (`modules.xml`, `codeStyles/`) are tracked while high-churn personal UI state (`workspace.xml`, `tasks.xml`, `shelf/`) is always gitignored even for solo developers because it causes constant merge conflicts and embeds local paths. VS Code splits project `.vscode/settings.json` (tracked) from global User Settings and path-bound `*.code-workspace` (ignored). Proves **churn + local paths alone justify untracking independent of repository privacy**. | IDEs have an interactive UI that auto-regenerates local workspace state cleanly on open; `aw` agents operate via CLI and shell git commands, so an accidental `git add` in an un-ignored companion repo has no IDE guardrail unless `.gitignore` and `aw commit` enforce it. | https://intellij-support.jetbrains.com/ (accessed 2026-12-29); https://code.visualstudio.com/docs/editor/workspaces (accessed 2026-12-29) |
| **5. Reproducible Builds path remapping (`-ffile-prefix-map`, `BUILD_PATH_PREFIX_MAP`)** | Strips or remaps absolute build-time paths (`OLD=NEW`) into deterministic relative or symbolic prefixes inside compiled artifacts and debug info. Proves that **prefix-remapping at write/emit time** is a low-cost, deterministic way to make artifacts portable across machines without leaking operator directory trees. | Applies only to deterministic textual/structured path references (home dirs, checkout roots). Cannot make inherently ephemeral machine state (live PIDs, file locks, transient worktrees) portable. | https://reproducible-builds.org/specs/build-path-prefix-map/ (accessed 2026-12-29) |
| **6. XDG Base Directory Specification** | Separates user files into four explicit classes with distinct sync/backup semantics: `XDG_CONFIG_HOME` (portable config), `XDG_DATA_HOME` (durable data), `XDG_STATE_HOME` (machine-local persistent history/logs/session state), `XDG_CACHE_HOME` (disposable cache), plus `XDG_RUNTIME_DIR` (volatile locks/sockets). Proves why `state` (`records/runs/`, `workflow-artifacts/`, `install.json`) must be separated from portable `data` (`records/plans/`, `specs/`) even for a single user. | XDG assumes OS-level per-user storage without cross-machine Git synchronization; `aw` must additionally split *project-scoped durable records* (companion Git) from *machine-local state* (`AW_HOME` / `.aw/state/`). | https://specifications.freedesktop.org/basedir-spec/latest/ (accessed 2026-12-29) |
| **7. Log & cache retention policies (`npm`, `Cargo`, `Gradle`, `systemd-journald`)** | `npm` has no auto-GC and grows unboundedly; `Cargo` (Rust 1.88+) sweeps unused caches after 1-3 months via an internal SQLite access tracker; `Gradle` sweeps unused entries after 30 days; `systemd-journald` enforces hard `SystemMaxUse=` / `MaxRetentionSec=` caps via daemon rotation. Proves **untracked operational logs require explicit bounded retention/pruning**, not version control. | `systemd-journald` requires a background daemon; `aw` has no daemon or scheduler, so pruning must be an explicit or opportunistically triggered read-safe CLI sweep (exactly what `agent_workflows/workflow_artifacts_prune.py` already implements). | https://doc.rust-lang.org/cargo/reference/cache.html (accessed 2026-12-29); https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html (accessed 2026-12-29) |
| **8. Append-only files & Git merge strategies (`merge=union` vs fragment files)** | `gitattributes(5)` documents `merge=union` as a naive 3-way line merger that leaves lines in unpredictable order and silently keeps duplicates; Python's Towncrier pattern and per-entity logs avoid single-file contention by writing one file per item/change. Proves **per-record file sharding beats `merge=union`** for multi-writer JSONL in Git. | Custom Git merge drivers require every clone to configure `.git/config` manually (not propagated by `.gitattributes` alone for security reasons), which breaks zero-config cloning on a second machine. Per-record files (`meta/<id6>.jsonl`) need zero Git driver setup. | https://git-scm.com/docs/gitattributes (accessed 2026-12-29) |
| **9. Secrets-in-Git (`git-crypt`, SOPS, BlackBox) & GitGuardian State of Secrets Sprawl (2026)** | GitGuardian's 2026 report (2025 data) measured 28.65M new public secrets, found **private/internal repositories are ~6x more likely than public repos to contain hardcoded secrets** (~35% of private repos contain plaintext secrets), and developers using AI coding agents leaked at ~2x baseline. `git-crypt`/SOPS/BlackBox all still leak filenames or schema metadata in plaintext and cannot revoke historical blobs without secret rotation + history rewrite. Proves **"private repo" is a false security boundary for credentials and raw AI transcripts**. | Cloud KMS-backed SOPS assumes centralized IAM/KMS infrastructure and CI pipelines; `aw` is local-first with no server or KMS. Keeping credentials and raw session transcripts untracked + fail-closed secret scanning is the only robust local-first defense. | https://www.gitguardian.com/state-of-secrets-sprawl (accessed 2026-12-29); https://github.com/getsops/sops (accessed 2026-12-29); https://github.com/AGWA/git-crypt (accessed 2026-12-29) |
| **10. GitOps separate config repo vs monorepo (Argo CD & Flux)** | Industry best practice decouples application source repositories from deployment/configuration repositories to avoid CI loops, separate RBAC/audit trails, and contain blast radius, while solving low metadata locality via CLI/automation rather than collapsing everything into one mega-repo. Proves **separating durable governance metadata from code repos works cleanly when tooling bridges the boundary**. | Argo CD/Flux run continuous reconciliation controllers with cluster RBAC; `aw` has no controller or server, so cross-repo bridging must happen deterministically at CLI invocation time (`project_context` + `federation`). | https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/ (accessed 2026-12-29); https://fluxcd.io/flux/guides/repository-structure/ (accessed 2026-12-29) |

---

### 10. The Hardest Calls (Where a Human May Overrule)

1. **Session-handoff drafts (`prompts/untracked/` vs opt-in tracked `prompts/handoffs/`):**
   - *Torn between:* (a) Tracking session handoffs by default in `acknowledged-private` companions after running `aw sanitize --fix` (high ergonomic value for laptop-to-desktop continuity), vs (b) Keeping raw `prompts/untracked/` strictly untracked and making sanitized handoff tracking opt-in (`default: false`).
   - *Runner-up:* Auto-sanitizing and tracking handoffs by default inside `acknowledged-private` companion repos.
   - *Tie-break reason:* Asymmetric irreversibility plus GitGuardian's 2x AI-session / 6x private-repo credential-leak evidence. Raw conversation summaries routinely include pasted tracebacks, temporary bearer tokens, or private snippets that regex-based path sanitizers miss. Making sanitized handoff tracking an explicit one-line opt-in (or one-command `aw handoff promote`) costs minimal effort while guaranteeing `aw` never silently commits conversation transcripts to Git history. **Overrule if** you work solo across multiple machines daily, trust your secret scanner, and want zero-friction cross-machine handoff sync.

2. **One private companion repo per project vs one global private mono-records repo for all ~20 projects:**
   - *Torn between:* (a) 1:1 companion repo per project + read-only `AW_HOME` federation queries, vs (b) One personal mono-records repo (`<mono>/projects/<slug>/records/`) syncing all 20 projects with a single `git pull`/`git push`.
   - *Runner-up:* One personal mono-records repo for solo maintainers who never share individual projects' records.
   - *Tie-break reason:* Concurrent autonomous agent lanes (`aw exec-set`, `aw drain`) across multiple projects would immediately fight over one `.git/index.lock` and force unrelated rebases; plus `storage.py` and `COMPANION_IDENTITY_RELPATH` already implement 1:1 identity cleanly. **Overrule if** you run strictly serial single-repo sessions, never plan to share any project's records individually, and value "one `git push` backs up all 20 projects" above lock/blast-radius isolation.

3. **`state_durable` in `Preset.PUBLIC_TARGET_PRIVATE_COMPANION`:**
   - *Torn between:* (a) Moving `state_durable` to `home-untracked` / `companion-untracked` immediately (simple, stops absolute-path leaks today), vs (b) Splitting `state_durable` into `state_durable_portable` (tracked in companion) and `state_durable_local` (untracked).
   - *Runner-up:* Splitting `state_durable` in two so schema/migration receipts become tracked in companion repos.
   - *Tie-break reason:* KISS and "a new noun does not automatically require a new class." Expanding 6 physical classes to 7 adds permanent schema complexity for a small receipt class whose CI-verifiable role is already better served by tracked `records/meta/<id6>.jsonl`. Making `state_durable` untracked across presets aligns `PUBLIC_TARGET_PRIVATE_COMPANION` with `PRIVATE_TARGET` (`agent_workflows/project_schema.py::PRESET_PLACEMENTS`). **Overrule if** you specifically need machine-independent install/migration audit trails committed in companion Git.

4. **Home-path sanitizer severity inside `acknowledged-private` companion repos:**
   - *Torn between:* `WARN + --fix` vs `FAIL` for structural home paths (`home-path`, `users-path`, `windows-home`) inside an `acknowledged-private` companion repo.
   - *Runner-up:* `FAIL` even in private companion repos, to enforce cross-machine portability strictly and make future companion-to-target migration frictionless.
   - *Tie-break reason:* `WARN` with automatic `--fix` availability avoids blocking a solo user's private notes over an incidental path mention, while the mandatory `public-safe` FAIL gate on `companion -> repository` migration still prevents any leak from ever entering a public repo. **Overrule to `FAIL`** if you regularly move between Linux, macOS, and Windows checkouts and want strict zero-absolute-path hygiene everywhere.

---

### 11. Honest Limits

Stated in the register this project uses:

- **"Untracked by default" is a safety goal, not an enforcement boundary.** `.gitignore` is strictly advisory (`git add -f` bypasses it), and adding a pattern to `.gitignore` never untracks an already-committed file and never scrubs Git history.
- **`aw` cannot verify or guarantee that any repository or remote is private.** `DestinationPrivacyState.ACKNOWLEDGED_PRIVATE` records a user's local assertion bound to the currently configured remote URLs. A hosting-provider visibility change, a misconfigured organization default, an invited collaborator, or a leaked SSH deploy key makes a "private" remote exposed without `aw` ever knowing.
- **No static sanitizer catches every sensitive disclosure.** `aw sanitize` catches structural home paths, known session-ID shapes, configured repo/handle tokens, and common credential formats, but candid prose in tracked durable records (or promoted handoffs) can still reveal sensitive strategy, third-party names, or unstructured secrets.
- **Cross-repository Git operations (`target` + `companion`) are never atomic.** A crash or interruption between committing in `<companion>` and updating `<target>` leaves a temporary split state that the user or `placement_switch` resume must reconcile.
- **Public Git history is a one-way door.** Once a record or secret has been pushed to a public remote, removing it from `HEAD` stops future leaks only; even `git filter-repo` plus force-push cannot retract forks, clones, or external caches.

---

## Open Questions / Unverified Claims

1. **Live companion defects from the brief vs current codebase (`2026-12-29`):** Several companion bugs cited in `.aw-research-inputs/brief.md` (drafted `2026-08-30`) have already been partially or fully addressed in later executed plans (for example, `agent_workflows/storage.py::_sync_local_binding_companion_dir`, `agent_workflows/record_producers.py::get_git_owner` in IPD `27sux-zeq27`, and `agent_workflows/placement_switch.py` companion moves). However, two gaps were **directly verified as still present** in this checkout:
   - `agent_workflows/project_schema.py::PRESET_PLACEMENTS[Preset.PUBLIC_TARGET_PRIVATE_COMPANION]` still places `state_durable` as `companion-tracked` despite absolute paths in `install.json` and `companion_attachment.json`.
   - `agent_workflows/storage.py::COMPANION_GITIGNORE_PATTERNS` still omits `aw:untracked`, credential patterns, `/state/durable/`, `/workflow-artifacts/`, `/worktrees/`, `setup-repo-needed.md`, and `/inbox/*`.
   - `agent_workflows/project_context.py::validate_physical_git_policy` was inspected for `target_repo`; whether it is also invoked against the companion repository's Git index on every command was **not exhaustively verified** across all CLI call sites and should be checked before implementing the companion policy gate.
2. **Test suite dependency on `records/runs/`:** The brief cited 15 tests failing on a fresh clone because `records/runs/` is gitignored. Whether all 15 tests have since been isolated onto synthetic fixtures in this 2026-12-29 tree was not tested via `pytest` (out of scope for a read-only research pass).
3. **Extending `federation.py` to `companion` backends:** `agent_workflows/project_schema.py::check_federation_backend_supported` currently rejects `companion`, `home`, and `repository-untracked` (verified in executed IPD `43rup-tad23`). Supporting read-only cross-project `aw attention --all-projects` across companion repos requires confirming whether federation should read the companion repo's integration ref (`origin/main`) or working tree for user-local personal dashboards.
4. **Companion `project.json` vs `companion-policy.json` location:** Whether companion-specific privacy/sanitizer toggles should live in `<companion>/.aw/config/project.json` (reusing `ProjectPolicySchema`) or `<companion>/.aw/config/local-leaks-allowlist.toml` (already loaded by `leak_sanitizer.py`) is an implementation-level choice to finalize in the governing IPD.

---

## Sources & References

### Repository Sources (Verified 2026-12-29)

- `.aw-research-inputs/brief.md` - Originating research brief and inventory baseline (2026-08-30 snapshot).
- `agent_workflows/project_schema.py` (`DeliveryMode`, `RecordsBackend`, `DurabilityState`, `LogicalRoot`, `RootClass`, `Placement`, `GitPolicy`, `Preset`, `PRESET_PLACEMENTS`, `validate_placement_combination`, `validate_physical_matrix`).
- `agent_workflows/storage.py` (`StorageStatus`, `validate_storage_boundaries`, `get_storage_status`, `acknowledge_remote_durability`, `COMPANION_RECORD_IGNORE_PATTERNS`, `COMPANION_GITIGNORE_PATTERNS`, `create_companion_identity`, `write_local_attachment_record`, `validate_companion_preflight`, `materialize_companion_storage`, `attach_companion`, `move_companion`).
- `agent_workflows/project_context.py` (`validate_physical_git_policy`, `resolve_project_context`).
- `agent_workflows/engine.py` (`UNTRACKED_PATTERNS`, `untracked_safety_body`, `_AW_GITIGNORE_TEMPLATE`, `_SETUP_MARKER_TEMPLATE`).
- `agent_workflows/layout.py` (`LOGICAL_ROOTS`, `ROOT_CLASSES`, `DURABLE_STATE_CLASSES`, `RUNTIME_STATE_CLASSES`, `TRAVERSAL_EXCLUSIONS`).
- `agent_workflows/record_history.py` (`SIDECAR_RELPATH` - documents retirement of global `history.jsonl`).
- `agent_workflows/artifact_meta.py` (`SUPPORTED_TYPES`, `COVERED_OPS`, `OQ_OPS` - per-record `meta/<id6>.jsonl` authority and `.aw/state/index.db` cache).
- `agent_workflows/leak_sanitizer.py` (`_FAIL_PATTERNS`, `_IP_PATTERNS`, `REPO_ALLOWLIST_REL`, `USER_HINTS_FILENAME`, `resolve_allowlist_path`).
- `agent_workflows/workflow_artifacts_prune.py` (`READER_SAFETY_REASONS`, `plan_prune`).
- `agent_workflows/project_registry.py` (`ProjectRegistryEntry`, `RegisteredProjectInfo`).
- `agent_workflows/placement_switch.py` (`SwitchItem`, `SwitchPlan`, `SwitchResult`, `COMPANION_RECORD_IGNORE_PATTERNS`).
- `.aw/records/plans/executed/20260924-untrackrec-01-27sux-zeq27-add-a-repository-untracked-records-backend-git-ignored-in-tr.ipd.md` - Shipped `repository-untracked` backend implementation record.
- `.aw/records/plans/executed/20261211-awfed-01-43rup-tad23-add-federation-config-schema-peer-resolver-and-git-ref-artif.ipd.md` - Shipped cross-repo federation core implementation record.
- `.gitignore` and `.aw/.gitignore` - Live root and framework ignore rules.

### External Sources (Verified via Web Search, Accessed 2026-12-29)

- Git SCM, `gitignore(5)` documentation: https://git-scm.com/docs/gitignore (accessed 2026-12-29).
- Git SCM, `gitattributes(5)` documentation (`merge=union` semantics and caveats): https://git-scm.com/docs/gitattributes (accessed 2026-12-29).
- Reproducible Builds Project, `BUILD_PATH_PREFIX_MAP` specification: https://reproducible-builds.org/specs/build-path-prefix-map/ (accessed 2026-12-29).
- freedesktop.org, XDG Base Directory Specification: https://specifications.freedesktop.org/basedir-spec/latest/ (accessed 2026-12-29).
- chezmoi documentation (dotfile templating, local config, secret-manager lookups): https://www.chezmoi.io/ (accessed 2026-12-29).
- yadm documentation (bare Git dotfile repo, alternates, GPG encryption): https://yadm.io/ (accessed 2026-12-29).
- `git-bug` (distributed CRDT bug tracker embedded in Git refs): https://github.com/git-bug/git-bug (accessed 2026-12-29).
- `git-appraise` (distributed code review in Git notes/refs): https://github.com/google/git-appraise (accessed 2026-12-29).
- JetBrains IntelliJ Support, managing `.idea/` and `workspace.xml` under VCS: https://intellij-support.jetbrains.com/ (accessed 2026-12-29).
- Visual Studio Code documentation, Workspaces and settings scoping: https://code.visualstudio.com/docs/editor/workspaces (accessed 2026-12-29).
- Rust Cargo documentation, Cache Reference and automatic cache GC: https://doc.rust-lang.org/cargo/reference/cache.html (accessed 2026-12-29).
- `systemd` documentation, `journald.conf(5)` log retention and caps: https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html (accessed 2026-12-29).
- GitGuardian, *State of Secrets Sprawl* (2026 report covering 2025 data: private-repo ~6x secret density, AI coding agent ~2x leak rate): https://www.gitguardian.com/state-of-secrets-sprawl (accessed 2026-12-29).
- SOPS (Secrets OPerationS): https://github.com/getsops/sops (accessed 2026-12-29).
- `git-crypt`: https://github.com/AGWA/git-crypt (accessed 2026-12-29).
- Argo CD documentation, GitOps Best Practices: https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/ (accessed 2026-12-29).
- Flux CD documentation, Repository Structure Guides: https://fluxcd.io/flux/guides/repository-structure/ (accessed 2026-12-29).
