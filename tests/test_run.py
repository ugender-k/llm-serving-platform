import unittest
from benchmarks.run import parse, percentiles, summarize


class Benchmark(unittest.TestCase):
    def test_stream(self):
        lines = [b'data: {"choices":[{"delta":{"content":"a"}}]}',
                 b'data: {"choices":[{"delta":{"content":"b"}}]}',
                 b'data: {"choices":[],"usage":{"prompt_tokens":5,"completion_tokens":3}}',
                 b'data: [DONE]']
        row = parse(lines, 0, iter([1,3,4]).__next__)
        self.assertEqual(row["tpot_est"],1)
        self.assertEqual(row["gaps"],[2])
        report = summarize([row,dict(error="timeout")],5)
        self.assertEqual(report["tokens_per_second"],.6)
        self.assertEqual(report["error_rate"],.5)
        for invalid in (lines[:-1], lines[-1:], lines[:2]+lines[-1:]):
            with self.assertRaises(ValueError):
                parse(invalid,0)

    def test_tail(self):
        self.assertEqual(percentiles(range(1,101))["p99"],99)
        self.assertIsNone(percentiles([])["p50"])
