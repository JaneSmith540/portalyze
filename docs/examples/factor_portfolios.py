"""用模拟日总收益核对等权分组。运行 uv run --locked python docs/examples/factor_portfolios.py。"""

from datetime import datetime

import pyarrow as pa

from portalyze import Portfolio


def main() -> None:
    """十只股票分五档。第一档两只各跌 1%，第五档一只涨 4%，一只持平。"""
    scores = list(range(10))
    data = pa.table(
        {
            "timestamp": [
                datetime(2026, 1, day, 16) for day in (5, 6, 7) for _ in scores
            ],
            "asset": [f"A{i:02}" for i in scores] * 3,
            "score": scores + [None] * 10 + scores[::-1],
            "ret": [None] * 10
            + [-0.01, -0.01]
            + [0.0] * 6
            + [0.04, 0.0]
            + [0.0] * 8
            + [100 / 104 - 1, 0.0],
        }
    )
    p = Portfolio(data, initial_cash=100_000)
    study = p.research.group_by_factor(
        factor="score", groups=5, frequency="signal", details=True
    )
    result = study.performance(daily_return="ret")
    print(study.schedule.to_pandas())
    if result.daily is not None:
        print(result.daily.to_pandas().query("group in ['D1', 'D5', 'H-L']"))
    # 第三天 A08 涨幅回吐，D5 净值回到 1。这天收盘的新评分只用于下一期。
    print(result.periods.to_pandas())


if __name__ == "__main__":
    main()
