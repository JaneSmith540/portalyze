"""在项目根目录运行 uv run --locked python docs/examples/factor_portfolios.py。"""

from portalyze import Portfolio

p = Portfolio("docs/examples/factors.csv", initial_cash=100_000)
groups = p.research.group_by_factor(
    factor="score", groups=5, frequency="1m", details=True
)
result = groups.performance(price="adj_close")
print(result.periods.to_pandas())  # H-L = 高分档 3% − 低分档 (−2%) = 5 个百分点
