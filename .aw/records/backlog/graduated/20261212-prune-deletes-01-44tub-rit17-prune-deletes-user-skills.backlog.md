---
id: 44tub-rit17
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/44tub-rit17.jsonl; use `aw show 44tub-rit17`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed 2026-12-12 while executing IPD 77pim-zab17 (Set awnamespace). engine.collect_target_framework_files adds EVERY file under resolve_skills_dir(...) (.agents/skills/) to the prune candidate set, and engine.prune_stale only applies the user-modification check to command shims, so a user's own skill package is removed on the next install. Reproduction (behavior identical on main at 1ef356b93, so this predates the plan): install into a fresh git repo, write .agents/skills/my-own/SKILL.md, run engine.install_into_repo(repo, src, yes=False); result['pruned'] == ['.agents/skills/my-own/SKILL.md [rm]'] and the file is gone (a copy lands in the backups dir). .agents/skills/ is a shared host-consumption directory that other tools and users also write to, so prune should only remove skill files the ownership manifest records as framework-written, or files inside a package directory the framework generates. Fix in engine.prune_stale / collect_target_framework_files with a behavioral test that a user skill survives and a recorded stale framework skill is still pruned.
