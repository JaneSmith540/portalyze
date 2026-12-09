"""运行方式：uv run --locked python docs/examples/architecture_demo.py。"""

from portalyze import Portfolio


def main() -> None:
    """不需要真实 Parquet 文件，即可查看架构 demo 的调用方式。"""
    p = Portfolio("demo.parquet")  # 省略初始现金，使用起点为 1 的归一化账户。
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
