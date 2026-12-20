"""Keep the interactive example consistent with the analysis contract."""
import json
from pathlib import Path
import re
from statistics import mean
import unittest
from linguistics import measure


class Rhythm(unittest.TestCase):
    def test_equal_summaries_but_different_order(self):
        js = (Path(__file__).resolve().parents[1] / "static/studio.js").read_text("utf8")
        lines = json.loads(re.search(r"const harbour = (\[.*?\]);", js, re.S)[1])
        orders = json.loads(re.search(r"const orders=(.*?);", js)[1])
        a, b = [measure(" ".join(lines[i] for i in order).encode()) for order in orders]
        self.assertEqual(a["length"], {"mean": 6, "median": 6, "sd": 4})
        for k in ["words", "openings", "tokens", "sentences", "length"]:
            self.assertEqual(a[k], b[k])
        for r, expected in [(a, 1.6), (b, 8)]:
            seq = r["trace"]
            self.assertEqual(mean(abs(y-x) for x,y in zip(seq,seq[1:])), expected)
