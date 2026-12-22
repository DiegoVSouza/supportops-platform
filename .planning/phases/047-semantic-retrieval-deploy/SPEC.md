# Specification

Owner request, 2026-12-22: "pode fazer e fazer deploy", in reply to preparing the demo with the phase 046 retrieval.

The full model peaks near 2 GB per process and the Fly machine has 512 MB for an API and a worker. The int8 file of the same model (279 MB, pinned by SHA-256) needs about 0.7 GB per process. On vectors alone it matches the full model within one question on both sets (35 vs 34 and 37 vs 38 of 40).

Acceptance:

1. `P05_EMBEDDINGS=local` uses the int8 file. The image carries it when built with `INSTALL_RAG=true` and never downloads at runtime. Images without the flag are unchanged.
2. The Linux image, limited to 2 GB, reruns `semantic-pt-v2`. That number describes the deployed version, whatever it is. This is a second run on the set, so it checks parity and is not a new confirmation.
3. Fly: volume snapshot first, p05 at 2 GB with autostop unchanged, demo documents ingested again, `readyz` 200, a Portuguese search returns the right document and nothing from another tenant.

Rollback: deploy the previous image (release v17). Migration 005 only adds nullable columns, so the old code keeps working.
