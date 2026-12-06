---
id: 40bin-xub92
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/40bin-xub92.jsonl; use `aw show 40bin-xub92`; agents read .aw/AGENT_QUICKSTART.md -->
Measured at HEAD 2e4e4c671 while authoring plan 35mab-bop49 (backlog 84xug-zov18): `python3 -m pytest -o addopts="" -q tests/test_clean_target_recognition.py` reports 7 failed, every test erroring in `setUp` at `_strip_in_target_residue`: `git -C <clean_repo> commit -m 'Clean residue'` exits 1 with stdout 'nothing to commit, working tree clean'. Since `63dij-pay47` the clean-target install writes nothing into the target, so the helper's `git rm -r --cached .` + `git add README.md` leaves no change to commit. The module's recognition coverage (35hob-zes19) is therefore not running at all. Fix: make the residue strip tolerate an empty change (for example `commit --allow-empty` or skip the commit when `git diff --cached --quiet`), then confirm the seven tests pass.

## Summary

test_clean_target_recognition setUp fails: _strip_in_target_residue commits nothing after zero-delta install
