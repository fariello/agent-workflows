# Troubleshooting

This document covers diagnosing a run that did not finish or did not pass. Every command here is
read-only and makes no writes.

## An incomplete run

Symptom: a run started but never reported complete.

1. Reconstruct the state from the ledger:

   ```
   aw runs status <run-id-or-path>
   ```

   This reports the reconstructed run and step state.

2. See which steps are runnable and which are blocked:

   ```
   aw runs show <run-id-or-path>
   ```

   The completion predicates show exactly which condition is not yet met (for example a
   verifier decision is missing, or a blocker is unresolved).

3. Check the evidence for the last step:

   ```
   aw runs evidence <run-id-or-path>
   ```

## A ledger that will not verify

Symptom: `aw runs verify-ledger` reports a broken chain or a sequence gap.

```
aw runs verify-ledger <run-id-or-path>
```

A broken link or a gap means a write was interrupted or the file was edited. Recovery truncates
the ledger to the last intact record; see [recovery.md](recovery.md).

## A capability shows unverified when you expected supported

This is by design when the evidence is missing, unproven, or expired. Render the support table
to see the reason (each unverified cell carries its reason in the registry). Re-run the host
probe to promote the capability with fresh evidence (see
[walkthroughs/host-probe.md](walkthroughs/host-probe.md)).

## Diagnosing startup instruction truncation with `aw doctor`

Some agent hosts enforce a startup byte cap across automatically loaded instruction files
(for example, Codex defaults to 32,768 UTF-8 bytes across the Git-root-to-working-directory
instruction chain). When eligible files exceed that cap, the host stops loading mid-file and
silently drops later rules.

Run `aw doctor` from the repository root or from a nested subproject working directory to
measure startup exposure without modifying any files:

```
aw doctor
aw doctor --json
aw doctor --agent --verbose
```

The `instruction_budget` evidence block reports eligible file paths in load order, raw on-disk
UTF-8 byte counts (preserving line-feed (LF) or carriage-return line-feed (CRLF) line endings
and multibyte characters), `aw_block_bytes`, `project_owned_bytes`, `effective_limit_bytes`,
`limit_state`, `excess_bytes` or `remaining_bytes`, `first_affected_file`,
`omitted_later_files`, and `primary_cause`. Output never prints private instruction prose or
unsanitized local home paths.

```mermaid
flowchart TD
    A["aw doctor runs probe_instruction_budget"] --> B{"Eligible file unreadable?"}
    B -->|Yes| C["Emit doctor.instruction-file-unreadable (warning, exit 1)"]
    B -->|No| D{"limit_state and byte total"}
    D -->|verified or estimated and total > limit| E["Emit doctor.instruction-truncation-risk (warning, exit 1)"]
    D -->|within limit, disabled, or unknown| F["Record instruction_budget evidence only (exit 0)"]
```

### Diagnostic rules

- `doctor.instruction-truncation-risk` (warning, exit 1): emitted when eligible startup
  instruction bytes exceed a `verified` or `estimated` host allowance. Names the first affected
  file, any omitted later files, the byte breakdown, and the `primary_cause`.
- `doctor.instruction-file-unreadable` (warning, exit 1): emitted when an eligible instruction
  file in the root-to-working-directory load chain cannot be read (for example due to
  permissions or invalid UTF-8). The probe records the sanitized path and operating-system
  error instead of crashing.

### Host-limit states (`limit_state`)

- `verified`: a readable host configuration file explicitly sets a positive byte cap (for
  Codex, `project_doc_max_bytes > 0` in `$CODEX_HOME/config.toml`, `$HOME/.codex/config.toml`,
  or repository-local `.codex/config.toml`).
- `estimated`: no explicit cap override was configured, so `aw doctor` evaluates against the
  documented Codex default of 32,768 UTF-8 bytes (`codex-cli 0.180.0`,
  `codex-rs/core/src/agents_md.rs`) and explains the assumption in `limit_source_note`.
- `disabled`: host configuration explicitly disables project instruction loading (for Codex,
  `project_doc_max_bytes = 0`). `aw doctor` records the state and emits zero truncation
  warnings (exit 0).
- `unknown`: the target host has no verified startup byte cap (for example Claude Code,
  Gemini, Antigravity, OpenCode, or Kiro). `aw doctor` reports measurable eligible files and
  byte counts without inventing a threshold or failing the installation (exit 0).

### Reproducing the 32,768-byte cutoff

Use `agent_workflows/walktest_baseline.py` to capture a full startup measurement snapshot or
slice a specific instruction file at the 32,768-byte boundary:

```
python3 -m agent_workflows.walktest_baseline --dir . --no-probe-hosts
```

To inspect the exact cutoff point (visible bytes, omitted bytes, last visible heading, first
omitted heading, and first omitted project heading) for `AGENTS.md` on LF or CRLF endings:

```
python3 -c "from pathlib import Path; from agent_workflows import walktest_baseline as wb; \
print(wb.measure_cutoff(Path('AGENTS.md').read_bytes()))"
```

### Distinguishing AW-managed overage from project-owned overage

Check `primary_cause` in the `instruction_budget` evidence block and in the warning detail:

- `aw_excess`: the Agent Workflows (AW) managed block (`aw_block_bytes`) exceeds the 8,192-byte
  AW target while project-owned bytes would otherwise fit within the host allowance.
- `project_owned`: the AW-managed block is at or below 8,192 bytes, and project-owned text
  outside `aw:block` (or additional nested/override instruction files) pushes `total_bytes`
  over the host allowance.
- `combined`: both `aw_block_bytes` (above 8,192 bytes) and project-owned text contribute to
  exceeding the host allowance.

### Remedies

- **AW-managed overage (`aw_excess` or `combined`):** upgrade or refresh the managed block
  with `aw install` (preview first with `aw install --dry-run`). Upgrading shrinks `aw:block`
  without moving or rewriting user-owned text outside `<!-- aw:block --> ... <!-- /aw:block -->`.
- **Project-owned overage (`project_owned` or `combined`):** shorten startup prose outside
  `aw:block` or relocate task-specific local instructions into linked on-demand documents
  referenced from `AGENTS.md`.
- **Intentional higher host allowance:** if the project genuinely requires more startup bytes
  on Codex, an operator may raise the known host setting `project_doc_max_bytes` in Codex
  `config.toml`. AW never modifies user host configuration automatically.
- **Unreadable file (`doctor.instruction-file-unreadable`):** fix file permissions or UTF-8
  encoding on the reported instruction file, then rerun `aw doctor`.

## A doc check fails

Run the documentation checks:

```
python3 -c "from agent_workflows import docs_check as c; from pathlib import Path; \
[print(f) for f in c.check_docs_dir(Path('docs'))]"
```

A finding names the file, the line, the check, and the message (a broken link, an unknown
`aw` subcommand, or an em/en dash in user-facing prose).

## Responsibility boundary

Diagnosis is read-only. Nothing here mutates the run, the ledger, or the repo. Recovery actions
are separate and documented in [recovery.md](recovery.md).

## Limitations

- The tools report WHAT is wrong deterministically. Deciding the fix, and applying it, is the
  operator's or the agent's job within the fence.
- Startup prefix byte caps and instruction-file discovery rules differ by host. `aw doctor`
  applies verified host-specific loading rules only where substantiated (Codex); unknown host
  caps are never invented, and an `unknown` limit state does not prove that a host loaded every
  file without truncation.
