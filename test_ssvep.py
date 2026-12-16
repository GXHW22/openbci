import unittest
from ssvep import np, evaluate, FS


class Pilot(unittest.TestCase):
    def setUp(self):
        i = np.arange(6*FS)
        self.data = np.column_stack((i/FS, i%256, np.random.default_rng(21).normal(size=(len(i),2))))

    def test_frequency_and_side(self):
        t = self.data[:,0]
        for j,f in enumerate((12,15)):
            self.data[:,2+j] += 6*np.sin(2*np.pi*f*t)
        q,s = evaluate(self.data)
        self.assertTrue(all(v.startswith("可用") for v in q))
        self.assertGreater(s[0,0]-s[1,0],20)
        self.assertGreater(s[1,1]-s[0,1],20)

    def test_quality(self):
        self.data[:,2] = 0
        self.data[:,3] += 300*np.sin(2*np.pi*50*self.data[:,0])
        q,_ = evaluate(self.data)
        self.assertIn("平线",q[0])
        self.assertIn("工频强",q[1])

    def test_missing(self):
        self.assertIsNone(evaluate(self.data[:5000])[1])
        self.data[201,1] += 1
        self.assertIsNone(evaluate(self.data)[1])
