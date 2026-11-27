import subprocess
import sys
import unittest

from wojak import proc


class ProcTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "只有 Windows 需要 CREATE_NO_WINDOW")
    def test_windows_no_window_flag(self):
        self.assertEqual(proc.no_window_kwargs().get("creationflags"), subprocess.CREATE_NO_WINDOW)

    @unittest.skipIf(sys.platform == "win32", "非 Windows 不帶 creationflags")
    def test_other_platform_has_no_flags(self):
        self.assertEqual(proc.no_window_kwargs(), {})


if __name__ == "__main__":
    unittest.main()
