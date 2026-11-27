import unittest

from wojak.paths import safe_slug


class SafeSlugTests(unittest.TestCase):
    def test_keeps_chinese_title(self):
        self.assertEqual(safe_slug("第一天上班"), "第一天上班")

    def test_replaces_windows_invalid_chars_and_spaces(self):
        self.assertEqual(safe_slug('a/b\\c:d*e?f"g<h>i|j k'), "a_b_c_d_e_f_g_h_i_j_k")

    def test_empty_falls_back(self):
        self.assertEqual(safe_slug("   ", fallback="未命名"), "未命名")

    def test_custom_fallback(self):
        self.assertEqual(safe_slug('///', fallback="out"), "out")


if __name__ == "__main__":
    unittest.main()
