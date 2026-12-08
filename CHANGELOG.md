# Changelog

All notable changes to `agent-workflows` are recorded here. Versions are git-tag-driven
semantic versioning (see `RELEASING.md`); the authoritative "why" for decisions lives in
`DECISIONS.md`.

## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state

This is the first release of a MAJOR rewrite, update, and upgrade of `agent-workflows`
now under way. The direction of the 2.x line (in progress, not all shipped in this entry):

- Broader multi-platform support. First-class, tested behavior across the hosts the
  maintainer uses daily: OpenCode, Hermes, Codex CLI, Antigravity CLI, and Claude Code
  (plus continued best-effort support for any other agent that reads instruction files).
- Lower token cost to run commands. Reduce the tokens an agent spends invoking and
  running workflows and tools, so day-to-day operation is cheaper and faster.
- Higher compliance and rigor. Stronger, harder-to-bypass execution guarantees
  (deterministic gates, honest validation, wrapper-owned test verdicts) so "done" and
  "tests passed" mean what they say.
- More consistency and formality. A more uniform, predictable surface across commands,
  documents, and workflows, with clearer contracts and conventions.
- More tools for agents and users. A growing set of dependable, dependency-free tools
  (and CLI verbs) that both agents and humans can rely on.

Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

- Fixed: `aw ipd finalize` scope auditing and committed-path attribution now include git rename source paths (`--no-renames` and defensive porcelain rename handling) so moved literal files, directories, and glob targets count as modified instead of `in_scope_unmodified`, bound oversized scope reconciliation history messages to the 4,300-character metadata cap with explicit content-alteration recording while preserving the full list in the lifecycle git commit message, finalize evidence, and runner run records (`state.json` and `events.jsonl`), and route metadata length-cap and finalize mutation refusals to dedicated non-retryable operator remedies instead of `E-*`/`V-*` bookkeeping advice.
- Fixed: `artifact_meta` and all metadata-reading commands and helpers (`aw search`, `aw ipd lint`, `aw partition`, `selectors`, `status_set`, `check_engine`, `plans`, `suite_cache`, and runner helpers) now align bare-repository records-root resolution with `project_records_dir`, preventing divergence from `aw find` when `AW_HOME` is active while preserving configured `repository`, `home`, and `companion` layouts.
- Fixed: `artifact_meta` now keys `reviews` cache rows by `(subject_id6, source_path, seq)` (and scopes legacy review updates, deletions, and `aw check meta` round checks by `source_path`) so multiple legacy review files for one subject do not overwrite or delete each other's rounds, and `.aw/state/index.db` rebuilds automatically because `LOADER_VERSION` advanced from `"log_v4"` to `"log_v5"`.
- Changed: `/askme` (`.aw/system/workflows/askme/askme.md` and the installed `AGENTS.md` pointer) is now the mandatory shared procedure whenever an agent asks the human a substantive project question or requests a decision, clarification, or approval, without requiring explicit user invocation, while preserving existing user authorization and treating explanation requests as non-decisions.
- Changed: `aw adopt` now supports both the `research` and `prompts` trees (delegating `prompts` planning to `agent_workflows/prompts.py::plan_new`), suggests the destination type from filename and body signals while explicitly flagging ambiguous drops with their alternatives, preserves prompt purity under `.aw/records/prompts/` by recording adoption provenance and any `--allow-leaks` rule names in `.aw/records/meta/<id6>.jsonl` instead of inserting a body blockquote, and adds `aw adopt <records-path> --retype --type <dest>` for fail-closed wrong-type recovery without hand-unwinding metadata logs or minted IDs.
- Fixed: `aw specs check` and `aw spec check` now resolve specification `id6` and canonical `id10` selectors (including compact, uppercase, and legacy `.agents/docs/specs/` layouts) instead of falsely reporting `attention.unreadable`, and refuse unmatched or colliding specification IDs fail-closed at exit 2.
- Fixed: the managed `AGENTS.md` pointer (`agent_workflows/engine.py::agents_pointer_prose`) and specification `95mon-hep29` `R-2` now document terminal-child orchestrator retirement (`executed`, `superseded`, or `not-executed`, shipped in `69sig-vom95`) instead of claiming only `executed` qualifies, while preserving that an `executed:` dependency edge still requires `executed`.
- Added: unified `aw.question/v2` structured open-question schema (`agent_workflows/question_schema.py`) shared across artifact open questions and autonomous runner worker/inbox prompts (retaining read compatibility for existing `aw.question/v1` run directories), append-only `oq_open`, `oq_revise`, `oq_resolve`, and `oq_defer` events in `.aw/records/meta/<artifact-id>.jsonl` with terminal artifact immutability refusal in both the writer and `check.meta-log-append` (spec `95cah-bic45`).
- Added: rebuildable `open_questions` SQLite index table in `.aw/state/index.db` indexing both structured `v2` events and read-only legacy Markdown `## Open questions` entries in parity with `body_metrics` and `aw attention`, plus unified `v2` and legacy open-question support across `aw check`, `aw check meta`, `aw ipd lint`, `aw specs check`, approval/carrier/finding-escalation/stale-finding gates, and runner preflight collection and resolution across all shared hosts.
- Added: shared rounded-box runner question renderer (`agent_workflows/question_render.py::render_question_box`) across active runs, preflight, parked drain, `aw runs answer`, `aw oq show`, and offline `answers.md`, including Unicode-to-ASCII and `NO_COLOR` fallbacks, free-text and clarification prompt hints, and explicit per-prompt timeout notices.
- Added: `aw oq` command group (`add`, `revise`, `list`, `show`, `resolve`, `defer`, `check`) with human, `--json`, and `--agent` output (`--yes` required on non-interactive/`--agent`/`--json` mutations) and opt-in, preview-token-gated `aw migrate questions` (preview by default; `--apply --preview-token <token>` copies legacy Markdown entries into structured metadata-log events without editing Markdown bodies, leaving terminal artifacts untouched unless `--include-terminal` is passed).
- Changed: runner question prompts no longer display opaque `g-<hash>` group identifiers as primary labels (showing 1-based position, Set, artifact ID, QID, and affected items inside the shared box instead), `.aw/system/workflows/askme/askme.md` now directs agents to `aw oq` for structured questions while keeping Markdown recording labeled as the legacy path, and `.aw/state/index.db` rebuilds automatically once because `LOADER_VERSION` advanced from `"log_v3"` to `"log_v4"`.
- Added: capability-gated Kiro CLI V3 runner integration (`aw kiro run`, `aw kiro review`, `aw kiro runipd`, `aw kiro prompt`, `aw kiro integrate`, `aw kiro profile`, plus `aw run as <kiro-profile>` and `aw review`/`exec`/`plan --host kiro`), Kiro runner profile registration with flat native model identifiers, distinct shell-safe `effort` field (refused on `oc` and `agy`, preserved verbatim through frozen profile replay), `validate_default=True`, and Tier-5 `HOST_BINARIES` exclusion so Kiro CLI 2.x installations never break single-host `PATH` auto-detection. Promoted canonical `KIRO_HOST_LABELS` into `agent_workflows/runner_shared.py`, wired shell completion over `agent_workflows/runners/kiro.py::build_parser`, registered `kiro_runipd` across run analytics, run viewer, dashboard, live runner monitor, `AW-Runner: aw kiro run` commit attribution, and default `aw host capabilities` reporting. Live Kiro dispatch remains refused fail-closed on Kiro CLI 2.x or unprobed installations until an operator runs a live V3 qualification probe and sets `AW_KIRO_QUALIFICATION_REGISTRY`.
- Added: cross-host runner parity features across `aw oc` and `aw agy`: repeatable `--add-dir <DIR>` on `aw oc|agy run` and `aw oc|agy prompt` (validated and frozen before launch, forwarded to Antigravity, merged into OpenCode `permission.external_directory` allowlists on isolated lanes while keeping other external directories denied, and refused fail-closed under hardened OS sandboxes), shared same-session Turn-2 prompt audit (`--audit`/`--verify` and `--verify-only`/`--audit-only`) backed by the packaged host-neutral `agent_workflows/data/prompt-audit.md` template, and exit-0 Antigravity terminal `result` classification with benign workspace `write_to_file` rejection downgrade in `agent_workflows/runners/agy.py`.
- Removed: legacy single-target Antigravity runner `agent_workflows/agy_run.py`, the `aw agy exec` subcommand, `tools/agy_run.py`, `tools/antigravity_execute_ipd.py`, and the six `tools/awphysical/agy-*.md` prompt files (marked `removed` in `agent_workflows/compat_migration.py`). Use `aw agy run` for IPD queues and `aw agy prompt` (with `--add-dir`, `--audit`, and `--verify-only`) for ad-hoc prompts; top-level `aw exec` remains unchanged.
- Added: verb-first top-level CLI commands (`aw review`/`rev`, `aw exec`, `aw plan`/`grad`/`graduate`, and `aw approve`), host-neutral `aw profile` management with per-state defaults and single-host `PATH` fallback, `--action execute` legality support in `runner_shared.py` (accepting approved IPDs and Set orchestrators while refusing `draft`, `to-review`, and non-IPD items), and native positional `as <profile>` plus `runner_profiles.resolve` (`model` and `validate`) parity in `aw agy run` and `aw run as`/`ipd`. `aw approve` auto-attests human approval on an interactive TTY while requiring `--by-human --message` for non-interactive/`--agent`/`--json` callers, preserves readiness, bulk-stale, and unreviewed-plan guards, and accepts selector-only invocations (such as `aw approve -s reviewed --sid <set>`). Shell completions cover the new top-level verbs, `aw profile`, and all seven `aw show` views (`stale-reviews`, `review-decisions`, `graduation`, `board`, `history`, `runs`, `artifact`). Lower-level `aw run`, `aw oc`, `aw agy`, and `aw set` remain intact; standalone `aw validate` is deferred to backlog `51yuf-boh78`, and `aw reviews record` remains intact until backlog `28jiz-mif11`.
- Added: unified read-only inspection views under `aw show` (`stale-reviews`, `review-decisions`, `graduation`, `board`, `history`, `runs`, plus `aw show artifact <selector>` as the collision escape hatch) alongside bare `aw show <id6|setid|status>` lookups. Artifact-scoped views accept normalized selector flags, `aw show history <id6>` renders durable tracked workflow and metadata history matching `aw show <id6> --history` (leaving `aw record-history <id6>` for the machine-local sidecar), and `aw show runs` keeps `aw runs` viewer flags (`-s`, `-S`, `--failed`, `--last`) isolated from artifact selector flags.
- Changed: retired `aw reviews decisions` in favor of `aw show review-decisions`. Top-level `aw reviews` remains solely for `aw reviews record` until follow-up backlog `28jiz-mif11` relocates it before 2.0.0.
- Changed: normalized artifact selector flags (`-t`/`-T`, `-s`/`-S`, `-p`/`-P`, `-r`/`-R`, `--sid`/`--nsid`, `-d`/`-D`, `--mtime`/`--not-mtime`, `--ctime`/`--not-ctime`, plus `--<field>-not` and single-dash aliases) across `aw att`/`next`, `aw find`, `aw search`, `aw partition` (no `-T`), `aw show`, `aw set`, `aw group`, `aw rename`, `aw archive`, `aw index` (accepted and ignored with a notice), `aw ipd board` (no `-t`/`-T`), `aw oc run`/`review`, and `aw agy run`/`review` (which keep their own `--type`), with matching shell completion. Conflicting flags moved to `aw att --details`/`--desc`, `aw find --paths`, `aw search --paths`/`--short`, `aw specs set`/`aw set --history-date`, `aw group`/`aw rename --new-date`, and `aw agy exec --prompt`; operational commands (`aw runs -s/-S`, `aw runners -t`, `pwatch`) remain unchanged.
- Fixed: in a repository whose records live in a companion repository, `aw oc run` and `aw agy run` no longer refuse a correctly reviewed orchestrator plan with `IPD-REVIEW-ORCHESTRATOR-READY` or spend correction turns on it; the review check now reads and writes coverage on the staged lane copy and metadata log.
- Fixed: `aw install` with companion records storage now names the companion `records/` directory in its pre-write plan, instead of a `.aw/records` directory inside the companion that is never created.
- Fixed: in a repository whose records live in a companion repository, `aw check` no longer reports valid `.aw/records/` Scope-Paths entries as moved, and it never suggests an absolute path on this machine as the replacement.
- Fixed: `aw install --no-interactive` (with or without `--dry-run`) no longer waits at the `Keep current policy and proceed?` prompt when run in a terminal.
- Fixed: `aw oc run` and `aw agy run` now refuse a status selector (`reviews`, `review`, `to-review`, `all`) combined with another selector, and print the command to use instead, such as `aw oc review <set>`. Before, the run failed with a misleading "not found" or "ambiguous" message, or silently queued a plan whose filename contained the word.
- Fixed: `aw checkup` (`checkup.read_ci_status`) now checks for a bare `.yml` or `.yaml` workflow file under `.github/workflows/` before invoking `gh`, returning CI `UNKNOWN` with an actionable reason naming the missing file instead of a raw GitHub API HTTP 404 when the file is absent.
- Fixed: legacy review loading and `aw check meta` now parse only anchored `## Round <n>` headings outside fenced code blocks and preserve sparse round numbers instead of synthesizing intermediate rounds.
- Fixed: `aw migrate metadata --apply` now detects the git repository that holds the integration lock and excludes its relative `runs/` directory via `info/exclude` when unignored, so companion record repositories without a `.gitignore` entry do not retain an untracked `records/runs/` directory.
- Fixed: `artifact_meta.check_freshness` now skips `README.md` (via `layout.RECORD_SCAN_SKIP_NAMES`) in the `records_root` walk so repository and migrated `README.md` files are not indexed as id-less artifacts.
- Changed: completed the attended metadata-v2 hard cutover (spec `45xew-rij49`, migration `m0001`, commit `5079765c0`). The toolkit now reads and writes only per-artifact append-only event logs under `.aw/records/meta/<id6>.jsonl` with a two-key YAML front-matter mirror (`id`, `status`), stamps `metadata_schema: 2`, retires legacy inline bullet blocks, `INDEX.{json,md}`, `STATUS.md`, and `.aw/records/history.jsonl`, and updates all tracked documentation and workflow templates to the log-format CLI commands.
- Added `aw migrate metadata` (dry-run by default; `--apply` when migrating an existing repository), added the `aw migrate layout` spelling alongside `aw migrate-layout`, and wired `aw install --migrate` to run registered repository migrations in `metadata_schema` order. This release prepares the `m0001` metadata-v2 migration chain and census dry-run without running `m0001` on any repository yet.
- Added: `aw migrate metadata` migrates repositories on the older `.agents/` layout, mixed layouts, records without ids, repositories with no history sidecar, and companion or home record storage.
- Added: `aw migrate metadata` AC-42 verification now covers `aw find` and `aw attention` parity across all five prior-format corpus shapes and a fresh clone of this repository.
- Added: terminal bell alerts (standalone ASCII BEL, triggering Zellij's `[!]` tab badge) on runner completion, newly parked open questions, and attended pauses. Enabled by default on TTYs; configure with `aw config set bell false|true` and override per command with `--no-bell` or `--bell`.
- Added: `--poll-for-deps <duration>` (accepting `s`, `m`, `h`, or `d` suffixes such as `30s`, `5m`, `30m`, `1h`, `1d`) on `aw agy run` and `aw oc run`, letting a dependent run wait before creating durable state until actionable external dependencies execute while still refusing permanently unsatisfiable dependencies immediately.
- Added: resuming a run with a different model or runner when credits run out (`aw agy run resume <run-id> --model ... [--effort ...]`, `aw oc run resume <run-id> --model ... [--variant ...] [--opencode ...]`, and cross-host `agy` <-> `oc` resume handoff). Updates `driver`, `options`, and `cost_attribution`, clears incompatible saved sessions, preserves `launch_profile` and preserved lanes, and records the switch in `resume_handoffs`.
- Added: `aw migrate metadata` generates short descriptions via a tool-less OpenCode model call cached in a local journal (`descriptions.jsonl`) before conversion, with `--describe-host`, `--describe-model`, `--describe-limit`, and `--no-describe` options. A record's existing one-line short description is kept as written without a model call, and `--describe-limit 0` reuses cached descriptions without calling a model.
- Fixed: `engine.run` `--diff` preview now includes `.aw/config/project.json` updates matching `install_into_repo`, fresh installs stamp `metadata_schema` before `sync_cutovers_on_install`, and `stage_tracked_policy_files` resolves missing `git_policies` defaults so minimal `project.json` files are staged cleanly.
- Fixed: `aw attention` showed the whole filename as the Set and no Order for plans numbered 100 or higher. Every part of the toolkit now reads record filenames through one shared parser, so the board, the run viewer, `aw ipd lint` and `aw check` always agree. The plan-name setup tool (`normalize_plan_names.py`) now needs the toolkit installed, the same Python environment that runs `aw`.
- Changed: a record's name may no longer start or end its descriptive part with a hyphen. New records never do, and the 8 existing records that did were renamed.
- Changed: when `aw oc run` or `aw agy run` retries a failed step, the retry now starts a fresh agent session in the same working copy, instead of continuing the failed conversation. Retries are faster and cheaper because they no longer re-read everything the failed attempt did. `--resume-correction-session` restores the old behavior.
- Changed: a plan's Order in its filename may now have three digits (Order 100 to 999), so a Set can hold more than 100 plans. Every existing two-digit name is unchanged.
- Added: `aw ipd lint` now gives advice (never an error) when a new plan gets too big for an agent to follow reliably: more than 5 steps, more than 8 files in scope, one step that names a long list of things, or a check that asks only for "the tests pass". The scaffold and plan templates describe the same guidance.
- Fixed: a type error already on main no longer makes every lane of a run fail to merge. Lane integration now refuses only the type errors a lane adds, a new pre-commit hook refuses a commit that adds type errors, and `aw oc run` / `aw agy run` check main's types at start: an unattended run refuses and an interactive run asks first, unless `--allow-failed-checks "<why>"` is passed.
- Added: `aw show <id6> --history` prints a record's metadata history, `aw show <id6> --format json` prints its metadata state as JSON, and `aw index rebuild` rebuilds the metadata cache (`.aw/state/index.db`) and reports invalid records (exit 1). `aw index plans`, `research` and `prompts` keep their output and also refresh the cache.
- Changed: `aw index` no longer generates `INDEX.json` or `INDEX.md` files. `aw index rebuild` rebuilds the local cache, and `aw index <type>` (such as `aw index plans`) and `aw research index` are aliases of it; `--limit` is ignored on them.
- Added: `aw check meta` checks artifact metadata mirrors, filename facets, disposition directories, review rounds, and orphan logs against the metadata cache (reporting log-only rows as `not-applicable (legacy format)` before the metadata cutover), and `aw meta repair <id6> [--apply] [--confirm]` previews and applies deterministic mirror, pending-move, journal, and confirmed diverged-tail repairs.
- Added: opt-in pre-commit hook `aw meta-log-append-gate` (backed by `artifact_meta.check_staged_log_append`) refuses staged changes to `.aw/records/meta/*.jsonl` unless they append whole, loader-valid JSONL events without modifying existing bytes.
- Changed: `selectors`, `aw find`, `aw search`, `aw ipd board`, `aw attention`, `aw ipd lint`, and the working-tree `aw check` readers now read metadata through the `artifact_meta` SQLite cache. `aw find plans executed` now matches canonical normalized plan status just like `aw find plans --status executed`, `aw attention`, and `aw ipd board`, so legacy multi-word terminal status values (such as `EXECUTED (...)` and `DONE (...)`) now appear under `aw find plans executed` and report canonical `executed` status in JSON output.
- Added: creation-time `--summary` short-description support on record creators (including `aw ipd scaffold --summary` and `aw prompts new --summary`) and `aw describe <selector> (--summary <text> | --clear) [--apply]` to preview, set, or clear `short_description` on active or terminal records.
- Added: Non-blocking info advisories for em and en dashes in authored prose across aw ipd lint (IPD-C802), aw specs check (spec.prose-dash), and aw backlog check (backlog.prose-dash) (spec 26suj-qic41 R-07).
- Added: Writing standard pointers and diagram requirements across the authoring and review workflow bodies.
- Added: unattended plan authoring by `aw oc run` and `aw agy run` now directs the agent to the writing standard.
- Changed: /plan-review is now a checklist of step files, each review check can be run on its own, and /askme recommendations use five strength levels.
- Added: Plans may record an optional - Review-Depth: field (simple, standard, complex, or orchestrator). Review attempts can record their tier in run state, queryable in attempt analytics via --group-by review_tier.
- Added: `aw oc run` and `aw agy run` can review a plan as a tiered sequence of checks with `--review-mode steps`; review prompts are recorded per step.
- Added: Steps-mode plan review re-checks its own material edits at most twice before verdict.
- Fixed: a backlog or spec planning turn that stalls, crashes or fails to start is now handed back to the same agent session to finish, and the run report no longer lists a removed lane as preserved.
- Fixed: /askme now writes each answer to its record before asking the next question.
- Fixed: /askme no longer closes a blocking decision on the strength of a code comment or default; it asks you.
- Fixed: `aw partition -t plans` no longer refuses a batch because of a Set whose orchestrator has already been executed. Such a Set has nothing left to keep together, so its plans that match the selection are scheduled, its other plans are ignored instead of being reported as blocking, and its plans are balanced across shards like any others. Declared plan dependencies are still enforced.
- Added: Notification channels now show question groups. In full mode each distinct question appears once, with how many plans asked it and the group answer command, the `aw.notify/v1` JSON gains `distinct_count` and per-entry group fields, and one Telegram reply or button press answers every parked plan that asked the question. Terse text is unchanged.
- Added: `aw notify` command family (setup telegram, setup webhook, setup command, status, disable, test, listen) for configuring and managing outbound runner notifications and live command listening. Includes `docs/notifications.md` user guide.

- Added: Mid-run question deduplication, ordering, and drain management. Open questions across runner queues and preflight batches are deduplicated by driver fingerprint and asked once in unblock order. Added `answers.md` written atomically at the drain with human-editable answers ingested on resume, `aw runs answer --group` to answer question groups, bounded re-dispatch rounds via `--question-rounds`, and runaway escalation protection via `--max-park-percent` and `--runaway-min-parked` with systemic defect diagnosis.
- Fixed: `aw run finalize --agent` on an incomplete run now emits a validated `aw.agent/v1` result record with outcome fail and exit 1, while preserving legacy payload keys and keeping bare JSON for wider refusal codes and `--json` mode.
- Changed: `aw run` and `aw runs` exit-0 and exit-1 answers under `--agent` now emit validated `aw.agent/v1` result records that keep legacy payload keys and honor `--fields`, while bare JSON is preserved for `--json` mode, exit-3 answers, and non-2 refusals.
- Added: `aw runs answer` command to answer a live or finished run's open questions interactively or via flags (`--answer`, `--choice`), writing answers through the question inbox and emitting `aw.agent/v1` result records under `--agent`. `aw runs questions` now also resolves runner run directories to inspect `<run_dir>/open-questions.md`.
- Added: `aw runs analyze --since WHEN --until WHEN` publishes a report covering only runs started in that window, and the dashboard gains quick date ranges (last 7, 30 or 90 days, latest month).
- Fixed: a plan marked `Attended: required` (it needs you answering questions while it runs) no longer takes four manual steps. `aw work begin <id6>` now opens an agent session in the plan's worktree, already told to execute it, and `aw oc run` / `aw agy run` at a terminal pause the queue at such a plan, open that session, and continue when you exit it. Runs with nobody at the terminal still skip the plan and say why. Use `aw work begin --no-session` to only set up the worktree.
- Fixed: run analytics counted Antigravity thinking tokens twice (Antigravity includes thinking in its output count). Output now shows the visible part only.
- Changed: per-kind costs are split step by step using the rates that reproduce each step's recorded cost, and include a separate thinking share billed at the output rate. Thinking tokens now count toward "in + out" and the total.
- Added: model time and an estimated thinking time in the dashboard, and readable model names (for example "Claude Opus 5.5 High") with the exact id kept in the data. Names can be corrected in `.aw/config/project.json` under `model_display_names`.
- Changed: the run-analytics bundle no longer includes the older `report.html` page; the dashboard (`index.html`) is the only report, alongside `analysis.json` and `attempts.jsonl`.
- Added: the dashboard's Stage summary has a Total row, and the Sessions tab shows how many queue items completed OK, ended in a fail state, or were not completed. Scrollbars are now thin and match the page theme.
- Added: per-attempt review-cost analysis. `aw runs analyze` now publishes attempt facts, and the new `aw runs query attempts`, `tools` and `experiment` views (plus a **Review cost** dashboard tab) report token composition and shares, steps and context size, new versus reused sessions, tool output bytes, shell command families, files read, redo counts, and per-plan comparisons by review variant and model.
- Added: review attempts record the plan's Readiness, which `aw runs query experiment` and `--group-by readiness` report.
- Added: `aw oc run` and `aw agy run` accept `--label` and `--review-variant`, and every run records the repository commit, working-tree state and toolkit version at start.
- Added: a **Tokens and cost** dashboard tab showing in + out, input, output, cached and cache-write tokens separately, each with count, total, average, median and p90, plus their costs, overall and split by agent (host and model) or any other dimension.
- Fixed: static type checking (`make typecheck`, CI "static type gate") passes again after three mypy errors in the comms broker, the installer engine and IPD authoring were fixed.
- Fixed: the core test tier wall-time budget now demotes to a warning when host load exceeds CPU count, prints the measured load in its banner, and is reported as a budget-only failure in suite and runner reports.
- Fixed: a merge whose tests all passed but ran over the core-tier time budget is now retried later instead of being reported as a failing suite and sent back to the agent.
- Fixed: `aw install --records-backend <new>` on an installed repository no longer silently leaves existing records where no reader looks: it refuses when records would be orphaned, and `--relocate` (with `--dry-run` preview, `--relocate-resume`, `--relocate-rollback`) moves them.
- Fixed: `aw releases readiness` no longer reports a false `workflow_disposition` NO-GO in a managed repository that adds its own workflows.
- Fixed: `aw work begin` no longer crashes on clean-delta installs (`completely-clean-target`, `local-only`) whose plans live outside the repository.
- Fixed: Commands acting on a record stored in a companion records repository now find the owning repository, so plan dependency checks, spec history, id6 collision checks, and rename hints work there.
- Fixed: `aw install` no longer leaves two project configs when switching between `private-target` and `completely-clean-target`/`local-only`. It refuses by default and `--relocate` (with `--dry-run` preview, `--relocate-resume`, `--relocate-rollback`) moves config, records and install history and retires the old files, and companion switches still refuse.
- Added: `aw install --relocate` now also switches into and out of `public-target-private-companion`, moving records between the target, the companion repository and AW home, attaching or detaching the companion, staging changes in each repository without committing, and leaving a detached companion repository in place; moving between two companion directories remains `aw storage move`.
- Fixed: `aw runs decisions` and `aw runs questions` now emit a JSON object under `--agent` and `--json`, and `aw runs evidence`, `aw runs verify-ledger` and `aw runs show` report the ledger as a repository-relative path.
- Fixed: aw set now refuses a review record (exit 2, file untouched) instead of writing a Status line and workflow history into it, since reviews have no status lifecycle.
- Added: Test suite split into a fast core regression tier (under 30s wall time budget on 6 workers) that covers every first-party module and every declared leaf command, and a thorough tier for pre-push, CI, and pre-release validation via aw suite --thorough and make test-all.
- Changed: Test suite pruned and consolidated to 8622 tests running in 681s median wall time on 6 workers, with coverage parity verified and regression catch verified through a mutation spot-check.
- Fixed: `runner_shared.check_lane_hook_bypass` and `leak_sanitizer._staged_files` now pass `--no-renames` to `git diff`, ensuring deleted rename sources are removed in disposable worktrees and renamed files are scanned for staged leaks even when git rename detection is enabled.
- Fixed: `aw releases readiness` now reports gates whose input files are absent as not-applicable instead of failing (or vacuously passing), so release review is usable in managed repositories.
- Fixed: `aw run` and `aw runs` exit-2 refusals under `--agent` now emit validated `aw.agent/v1` error records that honor `--fields`, while preserving legacy keys and keeping bare JSON for non-2 refusals and `--json` mode.
- Added: aw run verify records verifier decisions on frozen requirements for an active run ledger, returning exit 0 on satisfied results, exit 3 on non-satisfied results, exit 2 on unknown requirements or invalid arguments, and exit 6 on unauthorized actors or terminal runs.
- Added: aw run init now freezes workflow requirements preserving R-NN ids and appends a requirement_set record at seq=1 with matching requirement digest, and refuses workflows with empty or missing requirement ids with exit 2.
- Added: aw run init persists workflow.json beside the ledger and later aw run/runs leaves resolve it automatically when --workflow is omitted, verifying the workflow digest against the run header (refusing mismatches with exit 2).
- Added: aw runs now surfaces the count, keys, and event details of discarded agent user-config changes per run in human, --json, and --agent output from the run's durable events.jsonl log.
- Fixed: importing agent-workflows and its read-only git checks no longer take the git index lock, so a killed or timed-out command can no longer leave a stale index.lock that blocks your next commit.
- Fixed: the run summary Outcome word again reads FAILED for a turn that crashed or exited nonzero and COMPLETED or STRANDED for a turn that finished its work, instead of BLOCKED, which is now reserved for items waiting on a gate or a human.
- Added: aw run init command to initialize a new run ledger and write its header record from a workflow definition.
- Fixed: aw runs now displays a ledger-only run (from aw run init) with its ledger state and a pointer to aw runs status rather than an empty 0-step driver run, and ledger commands run without --workflow now recover started-but-unrecorded steps.
- Fixed: aw install and install_wizard.persist_project_policy now preserve existing project.json policy sections (cutovers, setids, run, release_gate_work_kinds, review_findings_gate, run_analytics_telemetry, ci_checkup_* keys, non_secret_consent, role, enabled_hosts, and existing presets) and local.json machine-local settings (run_analytics_sharing, runtime_overrides, local_aliases, human_slug, worktree_path, common_dir, and companion_dir) across reinstalls, and switching to a preset with a different config placement refuses with InvalidPolicyError instead of silently splitting configuration.
- Fixed: `aw install --preset completely-clean-target` and `--preset local-only` now leave the target repository untouched: workflow files, records, config, run state, installer backups and isolated worktrees live under `AW_HOME/projects/<project-id>/`, no host adapter or ignore file is written into the target, nothing is staged or committed, ordinary commands keep it that way, and `aw uninstall` removes the home trees (keeping records unless `--deep`) and refuses while a lane or a driver run is live. Two limits remain: an agent following a workflow can still create `.aw/workflow-artifacts/` in the target, and `/setup-repo` does not yet clear the home setup reminder.
- Fixed: commands acting on a record stored under AW_HOME (clean-target, local-only, and home records) now find the owning repository, so spec history, id6 collision checks, plan dependency checks, aw ipd coverage, and rename hints work there.
- Added: aw oc review and aw agy review now support re-reviewing a plan at reviewed, approved, or auto-approved behind an explicit confirmation (-y/--yes or typed phrase re-review), demoting to to-review at lane dispatch with approval withdrawn, and ending at reviewed awaiting fresh human approval.
- Added: aw check, aw ipd lint, aw ipd set approved, and aw attention now provide an advisory "review may be stale" signal for reviewed or approved plans whose blocking questions were resolved or whose content had substantive edits after review.
- Added: committed human-attested approval or re-affirmation (`aw set approved <id6> --by-human`) now clears both self-stale (`[stale-review]`) and prerequisite basis-stale (`[REVIEW-BASIS-STALE]`) signals, with a bulk-approval staleness guard and `--accept-stale` confirmation override (recorded in metadata-log `overrides`) so batch approvals cannot silently clear unreviewed edits.
- Added: `aw show stale-reviews [--diff]` provides a read-only unified view of self-stale and prerequisite basis-stale plans across text, `--json`, `--format json`, and `--agent` output, with `--diff` showing `Scope-Paths`, `E-*`/`V-*`, and resolved blocking open-question deltas since the review baseline.
- Added: `aw att --stale-review` filters attention output to self-stale plans in both board and list modes, and the colored attention legend documents `[stale-review]`.
- Added: re-review hints emitted by `aw check`, `aw ipd lint`, and `aw set approved` now name the user's configured `default_runner` host (`oc` or `agy`, falling back to `oc` when absent or malformed) instead of hardcoding `oc`.
- Fixed: aw config refusals and aw upgrade-test env, probe, and clean now print parseable JSON on stdout under --json on every branch, including errors.
- Fixed: aw releases readiness now checks the workflow manifest on disk instead of always passing artifact_manifest.
- Fixed: an install from a development checkout now stamps the installed workflows index.md with the same resolved version it writes to .aw/system/VERSION, so aw releases readiness no longer reports a false artifact_manifest version stamp mismatch in managed repos.
- Fixed: the end-of-run open-item report now groups unclosed backlog items by cause with actionable next commands instead of generic failure phrasing, and items whose orchestrator retires now close automatically upon retirement.
- Fixed: project_context.resolve_project_context and project_context.project_config_dir now read user configuration through config.config_dir() (honoring AW_CONFIG_DIR and XDG_CONFIG_HOME) instead of a hard-coded ~/.config/agent-workflows path when user_config_dir is omitted.
- Fixed: project_context.find_project_root, is_project_dir, and _find_git_root now treat shared system temp roots (/tmp, /var/tmp, tempfile.gettempdir(), TMPDIR/TEMP/TMP) and any paths listed in the new AW_PROJECT_CEILING environment variable (an os.pathsep-separated list) as climb ceilings: a listed directory is never itself a project or git root and upward climbs never pass above it into parent directories, while subdirectories continue to resolve normally, eliminating test fixture pollution from stray markers.
- Fixed: the shipped conformance host matrix (.aw/system/workflows/conformance/tools/host_matrix.json) no longer carries unproven supported booleans, so aw releases readiness no longer reports 19 stale capability claims; host support is established only by probe evidence recorded in the capability registry.
- Fixed: aw index all and aw index all --check now emit a single aggregate aw.agent/v1 result record under --agent and a single valid JSON document under --json, ensuring record exit parity with the process exit code and closing multi-document parsing failures.
- Fixed: aw index plans, prompts, research, and all now refuse with exit code 2 (cannot-run) and a structured record when the records directory does not exist, instead of crashing with a FileNotFoundError traceback.
- Fixed: aw index <type> --check --json no longer puts the absolute repository path (repo_root) or the human report text (human_rendered) in data; diagnostic locations stay repo-relative.
- Fixed: aw index prompts now reports wrote, up to date, or updated with the repo-relative prompts directory path on its human output instead of printing wrote on every run.
- Fixed: aw ipd scaffold now accepts --dir and no longer writes a plan into an enclosing project, and project discovery stops at an enclosing git repository that has no agent-workflows install.
- Fixed: aw rename and aw group now scan README.md files for citation rewrites while still skipping generated INDEX.md and STATUS.md manifests.
- Fixed: aw pwatch, aw runners, and runner stream headers, statuslines, event prefixes, and run summaries now honor the color_depth pin and 16-color terminal detection, so none removes all ANSI color escapes from those surfaces and 16 uses basic 16-color ANSI codes instead of 256-color sequences.
- Fixed: aw rename plans and aw group plans now refuse to rename or regroup a plan that is mid-execution (one holding a live begin receipt), preventing isolated-lane merge conflicts and finalize failures while the plan is in flight.
- Changed: the plans README and the IPD spec now recommend spelling a records entry in Scope-Paths as .aw/records/<type>/**/<filename> so it survives a status move, and the literal form remains valid.
- Changed: aw pwatch now returns exit 143 when terminated by SIGTERM, while continuing to exit 0 on SIGINT (Ctrl-C) and restoring previous signal handlers when exiting.
- Changed: aw runners (table dashboard) now returns exit 143 when terminated by SIGTERM, while continuing to exit 0 on SIGINT (Ctrl-C) and restoring previous signal handlers when exiting.
- Changed: `aw reviews decisions`, `aw record-history`, and `aw graduation` now refuse at exit 2 with an `aw.agent/v1` cannot-run outcome a selector naming no artifact in any tracked tree, while keeping legitimate empty answers at exit 0. `aw ipd recheck-readiness` moves from exit 1 to exit 2 for unresolved or non-plan selectors and now refuses a mixed invocation before re-checking or writing anything. Standing vocabulary queries remain exempt at exit 0 across all four verbs.
- Changed: `aw show <ref>` now refuses at exit 2 with an `aw.agent/v1` cannot-run outcome a selector naming no artifact anywhere in the repository, answers exit 0 when a standing-status token or a real but non-displayed artifact has nothing to show, and no longer exits 1.
- Changed: /askme is retained as a supported command alias instead of carrying a deprecation notice; its workflow is rewritten as a procedure-only runbook recognizing four request scopes (rewrite previous question, ask supplied question, examine specified records, use current conversation) with history moved to rationale.md; and plain-language communication requirements are installed as a shared default across all authored documents via reporting_contract and AGENTS.md.
- Fixed: bare /askme no longer searches the repository or asks other authors' open questions when no conversational question is pending. It now limits candidate records to those edited in the current conversation, and explains how to point /askme at a subject when both conversational and session sources are empty.
- Fixed: recorded answers in open questions now preserve the original question text, record only the reasons you gave rather than adopting an option's argument, and no longer repeat unchecked factual premises from project records.
- Added: a technical writing standard for all technical text (backlog items, specs, plans, research, prompts, reviews, walkthroughs, documentation, commit messages, code comments, and reports). `aw install` now installs it at `.aw/system/workflows/technical-writing/technical-writing.md`, the managed AGENTS.md block tells agents to read and follow it, and the spec, spec-review, plan-review, and research-prompt workflows apply it where the writing happens (see `docs/technical-artifact-writing.md`).
- Changed: the technical writing standard at `.aw/system/workflows/technical-writing/technical-writing.md` now includes a diagram requirement and a proofreading procedure.
- Added: new plans, specs, and backlog items now name the writing standard.
- Fixed: plain-text requests to use /askme (such as "use /askme" or "ask that again") are now recognized as commands rather than answers, including when submitted as custom answers in an interactive question tool. The workflow rewrites the most recent question asked even if askme was already applied in the session, and supersedes any earlier instruction for terse wording.
- Added: every commit and merge created by `aw` now keeps the user as author and records `AW Agent (<model>) <local+aw@domain>` as committer (or `local+tag-aw@domain` when already tagged), stamps `AW-Runner` (`aw oc run`, `aw agy run`, or `aw commit`) alongside `AW-Run` and `AW-Item` when known, exports the agent committer identity and `AW_RUNNER` into runner agent turns, and preserves commit signing by supplying `user.signingkey` from the author identity when `commit.gpgsign` is enabled with no explicit key (see `docs/commit-identity.md`).
- Fixed: aw rename and aw group now also rewrite citations that name a record by its filename without the type suffix, and skip with a warning when another record shares that name.
- Fixed: when `aw runs --agent` or `aw runs list --agent` finds no matching runs it now prints a standard `aw.agent/v1` summary record (clean, exit 0, zero counts, plus any excluded runs and active filters) instead of a bare `{"runs": []}` object; `--json` output and exit codes are unchanged.
- Fixed: `aw runs --agent` and `aw runs list --agent` now wrap non-empty run, `--latest-only`, `--summary-only`, and `--issues` streams in `aw.agent/v1` `kind: "item"` records followed by a terminal `kind: "summary"` record (carrying any `excluded_runs`) and emit `aw.agent/v1` `kind: "error"` records under `--agent` and `--json` on flag-conflict and invalid `--since` refusals, and `artifact_discrepancies` paths in `--json` and `--agent` are now repo-relative (and an artifact collision list serializes cleanly instead of raising TypeError).
- Changed: added `aw suite` (`agent_workflows/suite_cache.py`) as the single full-suite entry point with a tree-keyed result cache in `<git-common-dir>/aw-suite-cache` (14-day expiry, `--no-cache` bypass, `--explain` key breakdown) and a bounded xdist worker count (`max(2, cpus // slots)` from `AW_SUITE_SLOTS`, default `max(1, cpus // 6)`), and routed the runner's `run_suite_check`, `start_suite_baseline`, and `make_integration_validation_runner` seams through `run_full_suite` so an exact-key cached pass is reused across lanes and checkouts while a cached failure is never served to a gate.
- Fixed: concurrent test suite oversubscription across driver runs is now prevented machine-wide by a slot lock (`AW_SUITE_SLOTS`, default `max(1, cpus // 6)`) with bounded loud waiting, nested-run protection (`AW_SUITE_SLOT_HELD`), and a periodic stall watchdog heartbeat channel wired into both OpenCode and Antigravity drivers.
- Added: red-CI run-start gate on `aw oc run` and `aw agy run` refuses to start new run work (including under `--prepare-only`) when the saved checkup record reports CI's last pass is more than `ci_checkup_interval_commits` first-parent commits behind `ci_checkup_branch`, unless every selected plan belongs to a Set in `ci_red_exempt_sets` (default `[]`, configured to `["cihealth"]` in this repository) or `--allow-red-ci "<why>"` is provided with a recorded justification; unknown CI state warns without blocking, and durable `red-ci` refusals are shown by `aw runs`.
- Added: read-only `aw releases readiness` command (and `aw release readiness` alias) to evaluate and render the GO / NO-GO release-readiness report in human, `--json`, and `--agent` modes, exiting 0 on GO, 1 on NO-GO, and 2 on cannot-run. Explicit `--suite-passed` / `--suite-failed` and `--residual-risk-signer` flags supply human attestations without guessing defaults, and `release_readiness.gate_full_suite(None)` reports `full suite result not supplied` instead of `full suite RED`.
- Fixed: the run dashboard and verifier corroboration now count an Antigravity tool call that ended in the FAILED state, matching what the live stream shows.
- Fixed: an Antigravity verifier turn that hands work to a subagent is now reported as indeterminate in `aw runs` instead of uncorroborated, and the run dashboard counts that handoff in its subagent column.
- Added: `aw checkup` command and periodic CI health checks with configurable interval (`ci_checkup_interval_commits`, default 100), workflow (`ci_checkup_workflow`, default `tests.yml`), and branch (`ci_checkup_branch`, default `main`) in `project.json`, showing checkup status in run start and run end banners, `aw attention`, and `aw doctor`.
- Added: merge-time stale spec line-anchor citation gate refuses integration of lanes that introduce new stale spec line citations (cause spec-anchor-new-stale) before the merge-and-revalidate gate, with bounded fix-it retry turns and fail-open behavior on unknown detector errors.
- Added: `backlog.validate_item` and `aw backlog check` now report rule `backlog.history-empty` when a backlog item lacks a `## Workflow history` heading or its block contains no column-zero records.
- Fixed: runs with verification on no longer start a background test-suite baseline they never read.
- Fixed: attention, check and readiness readers now share the history bounding rule, so a quoted indented history line can no longer attest a review.
- Fixed: a mismatch between the runner's own agent_workflows package and the one a nested aw call would load now fails only the affected item (with a tool-identity-mismatch refusal) instead of stopping the whole aw oc run or aw agy run; other independent items keep running.
- Fixed: aw runs and aw run human output now masks tokens (such as ghp_ tokens and Bearer credentials) the same way --agent and --json already did.
- Fixed: closing a release-blocking backlog item with --evidence now refuses a cited plan that has not been executed, on both setter spellings.
- Fixed: - Carrier-Evidence: now refuses a cited plan that is not in executed/ and both --evidence (- Close-Evidence:) and - Carrier-Evidence: now refuse a cited spec whose status is not implemented.
- Fixed: clean-target installs (presets completely-clean-target and local-only) now place project config, local binding, and install state under AW_HOME/projects/<project-id>/ where the resolver places them, rather than writing config files into the target repository. Readers locate configuration target-first then home via project_config_dir, treating empty project IDs as absent, while aw uninstall cleans up home-placed config and state for clean-target repositories.
- Added: advisory check rule `check.source-test-citation-dangling` flags comments and docstrings in shipped source (`agent_workflows/` and `tools/`) citing nonexistent `tests/test_*.py` files. The rule runs during `aw check all` at `info` severity without altering the exit code, and deliberate historical citations can be silenced by naming the deleting commit hash.
- Added: `aw check --source-offsets` reports Python comment and docstring citations of the form `file.py:LINE` that point past the end of the file, at a blank line, or at a line holding only punctuation. It is opt-in and advisory, so it never changes the exit status, and a citation that names a commit hash is treated as historical and skipped.
- Fixed: `RedactionPolicy` sensitive-key matching is now case-insensitive (security fix, backlog 75qas-pux75).
- Fixed: setting a record's Priority, Work-Kind, From-Backlog, From-Spec, Item-Dependencies or Graduated-To line no longer deletes a matching line quoted in the record's body.
- Added: research document companion directory convention (`<doc-stem>.data/`) for non-Markdown companion files. `aw research index` lists companions in `INDEX.json` and flags orphaned companions via `check.research-companion-orphaned`, `aw research mv` and `set-assign` rename companion directories with collision refusal, `aw research promote` and `aw archive` carry companion directories to shards, all research walks skip companion contents, and `aw attention` excludes companion files from artifact status checks.
- Fixed: Antigravity session readers now agree on a tool call's name, so a subagent delegation is no longer counted as a shell command and can no longer make a verifier turn read as uncorroborated.
- Fixed: the workflow history block bounding rule is now shared, so aw backlog set no longer suppresses a same-status record against an indented line it cannot preserve, and closing a decision item no longer duplicates wrapped history records.
- Fixed: the color_depth pin now also governs general command styling (outcome words, paths, badges, severity labels), so none removes all color from those surfaces and 16 uses basic ANSI colors, and a terminal detected as 16-color (for example TERM=vt100 or TERM=linux) now gets basic ANSI colors there too instead of 256-color codes.
- Added: `aw attention` now lists graduated backlog items whose plan and spec carriers have all finished, with the command that closes them.
- Added: `aw partition -t plans` now keeps each Set's orchestrator in the same shard as its unfinished children, and refuses incomplete Sets by default (exit 2) when a member cannot run in the batch, naming blocking plans and fix commands. Added `--allow-partial-sets` to schedule ready plans while holding back orchestrators, and updated setid selection to skip finished members.
- Added: global fix-it turn caps across all fix-it mechanisms per artifact (default 20), per Set (floor 20, 15 per member), and per run (floor 40, 10 per artifact) configured by run.fix_it_caps in project.json; reaching any cap stops the item for a human with the cap named in the run report.
- Fixed: agents run by aw oc run and aw agy run can no longer change your aw user configuration; attempted changes are discarded and reported.
- Fixed: agents run by aw oc run and aw agy run can no longer change your aw project registry or pollute projects/ with scratch directories; attempted changes are discarded and reported, while project directories the repository already uses under AW_HOME pass through to keep records in place.
- Fixed: `git_mv` in `artifact_core` and `engine` now refuses moves that cross repository boundaries before making any filesystem modifications, preventing out-of-repository destinations from overriding git refusal through the untracked file fallback.
- Fixed: aw specs set <status> <path> run from outside the repository now writes the same history-sidecar record as aw specs set <path> --status <status> (F-06).
- Fixed: aw find --limit <N> now bounds the human row listing and the --paths listing to the first N matches instead of silently ignoring the flag. When rows are omitted, the human surface prints an informational notice and runnable continuation, --paths reports the notice on stderr while keeping stdout pure, and --json remains the full unbounded dictionary.
- Fixed: when aw backlog set, aw specs set, or aw ipd set moves a record to a new status directory without committing, the move now stays staged as a single file rename instead of a deleted file plus an untracked file.


- Fixed: aw sanitize and aw check-local-leaks under --agent and --json now emit structured records on stdout for the --fix branch and for cannot-run errors, and refuse un-attested machine --fix calls with an error record instead of prompting on stdout.
- Fixed: usage errors such as a missing required argument or an invalid choice now emit an aw.agent/v1 cannot-run error record on stdout under --agent and --json.
- Fixed: aw config exclude with no subcommand now refuses with a standard aw.agent/v1 error record under --agent (exit 2, pointing at aw config exclude list) instead of printing a human usage line to stdout, and aw config exclude add, list and rm now emit aw.agent/v1 result records under --agent and plain JSON under --json; human output and exit codes are unchanged.
- Fixed: drift messages quoting an authored status or gate value no longer double their backslashes.
- Changed: `aw backlog set <setid> --status <status>` now updates every item matching the setid rather than only the first match, requires `--yes` for machine-readable callers (`--agent` or `--json`), and refuses direct calls with invalid `--work-kind` or `--priority` enums with exit code 2. In addition, descriptive flag violations (`--message`, `--gate-ref`) and unresolvable selectors on this spelling now emit exit 2 with the `aw set:` prefix.
- Changed: `aw specs set --status` now accepts the same selectors as the positional spelling (an id6 or a setid, in addition to a file path), requires `--yes` for machine-readable callers (`--agent` or `--json`), and validates post-transition spec conformance before writing, refusing non-conforming results with a nonzero exit code while preserving the file byte-identical. In addition, descriptive flag violations (`--message`, `--blocks-release`, `--from-backlog`, `--gate-summary`) and malformed `--graduated-to` values on this spelling now exit 2 with the `aw set:` message prefix.
- Changed: `aw oc run` now denies the interactive-question permission on non-isolated (`--no-isolate-worktree`) turns too, so an unattended turn cannot wait on a question nobody can answer. Out-of-checkout file access on those turns is unchanged.
- Changed: the library-level gate validator (attention_contract.validate_gate_flags) now reports an unsafe --gate-summary with the same specific reason the CLI already uses (embedded newline, control character, or over-length with the actual length), so one wording is used everywhere.
- Added: an executing agent can now propose a gate, tool, or approach change in its outcome JSON under the proposal field. The runner validates the proposal and files it as a single tracked record on main via a coordinator worktree (a draft plan in its own Set for small proposals, or an open backlog item for material proposals) independent of whether the lane merges. The proposing item stops with fail-gate disposition awaiting a human decision, dependents cascade to dependency-blocked, independent items continue, and the proposal is surfaced at the top of the run summary.
- Added: `supports_deny_tcp_port` host sandbox capability probed by two-sided kernel Landlock network attempt at ABI >= 4, proving per-port TCP connect denial while maintaining fail-closed behavior and noting the port-granularity limit.
- Added: `aw set`, `aw ipd set`, `aw specs set`, `aw backlog set`, and `aw prompts set` now support `--skip-refused` to apply passing records and skip records that fail pre-flight gates in multi-record batches (exiting 1). On interactive terminals without the flag, status setters prompt the operator before applying the rest of the batch, while non-interactive, dry-run, and machine-mode invocations maintain default all-or-nothing refusal.
- Added: `aw lanes list` and `aw lanes prune [--apply]` commands to inspect worker and review sweep lanes, report ownership, live status, unmerged commits, and uncommitted files, and safely prune merged clean lanes through the R5.5 inventory gate. Integrated run-end lane cleanup at normal completion of OpenCode and Antigravity runner queues, removing merged lanes without snapshots on dirty work.
- Added: `aw oc run` and `aw agy run` now dispatch an `implementing` spec with uncited, non-deferred TRACE requirement identifiers into a plan-writing turn for its next stage, keeping the spec `implementing` and recording a workflow history note instead of requiring a step back to `approved`.
- Fixed: aw rename and aw group no longer rewrite citations inside a plan that is mid-execution (one holding a begin receipt), so renaming an artifact can no longer strand that plan at finalize; each skipped plan is reported instead.
- Fixed: fresh repository installation into non-Python targets now reports the running package version accurately, places durable install state exclusively under .aw/state/durable/ with machine-identifying home paths redacted, tracks only intended project config while ignoring local config and state, aligns consent plan physical paths with on-disk reality, installs a tracked .aw/inbox/README.md while keeping inbox drops ignored, makes the managed AGENTS.md block target-neutral without dangling references, numbers initial research set documents consistently starting at 01 with normal file permissions (0644), and checks for order and kind mismatches during research index verification.
- Fixed: HumanRenderer now renders severity badges on all check finding lines (including records-tree paths) and block headers, orders finding blocks worst-severity-first (failing safe on unrecognized tiers), and deduplicates Next action commands.
- Fixed: `aw backlog check`, `aw attention --check`, `aw research check-refs` and `aw sanitize` now report how many items or files they examined, so a clean result over nothing is distinguishable from a clean result over many.
- Fixed: aw research new-comparison --summary is now written onto every scaffolded document as <summary> (<role>) instead of being silently discarded, and omitting --summary leaves the output unchanged.
- Fixed: aw specs set and aw set now refuse to mark a spec implemented unless a resolvable evidence citation is supplied, whichever spelling is used, and aw set now accepts --evidence so that citation can be given.
- Added: documented CommandDeclaration.exit_contract as enumerating codes produced by a command's own return path while excluding signal-derived codes (130/143), pinned by a conformance gate on the universal 130 floor (D162).
- Fixed: aw config get --help no longer claims a nonzero exit for an unset variable.
- Fixed: failed backlog or spec mutations no longer record phantom history events in the sidecar log if their durable file write fails, preventing false transition records from being shown to operators.
- Fixed: escaped Markdown metacharacters (backslash, pipe, open and close brackets, open angle bracket) and neutralized control characters to U+FFFD on attention board detail lines, and made the attention command with format markdown a color-free surface.
- Added: declared the verifier test evidence corroboration verdict strictly observational, confirming it never refuses, downgrades, or blocks integration (D160).
- Fixed: split the Section 8.8 descriptive length bound into two measured classes in attention_contract: a 300-character bound for one-line fields (Summary, Gate-Summary, Title, Close-Evidence) and a 4300-character bound for multi-sentence prose fields (Scope, Concern, Question), repointed the spec checker to validate Scope against the prose bound, and guarded the specs new write path against the prose bound rather than the one-line bound.
- Added: `check.gate-ref-dangling` (error severity) to report well-formed artifact or todo gate references that resolve to neither an in-repo path nor an inventoried artifact id6, and `check.gate-ref-discharged` (warning severity) to detect gates whose targets have completed or parked, preventing gates from silently outliving their blockers.
- Added: `check.lifecycle-transition-unvalidated` companion rule (info severity) in `aw check plans` to report when the lifecycle gate examined a plan carrying two or more distinct forward statuses but validated zero transitions because date variation was removed, making gate coverage loss observable; this visibility does not restore lost transition enforcement, which requires spec 98nux-gon70 Section 4.3 explicit per-artifact seq.
- Fixed: the runner's backlog close predicate now requires a mixed item's spec carriers to be implemented before closing the item.
- Fixed: aw backlog set <item> --status done on a release-gated item now also waits for any ungated or differently gated From-Backlog sibling plan or spec to execute, matching the runner's own close rule.
- Fixed: `aw specs set`, `aw backlog set`, and `aw set` now refuse a Gate-Kind outside the documented vocabulary (artifact, date, decision, external, issue, todo) or a Gate-Ref that does not match its kind, whichever spelling is used, instead of writing an invalid gate record that the checker later reports.
- Fixed: `aw backlog new --status blocked` now refuses a Gate-Kind outside the documented vocabulary or a malformed Gate-Ref instead of writing a record the checker later reports.
- Fixed: positional evidence-satisfied backlog closes now persist their citation portably, so aw check release-gates no longer reports a legitimate close as a dropped release gate.
- Fixed: repeated same-status re-assertions on aw backlog set --status now deduplicate against the newest existing record instead of appending redundant history records, matching the behavior of the positional spelling.
- Fixed: bound Blocks-Release readers across aw set, aw attention, aw check, and releases to the metadata region, preventing prose quotations from triggering false release gates, diverging setter defaults, or deleting body lines.
- Fixed: corrected the message prefix printed by aw specs set --status when inheriting a release gate from a backlog item, so it attributes the notice to aw specs set rather than aw set.
- Fixed: unified artifact workflow history dates onto the UTC clock across all history writers per spec 98nux-gon70 Section 4.4, while human-facing artifact filename date prefixes deliberately remain on the local machine clock per DECISIONS.md D55.
- Fixed: the coverage record and the proposal-fallback record now stamp history dates in UTC like every other history writer, preventing workflow history date desync across UTC midnight.
- Added: status setters (aw backlog set, aw specs set, and aw set) gain an opt-in --rewrite-citations flag (default off) to rewrite citing Scope-Paths in pending plans when relocating records, guarded by a fail-closed check that skips in-flight plans with live begin receipts (D159).
- Fixed: widened the Section 8.8 control-character rejection predicate to reject Unicode bidirectional overrides and isolates (U+202A..U+202E, U+2066..U+2069), defending descriptive fields against display-reordering presentation attacks.
- Changed: the three aw index <type> --check verbs (plans, prompts, and research) now emit canonical aw.agent/v1 result records under --agent and structured JSON under --json, completing the retirement of the legacy tab-separated form across all check surfaces.
- Changed: aw index <type> without --check now emits one aw.agent/v1 result record under --agent (and a structured document under --json) reporting which index files changed, and a refused research regeneration now lists its findings.
- Added: options may now be placed anywhere among positional arguments on commands that accept them, so invocations such as aw specs set approved abc --dir /tmp def no longer fail with unrecognized arguments. Three limits apply. First, forwarding and passthrough commands (such as aw commit, aw test, aw oc run, aw agy run, aw integration-lock, and aw run as) still require their flags before the -- marker. Second, commands that declare no options of their own beyond presentation flags (including aw config set, aw exclude, and aw include) still reject undeclared flags wherever placed. Third, tolerance applies to flags placed among the positional arguments of a leaf command, not to flags placed before an intermediate group token; for example, aw specs --dir /tmp set approved abc still exits 2 because the group parser must select a subcommand before leaf flags come into scope.
- Fixed: widened the Gate-Kind: decision reference grammar to accept additive suffixes such as D22b used in DECISIONS.md, and added the advisory check.decision-ref-dangling rule to resolve decision gates against actual headings in the decisions log.
- Added: published the check engine severity tier contract in docs/cli-output-contract.md naming info as the only non-failing findings tier and defining per-gate lifecycle distinctions, and pinned the exit mapping and registry properties in tests/test_severity_tier_contract.py.
- Added: `backlog.validate_item` checks for duplicated metadata bullets (`backlog.metadata-bullet-repeated`), unexpected `Gate-Summary` on non-blocked items (`backlog.gate-summary-unexpected`), and unsafe descriptive `Gate-Summary` values (`backlog.gate-descriptive-unsafe`).
- Added: `specs.validate_spec` checks for duplicated metadata bullets (`spec.metadata-bullet-repeated`), exempting list-shaped keys in a multi-valued allowlist (`SPEC_MULTI_VALUED_KEYS`).
- Added: `research_index.check_drift` checks for repeated frontmatter keys (`research.frontmatter-key-repeated`) in research documents, canonicalizing the `blocks-release` spelling family and reporting one error finding per repeated key.
- Added: `check.from-backlog-malformed` release gate rule, enforcing single-valued `- From-Backlog:` metadata in plans and specs, reporting multi-token values separately from dangling references while preserving `-` clearing semantics.
- Added: ratified and published the `aw attention` fail-closed no-match exit contract in `docs/cli-output-contract.md`, distinguishing standing questions from named-artifact assertions, and pinned all nine surfaces plus derived vocabulary exemption sources in `tests/test_attention.py` (D157).
- Changed (BREAKING): the human no-project exit code for aw next and aw ipd board (and their aliases) now returns 2 (cannot-run) instead of 3, aligning with the published uniform three-state exit classification and machine-readable command declarations (D158).
- Fixed: `aw attention` now emits a degraded blocked item for a malformed artifact failing its status parse, allowing every CLI surface to name and select it while preserving drift violations.
- Fixed: `aw set` and `aw ipd set` no longer refuse a record as an id6 collision because another document quotes its id6 as an example.
- Fixed: `aw specs check` now reports the examined count in human output, distinguishing a clean verdict over zero specs from a clean verdict over many.
- Fixed: a backlog item closed through the question-answered path now keeps its full workflow history instead of losing prior records and gaining a re-dated created line; `aw record-history` help text no longer claims the gitignored sidecar holds full history; and the obsolete inline-history migration has been removed.
- Fixed: a backlog item's history record now names the transition (such as graduated, done, or same-status) whichever spelling of `aw backlog set` was used, replacing the uninformative set label on the flag-based path.
- Fixed: a backlog item closed on cited evidence now records that citation, so the release-gate check can tell a legitimate evidence-satisfied close from a hand close.
- Fixed: the release-gate check now sees a release-blocking item closed without a preserved gate even when the close was already committed, with items closed before the repository's cutover left as history.
- Added: `aw backlog set` gains `--lane-carrier-ref` and `--lane-carrier-path` to allow the runner's in-lane close to verify a lane carrier while evaluating the release gate against main.
- Fixed: the installer's --diff preview now reports the only-when-absent scaffolding files an install would create.
- Fixed: `aw uninstall` now removes the install-emitted `.aw/system/layout.json` and `.aw/system/layout.schema.json` so no `.aw/` directory is left behind.
- Fixed: when another process holds the shared writer lock past the wait budget, commands now report a clean refusal message naming the lock holder instead of failing with an unhandled exception traceback.
- Fixed: `aw ipd finalize` preview now reports an ambiguous prior finalize attempt instead of reporting that the transition may proceed.
- Fixed: `aw ipd finalize` and `aw set executed --dry-run` previews of a plan whose previous attempt was interrupted after its commit landed now report what they would do instead of silently completing the transition and spending the plan's begin receipt.
- Fixed: `aw config show`, `get`, `set`, `unset`, `add`, `remove`, and `is` now produce machine readable output when you pass `--agent`, where before they stopped with an error and printed nothing.
- Fixed: `aw --help` surfaces no longer promise `aw.agent/v1` JSONL on piped or redirected stdout, and `--agent` is the explicit and only route.
- Added: `aw check --source-citations`, a read-only scan mode reporting dangling record-filename citations under packaged source (agent_workflows/ and tools/, non-test .py files), with an exit code of 0 when clean and 1 when findings exist.
- Added: an advisory check.spec-criteria-uncovered rule (info severity) in aw check that cross-checks a spec acceptance criteria against the validation coverage of the plan Set implementing it.
- Added: `aw runs analyze` now publishes a drill-down dashboard as the report's `index.html`. One row per agent session (review, execute, verify, gate answer, defect re-ask) is read from the run's session logs, so you can filter by model, host, stage, outcome, attempt type, Set and date, and compare tokens, cost, time, LLM steps, tool calls (reads, edits, shell, search) and tool errors. Views cover side-by-side comparisons, what retries and failures cost, trends over time, scatter plots, tool use and a sortable session table with CSV export; click any group or point to drill in. The previous report is kept beside it as `report.html`.
- Changed: `aw check` now grades plain moved scope target findings as info rather than error, preventing false gate refusals on runnable plans while keeping moved-terminal and vanished at error.
- Changed: when a finished item's work conflicts with main, the run now hands the conflict back to the same agent to resolve in its lane and then merges it, instead of failing the item; it fails only if the agent cannot resolve it within the run's retry budget.
- Changed: plan reviews no longer mark a question answered by a fix nobody tried; an untried fix stays an open question or becomes a first test step.
- Changed: when a plan or backlog item that other plans handed work to is finished, a run now asks the agent to confirm the work was done and records the proof, and aw check plans no longer fails the build on a finished owner (the finding is advisory and no longer fails CI), while an abandoned owner still fails.
- Changed: runs and `aw` commands now wait for a busy peer, reporting every minute for up to 30 minutes, instead of failing the item or leaving a change uncommitted.
- Added: a new `aw partition` command splits approved plans into balanced groups for running in several terminals at once, keeping dependent plans together.
- Changed: `aw partition --json` and `--agent` no longer emit the `unknown` key, which was always empty; an unrecognized selector is still refused with exit 2 and an error message on stderr.
- Added: when two runs share a checkout, a run that has finished its other work now waits up to 30 minutes for a prerequisite the other run is still executing, instead of failing the dependent item.
- Added: `aw agy profile` (`add`, `list`, `show`, `remove`, `default`) verbs to manage Antigravity launch profiles, and `validate-default` under both `aw oc profile` and `aw agy profile` to configure the host-neutral `defaults.validate` verification posture. Profile names share a single flat namespace across runners, guarded against cross-host modifications.
- Changed (BREAKING): the canonical layout is now the physical `.aw/` hierarchy with four roots on disk: `.aw/system/` (the CLI-owned workflow bundle, nested at `.aw/system/workflows/` with `VERSION`/`manifest`/`templates` as siblings), `.aw/records/` (durable project records: plans, docs, backlog, comms, prompts), `.aw/config/` (`config.json` + allowlist tracked; `local.json` never tracked), and `.aw/state/` (runtime scratch + durable install/migration state; never tracked). Replaces the earlier logical-only four-root model that left canonical content under `.agents/`.
- Changed (BREAKING): a fresh `aw install` now creates ONLY the `.aw/` hierarchy (no `.agents/workflows/`). Generated command shims and the AGENTS pointer reference `.aw/system/workflows/`.
- Changed (BREAKING): the user config file (`~/.config/agent-workflows/config.json`, honoring `XDG_CONFIG_HOME`) groups every repository setting under a single `repos` section, and its `config_version` is now `2`. The four former top-level keys move as follows: `search_roots` becomes `repos.search`, the `repos` list becomes `repos.installed`, `exclude` becomes `repos.exclude`, and `ignore` becomes `repos.ignore`. Your existing config migrates forward automatically the first time a command reads it, with nothing lost; the file on disk is rewritten in the new form the next time a command saves it, so a read-only session leaves it untouched. No action is needed. One command form changes: because `repos` is now a group of settings rather than a list, `aw config add`, `aw config remove`, and `aw config is` no longer accept a bare `repos` target and instead tell you which of the four subkeys to use (`repos.installed` is the direct successor of the old `repos` list). Reading still works, so `aw config show repos` prints the whole group and `aw config show repos.search` prints one setting. The machine-readable `aw status` payload is unchanged: it still reports `search_roots` and `repos_configured`, because that output is a published contract.
- Added: the user config now refuses to overwrite a config file written by a NEWER version of `aw` than the one you are running, and reports which version wrote it and that nothing was changed. Previously an older `aw` reading a newer config would quietly discard every setting it did not recognize and then save the emptied file, which could destroy your search roots, your repository allowlist, and your never-install blocklist. Refusing to write is the safe outcome; upgrade `aw` to manage that config.
- Added: `aw install`/`aw setup` auto-detect a legacy `.agents/`-only repository and offer to migrate it to `.aw/` (`--to-aw` / `--keep-legacy`); declining keeps updating the legacy layout in place for a documented compatibility window with a one-time deprecation notice, never a second divergent layout.
- Changed (BEHAVIOR CHANGE): `aw install` now migrates a legacy `.agents/` layout by default, including under `--yes`, advancing repositories onto `.aw/`. Users who prefer to keep the legacy layout unattended can opt out once with `aw config set defaults.migrate_layout false`, or per-command via `--keep-legacy`. Two new configuration keys (`defaults.migrate_layout` and `defaults.leftovers`) remember answers to install policy prompts, and `aw config unset <key>` removes saved answers.
- Changed (BEHAVIOR CHANGE): `aw install` unattended migrations now default the leftover legacy file disposition to `remove` instead of `defer`, automatically cleaning up obsolete legacy files that are fully committed and unmodified relative to `HEAD`. Safety checks strictly preserve any files with uncommitted edits, staged files that were never committed, untracked files, or git-failed checks. Candidate removals are archived before deletion to a compressed tarball in `.aw/state/durable/migrations/leftover-backups/`. Users can preserve leftovers by passing `--leftovers defer` or saving `aw config set defaults.leftovers defer`.
- Added: `aw migrate-layout` runs as a guided wizard by default (preview, records-destination choice, leftover disposition, confirm, apply) and accepts a JSON `--config` plus flags for non-interactive use; it MOVES material (no retained legacy twin), with a per-item journal for crash-safe resume and rollback, and an interactive keep/remove/defer step for anything not moved (never deletes without an explicit choice).
- Added: the earlier logical roots (`system`, `config`, `state`, `records`) and dual delivery/records orthogonal axes, now realized as the physical `.aw/` roots above.
- Added: User-level `AW_HOME` (`~/.aw/`) and durable project registry (`registry.json`).
- Added: Flexible records storage backends (`home`, `companion`, `repository`) with explicit durability policies.
- Added: Interactive and noninteractive install/update policy wizard (`aw install`).
- Added: Operational action ledger (`aw todo`, `show`, `complete`, `dismiss`, `reopen`, `history`).
- Added: Dual-surface record routing (`aw path records --agent` and `resolve_record_routing()`).
- Added: Transactional layout migration with rollback journal (`aw migrate-layout`) and conservative uninstall preserving config, state, and records by default.
- Added: Clean-delta mode zero-target-write repository guarantees with D113 host evidence gating.
- Added: a portable concise-reporting default for the AGENT's own user-facing prose, so a routine answer leads with the outcome and drops preambles, routine narration, praise, recaps, and closing offers. One host-neutral contract (`agent_workflows/reporting_contract.py`) is delivered four ways: a separately owned `aw:reporting` managed section in `AGENTS.md` (mirrored into an existing `CLAUDE.md`/`GEMINI.md`), a one-line pointer in every generated OpenCode and Claude command shim, and the full text in both IPD drivers' worker and verifier prompts. Concision governs REPORTING only: a workflow that mandates a report (for example `/plan-review`'s findings table or `/release-review`'s final report) still produces it in full, required runner output is still pasted, and structured outcomes, safety warnings, and durable artifacts stay complete. The section is separately owned, so declining it or editing its body is preserved across updates and does not affect the sibling `aw:pointer` section. Command shims carry a POINTER rather than a copy on measured grounds (duplicating the prose into all 48 shims would have tripled the shim corpus that hosts re-read on every invocation), and a size-budget test keeps that from regressing. See `docs/reporting-contract.md`.
- Added: Never-install exclude list (`aw config exclude {add,list,rm}`). A user-curated blocklist of repos (absolute paths or fnmatch globs) that must never receive an install, distinct from the discovery-only `ignore` noise filter. Discovery drops excluded repos into a separate `excluded` bucket; an explicitly targeted excluded repo warns and asks to continue interactively (default yes, then an offer to unexclude), and is skipped fail-safe under `--yes` or non-interactive runs so automation never silently installs into one.
- Added: A generated `.agents/skills/aw/SKILL.md` router skill package is now emitted during repository install. It allows Antigravity and other hosts to dispatch any workflow verb through `/aw` even when command shims are not natively supported.
- Fixed (BEHAVIOR CHANGE): `aw oc run A B` and `aw agy run A B` now run A before B. The order you ask for was recorded and then discarded when the queue was dispatched, so two independent plans in different Sets were run in alphabetical Set order instead, silently. In one measured run the maintainer asked for two plans in a specific order and the runner executed them in the opposite one, and the only way to notice was to compare event timestamps against the stored queue afterwards. The order you request is now authoritative among items that are equally ready. A declared `Item-Dependencies` prerequisite still wins, exactly as before: if a plan you named first must wait for one you named later, it still waits.
- Added: `aw oc integrate <id6>` and `aw agy integrate <id6>` (also spelled `aw oc run integrate <id6>` and `aw agy run integrate <id6>`), which recover a lane that already finished its work, passed its verification and finalized its plan but then failed to merge back to main. Before this, the only routes were a full agent re-run, which pays for work that was already done, or a hand merge outside the tooling, which leaves no record. The verb costs no agent turn. It does re-verify, deliberately: it runs the repository suite in your main checkout and puts the merge through the same gate an in-run integration uses, because a lane verified against yesterday's main is not verified against today's. A failing suite, a real conflict, or an uncommitted local change the merge would overwrite refuses the attempt, leaves main untouched and leaves the lane exactly where it was. The lane is read from the run's own record rather than guessed from the id, so a lane that was allocated under a second-attempt name is found and merged as itself.
- Changed: resuming a run now merges such a lane automatically, before it can consider spending an agent turn on it. This is not behind a flag, because the previous default was worse than doing nothing: a plain resume ignored the item entirely, while `--retry-incomplete` re-ran it from scratch and, because the finished lane still held its commits, allocated a SECOND lane and abandoned the first. That is measured, not hypothetical: one item in this repository accumulated three lanes across resumes and about forty dollars of finished work had to be recovered by hand from the third. A resume now merges the existing lane, reports that it did so with no turn spent, and if the merge cannot be made safely it says which item it held back and why instead of re-running it. `--retry-incomplete` still retries items that genuinely need another turn. Note the new cost: a resume with such a lane runs the suite once per lane before it dispatches anything, which is the right trade against a paid turn but is not free.
- Added: both runners now announce the order they will execute in, before the first agent session starts, and warn loudly when that order differs from the one you requested. The warning names both orders and, for each item that moved, why it moved, distinguishing a real declared prerequisite (expected) from an ordering tiebreak (the case worth a second look). The comparison is also recorded in the run's durable state and event log, so the order is auditable from the run record rather than reconstructed from timestamps. The wording is honest about what it can claim: for a selector that expands to many items (a Set id, `all`, `reviews`, or a file path) the order comes from the manifest, not from your typing, and the message says "requested order" rather than implying you typed it.
- Fixed: the run summary table (including `--prepare-only`, which is how you preview a run) showed the queue's frozen identity numbers under a `#` heading that read as sequence, so a careful preflight could show one order while the run executed another. The table now lists rows in execution order and shows both numbers in separate labelled columns: `Run` is the order the run will execute in, `Pos` is the stable identity that outcome and session filenames key on.
- Changed: the live event stream from `aw oc run` and `aw agy run` now says what the agent actually did, in aligned columns. Each line carries a tool class prefix (`read`, `write`, `edit`, `find`, `todo`, `diag`, `subagent`, `bash`) whose payload starts at one fixed column, so the stream scans as a table instead of a ragged list. An edit reports its real line counts (`+12, -3`), a write reports whether it created or overwrote the file and how many lines it wrote, and a task list reports transitions (which task finished and which started) instead of a bare item count. Paths are shown relative to the repository instead of absolute or stripped to a bare filename. The per-status glyph is kept alongside the new prefix, since outcome and tool class answer different questions. On a terminal that renders the geometric shape glyphs double width, a narrow safe prefix set is available so alignment stays exact.
- Added: verbosity tiers for that stream, on both runners and on both `start` and `resume`. The default keeps the operations that change your repository and hides file reads and searches, which do not. `-v` shows reads with the line range they read and searches with their hit count. `-vv` also shows diff hunks and the diagnostics a tool reported. `--quiet` and `--raw` are unchanged and take precedence, since they choose which renderer runs at all. The tier is recorded with the run, so a resume keeps the setting unless you pass a new one.
- Fixed: an error event from the child agent produced no output at all. The stream dropped the event silently, so a failure that the agent did report could look like nothing happening. Error events now render at every verbosity level, including the quietest.
- Fixed: `-v` was reserved as an abbreviation of a `--version` flag that neither runner actually had, so it was treated as a command name rather than an option. `aw oc run -v <selector>` failed with a confusing complaint about the selector, and `aw oc run -vv <selector>` failed differently. Both now work, in leading or trailing position. There is still no `--version` on the runners.
- Added: `/askme`, a workflow that puts the open decisions in front of you. It sorts a plan's open questions into what the repository itself can answer, what only you can decide, and what can genuinely wait; asks yours one interactive prompt at a time in plain English, with enough context to decide from the prompt alone and a labelled recommendation; and records each answer in the artifact that raised the question so it survives the session. Under a runner there is nobody to ask, so it records and defers instead of blocking.
- Fixed: `/askme` asked a question its maintainer could not understand, so its instructions now make an unreadable question fail before it is asked. Four changes, each from a measured failure. It must state what is going wrong before it offers you any options, because a question that describes only the proposed repair leaves you nothing to weigh the options against. It may no longer replace an internal name with a placeholder like "a pair of helpers": dropping a name now obliges it to say what the thing actually does, since a named thing can at least be looked up while an anonymous one cannot be pictured at all. It must check whether the plan or spec raising the question already states the rule for deciding it, and if so answer it rather than asking you to repeat yourself. And if you reply that you did not understand, including by typing your own answer instead of picking one, that is now treated as a broken question: it is thrown away and asked again, never recorded as your decision. The final checklist also gains one item that is deliberately not mechanical, asking whether a reader who has never opened the repository could restate the problem, the choice, and what each option would cost. The nine checks it already had were all the kind a machine could make, which is exactly how an unreadable question passed every one of them. That item is a self check, so it is honest about its limit: it cannot prove a question is clear, and only your reply can.
- Changed: an unresolved BLOCKING open question in a plan (`Blocking: yes` with `Status: open`) is now refused by `aw ipd lint` at EVERY checkpoint, not only at `pre-execution`. Previously a default lint reported such a plan as conforming, so a plan could be authored, handed over, and reported complete with a question its own author had marked load-bearing never actually asked. The refusal names the remedy: ask and record the answer, or set `Blocking: no` if it does not really block. Non-blocking open questions are unaffected and remain legal at every checkpoint, since that is the normal state of a plan in progress.
- Changed: `aw --help` and every subcommand group now list their subcommands in alphabetical order (display only; dispatch is unchanged).
- Changed: `aw <command> --help` now shows a fuller description of what each command does (inputs, outputs, key flags, and caveats), not just the one-line summary from the parent listing.
- Changed: dual-audience CLI output with canonical `aw.agent/v1` machine format. The earlier proposal for an automatic non-TTY hard cutover was retracted before release (2026-09-10, maintainer ruling, ttyflags `61qak-miw18` OQ-01): piped output remains human text, and machine output is obtained explicitly with `--agent` (machine JSONL) or `--json` (pretty structured). Three legacy byte forms are removed and are now `aw.agent/v1`: (1) piped `aw status` JSON, (2) the `render_agent_drift` TSV lines (`location<TAB>rule<TAB>detail`) that check/doctor-style commands printed, now the `diagnostics` array of a record, and (3) the `aw find`/`aw search` path lines (`path` / `path:line`), now `item` records terminated by a `summary` record. If you scrape `aw` output in a script, you MUST migrate: use `--agent` (machine JSONL) or `--json` (pretty structured) explicitly and parse JSON. There is no flag that restores the old bytes. The 0/1/2 exit classification is unchanged (0 clean, 1 findings, 2 cannot-run). See the migration guide (`docs/cli-migration.md`), the human guide (`docs/cli-human-guide.md`), the agent protocol reference (`docs/cli-agent-protocol.md`), and the normative contract (`docs/cli-output-contract.md`). This supersedes the retired `Drift`/`drift_exit_code` machine convention that spec `20260818-20yub-kis57-01` G6 previously mandated; `aw.agent/v1` is now the single canonical machine format.
- Added: a generated output-conformance harness (`tests/test_cli_conformance_matrix.py`, `tests/test_cli_quality_gates.py`, `tests/conformance_matrix.py`) that fails CI on any undeclared parser leaf and gates schema validity, human/agent fact parity, ANSI-free agent streams, deterministic bytes with reviewed goldens, ASCII-glyph accessibility fallback, truncation accounting, and per-leaf byte/token budgets.
- Fixed (BEHAVIOR CHANGE): `aw find research <status>` now returns the research documents that actually carry that status, which is roughly ten times as many as before. A research document records its metadata as YAML between `---` fences, while every other record type uses `- Key: value` bullets, and the selector understood only the bullet form. So for research the id, set, and status rules could never match anything and every research search quietly fell back to matching the FILENAME. That produced a short, plausible answer with nothing to tell you the metadata had never been read: `aw find research reference` reported 5 documents while 64 carried `status: reference`, and `aw find research archive` and `aw find research todo` reported none at all while 32 and 19 existed. Searching by a research document's id or set was filename-shaped in the same way. Expect noticeably larger result sets for these three kinds of research query; that is the correction, not a regression, and the counts above are what the repository held when the fix shipped. Nothing changes for any other record type: plans, specs, backlog, releases, reviews, prompts, walkthroughs, comms, and roadmaps resolve byte for byte as before, verified record by record across all 1642 of them. No command that MOVES or MODIFIES a file changes behavior either, which was checked rather than assumed: `aw archive`, `aw rename`, and `aw group` reach a research document by its id or its set, never by its status, and their output is identical before and after. The bullet form is still tried first everywhere, so no record that matched before matches differently now.
- Fixed: the mandatory execution contract in `templates/plans-README.md` (element 5) told executing agents to perform a hand-rolled terminal lifecycle move with `git mv` plus a manual `Status: executed` edit, which the `aw ipd finalize` post-transition gate and attribution linter (`IPD-M104`, `IPD-S406`) refuse. In an unattended run this caused an agent that completed all work to be rejected by the gate, revert the transition, and report `partial`, stranding its verified changes on an unintegrated lane. The obvious substitution (telling every agent to run `aw ipd finalize`) is also refused in a managed lane by `AW-LIFECYCLE-ROLE-001`, because the runner owns lifecycle transitions for isolated worker turns. Element 5 now separates the unconditional finalize obligation from the conditional owner (the runner finalizes in managed lanes; the executor finalizes only in unmanaged or manual runs), the review workflows now enforce the corrected contract, and a new gate-section lint rule (`IPD-M108`) refuses gates prescribing hand-rolled terminal moves. Downstream repositories do not need to rewrite historical executed plans (which are exempt from the lint), but should check pending plan gates to ensure they do not prescribe hand-rolled moves.
- Fixed: `aw commit` and `aw work begin` no longer refuse over a warning-level finding on the plan. They print the warning as a non-blocking note and continue, while still refusing over error-level findings.
- Fixed: managed sections in AGENTS.md (and native instruction files) could freeze after a tracked edit or overwrite unrecorded user edits. The installer section consent decision now explicitly handles four cases: (1) on-disk equals desired generator output adopts and re-records the hash, self-healing stale manifest records; (2) on-disk equals recorded hash performs normal refresh to desired; (3) on-disk differs from both preserves the user edition and emits a warning with the delete-and-reinstall remedy; (4) no recorded hash preserves the unrecorded user edition and emits a warning.
- Fixed: `aw backlog set <item> --status <s> --dry-run` and `aw specs set <spec> --status <s> --dry-run` previously ignored `--dry-run` and performed the change (a spec was even moved to another folder); both now preview only.
- Fixed: `aw backlog set <item> --status <s>` no longer deletes metadata lines it does not recognize (for example a custom field, and previously any field without its own workaround); the item now keeps them where they were in original order.
- Fixed: `aw backlog set <item> --status <s>` no longer deletes prose written between an item's metadata bullets and its `## Workflow history` heading, preserving existing report text in place.
- Added: `aw backlog set` gains `--gate-dir` to specify which repository tree its release gate is evaluated against, defaulting to `--dir` (the move tree).
- Fixed: `aw rename` and `aw group` now also rewrite inbound citations in review records and test files, keep short handles short, leave fenced code blocks and transcripts unmodified, and warn instead of rewriting when a legacy date-time prefix is shared across multiple records.
- Fixed: `aw uninstall` previously warned that deleting the leftover scaffolding was permanent and unrecoverable even when the user had committed everything they could commit, because it counted its own run-scratch README (a file it writes, never commits, and can always write again) as content at risk. That file no longer counts. It is still listed and still removed, any other file you put in that folder is still flagged, and the README itself is still flagged in the one case where git cannot bring it back.
- Fixed: a run no longer fails a finished item just because another command was briefly committing in the same checkout. Finalize now waits for a briefly held writer lock before refusing, and the runner re-attempts a lock contention refusal instead of failing the item.
- Fixed: on Windows, running `aw` with input redirected from `NUL` was treated as an interactive session, so `aw specs set ... --status approved` could record a human approval that nobody gave (writing an attributed `--by-human` provenance line into the spec's history and licensing execution), and a commit prompt could be printed; a real console is now required.
- Fixed: `--help` on the upgrade rehearsal subcommands and on `aw config unset` now explains what the command does, including that cleaning sandboxes only previews until you confirm; previously those screens showed a usage line and a flag list with no explanation.
- Fixed: a corrupt or unreadable run state file now makes `aw oc run` / `aw agy run` stop with a clear message naming the file and how to recover (start a new run; merged work is kept), instead of a crash traceback.
- Removed the `--follow-generated` run flag. It was never implemented and always refused. Plans created during a run are reported as next actions, as before.

## 1.3.0 (pending) - new conventions/features, internal install unification, and install-path fixes

Not yet cut. This MINOR collects the new user-facing conventions and features of this development cycle
(agent-comms, plan sets, readiness vocabulary, auto-parallel audit lanes), an internal
behavior-preserving install refactor, and the bug-fix / install-path corrections found by using 1.2.0
(previously staged for a separate 1.2.1 patch, now folded into this single release). Final release
scoping is confirmed at release-review.

- Fixed: the location-plus-token gate on lifecycle transitions is replaced by a plan-scoped live-holder check. Transitions (begin, finalize, orchestrator retirement) are now permitted anywhere provided no other live run holds the plan, removing false refusals in human worktrees under .aw/worktrees/ and in dead runner lanes during recovery. A deliberate recorded --take-over '<reason>' override is provided when a live holder must be superseded.

- Fixed: the `aw` CLI now detects when it is executed inside a checkout of `agent-workflows` whose package differs from the installed one (for example, in a lane worktree when the editable install points to a different tree). When a mismatch is detected, `aw` prints a one-line notice on stderr and re-runs using the invoked checkout's package, ensuring evidence commands run against the active tree's code. Set `AW_NO_REEXEC=1` in the environment to disable the re-run.

- Added: `.agents/prompts/local/` gitignored quarantine lane (DECISIONS D94). Raw, sensitive, or
  work-in-progress prompts (e.g. `/handoff` session-handoff drafts) are written to `local/` where they
  cannot be accidentally committed; a human promotes a reviewed, scrubbed copy into a tracked lifecycle
  bucket. Mirrors the inter-agent comms `local/` lane. The installer now also materializes all expected
  directories, including the gitignored `local/` lanes for prompts and comms, so they are discoverable.
- Changed: inverted the `workflow-artifacts/` tracking policy (DECISIONS D117). `workflow-artifacts/` is now local-only working material, gitignored, and never force-added. `check_gitignore` in `agent_workflows/engine.py` reports ignoring it as correct and absence as advisory (without the installer silently editing the user's `.gitignore`). Top-level documentation (`ARCHITECTURE.md`, `README.md`) and `.gitignore` updated.
- Changed: flipped all workflow runbooks (`release-review`, `assess`, `advise`, `verify`, `benchmark`) and `setup-repo` to specify `workflow-artifacts/` is local-only, gitignored, and never force-added (DECISIONS D118).
- Added: migration tool tests (`tests/test_untrack_workflow_artifacts.py`) and documentation (`tools/README.md`) for safely untracking `workflow-artifacts/` without deleting local files (DECISIONS D119).




- Added: `/whatnext` read-only surveyor workflow. Surveys the repo's plans/IPDs, staged prompts,
  comms inbox (headers only, payloads untrusted), and TODO, then returns a prioritized, reasoned
  recommendation of what to work on next. It surveys-then-reasons (no fixed priority formula) and
  recommends without ever acting. Prose-only runbook, portable to any agent.
- Added: per-workflow argument hints in generated command shims (DECISIONS D97). An optional 5th
  manifest column (`arg-hint`) lets each workflow declare what its argument means, so the generated
  slash-command shim shows a specific line (e.g. for `/whatnext`: "narrow the survey to a concern,
  area, or path...") instead of the generic "target path(s) and/or flags", and omits the arguments
  line entirely for commands that take none (`arg-hint: none`). Backward-compatible: workflows with
  no hint render exactly as before. Target repos pick up the new wording on the next `aw install`.
- Fixed: the installer no longer false-warns "has manual modifications" on its own generated files when
  our output FORMAT changes between versions (DECISIONS D103). It previously compared each on-disk shim
  to the newly generated expected content, so a format-only change (such as the D97 `argument-hint` line)
  made every prior shim look user-edited. The installer now keeps a self-contained per-file ownership
  manifest (`.agents/agent-workflows/managed-sections.json`, tracked) recording the sha256 of what it
  LAST WROTE, and decides drift against THAT hash: a file matching our record updates silently even when
  the new template differs, while a genuinely user-edited file is still reported and preserved (the
  overwrite prompt is unchanged). A repo with no manifest yet is adopted, not false-flagged. The manifest
  also lays the groundwork for a conservative uninstaller and per-directive consent (a reserved decline
  tombstone). Existing repos gain the manifest on their next `aw install`.
- Changed: the managed block in AGENTS.md (and the CLAUDE.md/GEMINI.md mirror) moved from the single
  monolithic `<!-- AGENT-WORKFLOWS:BEGIN -->`..`:END` block to a sectioned scheme (DECISIONS D104): an
  outer `<!-- aw:block -->`..`<!-- /aw:block -->` wrapper containing individually marked
  `<!-- aw:<slug> -->` sections, so each agent-workflows directive can be identified, updated, removed,
  and (via the D103 manifest) individually consented to or preserved when you edit it. Markers render in
  each file's own comment syntax (bare HTML in Markdown, `#`-prefixed in a `#`-comment file). Existing
  repos are CONVERTED in place on the next `aw install` with no human-visible content change and no
  duplicate block; the old markers are recognized but never re-emitted. Any hand-authored sibling block
  you keep in the same file (a different `NAME:BEGIN/END` block) is left untouched. This is the mechanism
  the per-directive-consent and token-economy work builds on; the current pointer is one `aw:pointer`
  section for now.
- Added: an untracked-file safety convention (DECISIONS D105). On install, agent-workflows adds a small
  managed block to your repo's root `.gitignore` (in `#`-comment `aw:block` syntax) that ignores any
  file named `*.untracked.*` / `*.untracked` and any directory whose name contains `untracked`. This is
  a passive, name-based escape hatch: name a sensitive or provisional file `notes.untracked.md` (or put
  it under a `*untracked*/` dir) and a blanket `git add`, the hooks, and the sanitizer will not stage it,
  even inside directories the lifecycle rules say to commit. The install also prints an honest notice
  that agent-workflows tracks IPDs/prompts/research by default and names the safety valves (the untracked
  naming plus the gitignored `.agents/prompts/local/` and `.agents/comms/local/` lanes), and warns about
  any files that ALREADY match the patterns but are git-tracked (with the `git rm --cached` remedy, since
  ignoring does not untrack). The block is identifiable and is removed by `aw uninstall`, leaving your own
  `.gitignore` lines intact. Existing repos get it on the next `aw install`.
- Changed: `aw uninstall` is now conservative and manifest-driven (DECISIONS D106). It removes only
  what agent-workflows installed (per the D103 manifest), PRESERVES any generated file you have edited
  (reporting it and, interactively, offering to show the diff and let you decide; `--force` removes it),
  strips only the managed blocks from AGENTS.md/CLAUDE.md/GEMINI.md/`.gitignore` (leaving your content and
  any hand-authored sibling block intact), and removes its own manifest last. It then OFFERS a deeper
  `.agents/` cleanup of the scaffolding it left behind, announcing how many files it would delete per
  directory, letting you list them or abort, and warning louder when files are not recoverable from git
  (untracked/uncommitted). New flags: `--dry-run` (report the full plan, change nothing), `--deep`
  (perform the deeper cleanup non-interactively), `--force` (also remove edited files, skip prompts).
  Tracked files are removed with `git rm`, and when done uninstall offers to commit ONLY the files it
  changed (never pushes). The separate `--undo` (roll back the last install from backups) is unchanged.
- Added (internal spec): a research/spec for delivering agent-workflows from outside a repo or via
  host-native skills (DECISIONS D107). This is groundwork, not a user-facing feature: it defines the
  delivery tiers (in-repo, packaged data path, host-native `.agents/skills/SKILL.md`, home-dir), a
  per-host probe protocol to prove whether each host actually resolves and follows out-of-repo content,
  and an upload-ready external-research prompt to gather that evidence. No external-delivery behavior
  ships yet; any build is gated on the probe results.
- Changed: the "ask self-contained questions" convention (GUIDING_PRINCIPLES P12) now also guides HOW to
  compose an interactive question, not just where the question set lives (DECISIONS D108, extending D100).
  It tells agents to give a compact, decision-ready synthesis (relevant facts, what changed, why a
  decision is needed, essential constraints/tradeoffs, a recommendation), to omit chronology/filenames/
  quotes unless essential, to keep it screen-sized, and specifically to NOT repeat or preview the choices
  the interactive tool already renders. The installer's AGENTS.md pointer gains a one-line reminder and
  both `/plan-review` variants clarify that their six-part question's "Options" item is satisfied by the
  tool's rendered choices (not restated in prose).
- Added (internal spec): a design spec for clean-delta contribution and artifact-tracking modes
  (DECISIONS D109). Groundwork, not a shipped feature: it defines two modes (the current tracked mode,
  and a clean-delta mode that lets you use agent-workflows in a repo you will PR upstream without adding
  any agent-workflows files to that repo, keeping your own artifacts in a sibling companion repo),
  chooses host-native skills as the primary delivery mechanism (a universal out-of-repo pointer is not
  viable across hosts), and decomposes the build into separate, gated per-phase IPDs starting with a
  conformance harness. No clean-delta behavior ships yet; it consumes and is grounded in the committed
  aw-delivery research bundle.
- Fixed: `/plan-review` (and the parallel `/plan-review-long`) no longer let the reviewer pad its final
  "reviewed / not reviewed" list with unrelated plans (DECISIONS D110). The scope ledger is now bounded to
  the plans you explicitly name plus any the project's own eligibility rules add; a plan that was never a
  candidate is an "incidental file" and is never listed; and the NOT REVIEWED section reads `(none)` when
  you reviewed a single target and skipped nothing, instead of enumerating the whole `.agents/plans/executed/`
  directory. Wording clarification only; the review logic is unchanged.
- Added: the IPD template now includes a `## Detailed Implementation Checklist (TODO)` section, a
  completion rule, and split-into-a-Set guidance (DECISIONS D111). Plans authored from the template now
  carry a tickable per-task checklist (with exact files/symbols and the literal verification command), and
  the execution gate requires every item to be checked AND independently verified before a plan may be
  claimed done or moved to `executed/` (STOP-and-report otherwise); it also advises splitting a large plan
  into an ordered Set of small, independently-verifiable plans. This markedly improves completeness for
  faster/weaker executing models, which have no external todo tool. Target repos get it on the next
  `aw install`.
- Added: a canonical IPD spec (`.agents/docs/specs/...-ipd-spec.md`) and a concise always-loaded directive
  in the managed AGENTS.md block requiring it (DECISIONS D112). Agents now have one authoritative "how to
  author and execute an IPD" reference (consolidating the template, the D111 checklist + completion rule,
  the lifecycle/status/commit conventions by reference), and the always-loaded pointer states the MUST
  explicitly so weaker/faster models follow it reliably. Target repos get the directive on the next
  `aw install`.
- Changed: the IPD template now carries TWO checklists (DECISIONS D114, extending D111): an execution
  checklist near the top (every action/decision/deliverable/validation) and a separate
  `## Validation and cross-check` checklist near the end whose items map 1:1 and require concrete evidence
  per item before reporting success, with an explicit "report incomplete/blocked/skipped/unverified work"
  rule. The completion gate now requires both checklists satisfied before a plan is done/`executed`, and
  the size guidance is sharpened (prefer <=5 major steps; avoid more than ~10 / 12-18 items; beyond that
  split into an ordered Set, coordinated by a `00` orchestrator IPD). Target repos get it on the next
  `aw install`.
- Changed: `/plan-review` (and `/plan-review-long`) now require, for an agent-executable plan, that the
  author included both the execution checklist and the end verification/cross-check checklist, and that the
  reviewer assessed both and confirmed the verification checklist is specific enough to catch a false
  "done" (DECISIONS D115, building on D114). A missing or weak checklist is a finding the reviewer fixes
  in place.
- Added: the canonical IPD spec now documents the two-checklist convention end to end, and a `00`
  orchestrator template is shipped alongside the IPD template (DECISIONS D116). Authors have one reference
  for the execution + verification checklists, the creator/reviewer duties, the size thresholds, and how to
  coordinate a split into a Set via a `00` orchestrator IPD (sequence, dependencies, completion criteria,
  cross-IPD validation). Completes the dual-checklist convention (D114-D116).
- Changed: producing workflows (`/assess`, `/assess-all`, `/incident`, `/migrate`, `/spec`) now end
  with a uniform closing report (DECISIONS D102): which artifact file(s) they created, with paths, or
  that they created none and WHY, plus concrete next steps. `/assess` also now reports the run-record
  path and handles the "assessed, nothing to propose" case explicitly. The shared convention lives at
  `.agents/workflows/assess/templates/closing-report.md`.
- Changed: the installer's interactive overwrite prompt is now clearer and stricter (DECISIONS D101).
  It reads `Do you want to overwrite it? [y/N/d/help]:` with a plain-English legend (Y = overwrite,
  N = do not, D = show differences, help), rejects unrecognized input and re-asks instead of silently
  treating it as "no", and accepts `y/yes`, `n/no`, `d/diff`, `h/help/?`. The stale-file delete prompt
  got the same validation. The safe default (preserve/keep), Ctrl-C abort, and `--yes`/non-interactive
  behavior are unchanged.
- Added: "ask self-contained questions" convention (DECISIONS D100, GUIDING_PRINCIPLES P12). When an
  agent poses a decision through an interactive prompt, the entire question set - the context needed
  to decide, the question, and the options - now belongs INSIDE the prompt, so a human can decide from
  the prompt alone. Reminded in AGENTS.md (every repo) and referenced from the question-asking
  workflows (plan-review, advise, spec, getting-started).
- Added: optional local-leaks backstop install via `/setup-repo` and agent awareness (DECISIONS D99,
  completing the leak-sanitizer Set). `/setup-repo` now asks (never auto-installs) whether to add the
  `local-leaks` pre-commit hook (default yes) and a CI backstop (default no) to your repo; the
  generated CI installs `agent-workflows` and runs the check. The `/assess local-leaks` lens now
  consumes the engine's machine-parseable `--agent` output instead of re-deriving findings in prose,
  and AGENTS.md now tells any agent to run `aw sanitize --agent` before hand-judging identifying-info
  leaks, even in a repo with no hook installed.
- Added: `aw sanitize --configure` interactive config wizard (DECISIONS D98). Walks you through
  the leak-sanitizer's allowlist, the IP and hostname toggles, and your never-committed personal
  hints, explains each control, shows a diff, and writes only on confirmation (re-runnable, safe,
  needs a terminal). Also hardened the minimal TOML parser it builds on: a config value containing
  a `]` (e.g. a `[a-z]` regex character class) is no longer silently dropped, a pre-existing bug
  that also affected hand-authored configs.
- Added: unified `agent_workflows.leak_sanitizer` engine and the `aw sanitize` alias (DECISIONS D96).
  One deterministic stdlib engine now backs every leak surface: it adds `--fix` (opt-in, interactive,
  never in the hook), an `--agent` machine-parseable mode, an off-by-default IP ruleset, a staged-blob
  scan mode, and FQDN hostname derivation, while `aw check-local-leaks`/`local_leaks` keep working
  unchanged (they re-export the engine; the D93 warn/fail split is preserved). Adopts and credits ideas
  from pubrun's `sanitize_paths.py`. New guiding principle: deterministic, no-judgment checks belong in
  agent-friendly scripts (with an `--agent`/`--llm` mode), not in token-burning LLM workflows.
- Added: `aw check-local-leaks` and the `/assess local-leaks` lens (DECISIONS D93). A first-class
  detector for maintainer/machine identifying info that must not appear in a public artifact
  (home paths, usernames, other local accounts, private repo names, hostnames, session ids) - the
  class ordinary secret scanners miss. One shippable engine (`agent_workflows/local_leaks.py`) feeds
  the CLI, the pre-commit hook, the tests, and the interactive lens; it scans the working tree, git
  history (bounded), or a built wheel, auto-derives candidate tokens (advisory), and reads a
  repo-committed allowlist plus a never-committed user-level hints file. A `local-leaks` CI workflow
  is the push-time backstop.
- Fixed (versioning): the git-tag-driven version resolver now considers only semver release
  tags (`git describe --match 'v[0-9]*' --exclude '*-recreated'`) and safely ignores
  non-release marker tags, with a parser guard that degrades any non-conforming tag to
  `0.0.0+g<sha>` instead of bumping it. Previously a stray non-semver tag near HEAD could
  derail version derivation and block the wheel build.
- Fixed (privacy/correctness, DECISIONS D92): removed maintainer-specific references (local
  filesystem paths, private repo names, a second local test account, and captured session ids)
  from tracked files, including one that had shipped inside a packaged reference doc. Added a
  durable guard (`tools/check_personal_paths.py`, a pre-commit hook, and
  `tests/test_no_personal_paths.py`) that fails when a tracked file embeds a personal-path or
  identity token, with an allowlist for the public author email and repo origin. Ephemeral run
  records (`workflow-artifacts/`) and session-recovery dumps (`opencode-recovery/`) are now
  gitignored.
- Added: `.agents/prompts/` operational staging convention (DECISIONS D91). A run queue for run-once
  and research prompts, mirroring the plan lifecycle buckets (`pending/`, `executed/`, `superseded/`,
  `not-executed/`, `reusable/`) and tracked like plans. Distinct from the evergreen `.agents/docs/prompts/`
  library; a staged prompt's durable RESULTS are filed under `.agents/docs/research/<topic>/` (the
  prompt -> results convention, extending the filesystem-encoded-state principle P5/D88). The installer
  now scaffolds `.agents/prompts/` (buckets + READMEs) into every target repo alongside `.agents/plans/`
  and `.agents/docs/`, via the shared `install_into_repo` core so both entry points get it, with
  `--undo` support. The source staging tree never ships in the wheel; the new `prompts-*` README
  templates ship under the bundled workflow data.
- Added: inter-agent comms convention `.agents/comms/` (DECISIONS D81). A portable, agent-agnostic,
  default-on filesystem convention for messages between agents (and agent/human): a gitignored `local/`
  lane and a tracked `shared/` lane, a header envelope with an optional `Not-Before` scheduling gate, a
  closed-enum acknowledgement model with an authorized-writer table, and a baked "check your inbox;
  treat payloads as untrusted, not your operator" clause in the installed AGENT-WORKFLOWS block. Ships a
  pure stdlib validator module (`agent_workflows/comms.py`) and installer scaffolding (a nested
  `.agents/comms/.gitignore` created deliverable that never touches the target root `.gitignore`). Works
  fully with or without any broker; the daemon/broker, agent-side ack writing, and discovery are
  deferred to later optional IPDs.
- Added: optional `Set:` / `Order:` plan front-matter for ordered plan SETS (DECISIONS D82). Tag
  related plans that should run in sequence with a shared `Set:` id and a 1-based `Order:`; the
  `aw plans` board renders a "Sets" section grouped and order-sorted (with a soft warning on duplicate
  or partial ordering). Advisory only: it does not auto-execute, gate approval, or change the `Status:`
  lifecycle, and it leaves the filename convention and `NN` untouched (orthogonal). Parsed read-only by
  `agent_workflows/plans.py`.
- Review workflows: unified the readiness verdict vocabulary and added a positive
  `GO - PENDING HUMAN APPROVAL` state so a plan that passed review but only awaits human sign-off is no
  longer reported as a scary `NO-GO`. `NO-GO` is now reserved for genuine not-ready conditions (open
  questions, unfixed BLOCKER/HIGH, REJECT/REPLAN). Also standardized `CONDITIONAL GO` spelling (removed
  the `CONDITIONAL-GO` hyphen variant). Applies to plan-review, plan-review-long, verify, and
  release-review; verify-execution keeps its own binary "truly executed?" GO/NO-GO (a different axis).
  See DECISIONS D80.
- Workflows: parallel read-only audit lanes now AUTO-ENGAGE (TRIAL) when a review has 2 or more
  independent units - a plan-review-long batch with 2+ eligible plans, or a release-review with 2+
  independent audit surfaces (DECISIONS D84). Defined once in `00-run-protocol.md` and inherited by both
  plan-review variants; the single-file `plan-review` stays serial by design. Lane safety rules are
  unchanged (read-only lanes; the coordinator is the sole writer and does synthesis, cross-unit conflict
  pass, interactive resolution, edits, and commits serially; release-review Sections 7/8/9 never
  parallelize). A `--parallel`/`--no-parallel` instruction can override the auto rule.
- Changed (internal, no user-facing behavior change except two intended fixes): unified the install
  orchestration on the single shared `install_into_repo` core (DECISIONS D83). `engine.run()` (the
  `install-workflows.py` / `aw run` path) now drives `install_into_repo` for the install STEPS instead
  of re-inlining a parallel sequence, so the two entry points can no longer drift. Intended fixes that
  fall out: the CLI install summary now lists migrated files (it silently omitted them before), and
  `aw install --yes` now overwrites a customized shim to match `install-workflows.py --yes`. The
  deliberately-terse `aw install all` batch path is unchanged.
- Fixed (metadata): the author email now matches across `pyproject.toml` and `CITATION.cff`
  (`gfariello@fariel.com`); they previously disagreed (release-review REL-002).
- Fixed (HIGH, install parity - DECISIONS D85): `aw install all` and `aw setup` previously STAGED the
  framework files in every configured repo but never offered to commit them, silently leaving a whole
  fleet dirty. All install entry points (`aw install`, `aw install all`, `aw setup`,
  `install-workflows.py`) now share one per-repo orchestration shell that installs, summarizes, AND
  offers to commit (auto-commits under `--yes`; prompts otherwise; on decline it tells you what is left
  staged and how to commit) - so no path leaves a repo silently dirty. Also finished the batch
  SystemExit-isolation fix in the legacy `engine.run()` multi-repo path (one bad repo no longer aborts
  the batch), made `--undo` rollback survive a corrupt install record, removed em dashes from `NOTICE`,
  corrected stale "3.8 floor" wording to the declared 3.9, and made `make version-file` sync the
  `index.md` version stamp.
- Fixed (install correctness, from an `/assess bugs` pass): (1) `install-workflows.py` / `engine.run()`
  now returns its computed exit code instead of always `0`, so a failed/aborted target repo makes the
  process exit non-zero. (2) `--undo` rollback now removes the installer's setup-artifact files
  (`.gitleaksignore`, the secret-scan CI workflow, and the `.agents/comms/` skeleton), which were
  previously left behind because they were not recorded in `.created-files.json`. (3) `aw install all`
  and `aw setup` now isolate a per-repo `SystemExit` (e.g. a directory conflict), so one failing repo no
  longer aborts the whole batch. Also: fixed an `Optional` type annotation, a preserved-customized-shim
  status tag (now `[preserved]` instead of the misleading `[no change]`), a silent install-record write
  failure (now warns), CSV outputs opened with `newline=""` (no double blank rows on Windows), a dead
  Makefile meta-target skip in the check runner, and short-secret redaction (short secrets are no longer
  nearly fully revealed in scan output).
- Fixed: the installer stamped the wrong version into target repos. `.agents/workflows/VERSION`
  was baked at `1.1.0` even in the `v1.2.0` release, and the installer copies that file into each
  target. The baked VERSION is now re-baked from the intended release version and committed before
  tagging (bake-then-tag), and a test guards against a stale/dev baked value. (The 1.2.0 PyPI wheel
  was unaffected; its version is resolver-computed.)
- (Pending) `aw install` now runs the full git-diagnostics pre-flight (parity with the
  deprecated installer), and the diagnostics no longer offer a no-op "git pull" for a repo that is
  merely dirty from untracked files and already in sync.
- Internal: fixed wall-clock-proximity flakiness in the plan-filename normalizer tests (they now use
  today-relative dates); no product behavior change.
- Fixed (bug): `aw plan-names` now recognizes the `specs`/`prompts` doc buckets - the shipped
  `normalize_plan_names.py` `DOCS_SUBDIRS` had drifted from the engine's; added a drift-guard test.
  (The rest of the docs/consistency pass that shipped alongside it is documentation-only; see below.)
- Docs/consistency pass (repo-wide `.md` audit, documentation-only; DECISIONS D79): corrected
  `RELEASING.md` first-PyPI-release fact (`1.2.0`, not `1.1.0`); synced the
  `.agents/workflows/index.md` version stamp to `VERSION` (`1.2.1`); added a DECISIONS erratum (D79)
  disambiguating duplicate `D22/D23/D24` numbers as `D22b/D23b/D24b` and fixed the affected
  `ARCHITECTURE.md` references; corrected `CONTRIBUTING.md` to the bake-then-tag release order; documented
  the `auto-approved` status in the plans READMEs; and assorted small reference/label fixes. (The one
  behavioral change from that pass, the `aw plan-names` bucket fix, is the separate "Fixed (bug)" bullet
  above.)

## 1.2.0 - first PyPI publish

This is the first release of `agent-workflows` published to PyPI. The project has been
git-tag-released since `v1.0.0` and used across multiple repositories before this publish, so
the PyPI history begins mid-story at `1.2.0` (continuing the existing `v1.0.0` -> `v1.1.0` tag
line) rather than at `1.0.0`. Numbering it `1.0.0` would make `1.0.0` refer to two different
trees (the existing git `v1.0.0` tag and a much newer PyPI build), which the project's
versioning decisions (DECISIONS D44/D50/D51/D74) deliberately avoid.

Highlights since `v1.1.0` (all backward-compatible, hence a MINOR bump):

- Release consent decision tree (close-out / release-candidate / full release) and a
  release-candidate version convention (`vX.Y.Z-rc.N`), with an rc-aware version resolver.
- A standing agent execution contract in the managed pointer block, plus enforcement in the
  plan-review workflows; MUST-mirror rules for private "brain"-dir plans and walkthroughs.
- Mirroring of the workflow pointer into existing `CLAUDE.md` / `GEMINI.md` so it reaches
  Claude Code and default Gemini.
- A new `data-modeling` assess lens and sharpened UX/data-modeling guiding principles.
- A `.agents/docs/` bucket standard (research / walkthroughs / specs / prompts / roadmaps);
  the reference prompt library and design specs were consolidated under `.agents/docs/`.
- A `/verify-execution` workflow and an `auto-approved` plan-readiness status.

## Earlier (git tags, not on PyPI)

- `v1.1.0`, `v1.0.0` - git-tagged releases prior to PyPI publication. See `git log` and
  `DECISIONS.md` for the full history.
