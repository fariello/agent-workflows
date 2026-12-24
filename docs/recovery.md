# Recovery and rollback

This document covers resuming an interrupted run, recovering a corrupted ledger, and rolling
back an update safely. The modules are `agent_workflows/run_recovery.py` and
`compat_migration.py`.

## Resume an interrupted run

```
aw runs resume <run-id-or-path>
```

`resume` reconstructs the run state and reports the steps it can resume. It refuses to resume a
step whose side effect was interrupted (it will not silently re-apply a half-done mutation).
Under the hood, `run_recovery.resume` inspects the ledger to determine which steps are safe to resume and reports any interrupted steps that require reconciliation; it does not evaluate or spend a retry budget on this path (`plan_retry` has no production callers today). Driver runs use their own retry substrate.

## Recover a corrupted ledger

If `aw runs verify-ledger` reports a broken chain from an interrupted write,
`RunLedgerStore.recover` truncates the ledger to the last intact record. This preserves every
verified record and drops only the torn tail. It never rewrites history.

## Roll back an update

An update is reversible in two DISTINCT kinds, and the tool distinguishes them:

- An ADAPTER rollback reverts the generated set and runtime adapters to the last compatible
  state. It is fully reversible with no data loss (it reuses the journaled move-not-copy engine,
  so records move back, they are not deleted).
- A DATA-SCHEMA DOWNGRADE is when the older version cannot READ data written by the newer
  version (for example newer run-ledger records). This is NOT a safe adapter rollback. The tool
  WARNS and REFUSES it by default rather than corrupting the future data; the data is left
  intact.

`compat_migration.CompatRollback.assess` classifies the rollback and returns the warnings; only
a pure adapter rollback is `safe`. See the walkthrough
[walkthroughs/rollback.md](walkthroughs/rollback.md).

## Recover an interrupted update

`CompatRollback.recover_interrupted` reuses the migration manager's status and resume to drive a
partial migration to completion without record loss. A completed or absent transaction is a
no-op.

## Roll back a pointer prose regression

If a compacted Agent Workflows (AW) managed startup block makes a mandatory rule harder for
fresh agents to discover or triggers an offline or live walk-test regression, restore the prior
working guidance for that rule through the supported generator while keeping diagnostics and
tests intact:

1. **Identify the regressed rule and prior wording.** Inspect the failing walk-test case and
   locate the prior working wording in Git history for
   `agent_workflows/engine.py::agents_pointer_prose` or in the frozen baseline snapshot
   `tests/fixtures/instrdiscovery/baseline_control.json`.
2. **Restore only the affected rule in the generator.** Edit
   `agent_workflows/engine.py::agents_pointer_prose` to restore the prior trigger or guidance
   for the affected rule (keeping both `aw` and `legacy` layout paths valid and using zero em
   or en dashes in user-facing prose). Do not delete or weaken `aw doctor` truncation
   diagnostics (`agent_workflows/instruction_budget.py`,
   `agent_workflows/doctor.py::probe_instruction_budget`) or any walk-test regression tests.
3. **Regenerate `AGENTS.md` and section records in the AW source repository.** Run:

   ```
   python3 -m tools.regen_agents_block
   python3 -m tools.regen_agents_block --check
   ```

   This rewrites only the `<!-- aw:block --> ... <!-- /aw:block -->` region of `AGENTS.md` and
   updates section hashes in `.aw/system/managed-sections.json` via `engine.merge_aw_block`.
   All user-owned prose before and after `aw:block` remains untouched, and native files such
   as `GEMINI.md` are not modified.
4. **Propagate to managed target repositories.** Run `aw install --dry-run` to preview, then
   `aw install` to update `AGENTS.md` (and existing native mirrors). `engine.merge_aw_block`
   preserves all user-owned prose outside `aw:block`, preserves locally edited managed
   sections with a warning, and honors prior section decline tombstones.
5. **Revalidate diagnostics and walk tests.** Run `aw doctor --json` and the walk-test and
   installation regression suites (`tests/test_walktest_offline.py`,
   `tests/test_doctor_instruction_budget.py`, `tests/test_instrdiscovery_install_upgrade.py`,
   and `tests/test_instrdiscovery_packaging_layouts.py`), then rerun the affected live
   walk-test cases via `python3 -m agent_workflows.walktest_live --mode compare ...` before
   accepting the restored wording. If restoring essential rule prose pushes `aw:block` above
   8,192 UTF-8 bytes, record the exact byte overage and remaining 32,768-byte headroom rather
   than disabling the diagnostic or regression tests.

## Release readiness (decision only)

The final release-readiness review aggregates the gates into a GO or NO-GO verdict
(`agent_workflows/release_readiness.py`). It NEVER tags, publishes, deploys, or pushes; those are
separately authorized actions (see `RELEASING.md` and the release-review workflow). The review
runs the canonical leak scan and all IPD lint phases for real, checks generated workflow drift,
documentation checks, workflow dispositions, capability freshness, benchmark invariants, the
changelog and versioning, the workflow artifact manifest, and the residual-risk sign-off, then
emits the verdict.

A gate whose input is absent (no `docs/`, no host matrix, no canonical `workflow.yaml` packages,
no workflow manifest, no `CHANGELOG.md`) is reported NOT-APPLICABLE, is never counted as passed,
does not force `NO-GO`, and is named in a WARNING line and as warning diagnostics. The `full_suite`
and `residual_risk` gates are never not-applicable. The accepted risk is that an input deleted by
mistake reads not-applicable, so review the WARNING line.

In a managed repository, manifest rows outside the toolkit's reviewed catalog (normally the
workflows the repository added itself, but also any toolkit row the running `aw` version does not
know, for example after a version skew between the installed tree and the CLI) are listed by name
as repo-local by the `workflow_disposition` gate and do not force `NO-GO`, so review that list,
while in the toolkit's own source checkout every command must carry a reviewed disposition.

Run the read-only report from the CLI:

```
aw releases readiness --suite-passed --residual-risk-signer <name>
```

The command never runs the full test suite itself and never invents human attestations:

- `--suite-passed` / `--suite-failed` (mutually exclusive): attests the outcome of a real full
  test suite run. If neither flag is passed, the `full_suite` gate fails with `full suite result
  not supplied` rather than claiming a red suite that was not run.
- `--residual-risk-signer NAME`: attests the human residual-risk sign-off. Without a signer, the
  `residual_risk` gate fails with `residual-risk sign-off missing`.
- `--agent` / `--json`: emits a canonical `aw.agent/v1` result record or structured JSON.

Exit codes are `0` on `GO`, `1` on `NO-GO`, and `2` when the command cannot run (such as a
non-project `--dir` or conflicting flags). The `artifact_manifest` row checks
`.aw/system/workflows/index.md` presence and consistency on disk.

## Responsibility boundary

The tool resumes, recovers, and rolls back deterministically, and refuses an unsafe downgrade.
The human authorizes a release; the review only decides GO or NO-GO.

## Limitations

- A data-schema downgrade is refused, not performed, unless the operator explicitly opts in with
  full knowledge that the future data will be unreadable by the older version.
