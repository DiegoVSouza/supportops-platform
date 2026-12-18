# Single-account demo policy

An identity in `tenant-demo` with the signed `demo-visitor`, `agent` and `approver` roles can decide its own simulated refund. The approval action, approval scope, tenant check, task authorization lease and idempotent simulated effect still apply. Standard tenant approvals continue to require a different requester and approver. The public demo uses its own synthetic billing, customer and knowledge fixtures.
