import unittest

from wojak.render import srt_time


class RenderTests(unittest.TestCase):
    def test_srt_time(self):
        self.assertEqual(srt_time(0), "00:00:00,000")
        self.assertEqual(srt_time(3725.5), "01:02:05,500")


if __name__ == "__main__":
    unittest.main()
