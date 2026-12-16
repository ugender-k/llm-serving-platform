import io
import unittest
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import patch

from benchmarks.cache_context import measure, metrics


class CacheContextTest(unittest.TestCase):
    def test_prometheus(self):
        data = (b'vllm:cache_config_info{engine="0",kv_cache_size_tokens="1152"} 1\n'
                b'vllm:num_preemptions_total{engine="0"} 2.0\n')
        with patch("urllib.request.urlopen", return_value=io.BytesIO(data)):
            self.assertEqual(metrics("http://localhost"), (1152, 2))

    def test_pair(self):
        args = SimpleNamespace(url="http://localhost", mib=32)
        rows = [dict(inputs=74, tokens=8, first_text=t) for t in (3, 1)]
        with ThreadPoolExecutor(2) as pool, patch(
            "benchmarks.cache_context.metrics", side_effect=[(1152, 1), (1152, 3)]
        ), patch("benchmarks.cache_context.request", side_effect=rows):
            result = measure(args, pool, 32)
        self.assertEqual(result["preemptions"], 2)
        self.assertEqual(result["output_tokens"], 16)
        self.assertEqual(result["first_text_max_s"], 3)
        self.assertEqual(result["first_text_min_s"], 1)

    def test_request_failure_invalidates_pair(self):
        args = SimpleNamespace(url="http://localhost", mib=32)
        with ThreadPoolExecutor(2) as pool, patch(
            "benchmarks.cache_context.metrics", return_value=(1152, 0)
        ), patch("benchmarks.cache_context.request", return_value={"error": "timeout"}):
            with self.assertRaises(RuntimeError):
                measure(args, pool, 32)
