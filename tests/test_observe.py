import base64
import unittest
from scripts.observe import find_span


class TraceMatch(unittest.TestCase):
    def test_request_and_trace_must_both_match(self):
        trace = bytes(range(16))
        rid = "chatcmpl-otel-" + trace.hex()
        span = {"name": "llm_request", "traceId": base64.b64encode(trace).decode(),
                "attributes": [{"key": "gen_ai.request.id", "value": {"stringValue": rid}}]}
        data = {"batches": [{"scopeSpans": [{"spans": [span]}]}]}
        self.assertEqual(find_span(data, rid)["gen_ai.request.id"], rid)
        self.assertIsNone(find_span(data, "unrelated"))
        span["traceId"] = base64.b64encode(bytes(16)).decode()
        self.assertIsNone(find_span(data, rid))

    def test_pending_trace(self):
        self.assertIsNone(find_span({}, "pending"))
