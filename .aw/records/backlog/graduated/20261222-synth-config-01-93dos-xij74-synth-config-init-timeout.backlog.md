---
id: 93dos-xij74
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/93dos-xij74.jsonl; use `aw show 93dos-xij74`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

In tests/test_agent_surface_conformance.py::test_agent_surface_conformance_mutation[synth config init], agent_workflows/synth_config.py::config_init invokes agent_workflows/oc_models.py::discover_models under an isolated HOME, hitting the 20s CATALOG_TIMEOUT and emitting an unlisted slow-test warning. Stub or bound the catalog probe in isolated conformance fixtures or skip probing when no profiles are configured.
