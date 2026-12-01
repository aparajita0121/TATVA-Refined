"""Ingredient screening entry point used by the nutrition analysis."""
from __future__ import annotations

from dataclasses import dataclass

from .matcher import IngredientMatch, match_ingredients


@dataclass(frozen=True)
class IngredientScreen:
    cancer: tuple[IngredientMatch, ...]
    reproductive: tuple[IngredientMatch, ...]
    input_present: bool

    def to_dict(self) -> dict:
        return {
            "input_present": self.input_present,
            "cancer": [m.to_dict() for m in self.cancer],
            "reproductive": [m.to_dict() for m in self.reproductive],
        }


def screen_ingredients(text: str | None) -> IngredientScreen:
    matches = match_ingredients(text)
    return IngredientScreen(
        cancer=tuple(m for m in matches if m.record.screen == "cancer"),
        reproductive=tuple(m for m in matches if m.record.screen == "reproductive"),
        input_present=bool((text or "").strip()),
    )
