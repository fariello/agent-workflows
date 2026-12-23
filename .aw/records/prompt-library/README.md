# Prompts (reusable prompt library)

Standalone, copy-paste prompts kept as origin and reference material. They are
independent of the installable workflows under `.aw/system/workflows/`, which are the
canonical, maintained versions of these ideas. When a prompt here has a maintained
successor, prefer the workflow; the prompt is retained to show where the workflow came
from and for direct copy-paste use in a tool that has no workflow installed.

**Before creating or editing a prompt in this directory, read this README.** Files here are
historical reference material and carry no `.aw/records/meta/` metadata logs. Do not queue active
prompts here: stage operational prompts with `aw prompts new` under `.aw/records/prompts/`, or edit
maintained workflows under `.aw/system/workflows/`.

These files are historical reference: they are not stamped with the framework version and
are not updated in lockstep with the workflows. Do not treat them as the current spec.

| File | What it is | Status / maintained successor |
|---|---|---|
| `modular-release-review-instruction-set-generation-prompt.prompt.md` | The meta-prompt used to generate the modular `release-review/` runbook hierarchy. | Historical. Its output is now the maintained `.aw/system/workflows/release-review/` framework. |
| `final-release-validation-executable.prompt.md` | A single-file autonomous "final review and release hardening" runbook prompt. | Superseded for repo use by `.aw/system/workflows/release-review/`. Its illustrative `repository-review/<RUN_ID>/` paths are not the shipped convention (the framework writes to `workflow-artifacts/`; see `DECISIONS.md` D19). |
| `fix-bar.prompt.md` | The "fix bar" decision policy (fix by default; defer only at Medium-High-or-higher Remediation Risk), written for RhodyPACT's IPD reviewer. | Origin note. The maintained version is `.aw/system/workflows/release-review/fix-decision-policy.md`; this prompt predates and inspired it. |
| `older-general-qaqc-prompt-library.prompt.md` | An older, broader library of copy-paste QA/QC, audit, sync, and release-readiness prompts. | Reference material. Lighter, general-purpose prompts not folded into a specific workflow. |

To run the maintained equivalents instead, see `.aw/system/workflows/index.md` (the workflow
manifest) or run `/aw-list-workflows`.
