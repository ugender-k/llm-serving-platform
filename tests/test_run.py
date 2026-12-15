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

    def test_report(self):
        import tempfile
        import json
        from pathlib import Path
        from benchmarks.report import report
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            rows = [{"error":"timeout"}]
            (path/"1.json").write_text(json.dumps(dict(rows=rows,concurrency=1,summary=summarize(rows,2))))
            self.assertIn("100.000|0.000", report([path]))

    def test_request_posts_json(self):
        import io
        import json
        from types import SimpleNamespace
        from unittest.mock import patch
        from benchmarks.run import request

        stream = io.BytesIO(
            b'data: {"choices":[{"delta":{"content":"Paris"}}]}\n'
            b'data: {"choices":[],"usage":{"prompt_tokens":8,"completion_tokens":1}}\n'
            b'data: [DONE]\n'
        )
        args = SimpleNamespace(url="http://localhost:8000", limit=16)
        with patch("urllib.request.urlopen", autospec=True, return_value=stream) as send:
            result = request(args, "Capital of France?")
        self.assertEqual(result["tokens"], 1)
        req = send.call_args.args[0]
        self.assertEqual(req.get_method(), "POST")
        self.assertEqual(req.get_header("Content-type"), "application/json")
        self.assertTrue(json.loads(req.data)["stream"])

    def test_select_distinct_contexts(self):
        from benchmarks.select_prompts import select
        a, b = {"context": "a"*351}, {"context": "b"*649}
        self.assertEqual(select([{"context": "x"*350}, a, a, b], 2), [a, b])
        with self.assertRaises(ValueError):
            select([a, a], 2)

    def test_cache_isolation(self):
        import json
        from types import SimpleNamespace
        from unittest.mock import patch
        from benchmarks.run import request

        args = SimpleNamespace(url="http://localhost:8000", limit=16, isolate_cache=True)
        with patch("urllib.request.urlopen", side_effect=TimeoutError) as send:
            for _ in range(2):
                request(args, "Identical prompt")
        first, second = [json.loads(call.args[0].data) for call in send.call_args_list]
        self.assertNotEqual(first.pop("cache_salt"), second.pop("cache_salt"))
        self.assertEqual(first, second)

    def test_comparison_rejects_mismatched_tokens(self):
        import tempfile
        import json
        from pathlib import Path
        from benchmarks.compare import compare
        with tempfile.TemporaryDirectory() as folder:
            paths = [Path(folder)/name for name in ("a","b")]
            for index, path in enumerate(paths):
                path.mkdir()
                row = dict(inputs=12+index,tokens=2,latency=1,gaps=[],first_text=.2,tpot_est=.8)
                config = dict(count=1,label=path.name,dataset_sha256="same",limit=2,repeat=False)
                report = dict(config=config,rows=[row],summary=summarize([row],1),concurrency=1)
                (path/"1.json").write_text(json.dumps(report))
            self.assertEqual(len(compare(paths[:1])),1)
            with self.assertRaises(ValueError):
                compare(paths)
