"""运行方式：uv run --locked python docs/examples/architecture_demo.py。"""

from pathlib import Path

from portalyze import Portfolio


def main() -> None:
    """用真实快照展示目录和账户计算；绘图与报告入口仍为 demo。"""
    sample = Path(__file__).resolve().parents[1] / "exampla.parquet"
    p = Portfolio(sample, initial_cash=100_000.0)
    p.list()
    p.list("plot.equity")
    print(p.calculate.summary())
    print(p.plot.equity(frequency="1d"))
    p.list("plot.report")


if __name__ == "__main__":
    main()
