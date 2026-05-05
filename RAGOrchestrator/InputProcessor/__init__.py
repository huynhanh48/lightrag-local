"""Input strategies (Strategy Pattern) — text / pdf / image -> plain text."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Mapping


class InputStrategy(ABC):
    """Abstract extraction strategy. Each concrete class handles one input type."""

    @abstractmethod
    async def extract_text(self, input_data: Any) -> str:
        ...


class InputProcessor:
    """Dispatches input to the right strategy. Constructed with a mapping so
    strategies can be swapped or extended (e.g. word/excel/audio later).
    """

    def __init__(self, strategies: Mapping[str, InputStrategy]) -> None:
        self._strategies: dict[str, InputStrategy] = dict(strategies)

    async def extract(self, input_type: str, input_data: Any) -> str:
        strategy = self._strategies.get(input_type)
        if strategy is None:
            raise ValueError(f"Unsupported input type: {input_type!r}")
        return await strategy.extract_text(input_data)


__all__ = ["InputStrategy", "InputProcessor"]
