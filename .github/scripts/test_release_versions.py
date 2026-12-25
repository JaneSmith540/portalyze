"""PR 只检查版本改动，发布时始终校验两个版本。"""

import unittest

from check_release_versions import check


class ReleaseVersionTests(unittest.TestCase):
    def test_unrelated_pr(self) -> None:
        check(("0.2.0", "0.1.4"), base=("0.2.0", "0.1.4"))

    def test_one_sided_bump(self) -> None:
        for current in [("0.2.1", "0.2.0"), ("0.2.0", "0.2.1")]:
            with self.subTest(current=current):
                with self.assertRaisesRegex(SystemExit, "版本不一致"):
                    check(current, base=("0.2.0", "0.2.0"))

    def test_matching_versions(self) -> None:
        check(("0.2.1", "0.2.1"), base=("0.2.0", "0.1.4"))
        check(("0.2.1", "0.2.1"))

    def test_release_requires_matching_versions(self) -> None:
        with self.assertRaisesRegex(SystemExit, r"0\.2\.0.*0\.1\.4"):
            check(("0.2.0", "0.1.4"))
