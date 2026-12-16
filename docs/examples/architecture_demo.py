"""运行方式：uv run --locked python docs/examples/architecture_demo.py。"""

from pathlib import Path

from portalyze import Portfolio


def main() -> None:
    """分别用账户快照和股票池展示各模块的用法。"""
    docs = Path(__file__).resolve().parents[1]
    p = Portfolio(docs / "exampla.parquet", initial_cash=100_000)
    p.list()
    print(p.view.head())
    print(p.calculate.summary())
    print(p.plot.equity())
    p.list("plot.report")

    stocks = Portfolio(docs / "examples" / "factors.csv")
    groups = stocks.research.group_by_factor("score", groups=5, frequency="1m")
    print(groups.performance(price="adj_close"))


if __name__ == "__main__":
    main()
