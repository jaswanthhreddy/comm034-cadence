import unittest
from bench.trial import passage, PLACES


class Workload(unittest.TestCase):
    def test_repeatability(self):
        inputs=[passage(i,0) for i in range(len(PLACES))]
        self.assertEqual(len(set(inputs)),9)
        self.assertEqual(inputs[0],passage(0,0))
        self.assertNotEqual(inputs[0],passage(0,1))
        self.assertTrue(all(0<len(data)<4*1024**2 for data in inputs))
