from __future__ import annotations

import pandas as pd

from legionforge.data.context.repl_sandbox import SafePythonREPL
from legionforge.data.context.rlm_chunker import RecursiveContextChunker


def test_recursive_chunker() -> None:
    df = pd.DataFrame({"close": list(range(5000))})
    chunks = RecursiveContextChunker(window=1000, overlap=100).chunk(df)
    assert len(chunks) >= 5
    assert chunks[0].summary.startswith("rows=")


def test_safe_repl() -> None:
    repl = SafePythonREPL()
    result = repl.run_expr("result = sum([1, 2, 3])", {})
    assert result.ok
    assert result.output == "6"
