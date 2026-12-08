# Verify

Status: COMPLETE for local durable duplicate delivery. Production queues and the model-graded eval family are out of scope.

| Check | Result | Evidence |
|---|---|---|
| Fast gate | PASS, exit 0 | `artifacts/evidence/duplicate-delivery-038/check-fast.txt`, `check-fast-exit-code.txt` |
| Services gate, attempt 1 | INCOMPLETE, exit 2: `UnicodeDecodeError` (cp1252) reading Docker output, then `service-E2E: INCOMPLETE`; environment, not product | `check-services-attempt1-cp1252.txt`, `check-services-attempt1-exit-code.txt` |
| Services gate, attempt 2 (`PYTHONUTF8=1`) | PASS, exit 0; 18 service checks PASS incl. `kill_after_effect_recovery` and `duplicate_delivery_single_effect` | `check-services.txt`, `check-services-exit-code.txt`, `service-summary.json` |
| Duplicate delivery | `product-duplicate-delivery: PASS deliveries=3 status=succeeded effect_rows=1 backend_attempts=1` | `check-services.txt` line with that prefix |
| Trace privacy in this run | `failure-privacy-service: PASS ... sentinel_absent=true`; 0 matches for `PRIVATE`/`password` in the exported trace | `check-services.txt`, `product-trace.json` |

Limit: the check proves one effect and an unchanged result; it does not inspect the Redis stream's pending list after draining (12 worker rounds).
