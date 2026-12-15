import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"benchmarks"))
from cloud_report import DATA_SHA, build, compute_cost


class CloudTests(unittest.TestCase):
    def test_rate(self):
        self.assertAlmostEqual(compute_cost(.1008,4),7)
        with self.assertRaises(ValueError):
            compute_cost(.1008,0)

    def test_reject_partial_or_shared(self):
        sample = dict(config=dict(label="EC2",dataset_sha256=DATA_SHA,limit=16,isolate_cache=True,repeat=False),
                      rows=[dict(inputs=10,tokens=16)]*12,
                      counters=dict(prefix_cache_hits_total=0,time_to_first_token_seconds_count=12),
                      summary=dict(seconds=48, latency=dict(p50=1,p95=3),ttft_s=.1,tpot_s=.01,
                                   cpu_pct=90,peak_used_gib=6,error_rate=0))
        mac = {c:dict(prompt_tokens="120",output_per_s="3") for c in (1,2,4)}
        raw = [dict(sample,concurrency=c) for c in mac]
        self.assertAlmostEqual(list(build(raw,mac))[0][-1],7)
        with self.assertRaises(ValueError):
            list(build(raw[:-1],mac))
        sample["counters"]["prefix_cache_hits_total"] = 1
        with self.assertRaises(ValueError):
            list(build(raw,mac))

    def test_prometheus_and_host_samples(self):
        import io
        from unittest.mock import patch
        import cloud
        sample = b'vllm:prefix_cache_hits_total{engine="0"} 0\n'
        for name in ("time_to_first_token_seconds","request_time_per_output_token_seconds"):
            sample += f'vllm:{name}_count{{engine="0"}} 12\nvllm:{name}_sum{{engine="0"}} 3.5\n'.encode()
        with patch("urllib.request.urlopen",return_value=io.BytesIO(sample)):
            self.assertEqual(cloud.metrics()["time_to_first_token_seconds_count"],12)
        with patch.object(Path,"read_text",side_effect=[
            "cpu 10 2 4 65 4 3 2 10 0 0\n", "MemTotal: 8388608 kB\nMemAvailable: 2097152 kB\n"]):
            self.assertEqual(cloud.host(), (100,21,6))
