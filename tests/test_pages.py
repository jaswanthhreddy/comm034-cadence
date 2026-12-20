import unittest
import test_routes
from server import CHOICES


class Pages(unittest.TestCase):
    def test_home_and_collection(self):
        case = test_routes.Routes()
        case.setUp()
        self.addCleanup(case.doCleanups)
        client = case.client
        self.assertIn(b"Compare writing", client.get("/").data)
        self.assertIn(b"Waiting for the first run", client.get("/collection").data)
        r = case.send(CHOICES).json
        client.post("/publish", json=r, headers={"X-Cadence": "1"})
        page = client.get("/collection")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Manual", page.data)
        self.assertIn(b"bells", page.data)
        self.assertNotIn(b"test.txt", page.data)
