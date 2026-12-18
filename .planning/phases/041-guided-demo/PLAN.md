# Plan

allowed_write_paths: supportops_platform/contracts.py, supportops_platform/repositories.py, supportops_platform/mcp/tools.py, supportops_platform/service_runtime.py, scripts/seed_demo_knowledge.py, tests/test_api_security.py, .planning/phases/041-guided-demo/**, artifacts/evidence/guided-demo-041/**

1. Add API regression coverage for the demo and the ordinary identity and tenant boundaries.
2. Apply the demo-only repository policy and provide isolated synthetic fixtures.
3. Run the P05 gate in fake mode. Stop on isolation or lease regression.
