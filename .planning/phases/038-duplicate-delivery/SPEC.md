# Specification

`duplicate_delivery` was recorded as NOT_EVALUATED ("needs the durable queue"). The services gate already proves recovery after a worker is killed post-commit (`kill_after_effect_recovery`, one effect row). It does not deliver the same durable message twice without a crash.

Acceptance, on the Docker services stack (PostgreSQL + Redis streams + installed P04 worker, `LLM_MODE=fake`):

1. An approved refund job whose backend message is published twice before any worker runs ends `succeeded` with exactly one `platform_effects` row.
2. Re-publishing the message after the job succeeded leaves the status, the result and the single effect row unchanged.
3. The check runs inside the worker container from `scripts/check_services.py` and its result lands in the service summary as `duplicate_delivery_single_effect`.

Out of scope: the model-graded `duplicate_delivery` eval family (needs a live campaign), production queues on Fly.
