---
id: 49kax-jah92
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/49kax-jah92.jsonl; use `aw show 49kax-jah92`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

agent_workflows/artifact_meta.py::file_id6 reads a candidate record file with Path(path).read_text(encoding='utf-8') inside an except OSError block that converts read failures into ValueError. Because UnicodeDecodeError subclasses ValueError rather than OSError, calling file_id6 on a file that contains invalid UTF-8 bytes raises an unhandled UnicodeDecodeError instead of the documented ValueError with the unreadable file path.

Catch (OSError, UnicodeDecodeError) in agent_workflows/artifact_meta.py::file_id6 and raise ValueError with the path and decode failure detail. Add a regression test verifying that calling file_id6 on a non-UTF-8 file raises ValueError (not UnicodeDecodeError) naming the unreadable path.
