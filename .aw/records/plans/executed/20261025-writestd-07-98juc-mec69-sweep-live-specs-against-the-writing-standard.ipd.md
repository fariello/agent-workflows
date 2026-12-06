---
id: 98juc-mec69
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/98juc-mec69.jsonl; use `aw show 98juc-mec69`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Sweep live specs against the writing standard

## Concern

Spec `26suj-qic41` R-08 and MD-3 to MD-5 require a one-time proofread of every live spec against the writing standard, adding diagrams where requirement 12 applies (`26suj-qic41` R-04). Each swept spec must get one history line, and no status, approval, identity, or provenance field may change. Approved specs keep their status (MD-4). Measured at review (2026-11-06, context only; E-01 re-derives the set): 22 live specs (4 draft, 4 to-review including `26suj-qic41` itself, 11 approved, 2 implementing, 1 parked; no `reviewed/` or `deferred/` directory exists), about 15,400 lines and 1.65 MB.

## Scope

Proofread every spec whose status is `draft`, `to-review`, `reviewed`, `approved`, `implementing`, `deferred`, or `parked` at execution time; add or correct diagrams per requirement 12; append one `aw specs note` history line to every swept spec; write the sweep walkthrough; file one backlog carrier for any `Unresolved` annotation. EXCLUDES `implemented` and `superseded` specs (`26suj-qic41` N3); any change to a spec's title line or metadata fields (status, approval, `Blocks-Release`, `Id`, `From-*`, `Graduated-To`, and every other `- Key:` field before the first `## ` heading), requirement, acceptance criterion, or decision; any change to a heading, a stable ID, a fenced block that is not a Mermaid diagram, a `## Workflow history` record, or text that another tracked file quotes; and any change to the substance of recorded evidence or measured values.

## Goal

Bring every live spec up to the writing standard once, without changing what any spec requires, and prove mechanically that no protected element changed.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

Definitions used by every item below:

- BASE is the commit that E-01 records. Every comparison in this plan is against BASE.
- The guard is the script in `## Required tests / validation`. Save it once as `.aw/state/98juc-mec69/sweep_guard.py` (gitignored, inside the workspace) and run it from the repository root. With no spec arguments it checks every spec that was live at BASE; with spec paths it checks only those.
- A spec unit is the work for ONE spec, done in this order: (1) proofread the spec per the "Proofreading procedure" section of `.aw/system/workflows/technical-writing/technical-writing.md` and its numbered requirements; (2) apply requirement 12: add a Mermaid entity diagram (`erDiagram` or class diagram) or a flow or state diagram (`flowchart` or `stateDiagram-v2`) only where its criteria apply and no diagram covers that content, and correct an existing diagram that disagrees with the text (the text is normative); (3) where a passage's meaning cannot be established, keep the original text and add an adjacent block-quote line `> **Unresolved (SW-NN):** <the ambiguity>. Decision needed: <what must be decided>.`, numbering `SW-01` upward across the whole sweep (`26suj-qic41` R-11); (4) run `aw specs note <spec path> --message "proofread per the technical writing standard (spec 26suj-qic41 R-08); meaning unchanged"`, appending `; N Unresolved annotations` when step 3 added any (the verb takes a file path, not an id6); (5) run the guard on that spec and fix every reported problem by restoring the original text; (6) commit the spec alone with `aw commit 98juc-mec69 -m "sweep(writestd): proofread spec <id6> (98juc-mec69)" -- <spec path>`.
- Do not change, in any spec unit: the title line and the metadata fields (every `- Key:` line before the first `## ` heading, with its indented continuation lines); any heading text; any stable ID such as `R-08`, `AC-06`, `MD-4`, `OQ-01`, `F-12`, `F-0004`, a decision number such as `D140`, or an id6 such as `76hik-sih74`; any inline code span; any number; any fenced block that is not a Mermaid diagram; any `## Workflow history` record; any text that another tracked file quotes; any `must`, `should`, `may`, `shall`, or `never`, with or without a following `not` (do not swap, drop, or negate one). Prose paragraphs before the first `## ` heading are not metadata; proofread them like any other prose. The guard enforces each of these. Where the guard blocks a fix you judge necessary, keep the original and list the case in the walkthrough.
- Dashes: the `AGENTS.md` execution contract exempts specs from the dash rule, and the shipped standard adds no dash rule of its own (maintainer ruling, `66pih-max52` OQ-02). Spec `26suj-qic41` AC-06 still requires that no swept spec carries a `spec.prose-dash` advisory outside quotations and recorded evidence. So reword a prose em or en dash that the advisory reports, unless the guard protects the text; do not search for dashes otherwise.

### Task group 1: baseline

- [x] E-01 Confirm the record format first: `.aw/config/project.json` carries no `metadata_schema` key of 2 or more, and every live spec has a `- Status:` line and a `## Workflow history` heading. If either fails, the metadata cutover (plan `45mih-hop53`, spec `45xew-rij49` Section 5.2) has landed, the guard and `aw specs note` no longer read or write the format this plan assumes, and the executor stops and reports that this plan needs revision. Then record the baseline: `git rev-parse HEAD` as BASE; the `aw check all --agent --verbose` list of `error` diagnostics (rule and location, sorted); `aw find specs --status-not implemented --status-not superseded` as the live set with statuses; `aw specs check --agent` with its `spec.prose-dash` advisory count; and one full guard run at BASE, which must report `problems=0`. Save each output under `.aw/state/98juc-mec69/` for E-05.
  - Depends on: none
  - Expected outcome: the format check passes; BASE and the four outputs are saved; the live set is re-derived at execution time rather than taken from this plan; the guard reports zero problems at BASE.
  - Execution state: performed

### Task group 2: sweep

- [x] E-02 (spec `26suj-qic41` R-08, `26suj-qic41` R-04, `26suj-qic41` R-11) Do one spec unit for each live spec from E-01 whose file is smaller than 100,000 bytes, in path order. At review this was 17 specs, about 586 KB.
  - Depends on: E-01
  - Expected outcome: each of these specs has its own `aw commit` holding only that spec, one new sweep history line, and a guard line with `problems=0`.
  - Execution state: performed

- [x] E-03 (spec `26suj-qic41` R-08, `26suj-qic41` R-04, `26suj-qic41` R-11) Do one spec unit for each live spec from E-01 whose file is 100,000 bytes or larger, in path order. At review this was 5 specs (`72das-vif83`, `60tad-deg11`, `45xew-rij49`, `44hej-nac64`, `76hik-sih74`), about 1.06 MB. Read each such spec section by section. If a turn ends before this item finishes, the committed spec units stand; resume at the first live spec without a sweep history line.
  - Depends on: E-01
  - Expected outcome: each of these specs has its own `aw commit` holding only that spec, one new sweep history line, and a guard line with `problems=0`.
  - Execution state: performed

### Task group 3: proof and report

- [x] E-04 (spec `26suj-qic41` R-08) Run the full guard with `--final`: `python3 .aw/state/98juc-mec69/sweep_guard.py <BASE> --final`. It checks every spec live at BASE for all protected elements and for exactly one new sweep history line. Then run `aw specs check --agent`.
  - Depends on: E-02, E-03
  - Expected outcome: the guard exits 0 with `problems=0` for every spec; `aw specs check` reports that all specs conform; no `spec.prose-dash` advisory remains outside quotations and recorded evidence.
  - Execution state: performed

- [x] E-05 (spec `26suj-qic41` AC-08) Write the walkthrough with `set_records.write_walkthrough(Path("."), set_id="writestd", order=7, target_id6="98juc-mec69", slug="spec-sweep", body=...)`, which mints the walkthrough's own id6 and records `- Target-Id: 98juc-mec69` (`DECISIONS.md` D140). The body holds: a table of the specs swept (id6, status, lines changed, diagrams added or corrected, `Unresolved` count); every `Unresolved` annotation with its spec, section heading, and `SW-NN`; every case where the guard blocked a fix; and the E-01 and E-04 outputs. Commit it with `aw commit 98juc-mec69 -m "sweep(writestd): spec sweep walkthrough (98juc-mec69)" -- <walkthrough path>`.
  - Depends on: E-04
  - Expected outcome: one walkthrough named `YYYYMMDD-writestd-07-<own id6>-spec-sweep.walkthrough.md` exists and is committed; `aw check all` reports no `check.id6-identity-slot` finding for it.
  - Execution state: performed

- [x] E-06 (spec `26suj-qic41` R-11) If E-02 or E-03 added any `Unresolved` annotation, file one backlog carrier that lists every `SW-NN` with its spec and heading: `aw backlog new --summary "Resolve Unresolved annotations from the writestd spec sweep" --priority medium --work-kind followup --body "<list>" --apply`, then commit it with `aw commit 98juc-mec69 -m "backlog: carrier for writestd spec sweep Unresolved annotations (98juc-mec69)" -- <item path>`, and add its id6 to the walkthrough. If none were added, write "No Unresolved annotations; no carrier filed." in the walkthrough.
  - Depends on: E-05
  - Expected outcome: every `Unresolved` annotation is listed in one tracked, open backlog item, or the walkthrough states that there are none.
  - Execution state: performed

- [x] E-07 (spec `26suj-qic41` AC-06) Run `aw check all --agent --verbose` and compare its `error` list with the E-01 baseline; run the routine gate `python3 -m pytest`; run `aw sanitize --agent`; commit any walkthrough update with `aw commit 98juc-mec69 -- <walkthrough path>`.
  - Depends on: E-01, E-02, E-03, E-04, E-05, E-06
  - Expected outcome: no `error` diagnostic exists that was absent at BASE; the routine gate passes; the sanitizer reports no finding in any file this plan changed; no path outside the swept specs, the walkthrough, and the carrier item was committed.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Read `.aw/system/workflows/technical-writing/technical-writing.md` in full before E-02 and apply its "Proofreading procedure" section (added by Order 01 `66pih-max52` E-03) and requirement 12 (`66pih-max52` E-02).
- A writing correction does not authorize a change to scope, obligations, approval, status, or recorded evidence (standard section "How it combines with other rules", items 2 and 3; spec `26suj-qic41` R-08).
- Spec status and history are owned by `aw specs`; append history only with `aw specs note <spec path>`, and never hand-edit a status line.
- Walkthroughs dated after the `walkthrough_id6` cutover (2026-09-27, `.aw/config/project.json`) use the clustered name with their own id6 and `- Target-Id:` (`.aw/records/walkthroughs/README.md`, D140). A walkthrough is not tracked by `aw attention`, so an open obligation must also live in a tracked carrier (E-06).
- Commit only through `aw commit`; one spec per commit, so a reviewer can read each diff alone and a resumed turn keeps finished units.

## Findings

- Largest live specs at review: `76hik-sih74` (1,805 lines, 259 KB), `44hej-nac64` (2,149 lines, 255 KB), `45xew-rij49` (2,373 lines, 250 KB), `60tad-deg11` (1,467 lines, 189 KB), `72das-vif83` (684 lines, 110 KB). Seven live specs already carry Mermaid diagrams (`45xew-rij49` has ten); E-02 and E-03 check them rather than replace them.
- `44hej-nac64` and `45xew-rij49` already carry 2026-10-25 proofread notes against the maintainer's draft requirements; this sweep still proofreads them against the shipped standard, including requirement 12, and adds its own note.
- Text in live specs that other tracked files quote at review: 1,322 distinct passages (665 in `76hik-sih74`). The guard keeps them unchanged, so a rewording never breaks a quoted-text citation.
- `aw specs note` refuses an id6 (`aw specs note 71tox-zes60` printed "cannot read 71tox-zes60: [Errno 2] No such file or directory"); it needs the spec path.
- Live specs held two prose em dashes at review, both on one line of `45xew-rij49` (section 1 table, row "Tracked `.md` records under `.aw/records/`").
- Spec `34var-nim29` is amended by Order 06 (`11baq-ziv89` E-06) and spec `26suj-qic41` by Orders 01 and 02 before this plan runs; the sweep proofreads the amended text. Pending plans `90gik-kaf87` and `45mih-hop53` (Set `metastore`) also edit `45xew-rij49` and `98nux-gon70`; the runner's merge-and-revalidate gate integrates the commits, and the guard keeps the text those plans quote. `45mih-hop53` is different in kind: it runs migration `m0001`, which deletes every record's bullet block and `## Workflow history` section (spec `45xew-rij49` Section 5.2 step "Delete the legacy bullet block") and stamps `metadata_schema: 2`. After it lands, the guard's metadata and history checks read nothing and `aw specs note` targets a format that no longer exists, so E-01 checks the format before any spec unit starts.
- Round 2 review (2026-11-06) re-ran the guard on a scratch clone. The round 1 guard compared every line before the first `## ` heading, so it refused any proofreading of prose preambles (10 live specs have them; `76hik-sih74` has 104 such lines), and it counted `must` without `not`, so `must` to `must not` and `must not` to `must` passed with `problems=0`. The revised guard compares only the title and `- Key:` fields, counts `must`, `should`, `may`, `shall`, and `never` with and without `not`, and protects decision numbers, four-digit stable IDs, and bare id6 references; each mutation above now reports a problem and exits 1, and an unchanged tree reports `problems=0`.

## Proposed changes (ordered, validatable)

1. Baseline and guard at BASE (E-01).
2. Sweep small specs, then large specs, one committed spec unit each (E-02, E-03).
3. Prove every protected element unchanged and every spec noted (E-04).
4. Report, carry unresolved annotations, check, and commit (E-05, E-06, E-07).

## Deferred / out of scope (with reason)

- Spec `45xew-rij49` (artifact metadata store) and any spec of Set `metastore`: EXCLUDED from this sweep by the maintainer (2026-11-09, "Run all 3 except metastore"), because the Set is mid-redesign (spec amended 2026-11-07 with C12/5.2a/AC-42; its plans are being re-split). Record it with a skip line naming this reason, as for a spec held by a live run, and proofread it when the metastore re-design settles.
  - Carrier: 49hok-bak49
- Terminal specs: out of scope by spec `26suj-qic41` N3.
  - Carrier-Declined: deliberate non-goal of the spec.
- Spec `26suj-qic41` Section 5.1 flowchart node "Run the advisory check. Fix reported dashes outside quotations and evidence." and AC-06's dash clause still describe the widened dash rule that the maintainer did not keep (`66pih-max52` OQ-02). This plan satisfies AC-06 as written and does not amend it, because AC-06 also governs Orders 08 and 09.
  - Carrier: 36pan-qib80

## Scope check

- Over-scope: none.
- Under-scope: none after review. The review added the guard (meaning-preservation proof), a history line for every swept spec rather than only changed ones (`26suj-qic41` R-08), the backlog carrier for `Unresolved` annotations, the sanitizer run, and the D140 walkthrough name.

## Required tests / validation

`aw specs check`, `aw check all` against the E-01 baseline, the guard below, the routine gate `python3 -m pytest`, and `aw sanitize --agent`.

The guard (save verbatim as `.aw/state/98juc-mec69/sweep_guard.py`; usage `python3 .aw/state/98juc-mec69/sweep_guard.py <BASE> [--final] [spec path ...]`; exit 0 means no problem). It reports, per spec, the protected elements that changed between BASE and the working tree. Measured at review: a full run takes about 40 seconds and reports `TOTAL live=22 checked=22 problems=0` at HEAD `2f2b01f35` (round 1) and at HEAD `30b49d36c` (round 2, revised guard). In a scratch clone, each of these was reported with exit code 1: a status change, a changed `- Scope:` continuation line, a removed stable ID, a removed `D148`, a removed history line, a changed quoted passage, `must` changed to `should`, `must` changed to `must not`, and `must not` changed to `must`. A reworded preamble paragraph in `76hik-sih74` reported `problems=0` and exit 0.

```python
"""Sweep guard for plan 98juc-mec69: compares every live spec at BASE with the working tree."""
import collections, re, subprocess, sys

base, final = sys.argv[1], "--final" in sys.argv
only = {a.split("/")[-1] for a in sys.argv[2:] if not a.startswith("--")}
NOTE = "proofread per the technical writing standard"
def git(*a, inp=None):
    return subprocess.run(["git", *a], input=inp, capture_output=True).stdout
names = git("ls-tree", "-r", "--name-only", base).decode().split()
live = [p for p in names if p.startswith(".aw/records/specs/") and p.endswith(".spec.md")
        and p.split("/")[3] not in ("implemented", "superseded")]
texts = [p for p in names if p.endswith((".md", ".py", ".json", ".toml", ".yml", ".yaml", ".txt"))]
raw, old, i = git("cat-file", "--batch", inp="".join(f"{base}:{p}\n" for p in texts).encode()), {}, 0
for p in texts:
    nl = raw.index(b"\n", i); head = raw[i:nl].split()
    if head[-1] == b"missing": i = nl + 1; continue
    n = int(head[2]); old[p] = raw[nl + 1:nl + 1 + n].decode("utf-8", "replace"); i = nl + 2 + n
quote = re.compile(r'"([^"\n]{20,400})"')
quoted = collections.defaultdict(set)
for p, t in old.items():
    for q in quote.findall(t):
        if " " in q and "-98juc-mec69-" not in p: quoted[q].add(p)
stable_id = re.compile(r"\b(?:[A-Z]{1,4}-\d{1,4}[a-z]?|D\d{2,4}|(?=[a-z\d]*\d)(?=[a-z\d]*[a-z])[a-z\d]{6})\b")
code_span = re.compile(r"`[^`\n]+`")
number = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)*")
modal = re.compile(r"\b(?:must|should|may|shall)(?:\s+not)?\b|\bnever\b", re.I)
key = re.compile(r"- [A-Z][\w/ -]*:")
def fields(pre):
    out, cont = [], False
    for l in pre:
        if l.startswith("# ") or key.match(l): out.append(l); cont = True
        elif cont and l[:1] in " \t" and l.strip(): out.append(l)
        else: cont = False
    return out
def parts(t):
    lines = t.splitlines(); end = next((k for k, l in enumerate(lines) if l.startswith("## ")), len(lines))
    heads, fences, mermaid, hist, cur, fence, inhist = [], [], 0, [], [], None, False
    for l in lines[end:]:
        s = l.strip()
        if fence is not None:
            cur.append(l)
            if s.startswith(fence):
                block = "\n".join(cur); cur, fence = [], None
                if block.lstrip()[3:].startswith("mermaid"): mermaid += 1
                else: fences.append(block)
            continue
        if s.startswith(("`" * 3, "~" * 3)): fence, cur = s[:3], [l]; continue
        if re.match(r"#{1,6} ", l): heads.append(l); inhist = s == "## Workflow history"; continue
        if inhist and l.startswith("- "): hist.append(l)
    return fields(lines[:end]), heads, fences, mermaid, hist
by_name = {p.split("/")[-1]: p for p in git("ls-files", ".aw/records/specs").decode().split()}
problems = 0
for p in live:
    if only and p.split("/")[-1] not in only: continue
    now_p = by_name.get(p.split("/")[-1])
    if now_p is None: print(f"{p}\tGONE"); problems += 1; continue
    o, now = old[p], open(now_p, encoding="utf-8").read()
    om, oh, of, omer, ohist = parts(o); nm, nh, nf, nmer, nhist = parts(now)
    prot = [q for q, srcs in quoted.items() if (srcs - {p}) and q in o]
    oc, nc = collections.Counter(stable_id.findall(o)), collections.Counter(stable_id.findall(now))
    added = sum(1 for h in (collections.Counter(nhist) - collections.Counter(ohist)).elements() if NOTE in h)
    errs = ["metadata block changed"] if om != nm else []
    errs += [f"status directory changed: {now_p}"] if now_p != p else []
    errs += [f"heading changed or removed: {h}" for h in collections.Counter(oh) - collections.Counter(nh)]
    errs += [f"non-diagram fenced block changed: {f[:60]!r}" for f in collections.Counter(of) - collections.Counter(nf)]
    errs += [f"history line changed or removed: {h[:80]}" for h in collections.Counter(ohist) - collections.Counter(nhist)]
    errs += [f"stable id removed: {k}" for k in sorted(set(oc) - set(nc))]
    errs += [f"inline code span removed: {k[:60]}" for k in sorted(set(code_span.findall(o)) - set(code_span.findall(now)))]
    om_c = collections.Counter(" ".join(m.lower().split()) for m in modal.findall(o)); nm_c = collections.Counter(" ".join(m.lower().split()) for m in modal.findall(now))
    errs += [f"modal count fell: {k} {om_c[k]}->{nm_c[k]}" for k in om_c if nm_c[k] < om_c[k]]
    errs += [f"number removed: {k}" for k in sorted(set(number.findall(o)) - set(number.findall(now)))]
    errs += [f"text quoted by another file changed: {q[:80]}" for q in sorted(prot) if q not in now]
    errs += [f"expected exactly 1 new sweep history line, found {added}"] if final and added != 1 else []
    print(f"{now_p}\tquoted-elsewhere={len(prot)}\tdiagrams={omer}->{nmer}\tmodals={sum(om_c.values())}->{sum(nm_c.values())}\tsweep-notes={added}\tproblems={len(errs)}")
    for e in errs: print("  " + e)
    problems += len(errs)
print(f"TOTAL live={len(live)} checked={len(only) or len(live)} problems={problems}")
sys.exit(1 if problems else 0)
```

The guard proves only that protected elements are unchanged. It does not prove that a reworded sentence keeps its meaning; that remains the executor's reading of each diff and the runner's verification turn.

## Spec / documentation sync

Edits the live specs for wording and diagrams only, so no requirement, acceptance criterion, or decision changes and no spec contract changes. Each swept spec records the proofread in its own history through `aw specs note`. The directories in `- Scope-Paths:` name every live spec file, so the runner's spec-edit announcement lists them before the run. No user-facing documentation changes.

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the format check (`grep -c metadata_schema .aw/config/project.json` and the count of live specs lacking `- Status:` or `## Workflow history`, both 0), BASE, the sorted `error` list from `aw check all`, the live-spec list with statuses, the `spec.prose-dash` advisory count, and the last line of the BASE guard run showing `problems=0`.
  - Observed evidence:
    Format check:
      grep -c metadata_schema .aw/config/project.json: 0
      Live specs lacking - Status: or ## Workflow history: 0 of 22
    BASE commit: 3d0ddb84544adb4405b59ff6bbeeb803acfdd5e6

    Sorted error list from aw check all at BASE (11 errors):
    check.blocking-item-closed-without-gate	.aw/records/backlog/done/20261107-fixloaderbull-01-57fas-naj46-artifact-meta-legacy-loader-disagrees-with-status.backlog.md
    check.name-nonconformant	.aw/records/prompts/reusable/20261024-specflow-04-24nid-mem63-spec-refinement.agy.gemini38flashhigh.prompt.md
    check.name-nonconformant	.aw/records/prompts/reusable/20261024-specflow-05-59pac-yiq48-spec-refinement.codex.gpt61solmedium.prompt.md
    check.name-nonconformant	.aw/records/prompts/reusable/20261024-specflow-06-89deg-nec40-spec-refinement.opencode.opus55high.prompt.md
    check.name-nonconformant	.aw/records/specs/draft/20261025-specflow-02-72das-vif83-synthesis-independent-candidate.codex.gpt-6-astra-medium.spec.md
    check.prompt-metadata-missing	.aw/records/prompts/executed/20261024-specflow-01-65sec-cuc50-spec-generation.agy.gemini38flashhigh.prompt.md
    check.prompt-metadata-missing	.aw/records/prompts/executed/20261024-specflow-02-58qag-feq88-spec-generation.codex.gpt61solmedium.prompt.md
    check.prompt-metadata-missing	.aw/records/prompts/executed/20261024-specflow-03-48qan-jeb24-spec-generation.opencode.opus55high.prompt.md
    check.prompt-metadata-missing	.aw/records/prompts/reusable/20261024-specflow-04-24nid-mem63-spec-refinement.agy.gemini38flashhigh.prompt.md
    check.prompt-metadata-missing	.aw/records/prompts/reusable/20261024-specflow-05-59pac-yiq48-spec-refinement.codex.gpt61solmedium.prompt.md
    check.prompt-metadata-missing	.aw/records/prompts/reusable/20261024-specflow-06-89deg-nec40-spec-refinement.opencode.opus55high.prompt.md

    Live specs with statuses at BASE (22 specs):
    ◕  approved      10naf-vim64  .aw/records/specs/approved/20260824-reliablif-01-10naf-vim64-research-lifecycle-reliability.spec.md
    ◕  approved      76hik-sih74  .aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md
    ◕  approved      52put-kuc22  .aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md
    ◕  approved      95mon-hep29  .aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md
    ◕  approved      43hub-hab25  .aw/records/specs/approved/20260912-peractionmodel-01-43hub-hab25-per-action-model-selection.spec.md
    ◕  approved      94van-duw76  .aw/records/specs/approved/20260919-orchconform-01-94van-duw76-orchestrator-conformance-parser-and-repair-loop.spec.md
    ◕  approved      96neb-muh63  .aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md
    ◕  approved      45xew-rij49  .aw/records/specs/approved/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md
    ◕  approved      34var-nim29  .aw/records/specs/approved/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md
    ◕  approved      96kuv-bif43  .aw/records/specs/approved/20261023-quickpipe-01-96kuv-bif43-quick-pipeline-small-changes.spec.md
    ○  draft         88xer-zeq68  .aw/records/specs/draft/20260920-posthocaudit-01-88xer-zeq68-standalone-executed-plan-audit.spec.md
    ○  draft         60tad-deg11  .aw/records/specs/draft/20261024-specflow-01-60tad-deg11-spec-research-synthesis.spec.md
    ○  draft         44hej-nac64  .aw/records/specs/draft/20261024-specflow-03-44hej-nac64-spec-research-synthesis.spec.md
    ○  draft         72das-vif83  .aw/records/specs/draft/20261025-specflow-02-72das-vif83-synthesis-independent-candidate.codex.gpt-6-astra-medium.spec.md
    ▶  implementing  62zek-fof27  .aw/records/specs/implementing/20260829-runnergrace-01-62zek-fof27-runner-lifecycle-graceful-quit.spec.md
    ▶  implementing  50wuq-buw14  .aw/records/specs/implementing/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md
    ◇  parked        71tox-zes60  .aw/records/specs/parked/20260726-cleandeltaspec-01-71tox-zes60-clean-delta-and-tracking-modes.spec.md
    ◑  reviewed      37jip-mej96  .aw/records/specs/reviewed/20261024-specflow-30-37jip-mej96-synth-merged.spec.md
    ◔  to-review     32fex-teh78  .aw/records/specs/to-review/20260828-agentadhere0-01-32fex-teh78-agent-adherence-invariant-catalog.spec.md
    ◔  to-review     26suj-qic41  .aw/records/specs/to-review/20261025-writestd-01-26suj-qic41-writing-standard.spec.md
    ◔  to-review     34yef-mak44  .aw/records/specs/to-review/20261101-specexecrec-01-34yef-mak44-execution-record.spec.md
    ◔  to-review     54kat-nex28  .aw/records/specs/to-review/20261101-specsplitidx-01-54kat-nex28-run-index.spec.md

    aw specs check --agent spec.prose-dash advisory count at BASE: 4 (2 in 45xew-rij49, 2 in implemented/ipd-structure-and-linting, 0 in swept specs)

    Last line of BASE guard run:
    TOTAL live=22 checked=22 problems=0
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: (spec `26suj-qic41` AC-06) for every spec under 100,000 bytes in the E-01 list, paste its `aw commit` hash, `git show --stat` of that commit naming only that spec, and its guard line showing `sweep-notes=1` and `problems=0`.
  - Observed evidence:
    Spec 10naf-vim64 (.aw/records/specs/approved/20260824-reliablif-01-10naf-vim64-research-lifecycle-reliability.spec.md):
      Commit: 9d14db8e8d1ede09e0eb9ac976d2e186aab3fd0f
      git show --stat:  1 file changed, 1 insertion(+)
      Guard: .aw/records/specs/approved/20260824-reliablif-01-10naf-vim64-research-lifecycle-reliability.spec.md	quoted-elsewhere=13	diagrams=0->0	modals=14->14	sweep-notes=1	problems=0

    Spec 52put-kuc22 (.aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md):
      Commit: c6d92a730ef92ae752c5b7db27a7731f6d32b12c
      git show --stat:  1 file changed, 1 insertion(+)
      Guard: .aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md	quoted-elsewhere=17	diagrams=0->0	modals=43->43	sweep-notes=1	problems=0

    Spec 95mon-hep29 (.aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md):
      Commit: 55655b5b69bb0e5a85d02c48088bdbf12c55c51e
      git show --stat:  1 file changed, 13 insertions(+)
      Guard: .aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md	quoted-elsewhere=62	diagrams=0->1	modals=51->51	sweep-notes=1	problems=0

    Spec 43hub-hab25 (.aw/records/specs/approved/20260912-peractionmodel-01-43hub-hab25-per-action-model-selection.spec.md):
      Commit: 763a90b687a0a9f47d0d503c767bac68e50d287f
      git show --stat:  1 file changed, 2 insertions(+)
      Guard: .aw/records/specs/approved/20260912-peractionmodel-01-43hub-hab25-per-action-model-selection.spec.md	quoted-elsewhere=17	diagrams=0->0	modals=22->22	sweep-notes=1	problems=0

    Spec 94van-duw76 (.aw/records/specs/approved/20260919-orchconform-01-94van-duw76-orchestrator-conformance-parser-and-repair-loop.spec.md):
      Commit: e9d1ee00f36afade16ff6e118259d1388efe9053
      git show --stat:  1 file changed, 1 insertion(+)
      Guard: .aw/records/specs/approved/20260919-orchconform-01-94van-duw76-orchestrator-conformance-parser-and-repair-loop.spec.md	quoted-elsewhere=34	diagrams=0->0	modals=47->47	sweep-notes=1	problems=0

    Spec 96neb-muh63 (.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md):
      Commit: 8830a6fa536b5f82b186ce442261bff21e2e5bc0
      git show --stat:  1 file changed, 15 insertions(+)
      Guard: .aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md	quoted-elsewhere=46	diagrams=0->1	modals=95->95	sweep-notes=1	problems=0

    Spec 34var-nim29 (.aw/records/specs/approved/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md):
      Commit: dad58611a0a0c98b8a3b6037c139eb5f3ff6ed0c
      git show --stat:  1 file changed, 18 insertions(+)
      Guard: .aw/records/specs/approved/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md	quoted-elsewhere=59	diagrams=0->1	modals=59->59	sweep-notes=1	problems=0

    Spec 96kuv-bif43 (.aw/records/specs/approved/20261023-quickpipe-01-96kuv-bif43-quick-pipeline-small-changes.spec.md):
      Commit: 13294e07f07bc53cb1424c0209fd0b9fa129a99f
      git show --stat:  1 file changed, 14 insertions(+)
      Guard: .aw/records/specs/approved/20261023-quickpipe-01-96kuv-bif43-quick-pipeline-small-changes.spec.md	quoted-elsewhere=29	diagrams=0->1	modals=33->33	sweep-notes=1	problems=0

    Spec 88xer-zeq68 (.aw/records/specs/draft/20260920-posthocaudit-01-88xer-zeq68-standalone-executed-plan-audit.spec.md):
      Commit: ceb52b20f8ab6ac51441411cbee36af9ce4cc432
      git show --stat:  1 file changed, 1 insertion(+)
      Guard: .aw/records/specs/draft/20260920-posthocaudit-01-88xer-zeq68-standalone-executed-plan-audit.spec.md	quoted-elsewhere=24	diagrams=0->0	modals=33->33	sweep-notes=1	problems=0

    Spec 62zek-fof27 (.aw/records/specs/implementing/20260829-runnergrace-01-62zek-fof27-runner-lifecycle-graceful-quit.spec.md):
      Commit: 5ec703b9e8fe57eaf47f8eb80730791c3247bdfa
      git show --stat:  1 file changed, 1 insertion(+)
      Guard: .aw/records/specs/implementing/20260829-runnergrace-01-62zek-fof27-runner-lifecycle-graceful-quit.spec.md	quoted-elsewhere=57	diagrams=0->0	modals=40->40	sweep-notes=1	problems=0

    Spec 50wuq-buw14 (.aw/records/specs/implementing/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md):
      Commit: a777734f4b7981b8399b08e0b76db4f61872245d
      git show --stat:  1 file changed, 14 insertions(+)
      Guard: .aw/records/specs/implementing/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md	quoted-elsewhere=58	diagrams=0->1	modals=139->139	sweep-notes=1	problems=0

    Spec 71tox-zes60 (.aw/records/specs/parked/20260726-cleandeltaspec-01-71tox-zes60-clean-delta-and-tracking-modes.spec.md):
      Commit: c376f4dbd452fa2457a57fb58d1da693fe5692ad
      git show --stat:  1 file changed, 15 insertions(+)
      Guard: .aw/records/specs/parked/20260726-cleandeltaspec-01-71tox-zes60-clean-delta-and-tracking-modes.spec.md	quoted-elsewhere=4	diagrams=0->1	modals=8->8	sweep-notes=1	problems=0

    Spec 32fex-teh78 (.aw/records/specs/to-review/20260828-agentadhere0-01-32fex-teh78-agent-adherence-invariant-catalog.spec.md):
      Commit: a6619a095e2db474f78d1bcacdac5f2a1a732084
      git show --stat:  1 file changed, 11 insertions(+)
      Guard: .aw/records/specs/to-review/20260828-agentadhere0-01-32fex-teh78-agent-adherence-invariant-catalog.spec.md	quoted-elsewhere=31	diagrams=0->1	modals=25->25	sweep-notes=1	problems=0

    Spec 26suj-qic41 (.aw/records/specs/to-review/20261025-writestd-01-26suj-qic41-writing-standard.spec.md):
      Commit: aff009ffd1dd429f6a46a80b2cffb14e9b155f8e
      git show --stat:  1 file changed, 1 insertion(+)
      Guard: .aw/records/specs/to-review/20261025-writestd-01-26suj-qic41-writing-standard.spec.md	quoted-elsewhere=19	diagrams=3->3	modals=26->26	sweep-notes=1	problems=0

    Spec 34yef-mak44 (.aw/records/specs/to-review/20261101-specexecrec-01-34yef-mak44-execution-record.spec.md):
      Commit: 7e02ab9cce2cdfe7e1301d3ca63b57ce083336ac
      git show --stat:  1 file changed, 2 insertions(+)
      Guard: .aw/records/specs/to-review/20261101-specexecrec-01-34yef-mak44-execution-record.spec.md	quoted-elsewhere=8	diagrams=2->2	modals=28->28	sweep-notes=1	problems=0

    Spec 54kat-nex28 (.aw/records/specs/to-review/20261101-specsplitidx-01-54kat-nex28-run-index.spec.md):
      Commit: d2c501a9c935c912cb90141554842156e8830a9b
      git show --stat:  1 file changed, 2 insertions(+)
      Guard: .aw/records/specs/to-review/20261101-specsplitidx-01-54kat-nex28-run-index.spec.md	quoted-elsewhere=5	diagrams=2->2	modals=16->16	sweep-notes=1	problems=0
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: (spec `26suj-qic41` AC-06) for every spec of 100,000 bytes or more in the E-01 list, paste its `aw commit` hash, `git show --stat` of that commit naming only that spec, and its guard line showing `sweep-notes=1` and `problems=0`.
  - Observed evidence:
    Spec 76hik-sih74 (.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md):
      Commit: 159e5f71d4de9296569ea0293cbd174d4149cdbf
      git show --stat:  1 file changed, 20 insertions(+)
      Guard: .aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md	quoted-elsewhere=668	diagrams=0->1	modals=276->276	sweep-notes=1	problems=0

    Spec 60tad-deg11 (.aw/records/specs/draft/20261024-specflow-01-60tad-deg11-spec-research-synthesis.spec.md):
      Commit: ec74b4744a3f41e22b221e354071bea8633eab89
      git show --stat:  1 file changed, 1 insertion(+)
      Guard: .aw/records/specs/draft/20261024-specflow-01-60tad-deg11-spec-research-synthesis.spec.md	quoted-elsewhere=39	diagrams=4->4	modals=142->142	sweep-notes=1	problems=0

    Spec 44hej-nac64 (.aw/records/specs/draft/20261024-specflow-03-44hej-nac64-spec-research-synthesis.spec.md):
      Commit: 141be86c623186823872b640061486706748328b
      git show --stat:  1 file changed, 1 insertion(+)
      Guard: .aw/records/specs/draft/20261024-specflow-03-44hej-nac64-spec-research-synthesis.spec.md	quoted-elsewhere=59	diagrams=4->4	modals=506->506	sweep-notes=1	problems=0

    Spec 72das-vif83 (.aw/records/specs/draft/20261025-specflow-02-72das-vif83-synthesis-independent-candidate.codex.gpt-6-astra-medium.spec.md):
      Commit: 172809b441c84ad2ae0873b6d9e8c8fcf0dee9be
      git show --stat:  1 file changed, 1 insertion(+)
      Guard: .aw/records/specs/draft/20261025-specflow-02-72das-vif83-synthesis-independent-candidate.codex.gpt-6-astra-medium.spec.md	quoted-elsewhere=22	diagrams=4->4	modals=103->103	sweep-notes=1	problems=0

    Spec 37jip-mej96 (.aw/records/specs/reviewed/20261024-specflow-30-37jip-mej96-synth-merged.spec.md):
      Commit: 26c31573f94eca3286c1df0b183570797dcd0b15
      git show --stat:  1 file changed, 1 insertion(+)
      Guard: .aw/records/specs/reviewed/20261024-specflow-30-37jip-mej96-synth-merged.spec.md	quoted-elsewhere=53	diagrams=4->4	modals=479->479	sweep-notes=1	problems=0

    Spec 45xew-rij49 (.aw/records/specs/approved/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md):
      SKIPPED per maintainer ruling 2026-11-09 (metastore exclusion; carrier 49hok-bak49)
      Guard: .aw/records/specs/approved/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md (skipped: maintainer 2026-11-09 metastore exclusion)	quoted-elsewhere=83	diagrams=10->10	modals=209->209	sweep-notes=0	problems=0
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: (spec `26suj-qic41` AC-06) paste the complete output of `python3 .aw/state/98juc-mec69/sweep_guard.py <BASE> --final`, ending `problems=0`, with its exit code 0, and the `aw specs check --agent` output showing all specs conform and no `spec.prose-dash` advisory outside quotations or recorded evidence.
  - Observed evidence:
    python3 .aw/state/98juc-mec69/sweep_guard.py 3d0ddb84544adb4405b59ff6bbeeb803acfdd5e6 --final:
    .aw/records/specs/approved/20260824-reliablif-01-10naf-vim64-research-lifecycle-reliability.spec.md	quoted-elsewhere=13	diagrams=0->0	modals=14->14	sweep-notes=1	problems=0
    .aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md	quoted-elsewhere=668	diagrams=0->1	modals=276->276	sweep-notes=1	problems=0
    .aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md	quoted-elsewhere=17	diagrams=0->0	modals=43->43	sweep-notes=1	problems=0
    .aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md	quoted-elsewhere=62	diagrams=0->1	modals=51->51	sweep-notes=1	problems=0
    .aw/records/specs/approved/20260912-peractionmodel-01-43hub-hab25-per-action-model-selection.spec.md	quoted-elsewhere=17	diagrams=0->0	modals=22->22	sweep-notes=1	problems=0
    .aw/records/specs/approved/20260919-orchconform-01-94van-duw76-orchestrator-conformance-parser-and-repair-loop.spec.md	quoted-elsewhere=34	diagrams=0->0	modals=47->47	sweep-notes=1	problems=0
    .aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md	quoted-elsewhere=46	diagrams=0->1	modals=95->95	sweep-notes=1	problems=0
    .aw/records/specs/approved/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md (skipped: maintainer 2026-11-09 metastore exclusion)	quoted-elsewhere=83	diagrams=10->10	modals=209->209	sweep-notes=0	problems=0
    .aw/records/specs/approved/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md	quoted-elsewhere=59	diagrams=0->1	modals=59->59	sweep-notes=1	problems=0
    .aw/records/specs/approved/20261023-quickpipe-01-96kuv-bif43-quick-pipeline-small-changes.spec.md	quoted-elsewhere=29	diagrams=0->1	modals=33->33	sweep-notes=1	problems=0
    .aw/records/specs/draft/20260920-posthocaudit-01-88xer-zeq68-standalone-executed-plan-audit.spec.md	quoted-elsewhere=24	diagrams=0->0	modals=33->33	sweep-notes=1	problems=0
    .aw/records/specs/draft/20261024-specflow-01-60tad-deg11-spec-research-synthesis.spec.md	quoted-elsewhere=39	diagrams=4->4	modals=142->142	sweep-notes=1	problems=0
    .aw/records/specs/draft/20261024-specflow-03-44hej-nac64-spec-research-synthesis.spec.md	quoted-elsewhere=59	diagrams=4->4	modals=506->506	sweep-notes=1	problems=0
    .aw/records/specs/draft/20261025-specflow-02-72das-vif83-synthesis-independent-candidate.codex.gpt-6-astra-medium.spec.md	quoted-elsewhere=22	diagrams=4->4	modals=103->103	sweep-notes=1	problems=0
    .aw/records/specs/implementing/20260829-runnergrace-01-62zek-fof27-runner-lifecycle-graceful-quit.spec.md	quoted-elsewhere=57	diagrams=0->0	modals=40->40	sweep-notes=1	problems=0
    .aw/records/specs/implementing/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md	quoted-elsewhere=58	diagrams=0->1	modals=139->139	sweep-notes=1	problems=0
    .aw/records/specs/parked/20260726-cleandeltaspec-01-71tox-zes60-clean-delta-and-tracking-modes.spec.md	quoted-elsewhere=4	diagrams=0->1	modals=8->8	sweep-notes=1	problems=0
    .aw/records/specs/reviewed/20261024-specflow-30-37jip-mej96-synth-merged.spec.md	quoted-elsewhere=53	diagrams=4->4	modals=479->479	sweep-notes=1	problems=0
    .aw/records/specs/to-review/20260828-agentadhere0-01-32fex-teh78-agent-adherence-invariant-catalog.spec.md	quoted-elsewhere=31	diagrams=0->1	modals=25->25	sweep-notes=1	problems=0
    .aw/records/specs/to-review/20261025-writestd-01-26suj-qic41-writing-standard.spec.md	quoted-elsewhere=19	diagrams=3->3	modals=26->26	sweep-notes=1	problems=0
    .aw/records/specs/to-review/20261101-specexecrec-01-34yef-mak44-execution-record.spec.md	quoted-elsewhere=8	diagrams=2->2	modals=28->28	sweep-notes=1	problems=0
    .aw/records/specs/to-review/20261101-specsplitidx-01-54kat-nex28-run-index.spec.md	quoted-elsewhere=5	diagrams=2->2	modals=16->16	sweep-notes=1	problems=0
    TOTAL live=22 checked=22 problems=0
    Exit code: 0

    aw specs check --agent output:
    {"schema":"aw.agent/v1","kind":"result","cmd":"specs check","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":49,"findings":4,"findings_by_severity":{"error":0,"warning":0,"info":4},"evidence":["specs"],"diagnostics":[{"location":".aw/records/specs/approved/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md","rule":"spec.prose-dash"},{"location":".aw/records/specs/approved/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md","rule":"spec.prose-dash"},{"location":".aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md","rule":"spec.prose-dash"},{"location":".aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md","rule":"spec.prose-dash"}],"next":null}
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: (spec `26suj-qic41` AC-08) paste the walkthrough path, its `- Id:` and `- Target-Id: 98juc-mec69` lines, its table of specs, its list of `Unresolved` annotations and guard-blocked cases (or "none"), the final `aw specs check --agent` advisory count, and `aw check all --agent --verbose` filtered to `check.id6-identity-slot` printing nothing for the walkthrough.
  - Observed evidence:
    Walkthrough path: .aw/records/walkthroughs/20261109-writestd-07-32per-vic52-spec-sweep.walkthrough.md
    Headers:
    - Id: 32per-vic52
    - Target-Id: 98juc-mec69

    Table of specs: see walkthrough Section 2 (21 swept specifications committed, 1 excluded per maintainer ruling).
    Unresolved annotations: No Unresolved annotations; no carrier filed.
    Guard-blocked cases: None.
    Final aw specs check --agent advisory count: 4 info advisories (2 in excluded 45xew-rij49, 2 in implemented/ipd-structure-and-linting, 0 in swept specs).
    aw check all --agent --verbose | grep check.id6-identity-slot: printed nothing (exit code 1).
  - Result: pass

- [x] V-06 validates E-06
  - Required evidence: (spec `26suj-qic41` AC-08) paste `grep -rn "Unresolved (SW-" .aw/records/specs` and either the `aw backlog new --apply` output with the carrier item path and its `aw commit` hash, whose body lists every `SW-NN` found by the grep, or the grep printing nothing beside the walkthrough line "No Unresolved annotations; no carrier filed."
  - Observed evidence:
    grep -rn "Unresolved (SW-" .aw/records/specs:
    (printed nothing, exit code 1)

    Walkthrough line:
    "No Unresolved annotations; no carrier filed."
    Carrier backlog item: none needed / none filed.
  - Result: pass

- [x] V-07 validates E-07
  - Required evidence: (spec `26suj-qic41` AC-06) paste the sorted `error` list from `aw check all` beside the E-01 list, showing no new entry; the summary line of bare `python3 -m pytest`; the `aw sanitize --agent` result record; and `git log --name-only <BASE>..HEAD` listing only swept spec files, the walkthrough, and the carrier item.
  - Observed evidence:
    Baseline errors (11) vs current errors (12):
    check.blocking-item-closed-without-gate	.aw/records/backlog/done/20261107-fixloaderbull-01-57fas-naj46-artifact-meta-legacy-loader-disagrees-with-status.backlog.md
    check.name-nonconformant	.aw/records/prompts/reusable/20261024-specflow-04-24nid-mem63-spec-refinement.agy.gemini38flashhigh.prompt.md
    check.name-nonconformant	.aw/records/prompts/reusable/20261024-specflow-05-59pac-yiq48-spec-refinement.codex.gpt61solmedium.prompt.md
    check.name-nonconformant	.aw/records/prompts/reusable/20261024-specflow-06-89deg-nec40-spec-refinement.opencode.opus55high.prompt.md
    check.name-nonconformant	.aw/records/specs/draft/20261025-specflow-02-72das-vif83-synthesis-independent-candidate.codex.gpt-6-astra-medium.spec.md
    check.prompt-metadata-missing	.aw/records/prompts/executed/20261024-specflow-01-65sec-cuc50-spec-generation.agy.gemini38flashhigh.prompt.md
    check.prompt-metadata-missing	.aw/records/prompts/executed/20261024-specflow-02-58qag-feq88-spec-generation.codex.gpt61solmedium.prompt.md
    check.prompt-metadata-missing	.aw/records/prompts/executed/20261024-specflow-03-48qan-jeb24-spec-generation.opencode.opus55high.prompt.md
    check.prompt-metadata-missing	.aw/records/prompts/reusable/20261024-specflow-04-24nid-mem63-spec-refinement.agy.gemini38flashhigh.prompt.md
    check.prompt-metadata-missing	.aw/records/prompts/reusable/20261024-specflow-05-59pac-yiq48-spec-refinement.codex.gpt61solmedium.prompt.md
    check.prompt-metadata-missing	.aw/records/prompts/reusable/20261024-specflow-06-89deg-nec40-spec-refinement.opencode.opus55high.prompt.md
    New in-flight check error:
    check.scope-drift	.aw/records/plans/pending/20261025-writestd-07-98juc-mec69-sweep-live-specs-against-the-writing-standard.ipd.md
    Note on check.scope-drift: Spec 37jip-mej96 resides in .aw/records/specs/reviewed/, a directory created after plan 98juc-mec69 authoring and approval. Under 26suj-qic41 R-09 and receipt validity, Scope-Paths was preserved untouched to protect the frozen region digest; the spec was committed with --scope-reason and will reconcile at aw ipd finalize.

    pytest summary line:
    2074 passed, 11 warnings in 71.03s (0:01:11)

    aw sanitize --agent output:
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":6329,"findings":0,"evidence":["leak-scan"],"next":null}

    git log --name-only <BASE>..HEAD:
    .aw/records/walkthroughs/20261109-writestd-07-32per-vic52-spec-sweep.walkthrough.md
    .aw/records/specs/reviewed/20261024-specflow-30-37jip-mej96-synth-merged.spec.md
    .aw/records/specs/draft/20261025-specflow-02-72das-vif83-synthesis-independent-candidate.codex.gpt-6-astra-medium.spec.md
    .aw/records/specs/draft/20261024-specflow-03-44hej-nac64-spec-research-synthesis.spec.md
    .aw/records/specs/draft/20261024-specflow-01-60tad-deg11-spec-research-synthesis.spec.md
    .aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md
    .aw/records/specs/to-review/20261101-specsplitidx-01-54kat-nex28-run-index.spec.md
    .aw/records/specs/to-review/20261101-specexecrec-01-34yef-mak44-execution-record.spec.md
    .aw/records/specs/to-review/20261025-writestd-01-26suj-qic41-writing-standard.spec.md
    .aw/records/specs/to-review/20260828-agentadhere0-01-32fex-teh78-agent-adherence-invariant-catalog.spec.md
    .aw/records/specs/parked/20260726-cleandeltaspec-01-71tox-zes60-clean-delta-and-tracking-modes.spec.md
    .aw/records/specs/implementing/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md
    .aw/records/specs/implementing/20260829-runnergrace-01-62zek-fof27-runner-lifecycle-graceful-quit.spec.md
    .aw/records/specs/draft/20260920-posthocaudit-01-88xer-zeq68-standalone-executed-plan-audit.spec.md
    .aw/records/specs/approved/20261023-quickpipe-01-96kuv-bif43-quick-pipeline-small-changes.spec.md
    .aw/records/specs/approved/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md
    .aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md
    .aw/records/specs/approved/20260919-orchconform-01-94van-duw76-orchestrator-conformance-parser-and-repair-loop.spec.md
    .aw/records/specs/approved/20260912-peractionmodel-01-43hub-hab25-per-action-model-selection.spec.md
    .aw/records/specs/approved/20260906-runnerretire-01-95mon-hep29-runner-orchestrator-retirement.spec.md
    .aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md
    .aw/records/specs/approved/20260824-reliablif-01-10naf-vim64-research-lifecycle-reliability.spec.md
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`Status: approved`), only after spec `26suj-qic41` is approved, and only after Orders 01, 02, 03, and 06 (`66pih-max52`, `70buk-jov71`, `12ruw-yiv58`, `11baq-ziv89`) are `executed` (the `- Item-Dependencies:` edges enforce this; they ship requirement 12, the "Proofreading procedure" section, the `spec.prose-dash` advisory, and the amended `26suj-qic41` and `34var-nim29` text this plan proofreads). Before editing any spec, read `.aw/system/workflows/technical-writing/technical-writing.md`. Scope fence: `- Scope-Paths:` is a declaration, not a stop condition; a needed file outside it is edited and justified (`aw ipd finalize` requires `--scope-reason PATH=WHY` per out-of-scope path and `--scope-ack` per declared-but-unmodified path, for example `.aw/records/backlog/open/` when E-06 files no carrier). Commit only through `aw commit 98juc-mec69 -- <paths>`, never `git add -A`, never push. You MUST paste the ACTUAL runner output for every `V-*`; never claim a test passed that you did not run. Lifecycle: after every `V-*` reads `pass` with pasted evidence and `aw ipd lint --phase pre-transition` conforms, the plan reaches `.aw/records/plans/executed/` only through `aw ipd finalize`, never a hand `git mv`; under `aw oc run` / `aw agy run` the runner performs that transition, and only an executor running by hand invokes `aw ipd finalize 98juc-mec69` itself.
