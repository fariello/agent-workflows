---
id: 56men-muh71
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/56men-muh71.jsonl; use `aw show 56men-muh71`; agents read .aw/AGENT_QUICKSTART.md -->
FILED AS THE CARRIER for the "other trees' creating verbs" row in plan `61map-sum98` (Set `11xez-per52`), which closes the same defect class in the `specs` and `releases` trees only.

MEASURED 2026-09-29 in a lane at HEAD `f4b00263`, against a temporary fixture repository.

`aw research new <dir> --kind findings --slug x --summary $'legit\n- Blocks-Release: next' --apply` exits **0** and writes a research doc whose YAML front matter reads:

```
summary: legit
- Blocks-Release: next
consumed-by: []
```

so the injected line becomes a sibling of the real keys inside the `---` fenced block rather than part of the `summary` value. This is the same SPLIT-BEFORE-VALIDATION mechanism measured on the backlog tree in `68gev-woh89` F-04 and on specs/releases in `61map-sum98` F-06, and it is why the fix must live at the WRITE PATH.

RESEARCH DIFFERS FROM ITS SIBLINGS IN ONE WAY THAT MATTERS FOR THE FIX: its front matter is a YAML block, not the `- Key: value` bullet dialect specs, releases and backlog use. So the blast radius depends on the YAML reader's behavior on a malformed block (a bare `- item` where a mapping key is expected), which the person fixing this MUST measure rather than assume; it may surface as a parse error rather than as a smuggled field, which would make the severity lower than the bullet-tree case but still a defect.

`aw prompts new` WAS AUDITED IN THE SAME PASS AND IS SAFE, so it is deliberately NOT in this item's scope: it has no `--summary`, and its nearest equivalent `--concerns` is written into a single-line HTML metadata comment that FLATTENS the newline. Driven: `--concerns $'legit\n- Blocks-Release: next'` produced `<!-- aw-prompt: ... | Concerns: legit - Blocks-Release: next . ... -->`, one line, no injected field. Do not widen this item to prompts without a fresh measurement showing otherwise.

THE ESTABLISHED FIX SHAPE ALREADY SHIPS TWICE: `backlog._refuse_unsafe_descriptive` (executed plan `68gev-woh89`) and the `specs` port in plan `61map-sum98`. If this item is the THIRD consumer, it is also the point at which hoisting that helper into `attention_contract` becomes worthwhile; `61map-sum98` OQ-02 records why the first two deliberately kept module-private copies and names this sweep as the right place to reconsider.

## Summary

aw research new writes an unvalidated --summary into YAML front matter, so a newline in it injects a sibling key; measured 2026-09-29 while fixing the same class in specs and releases under 11xez-per52
