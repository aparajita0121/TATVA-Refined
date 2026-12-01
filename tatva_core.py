"""Nutrition parsing, deterministic goal scores, and the optional Nutri-Score classifier.

Missing values are represented as ``None`` everywhere. They are never silently
converted to zero in the output: the analysis lists them and marks scores as
provisional. Internal arithmetic treats a missing value as 0 only after that
has been recorded.
"""
from __future__ import annotations

import hashlib
import logging
import os
import re
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
import requests

from ingredient_engine import screen_ingredients

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent
MODEL_DIR = ROOT / "models" / "cache"
MODEL_PATH = MODEL_DIR / "food_classifier.pkl"
MODEL_URL = os.getenv(
    "TATVA_MODEL_URL",
    "https://raw.githubusercontent.com/anushkashukla1708/TATVAAI/main/models/food_classifier.pkl",
)
# Optional integrity pin. Strongly recommended: the classifier is a pickle, and
# unpickling an unverified file executes code. Set TATVA_MODEL_SHA256 to enable.
MODEL_SHA256 = os.getenv("TATVA_MODEL_SHA256", "").strip().lower()
MIN_MODEL_BYTES = 1_000_000

NUTRIENTS = [
    ("serving_size", "Serving size", "g"),
    ("calories", "Energy", "kcal"),
    ("protein", "Protein", "g"),
    ("carbs", "Carbohydrates", "g"),
    ("sugar", "Total sugars", "g"),
    ("added_sugar", "Added sugars", "g"),
    ("fat", "Total fat", "g"),
    ("saturated_fat", "Saturated fat", "g"),
    ("trans_fat", "Trans fat", "g"),
    ("sodium", "Sodium", "mg"),
    ("fiber", "Dietary fibre", "g"),
]
LABELS = {key: label for key, label, _ in NUTRIENTS}
# Values needed for scoring and for the Nutri-Score classifier.
REQUIRED_FOR_SCORES = ("calories", "protein", "carbs", "sugar", "fat", "saturated_fat", "fiber", "sodium")
DEFAULTS: dict[str, float | None] = {key: None for key, _, _ in NUTRIENTS}

FEATURES = [
    "energy-kcal_100g", "proteins_100g", "carbohydrates_100g",
    "sugars_100g", "fat_100g", "saturated-fat_100g",
    "fiber_100g", "sodium_mg_100g",
]


# --------------------------------------------------------------------------- helpers
def _num(value: Any) -> float:
    """Numeric view of a value for arithmetic. Missing values count as 0 here only."""
    if value is None:
        return 0.0
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        return 0.0


def _clean_value(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number >= 0 else None


def _clamp(value: float) -> float:
    return max(0.0, min(100.0, float(value)))


def _scale(value: float, low: float, high: float) -> float:
    if high <= low:
        return 0.0
    return _clamp((value - low) / (high - low) * 100)


def _inverse(value: float, good: float, bad: float) -> float:
    return 100.0 - _scale(value, good, bad)


def verdict_for_score(score: float) -> tuple[str, str]:
    if score >= 80:
        return "Excellent alignment", "good"
    if score >= 65:
        return "Good alignment", "good"
    if score >= 45:
        return "Moderate alignment", "warning"
    if score >= 25:
        return "Low alignment", "warning"
    return "Very low alignment", "poor"


# --------------------------------------------------------------------------- OCR text parsing
_NUMBER_RE = re.compile(r"(?<![a-z])(\d+(?:\.\d+)?)")
_UNIT_RE = re.compile(r"(?<![a-z])(?:kcal|kj|mcg|µg|ug|mg|ml|g|cal)(?![a-z])|%|\bdv\b|daily value|\bper\b|\bserving\b|\bservings\b")
_INCLUDE_WORDS = {"includes", "include", "including", "incl", "of which", "incl."}
# Label rules, checked in order. "added sugar" must precede "sugar".
_LABEL_RULES: tuple[tuple[str, str], ...] = (
    ("added_sugar", r"added sugar"),
    ("sugar", r"sugar"),
    ("saturated_fat", r"saturat|sat\.? ?fat"),
    ("trans_fat", r"\btrans"),
    ("fat", r"\bfat"),
    ("calories", r"energy|calori"),
    ("protein", r"protein"),
    ("carbs", r"carbohydrate|carbs?\b"),
    ("fiber", r"fib(?:re|er)"),
    ("sodium", r"sodium"),
    ("salt", r"\bsalt\b"),
)
_SERVING_RE = re.compile(r"(?:serving size|per serving|portion size)[^0-9\n]{0,30}?(\d+(?:\.\d+)?)\s*(g|ml)\b")


def _normalise_numbers(text: str) -> str:
    """Treat '1,200' as one thousand two hundred and '0,5' as zero point five."""
    text = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", text)
    return text.replace(",", ".")


def _clean_label(text: str) -> str:
    text = _UNIT_RE.sub(" ", text)
    text = re.sub(r"[^a-z\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _match_label(label: str) -> str | None:
    if not label:
        return None
    if re.search(r"unsaturat|mono|poly", label) and "fat" in label:
        return None
    for key, pattern in _LABEL_RULES:
        if re.search(pattern, label):
            return key
    return None


def _parse_row(line: str) -> tuple[list[tuple[str, float, str]], list[str]]:
    """Return ``(hits, notes)`` where each hit is (nutrient_key, value, unit_hint)."""
    low = _normalise_numbers(line.lower())
    matches = list(_NUMBER_RE.finditer(low))
    hits: list[tuple[str, float, str]] = []
    notes: list[str] = []
    last_before = ""
    for i, m in enumerate(matches):
        before_start = matches[i - 1].end() if i else 0
        after_end = matches[i + 1].start() if i + 1 < len(matches) else len(low)
        before = _clean_label(low[before_start:m.start()])
        after = _clean_label(low[m.end():after_end])
        tail = low[m.end():m.end() + 6].lstrip()
        unit = next((u for u in ("mcg", "mg", "kcal", "kj", "ml", "g", "cal") if re.match(rf"{u}(?![a-z])", tail)), "")
        label = before
        if not label and last_before == "energy":
            label = "energy"           # "Energy 754 kJ / 180 kcal": the second figure has no label
        elif label in _INCLUDE_WORDS:
            label = after              # "Includes 1 g Added Sugars"
        if label:
            last_before = label
        if "energy" in label:
            label = "energy"
        key = "calories" if label == "energy" else _match_label(label)
        if key is None:
            continue
        hits.append((key, float(m.group(1)), unit))
    # kJ and kcal on one line are the same energy value written twice, not a conflict.
    counted = [h for h in hits if not (h[0] == "calories" and h[2] == "kj")]
    if len({h[0] for h in counted}) < len(counted):
        notes.append("Two values with the same label on one line; check whether you are reading the per-100 g or per-serving column.")
    return hits, notes


def extract_nutrients_with_notes(ocr_text: str | None) -> tuple[dict[str, float | None], list[str]]:
    """Parse OCR text. Values not found are returned as ``None``, never as zero."""
    values: dict[str, float | None] = {key: None for key, _, _ in NUTRIENTS}
    notes: list[str] = []
    kj_energy: float | None = None
    text = ocr_text or ""

    for raw_line in text.splitlines():
        line = re.sub(r"\s+", " ", raw_line.strip())
        if not line:
            continue
        hits, row_notes = _parse_row(line)
        notes.extend(row_notes)
        for key, value, unit in hits:
            if key == "calories":
                if unit == "kj":
                    kj_energy = kj_energy if kj_energy is not None else value
                    continue
                if values["calories"] is None:
                    values["calories"] = value
            elif key == "sodium":
                if values["sodium"] is None:
                    if unit == "g":
                        values["sodium"] = value * 1000   # grams to milligrams
                        notes.append("Sodium was read in grams and converted to milligrams.")
                    else:
                        values["sodium"] = value
            elif key == "salt":
                if values["sodium"] is None:
                    grams = value if unit == "g" else value / 1000 if unit == "mg" else value
                    values["sodium"] = grams * 400            # salt (g) ~ sodium (mg) x 400
                    notes.append("Salt was converted to sodium using salt ÷ 2.5.")
            elif values.get(key) is None:
                values[key] = value

    if values["calories"] is None and kj_energy is not None:
        values["calories"] = round(kj_energy / 4.184, 1)
        notes.append("Energy was only found in kJ and converted to kcal.")

    serving = _SERVING_RE.search(_normalise_numbers(text.lower()))
    if serving:
        values["serving_size"] = float(serving.group(1))
    return values, notes


def extract_nutrients(ocr_text: str | None) -> dict[str, float | None]:
    return extract_nutrients_with_notes(ocr_text)[0]


# --------------------------------------------------------------------------- Nutri-Score classifier
_CLASSIFIER: tuple[Any, list[str]] | None = None
_CLASSIFIER_ERROR: str | None = None


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _download_model() -> Path:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    if MODEL_PATH.exists() and MODEL_PATH.stat().st_size > MIN_MODEL_BYTES:
        if not MODEL_SHA256 or _sha256(MODEL_PATH) == MODEL_SHA256:
            return MODEL_PATH
        MODEL_PATH.unlink()
    response = requests.get(MODEL_URL, stream=True, timeout=(15, 180))
    response.raise_for_status()
    temp = MODEL_PATH.with_suffix(".download")
    size = 0
    with temp.open("wb") as handle:
        for chunk in response.iter_content(chunk_size=1024 * 1024):
            if chunk:
                handle.write(chunk)
                size += len(chunk)
    if size < MIN_MODEL_BYTES:
        temp.unlink(missing_ok=True)
        raise RuntimeError(f"Downloaded model is unexpectedly small ({size:,} bytes). Check TATVA_MODEL_URL.")
    if MODEL_SHA256 and _sha256(temp) != MODEL_SHA256:
        temp.unlink(missing_ok=True)
        raise RuntimeError("Downloaded model failed the SHA-256 check set in TATVA_MODEL_SHA256.")
    temp.replace(MODEL_PATH)
    return MODEL_PATH


def _load_classifier() -> tuple[Any, list[str]]:
    """Load once per process. A failure is remembered so scans do not re-download on every click."""
    global _CLASSIFIER, _CLASSIFIER_ERROR
    if _CLASSIFIER is not None:
        return _CLASSIFIER
    if _CLASSIFIER_ERROR is not None:
        raise RuntimeError(_CLASSIFIER_ERROR)
    try:
        saved = joblib.load(_download_model())
        if not (isinstance(saved, dict) and "model" in saved):
            raise ValueError("Unexpected classifier format: expected a dict containing 'model' and 'features'.")
        features = list(saved.get("features", FEATURES))
        _CLASSIFIER = (saved["model"], features)
        return _CLASSIFIER
    except Exception as exc:
        _CLASSIFIER_ERROR = str(exc)
        logger.warning("Nutri-Score classifier unavailable: %s", exc)
        raise


def predict_nutriscore(nutrients: dict[str, Any]) -> dict[str, Any]:
    """Predict Nutri-Score A–E from per-100 g values. Refuses to predict on incomplete input."""
    serving = _clean_value(nutrients.get("serving_size"))
    if not serving:
        return {"available": False, "reason": "Serving size is needed to convert to per-100 g values."}
    missing = [LABELS[k] for k in REQUIRED_FOR_SCORES if nutrients.get(k) is None]
    if missing:
        return {"available": False, "reason": "Classifier not run: missing " + ", ".join(missing) + "."}

    factor = 100.0 / serving
    values = {
        "energy-kcal_100g": _num(nutrients.get("calories")) * factor,
        "proteins_100g": _num(nutrients.get("protein")) * factor,
        "carbohydrates_100g": _num(nutrients.get("carbs")) * factor,
        "sugars_100g": _num(nutrients.get("sugar")) * factor,
        "fat_100g": _num(nutrients.get("fat")) * factor,
        "saturated-fat_100g": _num(nutrients.get("saturated_fat")) * factor,
        "fiber_100g": _num(nutrients.get("fiber")) * factor,
        "sodium_mg_100g": _num(nutrients.get("sodium")) * factor,
    }
    try:
        model, features = _load_classifier()
        unknown = [f for f in features if f not in values]
        if unknown:
            raise ValueError(f"Model expects unknown features: {unknown}")
        row = pd.DataFrame([[values[f] for f in features]], columns=features)
        grade = str(model.predict(row)[0]).upper()
        probabilities: dict[str, float] = {}
        if hasattr(model, "predict_proba"):
            for label, probability in zip(model.classes_, model.predict_proba(row)[0]):
                probabilities[str(label).upper()] = round(float(probability) * 100, 1)
        return {
            "available": True,
            "grade": grade,
            "confidence": max(probabilities.values()) if probabilities else None,
            "probabilities": probabilities,
            "per_100g": {k: round(v, 2) for k, v in values.items()},
        }
    except Exception as exc:
        return {"available": False, "reason": f"Classifier unavailable: {exc}"}


# --------------------------------------------------------------------------- goal scores
def _scores(raw: dict[str, float | None]) -> dict[str, int]:
    v = {k: _num(raw.get(k)) for k in LABELS}
    cal, protein, carbs = v["calories"], v["protein"], v["carbs"]
    sugar, fat, sat, trans = v["sugar"], v["fat"], v["saturated_fat"], v["trans_fat"]
    sodium, fiber = v["sodium"], v["fiber"]
    # Added sugar falls back to total sugar only when it was not reported at all.
    added = v["added_sugar"] if raw.get("added_sugar") is not None else sugar

    protein_pct = protein * 4 / cal * 100 if cal > 0 else 0
    calorie_band = 100 if 120 <= cal <= 350 else (60 if cal < 120 else _inverse(cal, 350, 600))
    muscle = (
        _scale(protein, 3, 20) * .35
        + _scale(protein_pct, 8, 30) * .25
        + calorie_band * .10
        + (100 if carbs >= 10 else _scale(carbs, 0, 10)) * .05
        + (_inverse(added, 3, 15) * .5 + _inverse(sat, 2, 8) * .3 + _inverse(trans, 0, 1) * .2) * .20
        + _scale(fiber, 0, 5) * .05
    )
    weight = (
        _inverse(cal, 80, 300) * .28
        + _scale(fiber, 0, 6) * .15
        + _scale(protein, 0, 12) * .15
        + _inverse(added, 0, 12) * .15
        + _inverse(sugar, 3, 20) * .07
        + _inverse(fat, 3, 15) * .08
        + _inverse(sat, 1, 6) * .07
        + _inverse(trans, 0, .5) * .05
    )
    positive = _scale(fiber, 0, 5) * .55 + _scale(protein, 0, 12) * .45
    negatives = (
        _inverse(added, 0, 12) * .32
        + _inverse(sat, 1, 6) * .22
        + _inverse(sodium, 120, 600) * .22
        + _inverse(trans, 0, .5) * .14
        + _inverse(cal, 120, 400) * .10
    )
    overall = positive * .30 + negatives * .70
    return {
        "muscle_gain": round(_clamp(muscle)),
        "weight_loss": round(_clamp(weight)),
        "overall": round(_clamp(overall)),
    }


# --------------------------------------------------------------------------- analysis
def analyze_nutrition(nutrients: dict[str, Any], ingredients: str = "") -> dict[str, Any]:
    raw = {key: _clean_value(nutrients.get(key)) for key, _, _ in NUTRIENTS}
    missing = [LABELS[k] for k in REQUIRED_FOR_SCORES if raw[k] is None]

    serving_assumed = not raw["serving_size"]
    serving = 100.0 if serving_assumed else raw["serving_size"]
    working = {**raw, "serving_size": serving}

    scores = _scores(raw)
    ml = predict_nutriscore(working)

    good: list[str] = []
    watch: list[str] = []
    if raw["protein"] is not None and raw["protein"] >= 10:
        good.append(f"Provides {raw['protein']:g} g protein per serving.")
    if raw["fiber"] is not None and raw["fiber"] >= 3:
        good.append(f"Provides {raw['fiber']:g} g dietary fibre per serving.")
    if raw["added_sugar"] is not None and raw["added_sugar"] <= 5:
        good.append(f"Added sugar is low at {raw['added_sugar']:g} g per serving.")
    if raw["added_sugar"] is not None and raw["added_sugar"] > 10:
        watch.append(f"Added sugar is {raw['added_sugar']:g} g per serving.")
    if raw["sodium"] is not None and raw["sodium"] >= 400:
        watch.append(f"Sodium is {raw['sodium']:g} mg per serving.")
    if raw["saturated_fat"] is not None and raw["saturated_fat"] >= 5:
        watch.append(f"Saturated fat is {raw['saturated_fat']:g} g per serving.")
    if raw["trans_fat"] is not None and raw["trans_fat"] > 0:
        watch.append(f"Trans fat is reported as {raw['trans_fat']:g} g per serving.")
    if raw["calories"] is not None and raw["calories"] >= 400:
        watch.append(f"Energy is {raw['calories']:g} kcal per serving; check the serving size.")

    return {
        "scores": scores,
        "scores_provisional": bool(missing),
        "missing": missing,
        "serving_size_assumed": serving_assumed,
        "serving_size_g": serving,
        "ml": ml,
        "good": good,
        "watch": watch,
        "ingredient_screen": screen_ingredients(ingredients).to_dict(),
        "nutrients": raw,
    }
