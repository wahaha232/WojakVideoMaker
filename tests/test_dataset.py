import unittest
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


if __name__ == "__main__":
    unittest.main()
