"""基于宇宙表的已实现盈亏分析。"""

from .analysis import AnalysisResult, TradeResult, analyze_parquet

__all__ = ["AnalysisResult", "TradeResult", "analyze_parquet"]
