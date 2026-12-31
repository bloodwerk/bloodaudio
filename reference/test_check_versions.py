import unittest

from reference.check_versions import mismatches, version_values


class VersionConsistencyTests(unittest.TestCase):
    def test_project_versions_agree(self):
        self.assertEqual(mismatches(version_values()), [])

    def test_mismatch_is_reported(self):
        values = {"package.blood": "0.1.0", "cli/main.blood": "0.2.0"}
        self.assertEqual(
            mismatches(values),
            ["cli/main.blood: 0.2.0 (expected 0.1.0)"],
        )


if __name__ == "__main__":
    unittest.main()
