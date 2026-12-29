---
id: 18fin-wib10
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/18fin-wib10.jsonl; use `aw show 18fin-wib10`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

tests/test_agy_runipd_cli.py::AgyReviewsSelectorDocumentedTests.test_reviews_selector_documented_in_parser fails on main because line 1596 still asserts 'IPDs only' in agy_runipd.build_parser().description after commit c2355928ef3e442f73873cd8bbf9c8a76fcb5191 updated agent_workflows/runners/agy.py::build_parser and agent_workflows/runners/oc.py::build_parser to sweep both to-review IPDs and specs (amendment to spec 76hik-sih74 2.4a). Order 04 of Set testeff6 (80zub-qub21, commit c296b7718) updated the sister assertion in tests/test_oc_runipd.py, leaving tests/test_agy_runipd_cli.py out of sync and breaking make test-all. Update tests/test_agy_runipd_cli.py::AgyReviewsSelectorDocumentedTests.test_reviews_selector_documented_in_parser to assert the shipped description text ('Every reviewable IPD and spec', '--type ipd', '--type spec'). Discovered during Set testeff6 Order 07 (50kiw-pah77) make test-all verification.
