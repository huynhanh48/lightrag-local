"""Plain-text strategy — pass-through with safety/normalization."""
from __future__ import annotations

from typing import Union

from RAGOrchestrator.InputProcessor import InputStrategy


class TextStrategy(InputStrategy):
    async def extract_text(self, input_data: Union[str, bytes]) -> str:
        if isinstance(input_data, bytes):
            return input_data.decode("utf-8", errors="replace")
        if isinstance(input_data, str):
            return input_data
        raise TypeError(  # pragma: no cover - defensive
            f"TextStrategy expected str or bytes, got {type(input_data).__name__}"
        )
