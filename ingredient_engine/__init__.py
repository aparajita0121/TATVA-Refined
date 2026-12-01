"""Ingredient intelligence: structured database, deterministic matching, screening."""
from .database import EVIDENCE_LABELS, INGREDIENTS, IngredientRecord
from .matcher import IngredientMatch, match_ingredients, normalise
from .screening import IngredientScreen, screen_ingredients

__all__ = [
    "EVIDENCE_LABELS", "INGREDIENTS", "IngredientRecord",
    "IngredientMatch", "match_ingredients", "normalise",
    "IngredientScreen", "screen_ingredients",
]
