from __future__ import annotations

import ast
from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class ReplResult:
    ok: bool
    output: str


class SafePythonREPL:
    """Constrained Python expression sandbox for context introspection."""

    ALLOWED_NODES = {
        ast.Module,
        ast.Expr,
        ast.Assign,
        ast.Store,
        ast.Load,
        ast.Name,
        ast.Constant,
        ast.BinOp,
        ast.UnaryOp,
        ast.BoolOp,
        ast.Compare,
        ast.Call,
        ast.keyword,
        ast.List,
        ast.Tuple,
        ast.Dict,
        ast.Subscript,
        ast.Attribute,
        ast.Add,
        ast.Sub,
        ast.Mult,
        ast.Div,
        ast.Pow,
        ast.USub,
        ast.Eq,
        ast.NotEq,
        ast.Lt,
        ast.LtE,
        ast.Gt,
        ast.GtE,
    }

    ALLOWED_GLOBALS = {"abs": abs, "min": min, "max": max, "sum": sum, "len": len, "round": round}

    def run_expr(self, expression: str, locals_ctx: dict[str, Any]) -> ReplResult:
        try:
            tree = ast.parse(expression, mode="exec")
            for node in ast.walk(tree):
                if type(node) not in self.ALLOWED_NODES:
                    return ReplResult(False, f"disallowed syntax: {type(node).__name__}")
            compiled = compile(tree, "<sandbox>", "exec")
            env = dict(self.ALLOWED_GLOBALS)
            env.update(locals_ctx)
            exec(compiled, {"__builtins__": {}}, env)
            value = env.get("result", "")
            return ReplResult(True, str(value))
        except Exception as exc:
            return ReplResult(False, f"error: {exc}")
