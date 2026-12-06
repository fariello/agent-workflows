---
id: 61waw-nic80
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/61waw-nic80.jsonl; use `aw show 61waw-nic80`; agents read .aw/AGENT_QUICKSTART.md -->
Found 2026-10-12 while graduating backlog 76tib-doz75 at HEAD ffce69f34. Scratch `aw install <repo> --preset completely-clean-target -y --no-interactive` (AW_NO_REEXEC=1, HOME and AW_HOME pointed at a temp dir) leaves STAGED in the target: 161 paths under `.aw/system/`, 41 under `.aw/records/` (although the stored policy says `records_backend: home` and the resolver puts records at `<aw_home>/projects/<id>/records`), `.aw/.gitignore`, `.aw/inbox`, `.aw/workflow-artifacts`, `.gitignore`, `.gitleaksignore`, `.github/workflows`, plus the host adapters (AGENTS.md, .agents/skills, .claude/commands, .opencode/commands). AW_HOME receives no system or records. Plan 31hox-req54 fixes only the config and install-state writers (76tib-doz75) and makes the consent plan's Target Delta line state what is actually written; the zero-target-write install itself is spec 71tox-zes60 Phase 3 (parked carrier 15rew-sez58). Decision for the maintainer: build Phase 3, or refuse/relabel the preset until it exists.

## Summary

completely-clean-target install stages .aw/system, .aw/records, .aw/.gitignore and host adapters into the target despite records_backend home and the zero-target-delta promise
