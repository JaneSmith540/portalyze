"""在项目根目录运行 uv run --locked python docs/examples/factor_portfolios.py。"""

from portalyze import Portfolio

p = Portfolio("docs/examples/factors.csv")
groups = p.research.group_by_factor("score", groups=5, frequency="1m")
print(groups.performance(price="adj_close"))
