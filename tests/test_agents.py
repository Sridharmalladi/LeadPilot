import copy
import json
import threading
import unittest
from unittest.mock import patch
import requests
from fixtures import OUTPUTS, SOURCES


class AgentTests(unittest.TestCase):
    def test_audit_retries_invalid_references_once_without_accepting_bad_evidence(self):
        from agents import audit_evidence, AgentError
        calls = []
        bad = copy.deepcopy(OUTPUTS['auditor'])
        bad['checks'][0]['evidence'] = [{'source_id': 'S1', 'quote_id': 'S1Q999'}]
        def model(role, data, *args):
            calls.append(copy.deepcopy(data))
            return bad if len(calls) == 1 else copy.deepcopy(OUTPUTS['auditor'])
        self.assertEqual(audit_evidence({}, {}, {}, SOURCES, 'key', 'model', model), OUTPUTS['auditor'])
        self.assertEqual(len(calls), 2)
        self.assertIn('Unknown audit excerpt', calls[1]['validation_error'])
        self.assertEqual(calls[1]['quote_options'], calls[0]['quote_options'])
        with self.assertRaises(AgentError):
            audit_evidence({}, {}, {}, SOURCES, 'key', 'model', lambda *args: bad)

    def test_pipeline_has_parallel_research_and_dependent_distinct_calls(self):
        from agents import run_pipeline
        barrier = threading.Barrier(2, timeout=3)
        received = {}
        def model(role, data, key, model_name):
            received[role] = data
            if role in ("seller", "prospect"):
                barrier.wait()
            return copy.deepcopy(OUTPUTS[role])
        events = []
        result = run_pipeline(SOURCES[:1], SOURCES[1:], "secret-never-save", "test/model", call=model,
                              progress=lambda *event: events.append(event))
        self.assertEqual(set(result["agents"]), set(OUTPUTS))
        self.assertEqual(received["seller"]["sources"], SOURCES[:1])
        self.assertEqual(received["prospect"]["sources"], SOURCES[1:])
        self.assertEqual(received["opportunities"]["seller"], OUTPUTS["seller"])
        self.assertEqual(received["writer"]["opportunities"], OUTPUTS["opportunities"])
        self.assertEqual(received["reviewer"]["draft"], OUTPUTS["writer"])
        self.assertEqual(received["reviewer"]["sources"], SOURCES)
        self.assertEqual(received["writer"]["audit"], OUTPUTS["auditor"])
        self.assertEqual(received["reviewer"]["audit"], OUTPUTS["auditor"])
        self.assertNotIn("secret-never-save", json.dumps(result))
        self.assertEqual(sum(event[1] == "completed" for event in events), 6)

    def test_bad_types_and_unknown_citations_are_rejected(self):
        from agents import validate_output, AgentError
        for role, field, value in [("seller", "capabilities", "not a list"), ("reviewer", "checks", [{"claim": "X", "supported": "yes", "reason": "X", "source_ids": ["S1"]}]), ("writer", "source_ids", ["S99"])]:
            output = copy.deepcopy(OUTPUTS[role])
            output[field] = value
            with self.subTest(role=role), self.assertRaises(AgentError):
                validate_output(role, output, SOURCES)
        output = copy.deepcopy(OUTPUTS["seller"])
        output["summary"] = "Invented claim [S99]"
        with self.assertRaises(AgentError):
            validate_output("seller", output, SOURCES)

    def test_missing_evidence_and_unsupported_review_claims_are_flagged(self):
        from agents import evidence_warnings
        output = {"checks": [{"claim": "Unproven", "supported": False, "reason": "No evidence", "source_ids": []}]}
        warnings = evidence_warnings(output)
        self.assertTrue(any("Unproven" in item for item in warnings))
        self.assertTrue(any("source" in item.lower() for item in warnings))
        self.assertTrue(any("summary" in item for item in evidence_warnings({"summary": "Uncited company facts"})))

    def test_http_auth_error_is_safe_and_not_retried(self):
        from agents import call_model, AgentError
        response = requests.Response()
        response.status_code = 401
        response._content = b'{"error":{"message":"do not echo raw provider data"}}'
        with patch("agents.requests.post", return_value=response) as post:
            with self.assertRaisesRegex(AgentError, "API key") as error:
                call_model("seller", {"sources": SOURCES[:1]}, "secret", "test/model")
        self.assertNotIn("secret", str(error.exception))
        self.assertEqual(post.call_count, 1)

    def test_transient_failure_retries_once_and_invalid_json_is_rejected(self):
        from agents import call_model, AgentError
        response = requests.Response()
        response.status_code = 200
        response._content = json.dumps({"choices": [{"message": {"content": "not json"}, "finish_reason": "stop"}]}).encode()
        with patch("agents.requests.post", side_effect=[requests.Timeout(), response]) as post, patch("agents.time.sleep"):
            with self.assertRaisesRegex(AgentError, "JSON"):
                call_model("seller", {}, "secret", "test/model")
        self.assertEqual(post.call_count, 2)

    def test_failure_emits_failed_stage_and_never_returns_complete(self):
        from agents import run_pipeline, AgentError
        def fail(role, *args):
            raise AgentError("Provider unavailable")
        events = []
        with self.assertRaises(AgentError):
            run_pipeline(SOURCES[:1], SOURCES[1:], "key", "model", call=fail, progress=lambda *e: events.append(e))
        self.assertTrue(any(event[1] == "failed" for event in events))
        self.assertFalse(any(event[0] == "writer" for event in events))
