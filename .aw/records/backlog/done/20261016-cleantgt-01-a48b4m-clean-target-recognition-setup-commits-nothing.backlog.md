---
id: a48b4m
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/a48b4m.jsonl; use `aw show a48b4m`; agents read .aw/AGENT_QUICKSTART.md -->
Measured at HEAD 2e4e4c671 while authoring plan ki6t17 (backlog 4uw2a6): `python3 -m pytest -o addopts="" -q tests/test_clean_target_recognition.py` reports 7 failed, every test erroring in `setUp` at `_strip_in_target_residue`: `git -C <clean_repo> commit -m 'Clean residue'` exits 1 with stdout 'nothing to commit, working tree clean'. Since `3m8aix` the clean-target install writes nothing into the target, so the helper's `git rm -r --cached .` + `git add README.md` leaves no change to commit. The module's recognition coverage (fnnwj3) is therefore not running at all. Fix: make the residue strip tolerate an empty change (for example `commit --allow-empty` or skip the commit when `git diff --cached --quiet`), then confirm the seven tests pass.

## Summary

test_clean_target_recognition setUp fails: _strip_in_target_residue commits nothing after zero-delta install
