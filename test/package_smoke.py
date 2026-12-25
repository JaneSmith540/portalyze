"""在仓库外检查发布文件，再用已安装的 wheel 分析账户和研究组合。"""

import sys
import tarfile
from contextlib import redirect_stdout
from importlib.metadata import version
from io import StringIO
from math import isclose
from pathlib import Path
from sysconfig import get_path
from zipfile import ZipFile

import portalyze
from portalyze import Portfolio


def check_distributions(dist: Path) -> None:
    """核对两个发布文件的版本，并防止行情样例被打包。"""
    stem = f"portalyze-{version('portalyze')}"
    wheel = dist / f"{stem}-py3-none-any.whl"
    source = dist / f"{stem}.tar.gz"
    if set(dist.glob("*.whl")) | set(dist.glob("*.tar.gz")) != {wheel, source}:
        raise AssertionError(f"应仅生成与安装版本一致的 {wheel.name} 和 {source.name}")
    with tarfile.open(source) as archive, ZipFile(wheel) as package:
        for name in archive.getnames() + package.namelist():
            if name.endswith((".parquet", ".csv")):
                raise AssertionError(f"发布包中不应包含样例数据 {name}")


def main() -> None:
    """核对导入位置、发布文件和两类收益。"""
    package_path = Path(portalyze.__file__).resolve()
    print(f"Portalyze 导入位置为 {package_path}")
    if not package_path.is_relative_to(Path(get_path("purelib")).resolve()):
        raise AssertionError(f"预期从当前环境的安装目录加载，实际路径为 {package_path}")

    check_distributions(Path(sys.argv[1]))

    # 样例的账户资产从 100,000 元增至 100,090 元，累计收益率为 0.09%。
    for filename in ("exampla.csv", "exampla.parquet"):
        p = Portfolio(filename, initial_cash=100_000)
        result = p.calculate.returns()
        if not isclose(result, 0.0009, abs_tol=1e-12):
            raise AssertionError(f"{filename} 预期收益率为 0.09%，实际为 {result!r}")
        print(f"{filename} 累计收益率为 {result:.2%}")

    stocks = Portfolio("factors.csv")
    # 检查实际安装包的帮助目录，防止开发环境与用户安装的版本不一致。
    with redirect_stdout(StringIO()) as output:
        stocks.list()
    for module in ("view", "calculate", "research", "plot"):
        if f'p.list("{module}")' not in output.getvalue():
            raise AssertionError(f"安装包功能总览缺少 {module} 模块")

    for weight, expected in ((None, 0.05), ("market_cap", 0.04)):
        groups = stocks.research.group_by_factor(
            "score", groups=5, frequency="1m", weight_by=weight
        )
        performance = groups.performance(price="adj_close")
        periods = performance.periods
        spread = periods["return"][-1].as_py()
        if periods["group"][-1].as_py() != "H-L" or not isclose(spread, expected):
            raise AssertionError(
                f"加权列 {weight} 的 H-L 收益差异常，实际为 {spread!r}"
            )
        print(f"加权列 {weight} 的 H-L 收益差为 {spread:.2%}")
        if weight is None:
            fig = stocks.plot(performance, path="groups.html")
            html = fig.path.read_text(encoding="utf-8")
            if '"D5"' not in html or "@@" in html or "function paint(" not in html:
                raise AssertionError("安装包生成的图表缺少分组数据或画布资源")


if __name__ == "__main__":
    main()
