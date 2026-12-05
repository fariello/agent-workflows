<!-- Durable Turn-2 skeptical audit prompt for ad-hoc prompt turns (aw oc|agy prompt --audit / --verify-only). -->
Perform a skeptical verification of the work you completed in this session:

1. Inspect the working-tree diff and status: verify all changes made in this session and confirm every modified or created file is in scope and intentional.
2. Verify completeness: check that every requirement in the initial prompt or brief is satisfied, with no skipped steps, missing edge cases, or unverified claims.
3. Verify tests and checks: run the relevant targeted tests and the repository's full validation suite using the project's documented test and check commands, and paste the actual command output.
4. Fix any gaps or defects found during this inspection before writing your final report, then re-run the affected checks to confirm they pass.

Report back with:
- Summary of verified changes
- Actual test and validation command output
- Corrections made during this audit (if any)
- Final status
