"""静态检查 portalyze 的依赖方向和报错位置，不导入被检查的代码。"""

import argparse
import ast
import builtins
from collections.abc import Iterator, Set
from enum import IntEnum
from importlib.util import resolve_name
from pathlib import Path


class Layer(IntEnum):
    EXPORT = 0
    PORTFOLIO = 1
    FEATURE = 2
    TOOL = 3
    DATA = 4
    ERRORS = 5


def layer(module: str) -> Layer:
    """层号越大越靠下。新增功能模块默认与 calculate、plot、report 同层。"""
    if module == "portalyze":
        return Layer.EXPORT
    if module == "portalyze.main":
        return Layer.PORTFOLIO
    if module == "portalyze._errors" or module.startswith("portalyze._errors."):
        return Layer.ERRORS
    if module == "portalyze.tools.data":
        return Layer.DATA
    if module in {"portalyze.catalog", "portalyze.tools"} or module.startswith(
        "portalyze.tools."
    ):
        return Layer.TOOL
    return Layer.FEATURE


def dependencies(
    tree: ast.Module, package: str, modules: Set[str]
) -> Iterator[tuple[int, str]]:
    """检查包内导入，也检查由 Portfolio 传入、未直接导入的功能对象。"""
    entries = {
        name.split(".")[1]: name
        for name in modules
        if layer(name) == Layer.FEATURE and name.count(".") == 1
    }
    entries["portfolio"] = "portalyze.main"
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in modules:
                    yield node.lineno, alias.name
        elif isinstance(node, ast.ImportFrom):
            base = resolve_name("." * node.level + (node.module or ""), package)
            for alias in node.names:
                # from . import plot 引用子模块，from .plot import _Plot 引用类。
                submodule = f"{base}.{alias.name}"
                target = submodule if submodule in modules else base
                if target in modules:
                    yield node.lineno, target
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            receiver = node.func.value
            # 只识别约定的入口路径，避免把第三方库的 plot.show() 当成内部调用。
            if not isinstance(receiver, ast.Attribute):
                continue
            owner = ast.unparse(receiver.value)
            if owner in {"self", "p", "portfolio", "self.portfolio", "self._portfolio"}:
                entry = entries.get(receiver.attr.removeprefix("_"))
                if entry:
                    yield node.lineno, entry


def error_handling(tree: ast.Module) -> Iterator[tuple[int, str]]:
    """识别显式报错、异常转换和警告，保留正常输出和 try/finally 清理。"""
    aliases: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    aliases[alias.asname] = alias.name
        elif isinstance(node, ast.ImportFrom) and not node.level:
            for alias in node.names:
                aliases[alias.asname or alias.name] = f"{node.module}.{alias.name}"

    def qualified_name(expr: ast.expr) -> str:
        if isinstance(expr, ast.Name):
            return aliases.get(expr.id, expr.id)
        if isinstance(expr, ast.Attribute):
            return f"{qualified_name(expr.value)}.{expr.attr}"
        return ""

    for node in ast.walk(tree):
        if isinstance(node, ast.Raise):
            yield node.lineno, "raise"
        elif isinstance(node, ast.ExceptHandler):
            yield node.lineno, "except"
        elif isinstance(node, ast.Assert):
            yield node.lineno, "assert"
        elif isinstance(node, (ast.Return, ast.Assign, ast.AnnAssign)) and isinstance(
            node.value, ast.Call
        ):
            # 即使将 raise 放到别处，也不能在功能代码里组装异常再返回。
            name = qualified_name(node.value.func).removeprefix("builtins.")
            constructor = getattr(builtins, name, None)
            if isinstance(constructor, type) and issubclass(constructor, BaseException):
                yield node.lineno, name
        elif isinstance(node, ast.Call):
            name = qualified_name(node.func)
            if name in {
                "contextlib.suppress",
                "warnings.warn",
                "warnings.warn_explicit",
                "sys.exit",
                "sys.stderr.write",
            } or (
                name == "print"
                and any(
                    kw.arg == "file" and qualified_name(kw.value) == "sys.stderr"
                    for kw in node.keywords
                )
            ):
                yield node.lineno, name


def check(root: Path, rule: str) -> Iterator[tuple[Path, int, str]]:
    """按文件报告所有违规，方便在一次检查中修复多处问题。"""
    modules = {
        ".".join(path.relative_to(root.parent).with_suffix("").parts).removesuffix(
            ".__init__"
        ): path
        for path in sorted(root.rglob("*.py"))
    }
    for module, path in modules.items():
        tree = ast.parse(path.read_bytes(), filename=str(path))
        if rule == "dependencies":
            package = (
                module if path.name == "__init__.py" else module.rpartition(".")[0]
            )
            for line, target in dependencies(tree, package, modules.keys()):
                if target != module and layer(target) <= layer(module):
                    yield (
                        path,
                        line,
                        f"{module} 不应依赖同层或上层模块 {target}，请提取共用工具",
                    )
        elif path.relative_to(root).parts[0] != "_errors":
            for line, kind in error_handling(tree):
                yield path, line, f"请将 {kind} 对应的错误处理移至 portalyze/_errors/"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rule", choices=["dependencies", "error-handling"])
    args = parser.parse_args()
    root = Path("portalyze")
    if not (root / "__init__.py").is_file():
        parser.error("请在仓库根目录运行检查")
    failures = sorted(set(check(root, args.rule)))
    for path, line, message in failures:
        print(f"::error file={path.as_posix()},line={line}::{message}")
    print(f"{args.rule} 检查发现 {len(failures)} 处违规")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
