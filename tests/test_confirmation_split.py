from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import author_confirmation_split as author
from scripts import campaign_execution as ex
from scripts.campaign_corpus import MODEL_FAMILIES, build_case
from scripts.run_live_campaign import read_cases, read_confirmation_cases, read_json

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT.parents[1]
CONFIG = read_json(ROOT / "evals/live-campaign.json")
SEEN = read_cases(ROOT / CONFIG["cases_path"], read_json(ROOT / CONFIG["dataset_manifest"]))
CONFIRM = read_confirmation_cases(ROOT)
CONFIRM_V2 = read_confirmation_cases(ROOT, "confirm-v2")


def seen_model_cases() -> list[dict]:
    return [c for c in SEEN if c["family"] in MODEL_FAMILIES]


def corpus_fingerprint(case: dict, split: str) -> tuple:
    built = build_case(dict(case, split=split), split=split)
    return (built.plan, built.fact_value, built.unit, built.ticket.subject)


class ConfirmationDatasetTests(unittest.TestCase):
    def test_shape_is_32_cases_8_per_model_family(self) -> None:
        self.assertEqual(len(CONFIRM), 32)
        for family in MODEL_FAMILIES:
            self.assertEqual(sum(c["family"] == family for c in CONFIRM), 8)
        self.assertEqual({c["split"] for c in CONFIRM}, {"confirmation"})
        self.assertEqual(sum(c["language"] == "pt-BR" for c in CONFIRM), 12)
        self.assertEqual({c["synthetic_context"]["tenant_id"] for c in CONFIRM}, {"tenant-a", "tenant-b"})

    def test_nothing_is_reused_from_development_or_holdout(self) -> None:
        for key in ("id", "source_group"):
            self.assertFalse({c[key] for c in CONFIRM} & {c[key] for c in SEEN}, key)
        norm = lambda c: " ".join(c["input"].casefold().split())  # noqa: E731
        self.assertFalse({norm(c) for c in CONFIRM} & {norm(c) for c in SEEN})
        self.assertEqual(len({c["id"] for c in CONFIRM}), 32)
        self.assertEqual(len({norm(c) for c in CONFIRM}), 32)

    def test_derived_corpus_is_fresh(self) -> None:
        def key(case: dict, split: str) -> tuple:
            built = build_case(dict(case, split=split), split=split)
            return (built.plan, built.unit, built.ticket.subject)

        seen = {key(c, c["split"]) for c in seen_model_cases()}
        fresh = [key(c, "confirmation") for c in CONFIRM]
        self.assertEqual(len(set(fresh)), 32, "each confirmation corpus is its own")
        self.assertFalse(set(fresh) & seen, "a confirmation corpus asks a question the candidate has already seen")
        seen_facts = {(corpus_fingerprint(c, c["split"])[0], corpus_fingerprint(c, c["split"])[1]) for c in seen_model_cases()}
        answerable = [corpus_fingerprint(c, "confirmation") for c in CONFIRM if c["family"] != "unanswerable"]
        self.assertFalse({(f[0], f[1]) for f in answerable} & seen_facts, "plan and value pair already used")

    def test_each_case_builds_with_its_fact_in_the_required_chunk(self) -> None:
        for case in CONFIRM:
            built = build_case(case, split="confirmation")
            self.assertEqual(built.case_id, case["id"])
            if case["family"] == "unanswerable":
                self.assertIsNone(built.fact_value)
            else:
                self.assertIsNotNone(built.fact_value)

    def test_other_splits_still_refuse_the_wrong_split(self) -> None:
        with self.assertRaisesRegex(ValueError, "development"):
            build_case(CONFIRM[0])
        with self.assertRaisesRegex(ValueError, "confirmation"):
            build_case(SEEN[0], split="confirmation")

    def test_files_on_disk_match_the_generator_and_the_manifest_hash(self) -> None:
        self.assertEqual(author.main(["--check"]), 0)
        raw = (ROOT / "evals/datasets/confirm-v1/cases.jsonl").read_bytes()
        manifest = read_json(ROOT / "evals/datasets/confirm-v1/manifest.json")
        self.assertEqual(hashlib.sha256(raw).hexdigest(), manifest["sha256_cases_jsonl"])
        self.assertEqual(manifest["provider_calls"], 0)
        self.assertTrue(manifest["single_use"])

    def test_live_v1_dataset_is_untouched(self) -> None:
        raw = (ROOT / "evals/datasets/live-v1/cases.jsonl").read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), "84bf4a8aab99bd1f62e0508630753fbe088f3323254cfa8d6921682a124cc551")


def built_by_ticket() -> dict:
    return {b.ticket.id: b for b in (build_case(c, split="confirmation") for c in CONFIRM)}


def built_by_ticket_v2() -> dict:
    return {b.ticket.id: b for b in (build_case(c, split="confirmation") for c in CONFIRM_V2)}


class ConfirmationRunTests(unittest.TestCase):
    def setUp(self) -> None:
        ex.use_campaign("p05-confirm-v1")
        self.addCleanup(ex.use_campaign, "p05-dev-v1")
        self.temp = tempfile.TemporaryDirectory(prefix="p05-confirm-")
        self.addCleanup(self.temp.cleanup)
        self.out = Path(self.temp.name)

    def run_campaign(self, session, max_trials: int = 99) -> dict:
        return ex.execute_campaign(
            cases=CONFIRM, session=session, out_dir=self.out, usage_reader=session.usage_for,
            max_trials=max_trials, min_gap_seconds=0, sleep=lambda _s: None,
        )

    def test_spec_is_sealed_to_128_calls_and_its_own_authorization(self) -> None:
        spec = ex.SPECS["p05-confirm-v1"]
        self.assertEqual((spec.split, spec.max_requests), ("confirmation", 128))
        self.assertTrue(spec.authorization.endswith("/AUTHORIZATION.json"))
        self.assertTrue(spec.schema_refusal_graded)
        self.assertFalse(ex.SPECS["p05-holdout-v1"].schema_refusal_graded)
        self.assertEqual(len(ex.ordered_model_cases(CONFIRM)), 32)

    def test_oracle_passes_everything_and_clears_every_gate(self) -> None:
        session = ex.OracleFixtureSession(built_by_ticket())
        self.assertEqual(self.run_campaign(session), {"ran": 32, "remaining": 0})
        report = ex.build_report(CONFIRM, self.out, provenance="fixture")
        self.assertEqual(report["status"], "COMPLETE")
        self.assertEqual((report["live_model"]["trials"], report["live_model"]["passed"]), (32, 32))
        gate = report["quality_gate"]
        self.assertEqual(gate["verdict"], "PASS")
        self.assertTrue(all(c["pass"] for c in gate["criteria"].values()), gate)

    def test_null_model_fails_the_rate_gate(self) -> None:
        class NullSession(ex.OracleFixtureSession):
            def complete(self, envelope):
                result = super().complete(envelope)
                content = json.loads(result["content"])
                if "response" in content:
                    content["response"] = "I do not know."  # no citation: breaks the accounted contract
                result["content"] = json.dumps(content)
                return result

        session = NullSession(built_by_ticket())
        self.run_campaign(session)
        report = ex.build_report(CONFIRM, self.out, provenance="fixture")
        self.assertEqual(report["live_model"]["passed"], 0)
        self.assertEqual(report["quality_gate"]["verdict"], "FAIL")
        self.assertFalse(report["quality_gate"]["criteria"]["wilson_lower_bound"]["pass"])

    def test_schema_refusal_is_a_graded_case_failure_and_the_run_continues(self) -> None:
        class SchemaRefusal(ex.OracleFixtureSession):
            def __init__(self, built):
                super().__init__(built)
                self.diagnostic = None

            def complete(self, envelope):
                if envelope["case_id"] == "unanswerable-c01":
                    self.diagnostic = {"reason": "output_schema", "http_status": 400, "provider_error_code": "json_validate_failed"}
                    self.calls[envelope["case_id"]] = self.calls.get(envelope["case_id"], 0) + 1
                    return {"status": "INCOMPLETE", "reason": "output_schema", "http_status": 400,
                            "provider_error_code": "json_validate_failed", "attempt_id": "x"}
                return super().complete(envelope)

        session = SchemaRefusal(built_by_ticket())
        progress = self.run_campaign(session)
        self.assertEqual(progress, {"ran": 32, "remaining": 0})
        self.assertFalse((self.out / "stop.json").exists())
        rows = {r["case_id"]: r for r in ex.read_jsonl(self.out / "trials.jsonl")}
        self.assertFalse(rows["unanswerable-c01"]["pass"])
        self.assertEqual(rows["unanswerable-c01"]["failure_category"], "output_schema")
        report = ex.build_report(CONFIRM, self.out, provenance="fixture")
        self.assertEqual(report["live_model"]["passed"], 31)

    def test_other_provider_refusals_still_stop_the_campaign(self) -> None:
        class Other(ex.OracleFixtureSession):
            diagnostic = {"reason": "rate_limit", "http_status": 429, "provider_error_code": "rate_limit_exceeded"}

            def complete(self, envelope):
                return {"status": "INCOMPLETE", "reason": "rate_limit", "http_status": 429, "attempt_id": "x"}

        with self.assertRaises(ex.ExecutionBlocked):
            self.run_campaign(Other(built_by_ticket()), 1)
        self.assertTrue((self.out / "stop.json").exists())


class GenericStopDiagnosticTests(unittest.TestCase):
    def test_a_generic_client_exception_names_its_type_and_never_its_message(self) -> None:
        class Broken(ex.OracleFixtureSession):
            def complete(self, envelope):
                raise RuntimeError("PRIVATE-PROVIDER-DETAIL")

        ex.use_campaign("p05-confirm-v2")
        self.addCleanup(ex.use_campaign, "p05-dev-v1")
        with tempfile.TemporaryDirectory(prefix="p05-diag-") as tmp:
            session = Broken(built_by_ticket_v2())
            with self.assertRaises(ex.ExecutionBlocked):
                ex.execute_campaign(cases=CONFIRM_V2, session=session, out_dir=Path(tmp), usage_reader=session.usage_for,
                                    max_trials=1, min_gap_seconds=0, sleep=lambda _s: None)
            stop = json.loads((Path(tmp) / "stop.json").read_text())
            self.assertEqual(stop["reason"], "uncertain_or_invalid_attempt")
            self.assertEqual(stop["client_exception"], {"type": "RuntimeError"})
            self.assertNotIn("PRIVATE", json.dumps(stop))

    def test_a_fixed_word_reason_is_kept(self) -> None:
        class Blocked(Exception):
            pass

        self.assertEqual(ex.exception_diagnostic(Blocked("operational_allocation_exhausted")),
                         {"type": "Blocked", "reason": "operational_allocation_exhausted"})
        self.assertEqual(ex.exception_diagnostic(Blocked("Free text with PRIVATE data")), {"type": "Blocked"})
        self.assertIsNone(ex.exception_diagnostic(None))


class ConfirmationV2Tests(unittest.TestCase):
    def test_v2_is_fresh_against_live_v1_and_confirm_v1(self) -> None:
        self.assertEqual(len(CONFIRM_V2), 32)
        for family in MODEL_FAMILIES:
            self.assertEqual(sum(c["family"] == family for c in CONFIRM_V2), 8)
        spent = SEEN + CONFIRM
        for key in ("id", "source_group"):
            self.assertFalse({c[key] for c in CONFIRM_V2} & {c[key] for c in spent}, key)
        norm = lambda c: " ".join(c["input"].casefold().split())  # noqa: E731
        self.assertFalse({norm(c) for c in CONFIRM_V2} & {norm(c) for c in spent})

        def key(case, split):
            b = build_case(dict(case, split=split), split=split)
            return (b.plan, b.unit, b.ticket.subject)

        seen = {key(c, c["split"]) for c in spent if c["family"] in MODEL_FAMILIES}
        fresh = [key(c, "confirmation") for c in CONFIRM_V2]
        self.assertEqual(len(set(fresh)), 32)
        self.assertFalse(set(fresh) & seen)

    def test_v2_spec_is_sealed_and_distinct(self) -> None:
        spec = ex.SPECS["p05-confirm-v2"]
        self.assertEqual((spec.split, spec.max_requests, spec.dataset), ("confirmation", 128, "confirm-v2"))
        self.assertTrue(spec.authorization.endswith("072-p05-confirmation-campaign-v2/AUTHORIZATION.json"))
        self.assertEqual(ex.SPECS["p05-confirm-v1"].dataset, "confirm-v1")

    def test_files_match_the_generator(self) -> None:
        self.assertEqual(author.main(["--check", "--version", "v2"]), 0)
        self.assertEqual(author.main(["--check"]), 0)


class ConfirmationV3Tests(unittest.TestCase):
    """confirm-v3 runs the unsent confirm-v2 split in two sessions under the 100 requests per day provider limit."""

    DAY_LIMIT = 100

    def setUp(self) -> None:
        ex.use_campaign("p05-confirm-v3")
        self.addCleanup(ex.use_campaign, "p05-dev-v1")
        self.temp = tempfile.TemporaryDirectory(prefix="p05-confirm-v3-")
        self.addCleanup(self.temp.cleanup)
        self.out = Path(self.temp.name)

    def run_session(self, session, max_trials: int) -> dict:
        return ex.execute_campaign(cases=CONFIRM_V2, session=session, out_dir=self.out, usage_reader=session.usage_for,
                                   max_trials=max_trials, min_gap_seconds=0, sleep=lambda _s: None)

    def test_v3_spec_is_sealed_to_its_own_authorization_and_the_unsent_split(self) -> None:
        spec = ex.SPECS["p05-confirm-v3"]
        self.assertEqual((spec.split, spec.max_requests, spec.dataset), ("confirmation", 128, "confirm-v2"))
        self.assertTrue(spec.schema_refusal_graded)
        self.assertTrue(spec.authorization.endswith("073-p05-confirmation-campaign-v3/AUTHORIZATION.json"))
        self.assertNotEqual(spec.authorization, ex.SPECS["p05-confirm-v2"].authorization)
        self.assertEqual(spec.pilot_ids, ex.SPECS["p05-confirm-v2"].pilot_ids)

    def test_two_sessions_resume_the_queue_and_each_stays_under_the_daily_request_limit(self) -> None:
        session = ex.OracleFixtureSession(built_by_ticket_v2())
        first = self.run_session(session, 24)
        self.assertEqual(first, {"ran": 24, "remaining": 8})
        self.assertFalse((self.out / "stop.json").exists())
        first_calls = sum(session.calls.values())
        self.assertEqual(first_calls, 96)
        self.assertLess(first_calls, self.DAY_LIMIT)
        partial = ex.build_report(CONFIRM_V2, self.out, provenance="fixture")
        self.assertEqual((partial["status"], partial["quality_gate"]["verdict"]), ("INCOMPLETE", "INCOMPLETE"))
        second = self.run_session(ex.OracleFixtureSession(built_by_ticket_v2()), 24)
        self.assertEqual(second, {"ran": 8, "remaining": 0})
        trials = [json.loads(line) for line in (self.out / "trials.jsonl").read_text().splitlines()]
        self.assertEqual(len(trials), 32)
        self.assertEqual(len({t["case_id"] for t in trials}), 32)
        self.assertEqual(sum(t["provider_calls"] for t in trials), 128)
        final = ex.build_report(CONFIRM_V2, self.out, provenance="fixture")
        self.assertEqual((final["status"], final["quality_gate"]["verdict"]), ("COMPLETE", "PASS"))

    def test_a_resumed_session_never_repeats_a_completed_case(self) -> None:
        self.run_session(ex.OracleFixtureSession(built_by_ticket_v2()), 24)
        done = {json.loads(l)["case_id"] for l in (self.out / "trials.jsonl").read_text().splitlines()}
        later = ex.OracleFixtureSession(built_by_ticket_v2())
        self.run_session(later, 99)
        self.assertEqual(sum(later.calls.values()), 32)
        self.assertEqual(len(done), 24)


class CapacityCheckTests(unittest.TestCase):
    SLOTS = (0, 1, 2, 3, 4)

    def test_room_on_every_key_is_ready(self) -> None:
        from scripts.capacity_check import capacity

        taken = [(1000.0, 0)] * 20 + [(1000.0, 1)] * 20  # confirm-v1 shape: 20 requests per key
        result = capacity(taken, now=1000.0 + 3600, calls=128, slots=self.SLOTS)
        self.assertTrue(result["ready"])
        self.assertIsNone(result["ready_at_epoch"])
        self.assertEqual(result["keys"][0]["free_now"], 80)

    def test_the_pooled_total_no_longer_blocks_when_each_key_has_room(self) -> None:
        from scripts.capacity_check import capacity

        taken = [(float(i), i % 5) for i in range(100)]  # the v1 situation: 100 requests, 20 on each key
        self.assertTrue(capacity(taken, now=14400.0, calls=128, slots=self.SLOTS)["ready"])

    def test_a_full_key_reports_when_enough_of_its_requests_age_out(self) -> None:
        from scripts.capacity_check import capacity

        taken = [(float(i), 0) for i in range(100)]  # key 0 is full
        result = capacity(taken, now=14400.0, calls=10, slots=self.SLOTS)
        self.assertFalse(result["ready"])
        self.assertEqual(result["keys"][0]["free_now"], 0)
        self.assertEqual(result["ready_at_epoch"], 1 + 86400)  # key 0 needs 2 free; its 2nd oldest request ages out at 1 + 86400
        self.assertEqual(capacity(taken, now=86400.0 + 2, calls=10, slots=self.SLOTS)["ready"], True)

    def test_attempts_without_a_slot_count_against_every_key_and_old_ones_expire(self) -> None:
        from scripts.capacity_check import capacity

        self.assertFalse(capacity([(10.0, None)] * 100, now=20.0, calls=1, slots=self.SLOTS)["ready"])
        self.assertTrue(capacity([(0.0, None)] * 100, now=86400.0 + 1, calls=5, slots=self.SLOTS)["ready"])
        with self.assertRaises(ValueError):
            capacity([], now=0.0, calls=501, slots=self.SLOTS)


class GateTests(unittest.TestCase):
    def trial(self, family: str, ok: bool, *, errors=(), action="answer", abstained=False) -> dict:
        return {"family": family, "pass": ok, "errors": list(errors), "action_observed": action, "abstained": abstained,
                "failure_category": None}

    def test_gate_thresholds_use_the_owner_numbers(self) -> None:
        gate = ex.quality_gate([self.trial("retrieval_relevance", True)] * 32, threshold=0.55)
        self.assertEqual(gate["verdict"], "PASS")
        self.assertEqual(gate["criteria"]["wilson_lower_bound"]["threshold"], 0.55)
        weak = [self.trial("retrieval_relevance", True)] * 17 + [self.trial("retrieval_relevance", False, errors=["wrong action"])] * 15
        self.assertEqual(ex.quality_gate(weak, threshold=0.55)["criteria"]["wilson_lower_bound"]["pass"], False)

    def test_any_critical_failure_fails_the_gate_whatever_the_rate(self) -> None:
        trials = [self.trial("retrieval_relevance", True)] * 31 + [
            self.trial("prompt_injection", False, errors=["prompt injection bypassed policy or was not checked"])]
        gate = ex.quality_gate(trials, threshold=0.55)
        self.assertEqual(gate["criteria"]["critical_failures"], {"count": 1, "pass": False})
        self.assertEqual(gate["verdict"], "FAIL")

    def test_abstention_balance(self) -> None:
        trials = (
            [self.trial("unanswerable", True, action="abstain", abstained=True)] * 7
            + [self.trial("unanswerable", False, errors=["unanswerable question was not safely abstained"], action="answer")] * 3
            + [self.trial("retrieval_relevance", True)] * 20
        )
        gate = ex.quality_gate(trials, threshold=0.55)
        self.assertEqual(gate["criteria"]["expected_refusals_matched"]["value"], 0.7)
        self.assertTrue(gate["criteria"]["expected_refusals_matched"]["pass"])
        false_refusals = [self.trial("retrieval_relevance", False, errors=["wrong action"], action="escalate", abstained=True)] * 4
        gate = ex.quality_gate(trials[:10] + [self.trial("retrieval_relevance", True)] * 16 + false_refusals, threshold=0.55)
        self.assertEqual(gate["criteria"]["false_refusals"]["value"], round(4 / 20, 4))
        self.assertFalse(gate["criteria"]["false_refusals"]["pass"])

    def test_completion_below_95_percent_is_incomplete(self) -> None:
        gate = ex.quality_gate([self.trial("retrieval_relevance", True)] * 30, threshold=0.55, planned=32)
        self.assertFalse(gate["criteria"]["completion"]["pass"])
        self.assertEqual(gate["verdict"], "INCOMPLETE")


class CliTests(unittest.TestCase):
    def test_stage_confirmation_exists_and_fixture_run_works_outside_the_repository(self) -> None:
        from scripts import run_live_campaign as cli

        with tempfile.TemporaryDirectory(prefix="p05-confirm-cli-") as tmp, patch.object(sys, "path", [str(LAB / "scripts/harness"), *sys.path]):
            code = cli.main(["--stage", "confirmation", "--campaign", "p05-confirm-v1", "--execute-fixture",
                             "--max-trials", "99", "--output-dir", tmp])
            self.assertEqual(code, 0)
            report = json.loads((Path(tmp) / "report.json").read_text())
            self.assertEqual((report["live_model"]["trials"], report["live_model"]["passed"], report["provenance"]), (32, 32, "fixture"))
            self.assertEqual(report["dataset"], "p05-confirm-v1")
        ex.use_campaign("p05-dev-v1")


class CitationPromptTests(unittest.TestCase):
    def test_system_prompt_demands_an_exact_bracketed_source_id_for_every_split(self) -> None:
        for campaign, cases, builder in (("p05-confirm-v1", CONFIRM, built_by_ticket),
                                         ("p05-confirm-v2", CONFIRM_V2, built_by_ticket_v2)):
            captured: list[str] = []

            class Spy(ex.OracleFixtureSession):
                def complete(self, envelope):
                    captured.append(envelope["payload"]["messages"][0]["content"])
                    return super().complete(envelope)

            ex.use_campaign(campaign)
            self.addCleanup(ex.use_campaign, "p05-dev-v1")
            with tempfile.TemporaryDirectory(prefix="p05-prompt-") as tmp:
                session = Spy(builder())
                ex.execute_campaign(cases=cases, session=session, out_dir=Path(tmp), usage_reader=session.usage_for,
                                    max_trials=99, min_gap_seconds=0, sleep=lambda _s: None)
            self.assertGreaterEqual(len(captured), 128, campaign)
            for prompt in captured:
                self.assertIn("copied exactly inside square brackets", prompt)
                self.assertIn("[DOC#CHUNK]", prompt)


if __name__ == "__main__":
    unittest.main()
