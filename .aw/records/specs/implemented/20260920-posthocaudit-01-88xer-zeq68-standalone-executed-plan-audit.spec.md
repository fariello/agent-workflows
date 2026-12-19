---
id: 88xer-zeq68
status: implemented
---
<!-- aw-managed: metadata lives in .aw/records/meta/88xer-zeq68.jsonl; use `aw show 88xer-zeq68`; agents read .aw/AGENT_QUICKSTART.md -->
# Spec: Standalone post-hoc audit of an executed plan

## Scope

This specification defines an operator-invoked `audit` verb that runs one independent skeptical verification turn on an already-executed Implementation Plan Document (IPD). The verb reuses the in-run verifier prompt and verification outcome schema, never modifies the finished plan document or its metadata log, and operates across the OpenCode (`oc`) and Antigravity (`agy`) host runners.

## Constrained-by

- `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` (`76hik-sih74`, `approved`, constrains this spec): Section 1.3's "Audit only" row routes run-ledger audits to `aw runs verify-ledger` or `aw <host> run resume`. This specification does not amend or contradict that row: that row audits a run ledger, whereas this verb audits a finished plan's claims. Section 6 states the boundary.

## Implemented-by

- `.aw/records/plans/executed/20260908-reverify-01-35zuz-baj30-run-the-existing-verifier-prompt-against-an-already-executed.ipd.md` (`35zuz-baj30`, OpenCode host binding and shared verifier-prompt audit mode)
- `.aw/records/plans/executed/20261116-reverify-02-52hoh-kes43-implement-aw-agy-run-audit-via-shared-audit-runner-helper.ipd.md` (`52hoh-kes43`, shared `agent_workflows/runner_shared.py::handle_audit_command` helper and Antigravity host binding)
- `.aw/records/plans/executed/20261207-auditc8fix-01-27sum-pek43-fix-audit-diff-basis-restore-88xer-zeq68-ac-8-tests-advance.ipd.md` (`27sum-pek43`, audit prompt `diff_basis` schema alignment with `AC-3` and behavioral `AC-8` delegation tests)

## 1. The gap, and why configuration could not close it

The repository ships an independent skeptical verifier: a second agent turn, in a fresh session, that audits an execution it did not perform. The function `agent_workflows/runner_shared.py::build_verifier_prompt` composes this prompt. Before this verb existed (measured 2026-09-20), `build_verifier_prompt` had exactly one production caller, inside `runner_shared.execute_item_core`'s execute path, plus five callers in tests.

Because of that single call site, the verifier could run only as turn two of an execution. Operators had no command to request a verification turn after execution completed. Three observed consequences followed in this repository:

1. A run executed with verification disabled could not receive an independent opinion later. On OpenCode, verification is disabled by default (`agent_workflows/runner_profiles.py::RUNNER_REGISTRY["oc"].validate_default` is `False`, resolving with `provenance="shipped-default"`), so most executed plans never received a verifier turn.
2. An item that stopped at `fail-gate` (legacy `substantially-complete`) because finalization refused is a primary case where an operator wants a second opinion before trusting the lane, yet no command provided one.
3. Lanes integrated by hand during recovery passed the test suite but never received an independent verifier turn, and operators had no command to add that signal afterward.

The OpenCode and Antigravity hosts intentionally use opposite verification defaults, which is why changing the default is not the fix. In `agent_workflows/runner_profiles.py::RUNNER_REGISTRY`, `oc` sets `validate_default=False` and `agy` sets `validate_default=True`, resolved through `agent_workflows/runner_shared.py::resolve_verification_decision`. Thus the in-run verifier defaults to off on OpenCode and on on Antigravity. That posture is a maintainer ruling (2026-08-31) implemented by plans `72pas-xoz18` and `56hip-xaj94`, and this specification does not change it. Enabling the in-run verifier would also do nothing for plans already in `.aw/records/plans/executed/`, which is the primary use case.

## 2. Is the verb wanted? (the question `42biy-nip61` reserved as blocking)

Yes. The maintainer resolved this question on 2026-09-10.

The economics were open when backlog item `42biy-nip61` was authored. The maintainer had measured that on a strong executor, the verifier added only minor nits for roughly 33 percent extra cost. In addition, an earlier plan review found that the historical base commit was unreachable for roughly 97 percent of executed plans and argued the feature had limited value.

The maintainer withdrew that objection on its premise, not on its arithmetic:

> I can ask an agent today "another agent claims to have fully completed abc123. Please verify all of
> its claims and the completeness of execution". It needs exactly no work to compare against.

and

> this had almost nothing to do with the specific case of something left unfinished because of a
> terminated `aw oc|agy run` and everything to do with my wondering if a plan or similar was actually
> executed faithfully and completely.

Therefore, the verb is not a run-recovery tool and must not be designed as one. It answers whether a finished plan was executed faithfully and completely using material that is always available: the plan's recorded claims and the repository's present state. The alternative it replaces is manual friction: opening a host session and prompting an agent by hand.

A second obligation accompanied the maintainer's approval. Every finding must land in a tracked backlog item or plan rather than only in a local report, enforcing the maintainer's standing rule that "no defect, gap, or issue may be found, raised, or noted without a minimum of at least one IPD or one backlog item per issue". The maintainer explicitly declined a report-only design. Section 5 codifies that carrier rule as a requirement of the verb.

## 3. What it may write (the immutability question)

The audit may fix code in place and commit path-scoped; it must never modify the finished plan record. The maintainer resolved this on 2026-09-10.

An apparent conflict had made this question blocking: requirement 4 of the shared verifier prompt instructs the agent to "fix them, re-run validation, and commit path-scoped ... Never push", while `AGENTS.md` forbids adding commits to a plan already in `.aw/records/plans/executed/`.

Re-reading the policy dissolved the conflict: the rule forbids modifying or adding commits to the finished plan artifact, and states to "close a post-execution gap with a new corrective IPD, not an in-place edit". The immutable artifact is the executed plan record, not the repository code it produced. Fixing code behind a finished plan is therefore permitted; only the finished plan document and its metadata log are out of bounds.

- **R-1.** The audit MAY modify code, tests, and documentation within the audited plan's declared scope, and MUST commit path-scoped through `aw commit`. It MUST NOT push.
- **R-2.** The audit MUST NOT edit, re-status, move, or add any commit to the audited plan document or its companion metadata log (`.aw/records/meta/<id6>.jsonl`). It MUST NOT append to any legacy `## Workflow history` section, tick checkboxes, or fill in `Observed evidence` blocks. A gap the audit cannot close with an in-scope fix MUST be closed by a new corrective IPD (or tracked backlog item per R-8).

No cost argument may waive R-2. Making finished work appear as though it had always been complete is the exact integrity failure the immutability policy prevents.

Cost evidence was measured on 2026-09-10 from `.aw/records/runs/*/state.json` (59 of 144 run records carried a numeric cost field, including 8 of the 12 most recent). Per-attempt medians were $11.10 for a `review` turn (n=185) and $18.50 for an `execute` turn (n=94). A small fix routed through a separate corrective cycle therefore costs roughly $29.60 versus roughly $11.10 for an in-scope fix inside the audit turn (about 2.7x). Bounds on that measurement: those figures are per attempt (retries cost more), an audit turn may run longer than a plan review because it inspects finished work (making $11.10 a floor), and 85 of 144 runs lacked a cost field (making this a sample rather than a census).

## 4. What it verifies against

- **R-3.** The audit's primary basis MUST be the plan's own recorded claims compared against the repository's present state. Because this basis is always available, the verb MUST NOT refuse an executed plan for lack of historical diff metadata.
- **R-4.** When reachable, the verb MUST offer a historical diff basis as corroboration in strict precedence order: an operator-supplied revision (`--base`, yielding `operator`), then a surviving `aw ipd begin` receipt's `base_head` (excluding `"unversioned"`, yielding `receipt`), then `none`. The run state and verdict MUST record which basis was used in a `diff_basis` field (`operator`, `receipt`, or `none`).
- **R-5.** A verdict computed with `diff_basis: none` means "the plan's claims are, or are not, borne out by the code, tests, and artifacts that exist now". It does not mean "the diff at execution time was correct". The audit prompt MUST state this distinction explicitly to the auditor rather than leaving it to inference.

Why a recorded baseline cannot be the primary design: re-measured across the repository at HEAD `4b8f22b5`, of 561 plans in `.aw/records/plans/executed/`, exactly 17 still had a readable begin receipt carrying `base_head` and 544 did not. This behavior is intentional: `agent_workflows/ipd_lifecycle.py::_complete_after_commit` unlinks the begin receipt under the comment `Consume the begin receipt (the transaction is cleanly complete)`. A receipt therefore survives only when finalization did not complete cleanly, making the surviving population both small and biased toward recovery cases. Three representative plans measured receipt-absent at that commit: `43qeb-fip42`, `72pas-xoz18`, and `56hip-xaj94`.

## 5. Where a verdict goes

- **R-6.** The driver MUST write the audit's run state (`state.json`) and machine verdict (`outcomes/01-<id6>-verification.json`) to a fresh run directory under the runs root (`.aw/records/runs/` in repository-backed projects). Because `.aw/.gitignore` ignores `records/runs/`, the verdict and session logs remain local and are not committed to permanent repository history. If the auditor turn exits without writing a valid verdict JSON, the driver MUST record `status: "no-verdict"` in `state.json`, print an error naming the session log, and exit nonzero (1).
- **R-7.** Each invocation MUST receive a distinct run directory so a later audit cannot overwrite an earlier verdict. Because `agent_workflows/runner_shared.py::new_run_id` formats `run-<UTC seconds>-<pid>`, two invocations from one shell within the same second collide (measured 2026-09-20). The implementation (`agent_workflows/runner_shared.py::mint_run_dir`) MUST therefore suffix (`-2`, `-3`, ...) and reserve the directory atomically with `mkdir(parents=True, exist_ok=False)`.
- **R-8.** For every defect, gap, or concern the audit reports, the audit prompt MUST instruct the auditor to file a tracked backlog item via `aw backlog new` and record the filed identifiers in the verdict's `findings_filed` list so the finding reaches tracked history that release gates can see. If filing fails, the auditor MUST still report the finding in the verdict (reporting outranks filing).

What R-7 does and does not achieve: because an operator invokes the verb on demand, nothing prevents an operator from running a second audit on the same plan. The achievable guarantee is narrower: a second audit cannot overwrite or hide an earlier audit's run directory, and any backlog item filed by an earlier audit remains in tracked history.

Two alternative verdict destinations were rejected:

- **The reviews tree (`.aw/records/reviews/`):** Storing verdicts there would make them tracked and citable, but `agent_workflows/review_findings.py::SUBJECT_TYPES` is the closed pair `("ipd", "spec")`, and any other value triggers parse errors `REV-M101` or `REV-M102`. Filing there would either mislabel a post-execution verification as an `ipd` pre-execution review (different actor and lifecycle point) or require amending both the closed vocabulary and per-type checker resolution.
- **The plan's own history (`## Workflow history` on legacy plans or `.aw/records/meta/<id6>.jsonl`):** Although tracked and append-only, appending to an executed plan or its metadata log violates R-2's immutability rule.

## 6. Surface: which noun, and which host

- **R-9.** The verb MUST be `audit <id6>` (where `<id6>` is the target plan's stable artifact identifier), declared on the host runner's own parser and invoked as `aw <host> run audit <id6>`, alongside the existing out-of-band verbs `stop` and `integrate`. The command MUST accept `--repo <path>`, optional `--base <rev>`, and `--isolate-worktree` / `--no-isolate-worktree` (defaulting to isolated).
- **R-10.** The verb MUST be declared and implemented on both hosts in this specification's scope (`aw oc run audit` and `aw agy run audit`, including CLI aliases `aw antigravity run audit` and `aw agy runipd audit`) through one shared parser declarator (`agent_workflows/runner_shared.py::add_audit_parser`) and one shared orchestrator (`agent_workflows/runner_shared.py::handle_audit_command`). Each host driver (`agent_workflows/runners/oc.py::handle_audit_command` and `agent_workflows/runners/agy.py::handle_audit_command`) supplies only its host labels, resolved launch options, and fresh-session turn launcher. (Historically, `35zuz-baj30` implemented OpenCode only and had Antigravity exit 2; `52hoh-kes43` lifted orchestration into `runner_shared.py` and wired Antigravity.)
- **R-11.** The token `"audit"` MUST appear in each driver's implicit-start shim subcommand set. An unregistered first token is rewritten into `start <token>`, which would misinterpret a bare `audit <id6>` as starting an execution queue with `audit` as a selector. Refusing an invalid or non-executed target MUST return exit code 1 with a stderr message (never a traceback) and MUST NOT mint a run directory.

Rejected command surfaces:

- **`aw runs audit`:** In `agent_workflows/cli.py`, `aw runs` self-describes as "the READING half of the run surface ... Read-only, with FIVE exceptions, named rather than counted", and that prose has already drifted three times as exceptions accumulated. Launching a model turn and writing a verdict is not read-only, so adding a sixth exception is the wrong direction.
- **`aw run audit`:** `aw run` is "the WRITING half of the run surface", whose ledger verbs (`init`, `start`, `record`, `cancel`, `finalize`) perform deterministic bookkeeping without launching an agent turn.
- **Why the host runner noun fits:** `audit` launches a host agent turn, which is what `aw <host> run` owns, and `stop` and `integrate` establish the precedent for out-of-band verbs that touch no queue.

Boundary against `76hik-sih74` Section 1.3: that specification's "Audit only" row routes to `aw runs verify-ledger <run-id>` or `aw <host> run resume <run-id>` because run-ledger verification is a run-state operation. Both commands audit a run's hash chain, evidence envelopes, and resumable steps. `aw <host> run audit <id6>` audits an executed plan's claims, requires no run ID, and works when run records are absent or the plan was executed by hand. The two surfaces are disjoint.

### Audit execution flow

The normative requirements in Sections 4 through 8 define the following execution and refusal flow (the text above and below is authoritative if any label is summarized):

```mermaid
flowchart TD
    Start["Invoke aw (host) run audit (id6)"] --> Resolve["plan_audit_target: resolve plan"]
    Resolve --> Found{"Plan exists?"}
    Found -->|No| RefNotFound["Refuse: audit-plan-not-found (exit 1, no run dir)"]
    Found -->|Yes| ExecDir{"Plan in executed/?"}
    ExecDir -->|No| RefNotExec["Refuse: audit-plan-not-executed (exit 1, no run dir)"]
    ExecDir -->|Yes| Basis{"Select diff_basis"}
    Basis -->|"--base given"| BasisOp["diff_basis = operator"]
    Basis -->|"Surviving begin receipt"| BasisRec["diff_basis = receipt"]
    Basis -->|"Neither"| BasisNone["diff_basis = none"]
    BasisOp --> Mint["mint_run_dir (atomic mkdir, suffix on collision)"]
    BasisRec --> Mint
    BasisNone --> Mint
    Mint --> Prompt["build_verifier_prompt(..., audit=True)"]
    Prompt --> Iso{"--isolate-worktree? (default yes)"}
    Iso -->|No| Launch["Launch fresh-session auditor turn in shared checkout"]
    Iso -->|Yes| Alloc{"Allocate worktree succeeds?"}
    Alloc -->|No| RefIso["Refuse exit 1 (no fallback to shared checkout)"]
    Alloc -->|Yes| LaunchIso["Launch fresh-session auditor turn in isolated lane"]
    LaunchIso --> Preserve["Preserve lane and report branch/path (never tear down, never auto-integrate)"]
    Launch --> ReadVerdict{"Valid verdict JSON written?"}
    Preserve --> ReadVerdict
    ReadVerdict -->|No| NoVerdict["Record status=no-verdict in state.json (exit 1)"]
    ReadVerdict -->|Yes| Done["Record status=audited and verdict in state.json (exit 0)"]
```

## 7. The one-composer rule

- **R-12.** The audit MUST reuse `agent_workflows/runner_shared.py::build_verifier_prompt` and the existing verification outcome JSON schema, extended additively only with the audit-specific `diff_basis` and `findings_filed` fields. A second independent verifier prompt or a separate incompatible outcome schema is forbidden.
- **R-13.** The audit rendering MUST be a mode (`audit: bool = False`) of `build_verifier_prompt`. Because `audit` defaults to `False`, the in-run verifier prompt rendering MUST remain byte-identical before and after.
- **R-14.** In audit mode (`audit=True`), the prompt MUST preserve Requirements 2 (`Evidence Table`), 3 (`Run and Verify Test Suite`), and 4 (`In-Scope Fixes`, including path-scoped `aw commit` and `Never push.` per R-1) verbatim from the in-run rendering. The audit mode differs from the in-run rendering only in these specific ways:
  1. **Header and in-run-only omissions:** Uses the audit title and `Audit Run ID`, adds the `Diff basis available to you` line (including the R-5 explanation when `diff_basis` is `none`), and omits in-run-only blocks that do not apply to an already-executed plan (`Execution Outcome JSON`, `Recorded Human Answers`, the runner-owns-lifecycle notice, and in-run Requirement 6 on `VERIFIED_SPLIT`).
  2. **Requirement 1 replacement:** Replaces the working-tree-diff instruction with the claims-versus-present-state audit instruction of R-3 and optional diff-basis corroboration of R-4/R-5.
  3. **Requirement 5 additive outcome fields:** Extends the verification outcome JSON template with `"diff_basis": "receipt|operator|none"` (R-4) and `"findings_filed": []` (R-8).
  4. **Added Requirements 6 and 7:** Appends the R-2 plan-document immutability prohibition (Requirement 6) and the R-8 durable backlog-carrier obligation (Requirement 7).

Why one composer: backlog `42biy-nip61` and plan `68nec-ber27` record that two independent verifiers drift until neither can be trusted. That drift had already occurred once before `rununify` collapsed the prompts: OpenCode and Antigravity previously carried separate 68-line verifier prompts differing in 26 lines, and the Antigravity copy lacked any push prohibition while instructing the agent to commit.

## 8. Tree isolation

- **R-15.** The audit turn MUST NOT run in the shared primary checkout by default. It MUST allocate an isolated git worktree through the existing `worktree_lease` machinery (`allocate_isolation_worktree`, matching execute turns on both hosts). An operator MAY opt out explicitly with `--no-isolate-worktree`. If isolated worktree allocation fails while isolation is enabled, the verb MUST refuse (exit 1 with a message naming `--no-isolate-worktree`) and MUST NOT fall back to the shared primary checkout or launch a turn.
- **R-16.** The verb MUST NEVER tear down the allocated audit lane, even on failure or missing verdict (`teardown_isolation_worktree` is destructive and unsafe on a lane that may hold in-scope fixes). The driver MUST preserve the lane, record its branch and path in `state.json`, and print them so the operator can inspect and then integrate or discard the lane.
- **R-17.** The verb MUST NOT auto-integrate its own lane. Any in-scope code fix behind a finished plan requires operator review on its own merits before integration.

Primary versus secondary guard: the immutability guarantee for the finished plan record rests primarily on R-2 (explicit prompt prohibition), with tree isolation (R-15) serving as a contention control and secondary boundary. Making the worktree read-only was rejected as the primary guard because it would silently block the in-scope fixes that R-1 explicitly authorizes.

## 9. What this specification deliberately does not decide (non-goals)

- **Per-host in-run verification defaults:** OpenCode (`False`) and Antigravity (`True`) differ by design (Section 1), owned by plans `72pas-xoz18` and `56hip-xaj94`. Untouched here.
- **The `--validate` flag on Antigravity:** Reclassified from evidence to a separate defect tracked by backlog `26ciw-yok13` (since closed as `done`); registering in-run flags is outside post-hoc audit scope.
- **Per-role model selection for the auditor:** The audit reuses the configured verifier launch profile (`verify_with` / `roles["verify"]` per plan `82zeg-mic81` and implemented spec `43hub-hab25`) rather than inventing a separate model-selection mechanism.
- **Additional host runners beyond `oc` and `agy`:** This specification specifies the two-host contract (`oc` and `agy`) constrained by `76hik-sih74`. Parity for later host runners (such as `kiro` and `codex`) is outside this specification's scope and belongs to their respective host-runner specifications.
- **Re-auditing historical plans:** Deciding whether and when to spend tokens auditing past executed plans is an operator choice, not part of specifying the verb.

## 10. Acceptance criteria

Each criterion below maps to the requirements it verifies and names concrete observable evidence.

- **AC-1 (Covers R-6, R-9):** Invoking `aw oc run audit <id6>` or `aw agy run audit <id6>` against a plan in `.aw/records/plans/executed/` launches one fresh-session turn (`attempt_no=1`, no resumed session), writes `state.json` (`kind="audit"`, `queue[0].status="audited"`) and `outcomes/01-<id6>-verification.json` under a new run directory, and exits `0`.
- **AC-2 (Covers R-9, R-11):** Invoking `audit` on a plan outside `executed/` refuses with code `audit-plan-not-executed`, and invoking `audit` on an unknown `<id6>` refuses with code `audit-plan-not-found`. Both print an operator message to stderr with exit code `1`, raise no Python traceback, launch no turn, and create no run directory.
- **AC-3 (Covers R-3, R-4, R-5):** `plan_audit_target` and `handle_audit_command` enforce strict `diff_basis` precedence (`--base` -> `operator` over surviving begin receipt `base_head` -> `receipt` over `none`), record `diff_basis` in `state.json`, accept `none` as a normal outcome (exit `0` when a verdict is written), advertise exact schema `"diff_basis": "receipt|operator|none"` in the rendered audit prompt, and include the R-5 explanation in the prompt when `diff_basis` is `none`.
- **AC-4 (Covers R-2):** After an audit run completes, the audited plan file under `.aw/records/plans/executed/` and its companion metadata log under `.aw/records/meta/<id6>.jsonl` remain byte-identical to their pre-audit contents, verified by test.
- **AC-5 (Covers R-6, R-7):** Two audit invocations executed within the same second from the same process produce two distinct run directories under `.aw/records/runs/`, preserving both verdicts without overwriting.
- **AC-6 (Covers R-1, R-2, R-8, R-14):** The rendered audit prompt carries the R-2 plan-immutability prohibition (Requirement 6), the R-8 `aw backlog new` carrier obligation and `findings_filed` field (Requirement 7 and Requirement 5), replaces Requirement 1 with claims-versus-present-state instructions, omits `Execution Outcome JSON`, and preserves Requirements 2, 3, and 4 (including `aw commit` path-scoped instructions and `Never push.`) verbatim from the in-run prompt.
- **AC-7 (Covers R-13):** Calling `build_verifier_prompt` with default arguments (`audit` omitted) or `audit=False` on both `oc` and `agy` produces output byte-identical to `runner_shared.build_verifier_prompt(..., audit=False)`.
- **AC-8 (Covers R-12):** Behavioral delegation tests (compliant with Guiding Principle P16, using spy/mock delegation rather than AST or source inspection) prove that the `oc` and `agy` host `build_verifier_prompt` wrappers forward calls, host labels, and `audit`/`diff_basis` arguments directly to `agent_workflows/runner_shared.py::build_verifier_prompt` without duplicating prompt composition.
- **AC-9 (Covers R-9, R-10):** Both hosts (`aw oc run audit` and `aw agy run audit`, including `aw antigravity run audit` and `aw agy runipd audit`) declare identical CLI flags via `runner_shared.add_audit_parser` and execute through `agent_workflows/runner_shared.py::handle_audit_command` supplying only host labels, launch options, and fresh-session turn launchers.
- **AC-10 (Covers R-11):** `"audit"` is registered in both `oc` and `agy` drivers' implicit-start shim sets, verified behaviorally by invoking bare `audit <id6>` even when a pending Set named `audit` exists and asserting `run_queue` is never called and a refused invocation creates no run directory.
- **AC-11 (Covers R-15):** By default, `handle_audit_command` allocates an isolated worktree via `allocate_isolation_worktree` and runs the audit turn there; passing `--no-isolate-worktree` skips worktree allocation and runs with `work_dir=None`; if `allocate_isolation_worktree` raises while isolation is enabled, the verb exits `1` with an error naming `--no-isolate-worktree` and does not launch a turn.
- **AC-12 (Covers R-16, R-17):** `handle_audit_command` never calls `teardown_isolation_worktree` or any lane-integration helper on success or failure; the isolated worktree remains on disk, its branch and path are persisted in `state["audit"]["lane"]`, and `lane preserved:` is printed to stdout.
- **AC-13 (Covers R-6 failure path):** If the auditor turn exits without writing a valid verdict JSON to either the run directory or the worktree-relative verdict path, `handle_audit_command` marks `queue[0].status = "no-verdict"` in `state.json`, prints an error naming the session log to stderr, and exits `1`.

## 11. Compatibility, failure modes, and honest limits

### Compatibility and irreversible commitments

- **Existing executed plans:** Fully compatible. Plans without a surviving begin receipt (the vast majority of historical executed plans) audit cleanly under `diff_basis: none`, and neither the plan file nor its metadata log is modified.
- **Existing in-run verifiers:** Byte-identical when `audit=False` (default); existing verification outcome JSON consumers continue to read the same required keys while ignoring additive `diff_basis` and `findings_filed` fields.
- **Hard-to-reverse public/operator commitments:** The CLI grammar (`aw <host> run audit <id6> [--base <rev>] [--isolate-worktree|--no-isolate-worktree] [--repo <path>]`), the refusal codes (`audit-plan-not-found`, `audit-plan-not-executed`), and the additive JSON outcome keys (`diff_basis`, `findings_filed`) are stable operator and test contracts once shipped; changing or renaming them is a breaking change.

### Security and failure modes

- **No shell injection from `--base`:** The driver passes `--base` only as descriptive text in `diff_basis_detail` to the auditor prompt; it never interpolates `--base` into a driver shell command, and the prompt warns that `--base` is operator-supplied and unverified by the repository.
- **Leak containment:** Verdicts and session logs live under gitignored `.aw/records/runs/` (R-6), preventing local paths or session transcripts from entering git history.
- **Failure containment:** Unknown/non-executed targets exit `1` before minting a run directory (AC-2); worktree-allocation errors exit `1` without touching the primary checkout (AC-11); missing verdicts exit `1` with `status: "no-verdict"` and preserve the lane and session log for inspection (AC-12, AC-13).

### Honest limits

- **Model opinion, not deterministic proof:** An audit verdict is a non-deterministic model assessment against present repository state. It complements, and does not replace, deterministic test suites and `aw check` / `aw ipd lint` gates.
- **Prompt-enforced boundaries (Guiding Principle P15):** R-1 (scope-only edits, path-scoped commits, never push), R-2 (do not modify the audited plan document or its metadata log), and R-8 (file a backlog item for every reported finding) are enforced by explicit instructions in the auditor prompt, not by a deterministic post-turn gate inside `handle_audit_command`. Because R-15 isolates the turn in a worktree by default and R-16/R-17 preserve the lane without auto-integrating it, the operator inspects any lane commits before merging them into `main`.
- **No `diff_basis` historical proof when `none`:** Under `diff_basis: none`, the audit verifies whether claims hold now, not whether earlier intermediate commits were defect-free (R-5).

## 12. Open questions

None. All blocking questions reserved by backlog item `42biy-nip61` were resolved by the maintainer on 2026-09-10 (Sections 2 and 3), and the remaining design choices (verification basis, verdict destination, command surface, single-composer mode, and tree isolation) are decided in Sections 4 through 8.
