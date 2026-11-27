import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from wojak import dataset


class DatasetPlanTests(unittest.TestCase):
    @mock.patch.object(dataset, "list_folder")
    def test_plan_default_is_unlimited(self, list_folder):
        size = 2 * 1024 * 1024
        list_folder.side_effect = lambda folder: [{"path": f"{folder}/a.jpg", "size": size}]
        p = dataset.plan(log=lambda *_: None)
        self.assertIsNone(p["limit"])
        self.assertEqual(sum(len(v) for v in p["folders"].values()), len(dataset.APPROVED))
        self.assertEqual(p["total"], len(dataset.APPROVED) * size)


class DownloadFileTests(unittest.TestCase):
    def test_safe_relative(self):
        self.assertEqual(dataset.safe_relative("5_Doomer/a.png"), "5_Doomer/a.png")
        for bad in ("/abs.png", "../x.png", "a/../../x.png", "", "..\\x.png", "C:\\x.png"):
            with self.assertRaises(ValueError):
                dataset.safe_relative(bad)

    def test_download_file_verifies_size_and_replaces_atomically(self):
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / "a.png"
            data = b"x" * 100
            with mock.patch.object(dataset.urllib.request, "urlopen", return_value=io.BytesIO(data)):
                dataset.download_file("http://example/a.png", dest, 100)
            self.assertEqual(dest.read_bytes(), data)
            self.assertEqual(list(Path(d).glob("*.part")), [])

    def test_download_file_wrong_size_leaves_no_file(self):
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / "a.png"
            with mock.patch.object(dataset.urllib.request, "urlopen", return_value=io.BytesIO(b"x" * 10)):
                with self.assertRaises(IOError):
                    dataset.download_file("http://example/a.png", dest, 100)
            self.assertFalse(dest.exists())
            self.assertEqual(list(Path(d).glob("*.part")), [])


if __name__ == "__main__":
    unittest.main()
