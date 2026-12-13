"""用临时源码验证两条规则，无需改动或导入项目代码。"""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from check_architecture import check


class ArchitectureTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / "portalyze"
        for path in (
            "__init__.py",
            "main.py",
            "plot.py",
            "calculate.py",
            "view.py",
            "tools/__init__.py",
            "tools/account.py",
            "tools/data.py",
            "_errors/__init__.py",
            "_errors/account.py",
        ):
            self.write(path, "")

    def write(self, path: str, source: str) -> None:
        target = self.root / path
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_text(source, encoding="utf-8")

    def locations(self, rule: str) -> set[tuple[str, int]]:
        return {
            (path.relative_to(self.root).as_posix(), line)
            for path, line, _ in check(self.root, rule)
        }

    def test_peer_and_upward_dependencies(self) -> None:
        self.write("plot.py", "from .calculate import _Calculate as Calc")
        self.write("view.py", "def f():\n    from . import plot")
        self.write("tools/account.py", "import portalyze.plot as chart")
        self.write("_errors/account.py", "from ..tools import data")
        self.write("calculate.py", "from portalyze import Portfolio")
        self.assertEqual(
            self.locations("dependencies"),
            {
                ("plot.py", 1),
                ("view.py", 2),
                ("tools/account.py", 1),
                ("_errors/account.py", 1),
                ("calculate.py", 1),
            },
        )

    def test_injected_entries_without_imports(self) -> None:
        self.write(
            "plot.py",
            "self._calculate.summary()\np.view.head()\nself._portfolio.calculate.returns()",
        )
        self.assertEqual(
            self.locations("dependencies"), {("plot.py", n) for n in (1, 2, 3)}
        )

    def test_shared_tools_and_normal_output_are_allowed(self) -> None:
        self.write("__init__.py", "from .main import Portfolio")
        self.write("main.py", "from . import plot, calculate")
        self.write("plot.py", "from .tools.account import read\nself._analysis.read()")
        self.write("calculate.py", "import matplotlib.pyplot as plot\nplot.show()")
        self.write(
            "tools/account.py",
            "from .data import Data\nfrom .._errors import account as errors\n"
            "try:\n    errors.validate()\nfinally:\n    print('done')",
        )
        self.write("_errors/account.py", "raise ValueError('bad input')")
        self.assertFalse(self.locations("dependencies"))
        self.assertFalse(self.locations("error-handling"))

    def test_error_handling_outside_errors_package(self) -> None:
        self.write(
            "tools/account.py",
            "from warnings import warn as notify\n"
            "import sys as system\n"
            "try:\n    assert ok\nexcept ValueError as exc:\n"
            "    raise RuntimeError('invalid') from exc\n"
            "notify('invalid')\nprint('invalid', file=system.stderr)\n"
            "error = ValueError('invalid')\nraise errors.make_error()",
        )
        self.assertEqual(
            self.locations("error-handling"),
            {("tools/account.py", n) for n in range(4, 11)},
        )
