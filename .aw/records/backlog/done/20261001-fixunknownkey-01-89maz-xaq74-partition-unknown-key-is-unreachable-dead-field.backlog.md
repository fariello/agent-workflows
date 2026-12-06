---
id: 89maz-xaq74
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/89maz-xaq74.jsonl; use `aw show 89maz-xaq74`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

aw partition emits an unconditionally empty 'unknown' key on both machine surfaces, because partition.collect has one return statement returning [] for it and raises ValueError on an unknown selector instead, so the field can never carry anything and no caller can learn from it
