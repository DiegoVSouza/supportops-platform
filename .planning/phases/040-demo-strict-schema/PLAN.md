# Plan

allowed_write_paths: supportops_platform/agents/demo_live.py, tests/test_demo_live.py, .planning/phases/040-demo-strict-schema/, artifacts/evidence/strict-schema-040/

1. Test first: every call carries the strict schema of its worker.
2. Import and use `response_format` in `DemoClient._payload`.
3. Run demo and retry-policy tests, check_fast. Deploy to Fly and rerun ticket e5f9cd71 (owner go 2026-12-18).
