"""功能目录的查询提示。"""


def _require_catalog_query(query: str | None) -> str:
    """要求查询内容非空。"""
    if not query:
        raise ValueError("查询内容不能为空；使用 list() 查看目录。")
    return query


def _catalog_not_found_message(topic: str | None) -> str:
    """返回找不到功能时给用户的提示。"""
    return f"未找到功能：{topic}。使用 list() 查看目录。"
