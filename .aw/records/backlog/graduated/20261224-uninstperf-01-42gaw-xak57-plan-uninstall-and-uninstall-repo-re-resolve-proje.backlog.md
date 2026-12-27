---
id: 42gaw-xak57
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/42gaw-xak57.jsonl; use `aw show 42gaw-xak57`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

End-to-end warm measurement of `aw uninstall <repo> --yes` takes ~596ms-635ms (in-process `uninstall_repo`: ~417ms). Profiling `tests/test_installer.py::UninstallApplyTests::test_every_consent_mode_disposes_of_a_drifted_file_correctly` and `UntrackedGitignoreInstallTests::test_the_users_gitignore_is_managed_without_being_clobbered` shows ~70% of `uninstall_repo` CPU (~290ms per uninstall; 2.59s across 3 uninstalls in `UninstallApplyTests`) is spent inside `agent_workflows/engine.py::_system_member_destination` because `plan_uninstall` and `uninstall_repo` call `_system_member_destination` once per manifest entry (~700 calls total) without pre-resolving and forwarding `sys_dir_override`, `canon_root_override`, and `sys_dir_in_tree_override` as `install_all` already does. Separately, `_system_member_destination`'s fast path checks `not dest.exists()`, causing re-installs over existing files to re-run `_canonical_path` and `_is_safe_subpath` on every file (~0.87s across 7 reinstalls in `InstallPreservationTests`). Discovered during IPD `11dav-sew67` (Set `testeff4`, Order 02); left out of scope to respect `11dav-sew67`'s approved scope fence.
