import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from linguistics import measure, STOP, word_frequency, sentence_openings, sentence_lengths


class Measures(unittest.TestCase):
    def test_three_file_functions(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp, "test.txt")
            p.write_bytes(b"The ferry slows. Ferry!")
            self.assertEqual(word_frequency(p), [("ferry", 2), ("slows", 1)])
            self.assertEqual(sentence_openings(p), [("ferry", 1), ("the", 1)])
            self.assertEqual(sentence_lengths(p), {"mean": 2, "median": 2, "sd": 1})

    def test_dialogue_titles_paragraph_and_unicode(self):
        x = measure("Dr. Li said “Wait!” Café\n\nCafe\u0301? IT’S over...".encode())
        self.assertEqual(x["trace"], [4, 1, 1, 2])
        self.assertEqual(x["words"][0], ("café", 2))
        self.assertIn(("it's", 1), x["openings"])
        self.assertEqual(len(STOP), 127)

    def test_empty_fragments_and_boundary(self):
        self.assertIsNone(measure(b"... 99")["length"]["mean"])
        self.assertEqual(measure(b"well-lit deck")["length"]["sd"], 0)
        self.assertEqual(measure(b"The. A.")["words"], [])
        self.assertEqual(measure(b"I sail. I wait!")["openings"], [("i", 2)])

    def test_ranking_and_trace_limits(self):
        raw = "".join("term"+chr(0x4e00+i)+". " for i in range(100)).encode()
        x = measure(raw)
        self.assertEqual([len(x[k]) for k in ("words", "openings", "trace")], [50, 30, 72])
        self.assertEqual(x["sentences"], 100)
