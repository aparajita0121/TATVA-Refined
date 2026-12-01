# TATVA — Nutrition Label Intelligence

TATVA is a Streamlit app for packaged-food labels. You upload a nutrition-label photo, OCR extracts the values, you correct anything wrong, and TATVA produces a transparent report: goal scores, an optional Nutri-Score classifier prediction, and structured ingredient notices with their evidence level and source.

TATVA is educational. It is not medical advice, and it does not establish that a product causes or prevents disease.

## What it does

- **OCR extraction** (EasyOCR) with row reconstruction, from JPG, PNG or WEBP images.
- **Nutrient parsing** that is unit-aware. It converts kJ to kcal when only kJ is printed, grams of sodium to milligrams, and salt to sodium. It reads `1,200 mg` as 1200, not 1.2. Each parse also returns notes for anything that needs checking.
- **Missing is not zero.** A value the parser cannot find is blank in the form and listed in the report as "not on label". Goal scores are then marked **provisional**. Explicit zeros stay zero.
- **Transparent goal scores** (0–100): muscle gain, weight management and overall balance. These are heuristic rules, not validated clinical measures.
- **Nutri-Score A–E classifier** (Random Forest, optional). It refuses to run on incomplete input, and it reports the feature order it uses.
- **Ingredient evidence notices** from a structured database (`ingredient_engine/database.py`), covering cancer-related and reproductive/endocrine concerns. Each notice shows its evidence level, evidence basis, regulatory context and source organisation.
- **JSON report download.**

## What it deliberately does not do

- It does not state that any ingredient causes cancer or infertility. Evidence levels describe hazard classifications, and the report says so.
- It does not treat every unfamiliar ingredient as harmful.
- It does not use an LLM. There is no Qwen, Ollama or generated text in this build. The report is produced by deterministic code.

## Architecture

```text
TATVA/
├── app.py                     Streamlit UI (scan, review, report, guide)
├── tatva_core.py              Nutrient parser, goal scores, classifier wrapper, analysis
├── ocr_engine.py              EasyOCR wrapper and row reconstruction
├── ingredient_engine/
│   ├── database.py            Structured ingredient records, evidence vocabulary, negation rules
│   ├── matcher.py             E/INS codes, whole-word aliases, uncertain/fuzzy matching
│   └── screening.py           Splits matches into cancer and reproductive screens
├── tests/
│   ├── _path.py               Puts the project root on sys.path for both pytest and unittest
│   ├── test_nutrition.py      Parser, missing values, scores, classifier guards
│   ├── test_ingredients.py    Synonyms, codes, false-positive controls, evidence fields
│   ├── test_integration.py    OCR-text → parse → analysis → JSON, with classifier mocked
│   └── test_ocr.py            Skips when OpenCV/EasyOCR are not installed
├── models/cache/              Downloaded classifier is stored here (git-ignored)
├── .streamlit/config.toml
├── requirements.txt           Runtime dependencies
├── requirements-dev.txt       Adds pytest
└── runtime.txt
```

## Installation and running locally (Windows PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
streamlit run app.py
```

On the first OCR scan EasyOCR downloads its English model. On the first Nutri-Score prediction TATVA downloads the classifier into `models/cache/`. Both need internet access once.

## Running the tests

```powershell
# pytest (recommended)
python -m pytest -q

# standard library only (no pytest needed for the logic tests)
cd tests
python -m unittest -v test_nutrition test_ingredients test_integration test_ocr
```

`test_ocr.py` skips automatically when OpenCV or EasyOCR is missing. Nothing in the test suite downloads the classifier: those tests mock it.

## Environment variables

| Variable | Purpose |
|---|---|
| `TATVA_MODEL_URL` | Override the classifier download URL. |
| `TATVA_MODEL_SHA256` | **Recommended.** SHA-256 of the classifier file. When set, a download or cached file that does not match is rejected. The classifier is a pickle, and unpickling an unverified file can run arbitrary code. |

## Deploying on Streamlit Community Cloud

1. Push this folder to a GitHub repository, with `app.py` at the root.
2. Go to https://share.streamlit.io/, choose **Create app**, and select the repository, branch and `app.py`.
3. Open **Advanced settings** and choose Python 3.12. Streamlit Cloud does not reliably read `runtime.txt`, so set the version there.
4. Optionally add `TATVA_MODEL_URL` and `TATVA_MODEL_SHA256` under **Secrets** or the environment settings.
5. Deploy. The first run is slow, while EasyOCR and the classifier are fetched.

**Resource note:** `easyocr` depends on PyTorch, which is large. Free Streamlit Cloud resources may not be enough to load it. If the app runs out of memory, that dependency is the likely cause, and it needs a lighter OCR setup.

## Model configuration

The Nutri-Score classifier is `food_classifier.pkl`, from the upstream TATVAAI repository. It is not included in this ZIP. The repository reports about 74.57% accuracy on a held-out set of 468 examples. This is a useful baseline, not a guarantee for every product or market.

The upstream LoRA adapter (`Qwen/Qwen2.5-1.5B-Instruct` base) is **not** used. It is a different model from the Qwen2.5-3B used in the separate local training workflow, and its weights file is a Git LFS pointer in the source repository.

## Known limitations

- **Unverified references.** Every ingredient record has `source_verified = False`. The classifications were written without live access to the primary sources. Check each one against the reference named in `reference_hint` before relying on it, then set the flag and date it.
- **Classifier not verified in this build.** The pickle was not available in the build environment, so its loading, feature order and predictions were tested with mocks only. Pin it with `TATVA_MODEL_SHA256`.
- **OCR** is not tested against real label photos in this build. Parsing is tested on text samples only.
- **Streamlit UI** was smoke-run with a stub `streamlit` module, not in a live server.
- **Scores are heuristics**, and missing inputs make them provisional rather than correct.
- Layouts with values per 100 g and per serving side by side are flagged for review, not separated automatically.
- Other-ingredient observations (sweeteners, colours, preservatives beyond the screening list) are not implemented.

## Disclaimer

TATVA is educational food-label analysis. It is not medical advice, a diagnosis, or a substitute for a clinician or dietitian.
