"""运行方式：uv run --locked python docs/examples/architecture_demo.py。"""

from pathlib import Path
from tempfile import TemporaryDirectory

from portalyze import Portfolio


def main() -> None:
    """用真实快照展示账户计算和低代码移动平均图。"""
    sample = Path(__file__).resolve().parents[1] / "exampla.parquet"
    p = Portfolio(sample, initial_cash=100_000.0)
    p.list()
    p.list("plot.rolling_mean")
    print(p.calculate.summary())
    chart = p.plot.series("STOCK_A", "price").rolling_mean(5)
    with TemporaryDirectory() as directory:
        path = chart.report("html", path=Path(directory) / "stock_a_ma5.html")
        print(f"已生成图表：{path}")


if __name__ == "__main__":
    main()
