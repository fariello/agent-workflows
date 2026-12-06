---
id: 92rew-yen97
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/92rew-yen97.jsonl; use `aw show 92rew-yen97`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

finalize's commit-cohesion scope audit demands reasons for other plans' paths when several lanes share a hot file

## What happens

`aw ipd finalize <id6>` refuses with a `--scope-reason` demand naming ~19 paths that belong to OTHER
plans, whenever several lanes are recovered into `main` before any of them is finalized. Measured
2026-09-14 while recovering ten lanes stranded by the binary suite gate: finalizing `69qiw-huk95`, whose
declared Scope-Paths are just its plan file plus `agent_workflows/runner_shared.py` plus
`tests/test_orchestrator_probe_cache.py`, demanded reasons for `artifact_audit.py`, `cli.py`,
`run_viewer.py`, `lane_containment.py`, `runner_shutdown.py`, `test_defect_report.py`,
`test_run_flag_surface.py` and a dozen more, none of which `69qiw-huk95` touched.

## Why (mechanism, not speculation)

`ipd_lifecycle.committed_attribution` attributes committed paths by COMMIT COHESION: a commit in
`base_head..HEAD` is "this execution's" if it touched at least one declared Scope-Path, and then EVERY
path in that commit becomes attributable. Its docstring states the accepted cost honestly, and this is
that cost firing at scale:

    A co-worker who touches one of this plan's declared paths in the same commit as unrelated files
    makes those files look like this plan's (a false DEMAND, which is fail-closed and merely annoying).

The multiplier nobody accounted for is a SHARED HOT FILE. `agent_workflows/runner_shared.py` is
declared by many plans and touched by nearly every runner lane, so `69qiw-huk95` anchors on five foreign
commits at once:

    $ git log --no-merges --oneline fea2c9f8..HEAD -- agent_workflows/runner_shared.py
    70792b53 feat(run_viewer): ... (15gog-puf24)
    4e03ca49 feat(runners): guard the dirty-base cases ... (28wun-bip93)
    11013cb1 feat(runner): add the integration deferral ladder (23cok-mih99)
    b816200c feat(orchprobe): cache an orchestrator probe verdict ... (69qiw-huk95)
    2062fc5b feat(defreport): require an affirmative or negative defect report (33har-xoy25)

Four of those five are other plans' work. Their full path sets are then demanded from `69qiw-huk95`.

The three escape hatches the docstring names are all still shut: git authorship cannot partition
(every agent commits as the maintainer), the run record is gitignored and unreachable from finalize,
and `AW-Run:`/`AW-Item:` trailers (backlog `18hik-vey30`) are not written yet.

## Why this is worse than "merely annoying"

The only way past it today is to pass ~19 `--scope-reason` strings asserting why each foreign path was
needed for THIS plan. That is a false attestation: it records in tracked history that `69qiw-huk95`
deliberately edited `cli.py` and `run_viewer.py` when it did not. The gate is fail-closed and correct
to refuse; what is missing is any HONEST way to answer it. So ten recovered plans cannot be finalized
at all, and `aw ipd board` / `aw attention` keep reporting shipped work as `approved` in `pending/`,
which is the same lie about lane state that `lanestrand-01 28har-haj56` and `integearn-04 98xit-miy78` exist to
remove.

## Repro

1. Integrate two or more lanes that each touch `agent_workflows/runner_shared.py` into `main`.
2. Run `aw ipd finalize <either id6> --actor X -m Y`.
3. Observe reasons demanded for the other lane's paths.

## Candidate fixes (not decided here)

1. WRITE THE TRAILERS. Make the driver stamp `AW-Item: <id6>` on every lane commit and have
   `committed_attribution` prefer trailers when present, falling back to cohesion. This is `18hik-vey30`
   and it settles attribution exactly rather than heuristically. Strongest fix; needs the driver.
2. INTERSECT COHESION WITH THE COMMIT'S OWN ANCHOR SET. If a commit anchors on a DIFFERENT plan's
   declared paths and that plan exists, do not attribute its paths here. Cheap, no new channel, and it
   would have fixed this case completely, since each foreign commit anchors on its own plan.
3. A `--scope-foreign <path>=<owning-id6>` answer that records the path as ANOTHER plan's work instead
   of forcing a false claim that it was this plan's.

Option 2 is the smallest change that removes the false demand without inventing a new attestation.
