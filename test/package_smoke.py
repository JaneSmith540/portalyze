"""在仓库外运行，验证用户安装 wheel 后能直接分析两份样例。"""

from math import isclose
from pathlib import Path
from sysconfig import get_path

import portalyze
from portalyze import Portfolio


def main() -> None:
    """核对导入位置和两种文件的累计收益率。"""
    package_path = Path(portalyze.__file__).resolve()
    print(f"Portalyze 导入位置为 {package_path}")
    if not package_path.is_relative_to(Path(get_path("purelib")).resolve()):
        raise AssertionError(f"预期从当前环境的安装目录加载，实际路径为 {package_path}")

    # 样例的账户资产从 100,000 元增至 100,090 元，累计收益率为 0.09%。
    for filename in ("exampla.csv", "exampla.parquet"):
        p = Portfolio(filename, initial_cash=100_000)
        result = p.calculate.returns()
        if not isclose(result, 0.0009, abs_tol=1e-12):
            raise AssertionError(f"{filename} 预期收益率为 0.09%，实际为 {result!r}")
        print(f"{filename} 累计收益率为 {result:.2%}")


if __name__ == "__main__":
    main()
