---
subject: 70muw-kiw26
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/70muw-kiw26.jsonl; use aw show 70muw-kiw26; agents read .aw/AGENT_QUICKSTART.md -->
# Review: Refuse an unsafe descriptive value at every research write path

## Round 1

The plan was committed and unchanged (`9a3d3d03a`), so the pre-review snapshot was skipped. `aw ipd lint --phase author` was clean before edits and `--phase review-finalize` was clean after them.

Re-verified at lane HEAD `db3126a69`:

- `research_cmd` has no `_refuse_unsafe_descriptive` yet, and does not import `attention_contract` or `backlog` at module level. After `import agent_workflows.research_cmd`, `agent_workflows.backlog` is absent from `sys.modules`.
- Calling `build_frontmatter` with summary `legit\nstatus: reference\nblocks-release: next` and topic `a]\nstatus: reference\nblocks-release: next\njunk: [x` makes `parse_frontmatter` return `status=reference`, `blocks-release=next`, `topic=['a']`, `junk=['x']`, while `validate_frontmatter` returns `[]`.
- Calling `update_frontmatter_fields` with `consumed-by` rendered from `aaaaaa]\nstatus: active\njunk: [x` produces `consumed-by=['aaaaaa']`, `status=active`, `junk=['x']`, with no `validate_frontmatter` drift.
- The `backlog._refuse_unsafe_descriptive` outputs match the plan's quoted strings exactly, including the `bound_length=False` whole-value control-character case.
- `artifact_adopt._first_heading` passes the ESC byte through. `plan_adoption` returns `(None, err)` on a planner error, and `run_adopt` emits it as `cannot-run`, exit 2.
- `status_set._refuse_unsafe_descriptive` already forwards to `backlog` through a function-local import (`69tay-pod97`). `61map-sum98` has EXECUTED. Hoist plan `16san-yuc91` is pending, and its Deferred section says this plan "should import it instead of porting".
- `pyproject.toml` `addopts` is `-q -n auto --dist=worksteal -m 'not slow and not livecorpus'`.
- Pending `39viq-bed35` (`86pod-big34`) depends on `executed:70muw-kiw26` and already says to check for the `attention_contract` import before adding it. It stays compatible with the forwarder design.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-001 | MEDIUM | IN-SCOPE | Architecture, reuse (C/F) | plan E-01 "PORT `backlog._refuse_unsafe_descriptive` VERBATIM"; `agent_workflows/status_set.py` `_refuse_unsafe_descriptive` forwarder; pending `16san-yuc91` Deferred "should import it instead of porting" | E-01 adds a fourth literal copy while the shipped precedent forwards, and a pending hoist exists to remove copies. The plan's deferral rationale ("`61map-sum98` is still pending") is stale. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01, V-01, proposed change 1 and the hoist deferral were rewritten: the helper forwards to `attention_contract.refuse_unsafe_descriptive` if `16san-yuc91` has executed, otherwise to `backlog` through a function-local import. Wording is byte-identical by construction. |
| PR-002 | MEDIUM | IN-SCOPE | Validation honesty (E) | plan V-02(b) "against HEAD code"; Required tests "`git worktree` at HEAD" | Once the fix is committed, `HEAD` contains it, so a pre-fix counterpart run against `HEAD` would silently test the fixed code. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | The executor now records a `<base>` sha before any edit, and every pre-fix run uses `<base>`. |
| PR-003 | MEDIUM | IN-SCOPE | Testing (E) | plan E-06(d), V-06(d); `research_cmd._existing_id6s` scans filenames on disk | The `_existing_id6s(root) unchanged` assertion is vacuous. The planner never writes, so it passes both before and after the fix. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced with a before/after listing of the research tree. The mint ordering is verified by diff review, not by a test. |
| PR-004 | LOW | UNDER-SCOPE | UX, novice (F) | `artifact_adopt.plan_adoption` `summary=summary or _first_heading(text) or suggestion.slug` | In the heading-only adopt case the refusal names `--summary`, a flag the user never passed, which leaves them without a path to recovery. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 and V-02(d) add a clause, in `plan_adoption` only, that names the first heading as the source and `--summary` as the override. `artifact_adopt.py` is added to Scope-Paths, the fence and the commit line. No pending plan declares that file. |
| PR-005 | LOW | IN-SCOPE | Evidence accuracy | plan conventions, Required tests and gate quote `-m 'not slow'`; `pyproject.toml` `addopts` | The quoted addopts were stale. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | All three occurrences were corrected to `-m 'not slow and not livecorpus'`. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-1 | Port a fourth helper copy, or forward to the existing owner? | Forward, with the target picked at execution HEAD | Verbatim port, as authored; making this plan depend on `16san-yuc91` | `status_set._refuse_unsafe_descriptive` precedent; `16san-yuc91` Deferred; `61map-sum98` in `executed/` | yes |
| D-2 | Fix the misleading `--summary` refusal in the adopt heading case? | Yes, with a clause in `plan_adoption` and the planner wording left unchanged | Leave as is (user confusion); change the planner message (breaks cross-tree wording) | `artifact_adopt.plan_adoption` summary fallback expression | yes |
