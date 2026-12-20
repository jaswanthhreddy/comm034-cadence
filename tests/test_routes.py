import io
from itertools import combinations
import os
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from server import app, CHOICES, store

HEAD = {"X-Cadence": "1"}


class Routes(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, CADENCE_HOME=tmp.name, CADENCE_ACCOUNT="", WEBSITE_HOSTNAME="")
        env.start()
        self.addCleanup(env.stop)
        store.cache_clear()
        self.addCleanup(store.cache_clear)
        self.client = app.test_client()

    def send(self, choices, raw=b"Eight bells. One boat.", name="test.txt"):
        return self.client.post("/measure", headers=HEAD,
                                data={"text": (io.BytesIO(raw), name), "metric": list(choices)})

    def test_every_nonempty_selection(self):
        for n in (1, 2, 3):
            for choice in combinations(CHOICES, n):
                r = self.send(choice)
                self.assertEqual(r.status_code, 200)
                self.assertEqual(set(r.json) & set(CHOICES), set(choice))
                self.assertEqual("trace" in r.json, "length" in choice)

    def test_invalid(self):
        for raw in [b" \n", b"\xff", b"\x00"]:
            self.assertEqual(self.send(CHOICES, raw).status_code, 400)
        self.assertEqual(self.send([]).status_code, 400)
        self.assertEqual(self.send(["bad"]).status_code, 400)
        self.assertEqual(self.send(CHOICES, name="bad.pdf").status_code, 400)
        self.assertEqual(self.send(CHOICES, b"w"*(4*1024**2+1)).status_code, 413)

    def test_publish_then_report(self):
        self.assertEqual(self.client.post("/publish").status_code, 403)
        self.assertEqual(self.client.post("/publish", json={}, headers=HEAD).status_code, 403)
        r = self.send(CHOICES).json
        self.assertEqual(self.client.get("/summary").json["files"], 0)
        cred = {k: r[k] for k in ("id", "receipt")}
        for code in (200, 409):
            self.assertEqual(self.client.post("/publish", json=cred, headers=HEAD).status_code, code)
        self.assertEqual(self.client.get("/summary").json["files"], 1)
        self.assertNotIn("receipt", str(self.client.get("/summary").json))

    def test_cloud_entry_points(self):
        import function_app
        names = {f.get_function_name() for f in function_app.app.get_functions()}
        self.assertEqual(names, {"CadenceWeb", "RefreshCollection"})
