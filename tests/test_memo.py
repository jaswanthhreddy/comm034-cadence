import unittest
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
from memo import inspect
from stores import Disk, Collision


class Memo(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Disk(tmp.name)

    def test_renamed(self):
        one = inspect(self.db, "one.txt", b"Rivers.", ["words"])
        two = inspect(self.db, "two.txt", b"Rivers.", ["length"])
        self.assertTrue(two["reused"])
        self.assertIn("length", two)
        self.assertNotIn("words", two)
        self.assertNotIn("receipt", two)
        self.assertEqual(self.db.read(one["id"])[0]["name"], "one.txt")
        self.assertFalse(inspect(self.db, "one.txt", b"Rivers!", [])["reused"])

    def test_race(self):
        def request(i):
            return inspect(self.db, str(i), b"Long grey waves. "*2000, ["words"])
        with ThreadPoolExecutor(8) as pool:
            responses = list(pool.map(request, range(12)))
        self.assertEqual(sum(not x["reused"] for x in responses), 1)
        self.assertEqual(len(self.db.completed()), 1)

    def test_stale_writer(self):
        old = self.db.put("record", {"until": 0})
        self.db.put("record", {"until": 20}, old)
        with self.assertRaises(Collision):
            self.db.put("record", {}, old)

    def test_bad_input_never_completes(self):
        with self.assertRaises(UnicodeError):
            inspect(self.db, "bad.txt", b"\xff", ["words"])
        self.assertFalse(self.db.completed())
