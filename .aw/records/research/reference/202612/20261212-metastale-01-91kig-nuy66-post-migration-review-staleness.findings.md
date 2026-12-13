---
id: 91kig-nuy66
status: reference
---
<!-- aw-managed: metadata lives in .aw/records/meta/91kig-nuy66.jsonl; use `aw show 91kig-nuy66`; agents read .aw/AGENT_QUICKSTART.md -->

# Review staleness after metadata migration

## Finding

The metadata migration can cause a false review-staleness warning on a plan whose human approval was committed before migration. The warning says `substantive-edit`, even when the only change after review was approval. A later substantive edit also produces the warning, as expected. The experiment below does not establish which migration changes cause the false warning or whether the same result occurs for every migrated plan.

The implemented IPD specification `37fer-pey79`, in its review-staleness advisory paragraph, says the baseline is the latest review or a later committed human approval. It also says the advisory does not block approval. The warning affects the accuracy of the advisory; this experiment does not show an approval refusal.

## Reproduction

On `drain/oc-2680-audit` at `1ef356b93`, the following script created two isolated Git repositories. Each had a committed legacy reviewed plan and a later committed human approval. The second case also changed the plan item before approval. It applied and committed the real metadata migration, cleared the review-staleness cache, and checked the migrated plan. It then committed another edit and checked again.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from pytest import MonkeyPatch
from tests.test_m0001_roundtrip import _init_git_repo, _commit_all
from agent_workflows.plan_readiness import review_staleness_index, clear_review_staleness_cache
from tools.migrations import m0001_metadata_v2

with TemporaryDirectory() as tmp, MonkeyPatch.context() as mp:
    for case in ("approval-only", "reviewed-change-approved"):
        repo = _init_git_repo(Path(tmp), mp, name=case)
        plan = repo / ".aw/records/plans/pending/20261101-demo-01-lg0001-staleness.ipd.md"
        plan.parent.mkdir(parents=True)
        text = (
            "# IPD: Legacy staleness\n\n"
            "- Id: lg0001\n- Status: reviewed\n- Set: demo\n- Order: 1\n"
            "- Kind: child\n- Item-Dependencies: none\n- Scope-Paths: README.md\n"
            "- Short-Description: Test migration staleness\n\n"
            "## Detailed Implementation Checklist (TODO)\n"
            "- [ ] E-01 Original item\n  - Depends on: none\n"
            "  - Expected outcome: done\n  - Execution state: pending\n\n"
            "## Workflow history\n- 2026-11-01 /plan-review (reviewer): APPROVE\n"
        )
        plan.write_text(text)
        _commit_all(repo, "plan-review: review lg0001")
        if case == "reviewed-change-approved":
            text = text.replace("Original item", "Approved changed item")
        text = text.replace("- Status: reviewed", "- Status: approved").replace(
            "## Workflow history\n",
            "## Workflow history\n- 2026-11-02 approved (aw set, --by-human): status set to approved\n",
        )
        plan.write_text(text)
        _commit_all(repo, "approve plan")
        before = bool(review_staleness_index(repo, [plan]))
        result = m0001_metadata_v2.run(repo, apply=True, commit=True)
        migrated = next((repo / ".aw/records/plans/pending").glob("*lg0001*.ipd.md"))
        clear_review_staleness_cache(repo_root=repo)
        after = review_staleness_index(repo, [migrated])
        migrated.write_text(migrated.read_text().replace("- [ ] E-01 ", "- [ ] E-01 Later edit: "))
        _commit_all(repo, "edit plan after migration")
        clear_review_staleness_cache(repo_root=repo)
        later = review_staleness_index(repo, [migrated])
        print(case, "before:", before, "migration:", result["status"],
              "after migration:", bool(after), "after later edit:", bool(later),
              "reasons:", [s.reasons for s in after.values()])
```

Observed output from the equivalent script, using a temporary directory under `/tmp/opencode`:

```text
approval-only before: False migration: applied after migration: True after later edit: True reasons: [('substantive-edit',)]
reviewed-change-approved before: False migration: applied after migration: True after later edit: True reasons: [('substantive-edit',)]
```

Both migrations returned `applied`, produced a current plan and metadata log, and were committed. These were synthetic repositories, not a migration of this repository. The later-edit observation establishes that the warning remains present, not that its selected baseline or all warning causes are correct.

## Related code and limits

`agent_workflows.plan_readiness.review_staleness_index` uses legacy approval history when the current target has no usable log; when a current log exists, it searches historical log blobs instead. This difference is relevant to the investigation, but the experiment does not isolate it as the cause. The migration specification `45xew-rij49` Section 5.2 limits legacy readers outside the migration module. A fix must preserve the approved baseline without silently bypassing that contract. The separate inconsistent-repository fallback observation and the parked historical review are documented in walkthrough `96vin-xab33`.
