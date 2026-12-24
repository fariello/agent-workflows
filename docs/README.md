# agent-workflows documentation

This is the operator, author, and security documentation for the agent-workflows execution
runtime and host integration (awoptimize Orders 01-17). It describes the real system: exact
commands, their outputs, the limitations, and the responsibility boundaries between the tool,
the agent, and the human.

All host support and benchmark performance tables in these docs are GENERATED from their
evidence registries (the capability registry for support, the threshold policy for release
bars) so the documented prose can never claim more than the recorded evidence. See
`agent_workflows/docs_render.py`.

## Documents

- [Architecture](architecture.md): the layers, the data flow, and the module map.
- [Artifact lifecycles](artifact-lifecycles.md): how each record type is created and moves through its statuses, with flowcharts.
- [Authoring workflows](authoring.md): how to write a workflow and its validation predicates.
- [Skill selection](skill-selection.md): how a host discovers and dispatches a workflow.
- [Orchestration and isolation](orchestration.md): roles, isolation modes, and concurrency.
- [Evidence layer](evidence.md): the run ledger, provenance envelopes, and redaction.
- [Verification](verification.md): role contracts, verifier packets, and completion gates.
- [Benchmark](benchmark.md): the seeded corpus, metrics, release thresholds, and the repeatable offline and live startup-instruction walk test.
- [Host adapters](host-adapters.md): per-host adapters and the support table.
- [Model profiles](model-profiles.md): evidence-backed defaults, not universal claims.
- [Security](security.md): the hardened boundaries and their runbooks.
- [Troubleshooting](troubleshooting.md): diagnosing an incomplete or failed run, and diagnosing startup instruction truncation with `aw doctor`.
- [Recovery and rollback](recovery.md): resuming, recovering, rolling back updates safely, and rolling back managed pointer prose regressions.
- [Run analytics](run-analytics.md): the local cache, the offline report, the query surface, and the privacy boundary with its named detector blind spots.
- [CLI Output Mode Contract](cli-output-contract.md): dual-audience output modes, stream boundaries, and exit codes.
- [Concise reporting contract](reporting-contract.md): the portable default for model-authored user-facing prose, its overrides, and per-host delivery.
- [Technical writing standard](technical-artifact-writing.md): the installed standard for all technical text, how it is delivered, and how it relates to the reporting contract.
- [Human TTY guide](cli-human-guide.md): reading the styled interactive `aw` output at a terminal.
- [Agent protocol reference](cli-agent-protocol.md): parsing the `aw.agent/v1` machine format.
- [CLI output migration guide](cli-migration.md): moving scrapers to `--agent`, with the retracted automatic cutover noted (output format only; for repository upgrades see `migrate.md`).
- [Repository migrations (aw migrate)](migrate.md): user command reference for bare `aw migrate`, `aw migrate layout` (`aw migrate-layout`), `aw migrate metadata`, `aw install --migrate` / `aw setup --migrate`, and opt-in `artifact-ids` and `questions` subcommands (distinct from the 2.0.0 `--agent` scraper guide in `cli-migration.md` and the fleet scratch-clone runbook in `repo-migration-lifecycle.md`).
- [Repository migration lifecycle](repo-migration-lifecycle.md): repeatable isolate, test, bugfix, and promote runbook for migrating managed repositories to `.aw/`, metadata-v2, and `id10`.
- [Notifications](notifications.md): phone notifications, remote answers, channel setup, and verification.

## Operator walkthroughs

The walkthroughs reproduce a task end to end from a clean fixture, without reading
implementation internals:

- [Diagnose an incomplete run](walkthroughs/incomplete-run.md)
- [Inspect evidence](walkthroughs/evidence-inspection.md)
- [Run a host probe](walkthroughs/host-probe.md)
- [Recover an interrupted update](walkthroughs/recovery.md)
- [Roll back safely](walkthroughs/rollback.md)

## Responsibility boundaries (who is accountable for what)

- The TOOL enforces deterministic gates (schema, hash chain, role contracts, thresholds). It
  refuses fail-open: an unproven claim defaults to "unverified", not "supported".
- The AGENT performs the work inside the fence. It cannot self-verify, cannot mutate outside
  its declared scope, and cannot record human approval.
- The HUMAN grants approval, consents to destructive tools, and authorizes a release. No agent
  can synthesize a human decision.

## Limitations

- These docs cover the current-state system. A support claim is only as fresh as its evidence
  record; a stale record renders as "unverified", not "supported".
- The release-readiness review (see [recovery.md](recovery.md) and the release notes) produces
  a GO or NO-GO decision only. It never tags, publishes, deploys, or pushes.
