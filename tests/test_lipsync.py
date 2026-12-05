import unittest

from wojak import lipsync


class LipsyncTests(unittest.TestCase):
    def test_states_deterministic_and_bounded(self):
        a = lipsync.states("你好，世界！", 1.0)
        b = lipsync.states("你好，世界！", 1.0)
        self.assertEqual(a, b)
        self.assertEqual(len(a), 10)
        self.assertTrue(all(0.0 <= s <= 1.0 for _t, s in a))
        self.assertTrue(any(s > 0 for _t, s in a))

    def test_punctuation_and_spaces_close_mouth(self):
        self.assertEqual(lipsync.amplitude("，"), 0.0)
        self.assertEqual(lipsync.amplitude(" "), 0.0)
        self.assertEqual(lipsync.amplitude("！"), 1.0)

    def test_runs_cover_window_without_gaps(self):
        runs = lipsync.runs("哈囉你好", 2.0, 4.0)
        self.assertAlmostEqual(runs[0][0], 2.0)
        self.assertAlmostEqual(runs[-1][1], 4.0)
        for a, b, _s in runs:
            self.assertLess(a, b)
        for i in range(len(runs) - 1):
            self.assertAlmostEqual(runs[i][1], runs[i + 1][0])

    def test_empty_window(self):
        self.assertEqual(lipsync.runs("x", 3.0, 3.0), [])
        self.assertEqual(lipsync.states("x", 0.0), [(0.0, 0.0)])


if __name__ == "__main__":
    unittest.main()
