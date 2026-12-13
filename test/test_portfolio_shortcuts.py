"""检查 Portfolio 的预览和计算快捷入口。"""

import inspect
from pathlib import Path

from portalyze import Portfolio

# 两个模块的目录各有作用范围，p.list() 保留全局目录。
_EXEMPT = {"view.list", "calculate.list"}


def test_portfolio_shortcuts(tmp_path: Path) -> None:
    """先排除重名，再核对每个入口是否绑定到了对应实例的同名方法。"""
    p = Portfolio(tmp_path / "missing.parquet", initial_cash=100_000)
    assert "list" not in vars(p), "快捷入口不能覆盖 Portfolio.list()"

    modules = {"view": p.view, "calculate": p.calculate}
    sources: dict[str, str] = {}
    for module, instance in modules.items():
        # 从类上查找方法，避免访问实例属性时读取宇宙表。
        for name, _ in inspect.getmembers(type(instance), inspect.isroutine):
            if name.startswith("_") or f"{module}.{name}" in _EXEMPT:
                continue
            assert name not in sources, (
                f"{sources[name]}.{name} 和 {module}.{name} 的快捷入口 p.{name} 重名"
            )
            sources[name] = module

    for name, module in sources.items():
        expected = getattr(modules[module], name)
        hint = f"请在 portalyze/main.py 中设置 self.{name} = self.{module}.{name}"
        assert name in vars(p), f"{module}.{name} 缺少快捷入口。{hint}"
        assert vars(p)[name] == expected, f"p.{name} 绑定错误。{hint}"
