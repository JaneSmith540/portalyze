"""运行方式：uv run --locked python docs/examples/architecture_demo.py。"""

from portalyze import Portfolio


def main() -> None:
    """不需要真实 Parquet 文件，即可查看架构 demo 的调用方式。"""
    p = Portfolio("demo.parquet", initial_cash=100_000.0)
    p.list()
    print()
    p.list("plot.equity")
    print()
    print(p.calculate.summary())
    print(p.plot.equity())
    print()
    p.list("report.html")


if __name__ == "__main__":
    main()
