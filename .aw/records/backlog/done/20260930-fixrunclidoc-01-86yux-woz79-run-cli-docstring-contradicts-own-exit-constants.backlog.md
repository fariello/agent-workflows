---
id: 86yux-woz79
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/86yux-woz79.jsonl; use `aw show 86yux-woz79`; agents read .aw/AGENT_QUICKSTART.md -->
`run_cli`'s module docstring Contract block states "exit 1 = incomplete / invalid evidence / unsatisfied requirements", but the constant `EXIT_INVALID_EVIDENCE` declared a few lines below in the SAME module is 4, not 1. The docstring also omits 3 (`EXIT_BLOCKED`), 4 and 6 (`EXIT_OPERATIONAL`) entirely, listing only 0, 1, 2, 5 and 7. So the module disagrees with itself, independently of the two-table divergence tracked by item 32fuc-nic18. FOUND BY plan 22gog-zav72 (OQ-02) while surveying the exit vocabularies; recorded there as deliberately deferred. WHY NOT FIXED THERE: once 22gog-zav72 E-05 documents the run vocabulary in user-facing documentation, the right fix may be to shorten this docstring to a pointer rather than re-transcribe a table, and deciding that is a different question from the one 22gog-zav72 answers. Fixing it there would also have widened that plan's Scope-Paths into the one module whose constants it deliberately declined to renumber. LOW RISK: the docstring misleads a code reader only; the adjacent constants are correct and are what every caller imports.

## Summary

run_cli module docstring contradicts its own exit constants (folds invalid-evidence into 1 while EXIT_INVALID_EVIDENCE is 4; omits 3, 4 and 6)
