"""运行方式：uv run --locked python docs/examples/architecture_demo.py。"""

from pathlib import Path

from portalyze import Portfolio


def main() -> None:
    """用样例快照展示目录、账户计算、持仓分组以及绘图与报告演示。"""
    sample = Path(__file__).resolve().parents[1] / "exampla.parquet"
    p = Portfolio(sample, initial_cash=100_000.0)
    p.list()
    p.list("plot.equity")
    print(p.calculate.summary())
    # 按收盘价分两档。后三天持仓不足两只，会收到一次跳过提示。
    groups = p.holdings.group_by_factor(factor="price", groups=2, frequency="1d")
    print(groups.to_pandas())
    print(p.plot.equity())
    p.list("plot.report")


if __name__ == "__main__":
    main()
