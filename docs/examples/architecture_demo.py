"""运行方式：uv run --locked python docs/examples/architecture_demo.py。"""

from pathlib import Path

from portalyze import Portfolio


def main() -> None:
    """用真实快照展示账户计算和 Pandas 绘图序列。"""
    sample = Path(__file__).resolve().parents[1] / "exampla.parquet"
    p = Portfolio(sample, initial_cash=100_000.0)
    p.list()
    p.list("plot.series")
    print(p.calculate.summary())
    prices = p.plot.series("STOCK_A", "price")
    ma5 = prices.rolling(window=5).mean()
    print(ma5.tail())


if __name__ == "__main__":
    main()
