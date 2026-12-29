---
subject: 40nex-vig96
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/40nex-vig96.jsonl; use aw show 40nex-vig96; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 40nex-vig96

## Round 1

Reviewed `.aw/records/plans/pending/20261229-execrecord-05-40nex-vig96-add-post-finalize-evidence-integrity-check-in-aw-check-meta.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0), and `aw check citations` reported 0 unresolved citations across 34 checks. All four findings (`PR-001` through `PR-004`) were fixed in place with zero remaining open questions and no `scope_paths`, `item_dependencies`, or `E-*`/`V-*` count changes.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01`..`E-04`, `V-01`..`V-04` | Omitted qualified `34yef-mak44 R-08` and `34yef-mak44 AC-03` citations and left `LF` / `JSONL` unexpanded on first use | Added qualified `34yef-mak44 R-08` citations across `E-01`..`E-04` and qualified `34yef-mak44 AC-03` citations across `V-01`..`V-04`, expanded `Line Feed (LF)` and `JSON Lines (JSONL)`, and noted `validate_agent_record` schema checks in `E-04` | Post-cutover spec trace (`72wad-nit19` Section 6.2b), Technical writing Requirement 1, and `PR-001`/`PR-004` |
| `E-01`, `E-02`, `E-04`, `## Proposed changes` diagram and items 1-2, `V-01`, `V-02` | Did not check duplicate `item_id` entries in the on-disk body, omitted `state=st, path=abs_p` on `extract_plan_items_from_text`, did not normalize SQLite `0`/`1` `evidence_present`, and ran the check regardless of `st.status` (risking false positives on reopened plans) | Added duplicate `item_id` detection, `state=st, path=abs_p` forwarding, `bool(...)` normalization for `evidence_present`, and `st.status == "executed"` gating (with matching tests in `E-04`) | Technical writing Requirements 5, 6, 12(d)-(e), and `PR-002` |
| `E-03`, `## Proposed changes` item 1, `V-03`, `## Approval and execution gate` | Left `check_meta` emitting `NextAction(command="aw meta repair <id6>")` even for unrepairable `evidence-changed-after-finalize`-only runs, and omitted explicit human approval, `--scope-ack`, and conditional `AW_EXECUTION_ROLE=worker` wording in the execution gate | Gated `aw meta repair <id6>` `next_actions` on the presence of at least one non-`evidence-changed-after-finalize` finding and hardened `## Approval and execution gate` to the repository execution contract | Technical writing Requirements 6, 7, `steps/s7-finalize.md`, and `PR-003` |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. Yes: adds a new error-severity `aw check meta` rule (`evidence-changed-after-finalize`, exit `1`) implementing post-cutover approved specification `34yef-mak44` (`R-08`, `AC-03(b)`).
2. No: touches only `agent_workflows/meta_cli.py` (read-only metadata checking) and `tests/test_check_meta.py`.
3. No: 4 focused execution items in 1 task group across 2 files (Order 05 of 6-child Set `execrecord`, orchestrated by `54muw-kan51`, `scope_paths` strictly disjoint from parallel siblings `40tan-yut50`, `78han-nah62`, and `34piy-cog36`).
4. Yes: `scope_paths` explicitly declares both files (`agent_workflows/meta_cli.py` and `tests/test_check_meta.py`).
5. Yes (bounded risk): a false positive on reopened plans, CRLF/whitespace normalization, or historical logs would fail `aw check meta` across gates, while missing duplicate-item detection would miss post-finalize tampering.

AW-TIER: standard

### Step R1

- Checked: `aw check citations` on `40nex-vig96` (0 unresolved across 34 citations pre-edit), approved post-cutover specification `34yef-mak44` (`R-02(c)`, `R-07`, `R-08`, `AC-03(b)`, `AC-03(c)`), `agent_workflows/meta_cli.py` (`check_meta`, `render_check_meta_human`, `render_check_meta_agent`, `meta_repair`, `next_actions` emission at line 1894), `agent_workflows/agent_schema.py::validate_agent_record`, `tests/test_check_meta.py`, orchestrator `54muw-kan51`, reviewed predecessor `42buh-dik66` (`extract_plan_items_from_text`, `plan_items` SQLite schema), and downstream child `87fux-now67`.
- Verified `check_meta` already opens SQLite via `_meta.open_cache(ctx.records_root, ctx.state_root)` in one pass and reads each record's Markdown text once inside `for st in kept:`; verified `"evidence-changed-after-finalize"` is the exact rule name required by `34yef-mak44` `R-08` and `AC-03(b)`; verified `check_meta` unconditionally emitted `NextAction(command="aw meta repair <id6>")` whenever `diagnostics` was non-empty (`PR-003`).

### Step R2

- Checked: `E-01`..`E-04` and `V-01`..`V-04` 1:1 bijection, `scope_paths` (`agent_workflows/meta_cli.py`, `tests/test_check_meta.py`), `item_dependencies` (`executed:42buh-dik66`), post-cutover `from_spec: 34yef-mak44` qualified citation rules (`SPEC-PLAN-TRACE`), `## Deferred / out of scope` carriers (`87fux-now67`, live pending plan in Set `execrecord`), `## Approval and execution gate` execution contract, runtime-demonstration reachability, and disguised human preconditions (`IPD-Q502`, none found).
- Fixed missing qualified `34yef-mak44 R-08`/`AC-03` citations (`PR-001`) and incomplete execution contract wording in `## Approval and execution gate` (`PR-003`).

### Step R3

- Checked: tamper-detection completeness, read-only guarantee (`check_meta` and `meta_repair` never rewrite plan bodies from logs), control-character display neutralization via `_add` (`_safe(detail)`), and `aw.agent/v1` home-path redaction in `render_check_meta_agent`.
- Closed duplicate `item_id` tamper bypass in `_check_finalized_evidence_integrity` (`PR-002`) and confirmed `check_meta` reads SQLite `plan_items` only (never opening `.aw/records/meta/*.jsonl` directly, preserving `45xew-rij49` Section 4.3).

### Step R4

- Checked: correctness, data integrity, architecture reuse (`artifact_meta.extract_plan_items_from_text` from `42buh-dik66`), anti-regression coverage (`tests/test_check_meta.py`), KISS, right-sizing (4 focused E-items across 2 files; no split needed), and `## Spec / documentation sync` truthfulness (docs owned by child `87fux-now67`).
- Fixed duplicate `item_id` detection, `state=st, path=abs_p` forwarding, SQLite `0`/`1` `bool(...)` comparison, reopened-plan `st.status == "executed"` gating (`PR-002`), and `next_actions` `aw meta repair` suppression when only `evidence-changed-after-finalize` findings exist (`PR-003`).

### Step S5

- Checked: `## Open questions`, `## Goal`, `E-01`..`E-04`, `## Approval and execution gate`, and specification `34yef-mak44` `R-08` and `AC-03`.
- Confirmed zero open questions, zero disguised human preconditions (`IPD-Q502`), zero unfixed findings (all 4 findings `PR-001` through `PR-004` are `FIXED`), and zero `attended: required` needs.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R2/Executability | `.aw/records/meta/40nex-vig96.jsonl` (`from_spec: 34yef-mak44`); `.aw/records/specs/approved/20261101-specexecrec-01-34yef-mak44-execution-record.spec.md`; `.aw/records/plans/pending/20261229-execrecord-05-40nex-vig96-add-post-finalize-evidence-integrity-check-in-aw-check-meta.ipd.md` `E-01`..`E-04`, `V-01`..`V-04` | Post-cutover spec `34yef-mak44` (date `20261101 >= 20261001`) requires qualified `34yef-mak44 R-*` citations in `E-*` items and qualified `34yef-mak44 AC-*` citations in `V-*` items (`SPEC-PLAN-TRACE`, spec `72wad-nit19` Section 6.2b); `E-01`..`E-04` and `V-01`..`V-04` omitted them. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added qualified `34yef-mak44 R-08` citations across `E-01`..`E-04` and qualified `34yef-mak44 AC-03` citations across `V-01`..`V-04`. Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R4/Correctness & R3/Integrity | `.aw/records/plans/pending/20261229-execrecord-05-40nex-vig96-add-post-finalize-evidence-integrity-check-in-aw-check-meta.ipd.md` `E-01`, `E-02`, `Proposed changes` item 1; `agent_workflows/meta_cli.py::check_meta`; `.aw/records/plans/pending/20261229-execrecord-01-42buh-dik66-register-op-finalize-schema-validation-replay-and-sqlite-cac.ipd.md` `Proposed changes` items 1 & 3 | Dict-keying body items by `item_id` without duplicate detection can miss a post-finalize duplicate `E-*`/`V-*` row; `extract_plan_items_from_text` omitted `state=st, path=abs_p` and `bool(...)` normalization against SQLite `0`/`1` `evidence_present`; and running without `st.status == "executed"` risks false positives on plans legitimately reopened via `--allow-terminal-reopen` (`34yef-mak44 AC-03(c)`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `E-02`, `E-04`, `Proposed changes`, and `V-01`/`V-02` to detect duplicate `item_id` rows, pass `state=st, path=abs_p`, normalize `evidence_present` with `bool(...)`, and gate the check on `st.status == "executed"` (with test coverage for reopened plans and duplicate items). Recommendation strength: strong. |
| PR-003 | MEDIUM | IN-SCOPE | R4/UX & R2/Executability | `agent_workflows/meta_cli.py::check_meta` (lines 1894-1896); `.aw/records/plans/pending/20261229-execrecord-05-40nex-vig96-add-post-finalize-evidence-integrity-check-in-aw-check-meta.ipd.md` `E-03`, `## Approval and execution gate` | `check_meta` unconditionally sets `next_actions = [NextAction(command="aw meta repair <id6>")]` on any diagnostic, misdirecting operators when only unrepairable `evidence-changed-after-finalize` findings exist; and `## Approval and execution gate` omitted explicit human approval, `--scope-ack`, and conditional `AW_EXECUTION_ROLE=worker` finalize wording. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Gated `aw meta repair <id6>` in `next_actions` on at least one non-`evidence-changed-after-finalize` diagnostic (`E-03`/`V-03`) and hardened `## Approval and execution gate` to the repository execution contract. Recommendation strength: strong. |
| PR-004 | LOW | IN-SCOPE | P/Proofread | `.aw/records/plans/pending/20261229-execrecord-05-40nex-vig96-add-post-finalize-evidence-integrity-check-in-aw-check-meta.ipd.md` `E-02`, `E-03`, `E-04` | Left `LF` and `JSONL` unexpanded on first use and omitted `validate_agent_record` schema verification for `--agent` `evidence-changed-after-finalize` output in `E-04`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded `Line Feed (LF)` and `JSON Lines (JSONL)` on first use and added `validate_agent_record` verification in `E-04` and `V-03`. Recommendation strength: medium. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `check_meta` run `evidence-changed-after-finalize` on a plan that has historical `plan_items` with `source = 'finalize'` while legitimately reopened out of `executed` status via `--allow-terminal-reopen`? | Gate the check on `st.status == "executed"` (from the replayed log), so finalized `executed` plans (including any whose `.md` mirror was hand-flipped) are always checked while legitimately reopened plans (`approved`/`to-review`/`draft`) are not falsely flagged before re-finalization. | Check every plan with `source = 'finalize'` regardless of current status (would fail `aw check meta` whenever an operator edits a reopened plan prior to re-finalization). | `.aw/records/specs/approved/20261101-specexecrec-01-34yef-mak44-execution-record.spec.md` `R-07`, `R-08`, and `AC-03(c)` (reopen + re-finalize updates `plan_items` to the new finalize). | yes |
