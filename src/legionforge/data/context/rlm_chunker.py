from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(slots=True)
class ContextChunk:
    chunk_id: str
    start_idx: int
    end_idx: int
    summary: str


class RecursiveContextChunker:
    """Recursive large-memory chunker for long-horizon market context."""

    def __init__(self, window: int = 2048, overlap: int = 128) -> None:
        self.window = window
        self.overlap = overlap

    def chunk(self, frame: pd.DataFrame) -> list[ContextChunk]:
        chunks: list[ContextChunk] = []
        start = 0
        idx = 0
        total = len(frame)
        while start < total:
            end = min(total, start + self.window)
            slice_df = frame.iloc[start:end]
            summary = self._summarize(slice_df)
            chunks.append(ContextChunk(chunk_id=f"chunk-{idx:05d}", start_idx=start, end_idx=end, summary=summary))
            if end == total:
                break
            start = end - self.overlap
            idx += 1
        return chunks

    @staticmethod
    def _summarize(frame: pd.DataFrame) -> str:
        if frame.empty:
            return "empty"
        close_col = "close" if "close" in frame.columns else frame.columns[-1]
        series = frame[close_col].astype(float)
        return (
            f"rows={len(frame)} mean={series.mean():.5f} std={series.std():.5f} "
            f"min={series.min():.5f} max={series.max():.5f}"
        )
