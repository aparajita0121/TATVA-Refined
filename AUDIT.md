# TATVA — Technical Audit and Change Report

## Scope of this pass

The uploaded project was small: 10 files, roughly 550 lines of Python. This pass audited all of it, fixed the defects that could be reproduced in the build environment, replaced the ingredient screen with a structured module, and added tests.

It did **not** implement the full master-prompt architecture. The LLM/Qwen layer, a multi-page navigation redesign, the OCR layout detection and orientation pipeline, and the other-ingredient observations are all out of scope for this pass. See "Not done" below.

## Environment limits

The build environment had no network access, no Streamlit, no pytest and no EasyOCR. Consequences:
- The Streamlit app was smoke-run against a stub `streamlit` module. It was not run in a browser or server.
- OCR was not run on any image.
- The Nutri-Score pickle was not available, so classifier behaviour was tested with mocks.
- The reference sources for ingredient classifications could not be checked online.

## Defects found in the original ZIP (reproduced)

| # | Defect | Evidence | Fix |
|---|---|---|---|
| 1 | Substring ingredient matching gave false positives. | `e2501` triggered the nitrite notice; `bharat` triggered the BHA notice. | Replaced with whole-word matching and strict E/INS code boundaries (`ingredient_engine/matcher.py`). |
| 2 | Missing nutrients were silently zero. | Label without protein yielded `protein = 0.0`, indistinguishable from a real zero. | Missing values are `None` end to end. They are blank in the form, listed in the report, and mark scores provisional. |
| 3 | Thousands separators misread. | `1,200 mg` parsed as `1.2`. | Thousands/decimal disambiguation in `_normalise_numbers`. |
| 4 | kJ figure taken as kcal. | `Energy 754 kJ / 180 kcal` returned 754. | kcal is preferred; kJ is used only when no kcal is printed, and converted. |
| 5 | Sodium in grams and salt not converted. | `Sodium 0.5 g` returned 0.5 mg. | Grams converted to mg; salt converted to sodium (÷ 2.5 as sodium mg = salt g × 400). Both noted. |
| 6 | `Monounsaturated fat` could be read as total fat. | Fat alias matched any "fat". | Unsaturated/mono/poly labels excluded. |
| 7 | `added_sugar = 0` treated as "not reported" and fell back to total sugar. | Used `or`, which treats 0 as missing. | Fallback now applies only when the value is absent. |
| 8 | Classifier download retried on every scan after a failure. | `lru_cache` does not cache exceptions. | Failures are cached for the process, with a logged warning. |
| 9 | Classifier downloaded from a remote URL with no integrity check, and unpickled. | `joblib.load` on an unverified file. | Optional `TATVA_MODEL_SHA256` pin, verified on both cache and download. Documented as strongly recommended. |
| 10 | Classifier ran on incomplete input. | Missing values became 0 before prediction. | Classifier refuses input with any required nutrient missing. |
| 11 | Unused constant and unused logic. | `EXPECTED_MODEL_BYTES` never used; `GRADE_POINTS` never used. | Removed. |
| 12 | Widget state leaked across OCR runs. | Form values were pushed into session keys, which can conflict with the widget's `value`. | Widget keys include an OCR version counter, so each OCR run starts clean. |
| 13 | `BPA-free` on a label would flag BPA. | Negation not handled. | Negation patterns for BPA, phthalates, aspartame, BHA, nitrite and nitrate. |
| 14 | Tests were a single file covering three functions. | Missing-value handling, ingredient matching and the classifier were untested. | Replaced with 42 tests across four modules (see results). |
| 15 | Ingredient notices were keyword prompts with no evidence structure. | Notices had no evidence level, source or uncertainty label. | Structured records with evidence tiers, basis, regulatory context, source, and an explicit "uncertain" state. |

## Fuzzy-match tuning (recorded for review)

An early fuzzy rule matched `sodium citrate` to `sodium nitrate` (character similarity 0.929). That is higher than a genuine OCR typo like `partia11y` (0.909), so similarity alone cannot separate them. The final rule requires the same token count and either identical text after folding OCR-confusable characters (`1→l`, `0→o`, `5→s`, `8→b`) or similarity ≥ 0.95. Every fuzzy match is labelled "uncertain".

## Files changed, added and removed

- **Changed:** `app.py`, `tatva_core.py`, `README.md`, `models/README.md`.
- **Added:** `ingredient_engine/` (`__init__.py`, `database.py`, `matcher.py`, `screening.py`), `tests/_path.py`, `tests/test_nutrition.py`, `tests/test_ingredients.py`, `tests/test_integration.py`, `tests/test_ocr.py`, `requirements-dev.txt`, `AUDIT.md`.
- **Removed:** `tests/test_core.py`, replaced by the four test modules above. Its three checks are covered by the new tests.
- **Unchanged:** `ocr_engine.py`, `requirements.txt`, `runtime.txt`, `.gitignore`, `.streamlit/config.toml`.

No trained assets were removed. The original ZIP did not contain the classifier, so none existed to preserve.

## Which parts are deterministic and which use AI

- **Deterministic:** OCR row reconstruction, nutrient parsing, unit conversion, goal scores, ingredient matching, evidence labelling, JSON report.
- **Machine learning (not AI in the LLM sense):** the Random Forest Nutri-Score classifier. Its output is a grade estimate from per-100 g values only.
- **LLM / generative AI:** none in this build. The Qwen/Ollama layer from the master prompt was not implemented.

## Test results

Command: `python3 -m unittest -q test_nutrition test_ingredients test_integration test_ocr` from `tests/`.

- **42 tests run: 41 passed, 1 skipped** (`test_ocr` skips because OpenCV/EasyOCR were not installable in the environment).
- The skipped test is the only OCR-related check. OCR on a real image is **not verified**.
- The pytest runner was not available, so pytest collection was not executed. The tests are plain `unittest` cases and are written to work with pytest.

Additional checks:
- Parser checked on 9 realistic label strings, including kJ/kcal rows, thousands separators, sodium in grams, salt, and a missing-protein case.
- Ingredient matcher checked on about 20 tricky strings: look-alike codes, substrings, negations, OCR typos, generic versus specific caramel colour, and unrelated acids.
- `app.py` executed with a stub `streamlit` module, once with complete values and once with missing protein and serving size. Both runs produced reports and exercised the rendering branches. **This is not a live Streamlit run.**

## Not done (explicitly out of scope for this pass)

- Qwen / Ollama / LLM explanation layer (`ai/` package). None is implemented, so nothing in the app depends on a model besides the classifier.
- OCR improvements: orientation correction, contrast/sharpness tuning, nutrition-table region detection, per-100 g versus per-serving column separation.
- Navigation redesign into seven pages (the app is still one page with tabs).
- "Other ingredient observations" (sweeteners, colours, preservatives outside the screening list).
- Verification of the ingredient references against primary sources (`source_verified = False` for all records).
- Verification of the Nutri-Score classifier's weights, feature ordering and accuracy against the real pickle.
- Live Streamlit Cloud deployment check, and a memory check for the EasyOCR/PyTorch footprint.
- The `core/`, `ocr/` and `ai/` package layout from the master prompt. The current flat layout plus `ingredient_engine/` is working and small enough to keep.
