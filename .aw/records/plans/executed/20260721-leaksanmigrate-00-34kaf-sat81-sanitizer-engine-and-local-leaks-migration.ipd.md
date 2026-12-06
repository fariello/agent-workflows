---
id: 34kaf-sat81
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/34kaf-sat81.jsonl; use `aw show 34kaf-sat81`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: comprehensive leak sanitizer engine + config, and migrate local_leaks onto it (Set: leak-sanitizer, Order 1)

## Concern

privacy/security tooling (deterministic leak detection + sanitization) + token-economy refactor

## Scope

a comprehensive stdlib sanitizer engine (`--check`/`--fix`/`--agent`, layered tracked+gitignored config with whitelist/blacklist and regex/glob rules, home/username/hostname/private-repo/session-id rulesets + off-by-default IP), and MIGRATING the already-shipped `local_leaks` (D92/D93) + its pre-commit hook + tests + the D94 quarantine lane onto it so there is ONE engine, no double-reporting. Order 1 of the `leak-sanitizer` Set (Order 2 = config wizard; Order 3 = agent/workflow rewire + optional setup-repo install).

## Goal

Establish ONE robust, deterministic, stdlib-only sanitizer engine that both detects (`--check`) and optionally rewrites (`--fix`) leak-class strings, driven by layered config, and fold the existing `local_leaks` (D92/D93) detection into it so there is a single source of truth (P8) with no double-reporting. This is the deterministic core that the config wizard (Order 2) and the agent/workflow surfaces (Order 3) build on.

Why it matters: (1) privacy - a public repo must not carry maintainer/machine identifiers (D92 shipped one to PyPI); (2) token economy (new principle, this IPD's driver) - deterministic checks that need no judgment belong in a robust script with a precise `--agent` output mode, NOT in an LLM workflow that burns tokens re-deriving them; (3) coherence - we currently have `local_leaks` (detect-only) and pubrun independently built `sanitize_paths.py` (detect + fix + hostname + IP); merging avoids two overlapping scanners that would double-report and drift.

Credit: the `--fix`, hostname-derivation, off-by-default-IP, and layered-config ideas come from pubrun's `sanitize_paths.py` (peer contribution). We keep its functionality and add an `--agent` mode + fold in our identity-leak rulesets (private repo names, session ids).

## Project conventions discovered (Step 0)

- Guiding principles: `GUIDING_PRINCIPLES.md` (P8 single source of truth; zero runtime deps - stdlib only; P10 safety - `--fix` must be safe/opt-in). No em/en dashes.
- Existing shipped code to MIGRATE (verified this session): `agent_workflows/local_leaks.py` (D92/D93 detection engine: fragment-assembled patterns, `git ls-files` working-tree scan, `run()`/`scan_*`, `--history`/`--wheel` modes, the WARN/FAIL severity split, `derive_warn_tokens`, `build_ruleset`, layered config loaders); the `check-local-leaks` CLI subcommand and its passthrough `_run_check_local_leaks` (`agent_workflows/cli.py:220, 938-951, 994-995`); the pre-commit hook `local-leaks` (`.pre-commit-config.yaml:37-42` -> `python3 -m agent_workflows check-local-leaks`); the `/assess local-leaks` interactive lens (`.agents/workflows/assess/lenses/local-leaks.md`); `tests/test_local_leaks.py` (21 tests); the wheel assertions in `tests/test_packaging.py` (`:84` module ships, `:131` no-personal-path-leak); the D94 `.agents/prompts/local/` quarantine lane (`create_setup_artifacts`). `local_leaks` ships in the wheel (packaged module).
- INVARIANT to preserve (D93): the WARN/FAIL severity split. Structural patterns (home paths, vc-home, private-repo, session-id, other-account, handle) are `fail` and fail the non-interactive gate (pre-commit + CI); auto-derived environment tokens (hostname, $USER/$USERNAME, git identity, sibling-dir names) are `warn`-only ADVISORY and NEVER fail CI (they stay deterministic; the lens surfaces them for a human). The migration MUST keep this split; do not promote warn tokens to fail without an explicit decision (see the hostname question, OQ4).
- Peer source reviewed (read-only, human-authorized): the pubrun `sanitize_paths.py` script - `--check`/`--fix`, `_HOME_ANY_RE` anchored home-path rule, hostname needles via `socket.getfqdn/gethostname`, IPv4/IPv6 regexes gated off by default, two-layer config (`.sanitize-allow.toml` tracked + `.sanitize-local.toml` gitignored), consolidated end-of-run report, scans STAGED blob content (`git show :<path>`) in the default (hook) mode.
- Packaging: the engine must ship as an importable `agent_workflows/` module (like `local_leaks.py`); `.agents/prompts/` etc. do not ship; templates do.
- Plans lifecycle: `.agents/plans/pending/` + `YYYYMMDD-HHMM-NN-<slug>.md`; IPD born `to-review`.

## Findings

| ID | Severity | Remediation Risk | Persona | Area | Finding | Evidence |
|----|----------|------------------|---------|------|---------|----------|
| E1 | MEDIUM | Low | maintainer | coverage | Our `local_leaks` detects home paths / usernames / private repo names / session ids (fail-tier), AND already auto-derives hostname + $USER/$USERNAME + git identity + sibling-dir names as WARN-tier advisory tokens (`derive_warn_tokens`), AND already has layered config (tracked `.agents/local-leaks-allowlist.toml` + gitignored user-hints JSON). What it LACKS: `--fix`, an `--agent` mode, an IP rule, a STAGED-BLOB scan mode (for the hook), and hostname as a hard FAIL rule (it is warn-only today). pubrun's tool has `--fix` + hostname-as-check + off-by-default IP + staged-blob scan but not our identity rulesets or warn/fail split. Neither alone is complete. Corrected per plan-review PR-001 (earlier draft wrongly said "NO hostname detection" / no layered config). | `agent_workflows/local_leaks.py:181-226` (derive_warn_tokens incl. hostname), `:118-178` (layered config); the pubrun `sanitize_paths.py` |
| E2 | MEDIUM | Medium | maintainer | duplication / drift | Shipping BOTH tools would double-report overlapping home/username matches and drift. There must be ONE engine (P8). | two scanners with overlapping home/username rules |
| E3 | MEDIUM | Low | agent / token economy | efficiency | Deterministic leak-checking that needs no judgment currently has no agent-tailored output mode; an LLM surface either re-derives it or parses verbose human output, burning tokens. | no `--agent`/`--llm` mode in either tool |
| E4 | LOW | Low | maintainer | correctness | pubrun's `--check` SKIPS binary blobs (`_looks_binary` = `\x00`); a leak inside a binary should still be FLAGGED (human decision). | the pubrun `sanitize_paths.py` `_looks_binary`/`scan_text` |
| E5 | LOW | Low | maintainer | safety | `--fix` auto-rewriting `/home/<any>/...` -> `~/...` inside code/test fixtures can change behavior. It must be OPT-IN and interactive-confirm by default (`--yes`/`--force` to batch), NEVER wired into the pre-commit hook. | pubrun lesson #2; hook risk |
| E6 | LOW | Low | maintainer | self-cleanliness | The engine ships in the repo; it must not bake leak literals into its own source (our `local_leaks` uses fragment-assembly; pubrun derives needles at runtime). Keep runtime-derivation / fragment approach so the engine file is self-clean. | `local_leaks.py` fragment note; pubrun runtime needles |

## Proposed changes (ordered, validatable; checkpointed)

| Step | Source | Change | Files | Remediation Risk | Validation |
|------|--------|--------|-------|------------------|------------|
| 1 | E1,E6 | Create the unified engine `agent_workflows/leak_sanitizer.py` (stdlib only, self-clean via runtime-derivation + fragment-assembly): rulesets = home-user, home-any (anchored, keeps tail), hostname (FQDN + node + short label, runtime-derived), private-repo names, session-id, plus IP (v4/v6) available but CONFIG-GATED OFF by default (human: permissive IP is fine, opt-in). Modes: `--check` (report, exit nonzero), `--fix` (rewrite; INTERACTIVE-confirm per file/match by default, `--yes`/`--force` to batch, `--dry-run`), and `--agent` (precise, concise, machine-parseable output for an LLM caller - one line per finding `path:line:rule`, no prose footer). Scan modes preserved from local_leaks: working tree, `--history`, `--wheel`; plus pubrun's staged-blob scan for the hook. FLAG matches in binary blobs too (drop the binary skip, E4). | `agent_workflows/leak_sanitizer.py` (new) | Medium | unit tests: each ruleset matches/does-not-match fixtures; `--fix` rewrites + is interactive unless `--yes`; `--agent` emits parseable lines; IP off by default; binary match flagged; engine self-scan clean |
| 2 | E1 | Layered config (RECONCILE with the existing `local_leaks` config, PR-003, no new competing file): `local_leaks` ALREADY references a tracked `.agents/local-leaks-allowlist.toml` (`local_leaks.py:122`, not yet created) + a gitignored user-hints JSON (`local_leaks.py:123`, `<config_dir>/local-leaks-hints.json`). The engine MUST adopt these SAME two config surfaces (renaming both together with a documented migration if a `leak-sanitizer` name is preferred, OQ3), not add a third. Extend the tracked file's schema to also carry `[rules] enabled`, `[ip] enabled`, and whitelist/blacklist entries each accepting regex OR glob OR literal, while remaining readable by the existing minimal-TOML reader (`_parse_simple_toml_lists`) or upgrading that reader in the same step. Missing config = safe defaults (home + identity fail-rules on; hostname warn-tier per the D93 split unless OQ4 changes it; IP off). Create the tracked allow file + `.example` (it does not exist yet). | `agent_workflows/leak_sanitizer.py`, the tracked allow file (create) + `.example`, the gitignored user config | Medium | tests: allow entry exempts a line; blacklist adds a scrub; missing config = safe defaults; the gitignored user file is not tracked; NO second competing allowlist file exists (grep shows one canonical tracked config) |
| 3 | E2,E3 | MIGRATE `local_leaks` onto the engine: make `agent_workflows/local_leaks.py` a thin shim that delegates to `leak_sanitizer` (or re-point `cli.py check-local-leaks` at the engine and keep `local_leaks` as a compatibility alias), so there is ONE code path and NO double-reporting. Preserve: the existing `check-local-leaks` CLI surface + exit codes (0 clean / 1 fail / 2 usage, `local_leaks.py:29`); the `cli.py` passthrough `_run_check_local_leaks` (`cli.py:938-951`); the WARN/FAIL split (advisory warns still never fail the gate, PR-002); and the clean-path positive confirmation line (`local_leaks.py:474`, assess-self-documentation S4). Update the `/assess local-leaks` lens (`.agents/workflows/assess/lenses/local-leaks.md`) to reference the unified engine (PR-004). The pre-commit hook keeps running `--check`; add the staged-blob scan mode for the hook. | `agent_workflows/local_leaks.py`, `agent_workflows/cli.py`, `.pre-commit-config.yaml`, `.agents/workflows/assess/lenses/local-leaks.md` | Medium | `aw check-local-leaks` still works (same 0/1/2 exit codes); pre-commit still blocks a planted leak; warns still do NOT fail the gate; the clean-run confirmation line still prints; the lens references the engine; no double-report; the repo tree stays clean |
| 4 | E2 | Migrate tests + packaging: fold `tests/test_local_leaks.py` onto the engine (or add `tests/test_leak_sanitizer.py` and repoint), keep the wheel-token assertion in `test_packaging.py`, assert `agent_workflows/leak_sanitizer.py` ships. Ensure the engine self-scan (no baked literals) is tested. | `tests/*`, `tests/test_packaging.py` | Medium | full suite green; the guard still catches a planted leak; wheel token-free + engine module ships |
| 5 | - | Docs/decision sync: DECISIONS entry (pin at execution) recording the unified engine + the deterministic-checks-into-scripts principle (D-... ); update `.agents/prompts/README.md` / CONTRIBUTING references from "check-local-leaks" to note the unified sanitizer; CHANGELOG 1.3.0. Add a GUIDING_PRINCIPLES line for the deterministic-checks principle. Add a TODO item to AUDIT all workflows for deterministic work that can move to agent-friendly scripts (with `--agent`/`--llm` modes). | `DECISIONS.md`, `GUIDING_PRINCIPLES.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `TODO.md` | Low | entries present; links resolve; no em/en dashes |

## Deferred / out of scope (with reason)

| Finding ID | Remediation Risk | Axis | Reason | Recommended later step |
|------------|------------------|------|--------|------------------------|
| n/a | Medium | complexity | The re-runnable CONFIG WIZARD (interactive setup that exposes existing config, explains pros/cons, walks whitelist/blacklist). Substantial interactive-UX + config-authoring work. | Order 2 of this Set (its own IPD), depends on this engine + config schema. |
| n/a | Medium | functionality | The AGENT/workflow rewire (thin orchestration consuming `--agent` output) + the OPTIONAL setup-repo install of the hook+CI (off by default) + making agents AWARE of the script even without hooks. | Order 3 of this Set (its own IPD), depends on this engine. |

## Scope check

- Over-scope: none. The wizard (Order 2) and the setup-repo/agent integration (Order 3) are explicitly deferred to their own IPDs. This IPD is the engine + config + migration only.
- Under-scope: the migration MUST NOT regress D92/D93/D94 (the leak guard, the hook, the quarantine lane) - all must still pass. Specifically it MUST preserve: (a) the working-tree + `--history` + `--wheel` scan modes; (b) the WARN/FAIL severity split (PR-002 - advisory auto-derived tokens never fail CI); (c) the `check-local-leaks` 0/1/2 exit codes and the clean-run confirmation line; (d) the two existing consumer surfaces the earlier draft omitted (PR-004): the `cli.py` passthrough and the `/assess local-leaks` lens; (e) ONE canonical tracked config file, not two (PR-003).

## Required tests / validation

- New `tests/test_leak_sanitizer.py`: per-ruleset match/no-match; `--fix` interactive-vs-`--yes`; `--agent` parseable output; IP off-by-default + opt-in on; binary-match flagged; config allow/blacklist/local-vs-tracked; engine source self-clean.
- Migrated guard: the pre-commit `--check` still blocks a planted leak; `aw check-local-leaks` unchanged exit codes; NO double-reporting.
- `tests/test_packaging.py`: wheel token-free AND `agent_workflows/leak_sanitizer.py` ships.
- Full suite `python -m pytest -q` GREEN; paste ACTUAL output (baseline 295 passed, 1 skipped; expect more with the engine tests, and the D92/D93 tests migrated not deleted).
- Cross-platform: engine derivation (hostname, $HOME, $USER/$USERNAME) degrades safely when a source is absent (CI matrix ubuntu/macos/windows).

## Spec / documentation sync

- DECISIONS (unified engine + deterministic-checks principle), GUIDING_PRINCIPLES (the principle), CONTRIBUTING (the sanitizer command), CHANGELOG 1.3.0, TODO (the workflow-audit follow-up).

## Open questions

- OQ1 (naming/shim): RESOLVED (human, 2026-07-21 plan-review). KEEP `aw check-local-leaks` working unchanged (continuity, hook + docs untouched) AND add a broader alias (`aw sanitize`, or `aw leaks`; final alias word pinned at execution) exposing `--check`/`--fix`/`--agent`. Lowest regression risk.
- OQ2/OQ3 (config location + filenames): RESOLVED (human, 2026-07-21 plan-review). KEEP the existing `local-leaks-*` names: adopt the tracked `.agents/local-leaks-allowlist.toml` (CREATE it; `local_leaks.py:122` already references it) + the gitignored user-hints JSON (`<config_dir>/local-leaks-hints.json`, `local_leaks.py:123`) as the ONE canonical config, and EXTEND that schema with `[rules]`, `[ip]`, and whitelist/blacklist entries (regex/glob/literal). No rename, no second file, no migration (satisfies PR-003 + P8). The gitignored user layer stays the per-user config; a repo-local gitignored variant can be added later if wanted but is not required now. Provide a `.example`.
- OQ4 (hostname tier - raised by plan-review PR-002): RESOLVED (human, 2026-07-21 plan-review). KEEP the D93 warn/fail split: hostname (and $USER / git identity / sibling-dir names) stays WARN-only advisory and does NOT fail CI by default; a config `[rules] hostname = "fail"` opt-in can raise it. Default CI/gate behavior is unchanged (a shared CI-runner hostname will not fail every build).

## Approval and execution gate

This IPD is a proposal. It MUST be reviewed and approved by a human before execution, and it is NOT auto-executed.

Execution contract (per `.agents/plans/README.md` and `AGENTS.md`): commit ONLY files changed by this plan, path-scoped (`git commit -m msg -- <path>`), never `git add -A`/`-a`, never push; `git add` new files first. When reporting tests, paste the ACTUAL runner output; never claim a pass not run. No em or en dashes in authored Markdown. STOP and report if execution exceeds this plan's scope. Never create or push a tag / Release / PyPI upload.

CHECKPOINTED EXECUTION: (1) engine + config; (2) tests for the engine; (3) migrate local_leaks/cli/hook onto it; (4) migrate tests + packaging; (5) docs/decision. Re-run the full suite at each checkpoint; pause and report if a checkpoint's scope grows (esp. the migration of shipped D92/D93 code).

Recommended next steps:
1. Review (optionally `/plan-review`). Resolve OQ1-OQ3. Pin the DECISIONS number(s) at execution.
2. On human approval, set `Status: approved` (+ `Approval:`), execute in checkpoints, validate, sync docs; commit path-scoped (no push).
3. Set terminal `Status: executed` and `git mv` to `.agents/plans/executed/`. Then Order 2 (wizard) and Order 3 (agent/install) IPDs follow.
