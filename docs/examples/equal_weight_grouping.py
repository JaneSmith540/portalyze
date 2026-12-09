"""运行方式：uv run --locked python docs/examples/equal_weight_grouping.py。"""

from pathlib import Path

from portalyze import Portfolio


def main() -> None:
    """读取两期真实 Parquet 小样例，查看等权分组和初始资金分配。"""
    sample = (
        Path(__file__).resolve().parents[2] / "test/factor_universe_example.parquet"
    )

    # 1. 不传初始现金：总账户归一化为 1，十组各占 0.1。
    p = Portfolio(sample)
    grouped = p.group_by_factor(factor="score", groups=10)
    grouped.list("calculate.weights")

    print("\n第一期的十组初始分配：")
    for row in grouped.calculate.summary().slice(0, 10).to_pylist():
        print(
            f"第 {row['group']} 组：{row['asset_count']} 个标的，"
            f"账户权重 {row['weight']:.2f}，初始份额 {row['allocation']:.2f}"
        )

    print("\n前四个标的的初始权重：")
    for row in grouped.calculate.weights().slice(0, 4).to_pylist():
        print(
            f"{row['date']} {row['asset']}：第 {row['group']} 组，"
            f"组内权重 {row['within_group_weight']:.2f}，"
            f"账户权重 {row['weight']:.2f}"
        )

    # 2. 传入初始现金：权重不变，各组的资金份额变成 10000。
    funded = Portfolio(sample, initial_cash=100_000)
    funded_groups = funded.group_by_factor(factor="score", groups=10)
    first_group = funded_groups.calculate.summary().slice(0, 1).to_pylist()[0]
    print(f"\n初始现金 100000 时，第 1 组分配 {first_group['allocation']:.2f}。")
    print("以上是分组与初始分配，不是收益、回撤或连续净值。")


if __name__ == "__main__":
    main()
