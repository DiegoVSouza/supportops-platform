# Verify

Status: PASS (2026-12-18). Deployed to Fly and confirmed on the failing ticket.

| Check | Result | Evidence |
|---|---|---|
| Empty researcher context stops after 2 paid calls with `NoEvidence` | PASS | `tests/test_demo_live.py::test_empty_research_context_is_no_evidence_and_stops_before_billing` |
| Worker finishes no-evidence as succeeded + escalated, no ticket text in result | PASS | `test_a_ticket_the_sources_do_not_answer_is_handed_to_a_person_not_failed` |
| Denials map to fixed allowlisted codes (8 cases) | PASS | `test_a_model_denial_reports_its_fixed_code_not_a_generic_input_error` |
| Targeted tests | exit 0 | `artifacts/evidence/no-evidence-039/pytest.txt` |
| `check_fast.py` | exit 0 | `artifacts/evidence/no-evidence-039/check-fast.txt` |
| Fly deploy and re-run of ticket e5f9cd71 | PASS: task succeeded, handed to a support agent (was `invalid_input`) | `artifacts/evidence/no-evidence-039/live-fly-rerun.txt` |

The root cause is inferred, not read: the model output is never stored. A re-run after deploy will show `escalated` if the inference holds, or the precise denial code if it does not.
