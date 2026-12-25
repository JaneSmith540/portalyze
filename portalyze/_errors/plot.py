"""绘图入口的参数约束和使用提示。"""

import pandas as pd


def _require_plot_asset(asset: str | None, column: str | None) -> str:
    if not isinstance(asset, str) or not asset.strip() or asset == "*":
        raise ValueError(
            '请用 p.plot(data) 传入结果，或用 asset 指定一个标的或 "account"。'
        )
    if asset == "account" and column is not None:
        raise ValueError('asset="account" 固定绘制账户总资产，请省略 column。')
    if column is not None and (
        not isinstance(column, str)
        or not column.strip()
        or column in {"timestamp", "asset"}
    ):
        raise ValueError('column 应为数值列名，例如 "price" 或 "adj_close"。')
    return asset


def _require_plot_data(
    data: object, asset: str | None, column: str | None, performance_type: type
) -> None:
    if asset is not None or column is not None:
        raise ValueError("传入 data 后请省略 asset 和 column。")
    if not isinstance(data, (pd.Series, pd.DataFrame, performance_type)):
        raise TypeError(
            "请传入时间序列、单列 DataFrame 或 groups.performance() 的结果。"
            '画单个标的请用 p.plot(asset="STOCK_A")。'
        )
