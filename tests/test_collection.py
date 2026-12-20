from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from memo import inspect
from collection import publish, report
from stores import Disk, Collision


class Collection(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Disk(folder.name)
        self.a = inspect(self.store, "private.txt", b"Red. Blue!", ["length"])
        self.ticket = self.a["id"], self.a["receipt"]

    def test_two_triggers_and_weighting(self):
        self.assertEqual(report(self.store)["files"], 0)
        self.assertEqual(publish(self.store, self.ticket)["added"], 1)
        inspect(self.store, "b.txt", b"Red red red sky.", [])
        self.assertEqual(publish(self.store)["added"], 1)
        self.assertEqual(publish(self.store)["added"], 0)
        r = report(self.store)
        self.assertEqual((r["files"], r["mean"], r["typical_file"]), (2, 2, 2.5))
        self.assertEqual(r["words"], 6)
        self.assertEqual(r["words_list"][0], ("red", 4, 2))
        self.assertEqual(r["batches"], 2)
        self.assertNotIn("private.txt", str(r))

    def test_lost_race_does_not_expose_uncommitted_parts(self):
        with patch.object(self.store, "put", side_effect=Collision):
            with self.assertRaises(Collision):
                publish(self.store)
        self.assertEqual(report(self.store)["files"], 0)
        self.assertEqual(publish(self.store)["total"], 1)

    def test_manual_trigger_needs_unpublished_result(self):
        with self.assertRaises(PermissionError):
            publish(self.store, (self.a["id"], "incorrect"))
        publish(self.store, self.ticket)
        with self.assertRaises(FileExistsError):
            publish(self.store, self.ticket)
