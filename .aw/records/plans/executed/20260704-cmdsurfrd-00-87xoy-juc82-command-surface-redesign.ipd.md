---
id: 87xoy-juc82
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/87xoy-juc82.jsonl; use `aw show 87xoy-juc82`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Command-surface redesign (`/assess <thing>`, `/advise <persona>`)

## Concern

usability / command sprawl (the toolkit has 34 commands and is growing)

## Scope

how workflows are exposed as commands; the installer's shim generation; the

## Status-Note

2026-07-04 (the `/assess` half; `/advise` half deferred to the advise workflow). See DECISIONS.md D31.

## Goal

Cap the top-level command surface as concerns and personas grow, without losing
capability. Collapse the 29 `/assess-<concern>` commands into a single parameterized
`/assess <thing>`, and (paired with the future `advise` workflow, the advise-workflow IPD) `/advise
<persona>`. Keep genuinely distinct workflows (release-review, plan-review, setup-repo,
scaffold, and future verify/list/etc.) as their own commands.

## Why

- 34 commands today, heading well past 100 if every concern and every future expert
  persona is its own command. That is unusable in a slash-command menu and violates
  KISS.
- The `assess` family already shares one body (the harness) selected by a lens; a
  parameterized command matches that architecture exactly.
- Argument-carrying commands work in OpenCode and Claude Code (`$ARGUMENTS`); tools
  without native commands use the read-and-execute fallback either way.

## Proposed design

1. **`/assess <thing>`**: one command; the argument names the concern (lens). The shim
   passes the argument to the harness, which resolves it to `assess/lenses/<thing>.md`.
   Examples: `/assess security`, `/assess prose`, `/assess compliance-readiness nist-800-171`
   (extra args flow through as scope/options).
2. **Bare invocation is an interactive picker.** `/assess` with no argument lists the
   available concerns (from the manifest) and asks which to run. This turns "must know
   the arg" into guided discovery and pairs with the harness's existing "if no lens,
   ask the user" behavior.
3. **Argument aliases / fuzzy match:** accept common short forms (`a11y` ->
   accessibility, `perf` -> performance, `deps`/`supply` -> supply-chain). Resolve
   case-insensitively; on an unknown value, show the closest matches and the picker.
4. **Manifest change:** the manifest gains a way to mark a workflow as "parameterized
   over a set" (the assess concerns), so the installer generates ONE `/assess` shim
   plus the catalog data, rather than one shim per concern. Concern lenses remain
   individually listed (they are the source of truth for the picker/catalog and for
   the toolkit-discovery IPD's `/list`).
5. **Cross-tool behavior:** OpenCode/Claude Code get the native `/assess <thing>`;
   other agents use "read and execute the assess harness with lens `<thing>`". The
   `AGENTS.md` pointer and the catalog (the toolkit-discovery IPD) preserve discoverability.

## The trade-off this accepts (and how it is mitigated)

Collapsing to one command **loses per-concern autocomplete** (typing `/assess-` no
longer enumerates the ~29 concerns in the menu). Mitigation: the bare-invocation picker
(step 2) and the `/list` catalog (the discovery IPD) restore discoverability better than
a per-concern menu did. This is the deliberate reason the discovery IPD should ship with or
before this one.

## Scope check

- Over-scope: do not redesign the core workflows' invocation or rename them; only the
  assess (and, via the advise-workflow IPD, advise) families collapse.
- Under-scope: discoverability must not regress - hence the dependency on the toolkit-discovery IPD.

## Dependencies / sequencing

- Pairs with **the toolkit-discovery IPD** - ship together or discovery first, so users can
  find the `<thing>` values.
- The `/advise <persona>` half depends on **the advise-workflow IPD** (the advise workflow) existing.
- Requires an installer change (shim generation + manifest parsing). Backward
  compatibility: decide whether to KEEP the old `/assess-<concern>` shims for one
  transition period or remove them on install (open question).

## Required validation

- Installer generates exactly one `/assess` shim (per tool) plus the catalog; the
  harness resolves an arg (and an alias) to the right lens; bare invocation triggers
  the picker; an unknown arg shows suggestions.
- Cross-tool: native arg works in OpenCode/Claude Code; fallback wording is correct.
- README/index/`Running a workflow (by tool)` updated to the new surface.

## Open questions

1. Command word: `/assess <thing>` (keep the verb) - confirmed direction. Same pattern
   for `/advise <persona>`?
2. Transition: on install, remove the legacy `/assess-<concern>` shims immediately, or
   keep them for a deprecation period alongside `/assess`? (Removing is cleaner;
   keeping avoids breaking anyone's muscle memory briefly.)
3. Aliases: maintain a small curated alias map, or rely only on fuzzy matching?

## Approval and execution gate

Proposal only. Approve/reorder before execution. It changes the command surface and the
installer, so it should be plan-reviewed and ideally sequenced with the toolkit-discovery IPD.

## Execution record (2026-07-04)

Executed the `/assess <concern>` half. Open questions resolved by the human:
- Q2 (transition): REMOVE the legacy per-concern shims on install (prune handles it).
- Q3 (aliases): curated alias map + case-insensitive fuzzy/closest-match.
- Sequencing: build the bare-invocation picker into the harness now (no discoverability
  regression) rather than waiting for the standalone `/list` catalog.
- Scope: `/advise <persona>` deferred until the advise workflow exists.

Changes: `install-workflows.py` (`is_concern_catalog_row`; skip per-concern shims; `assess`
shim body with concern-resolution + aliases + picker); `index.md` (single `assess` row,
`assess-<concern>` rows kept as the concern catalog, manifest note); `assess.md` harness
(concern-selection section); README + DECISIONS D31. Verified: 34 -> 6 shims per tool;
legacy shims pruned on re-run; lenses retained. Nothing else built or executed.
