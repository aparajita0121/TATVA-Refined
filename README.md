# TATVA — Nutrition Label Intelligence

<p align="center">
  <strong>Understand what's inside your food. Make more informed choices.</strong>
</p>

<p align="center">
  <a href="https://tatva-assist.streamlit.app/">
    <img src="https://img.shields.io/badge/Live%20App-Try%20TATVA-brightgreen?style=for-the-badge&logo=streamlit" alt="Live App"/>
  </a>
  <img src="https://img.shields.io/badge/Python-3.12-blue?style=for-the-badge&logo=python" alt="Python"/>
  <img src="https://img.shields.io/badge/Framework-Streamlit-FF4B4B?style=for-the-badge&logo=streamlit" alt="Streamlit"/>
  <img src="https://img.shields.io/badge/OCR-EasyOCR-orange?style=for-the-badge" alt="EasyOCR"/>
  <img src="https://img.shields.io/badge/Status-Deployed-success?style=for-the-badge" alt="Deployed"/>
</p>

<p align="center">
  <a href="https://tatva-assist.streamlit.app/"><strong>Launch TATVA →</strong></a>
</p>

---

## About

**TATVA** is a nutrition-label intelligence application designed to make packaged-food analysis more understandable, transparent, and accessible.

Food labels contain valuable information, but interpreting nutrient quantities, understanding unfamiliar additives, and identifying ingredients with potential health concerns can be difficult.

TATVA simplifies this process. Upload a photograph of a packaged food's nutrition label, extract its nutritional information using Optical Character Recognition (OCR), review the extracted values, and receive a structured analysis.

Beyond conventional nutrition scoring, TATVA includes an evidence-aware ingredient screening system that highlights selected ingredients associated with cancer-related hazards and reproductive or endocrine health concerns.

The goal is simple: help people look beyond the front of a food package and understand what is actually listed on its label.

## Features

### 1. Nutrition Label Scanning

- Upload nutrition-label images in JPG, JPEG, PNG, or WEBP formats.
- Extract printed text using EasyOCR.
- Reconstruct detected text into rows for easier interpretation.
- Review and correct extracted nutrient values before analysis.

### 2. Intelligent Nutrient Extraction

TATVA processes common nutritional values, including:

- Energy
- Protein
- Total carbohydrates
- Total sugars
- Added sugars
- Total fat
- Saturated fat
- Trans fat
- Dietary fibre
- Sodium

The parser also handles common unit conversions, including:
- kJ to kcal
- Grams of sodium to milligrams
- Salt to estimated sodium content
- Thousands separators in numerical values

Missing values are kept distinct from actual zero values to avoid silently treating unavailable information as zero.

### 3. Personalized Nutrition Analysis

TATVA generates transparent heuristic scores across three dimensions:

| Score | Purpose |
|---|---|
| Muscle Gain | Evaluates nutritional characteristics relevant to protein-focused food choices. |
| Weight Management | Evaluates nutritional characteristics relevant to calorie and sugar awareness. |
| Overall Balance | Provides a combined overview of selected nutritional parameters. |

Scores are presented on a 0–100 scale. When important nutrient information is missing, the analysis is marked provisional.

### 4. Ingredient Health Screening

One of TATVA's key features is its structured ingredient screening engine.

It checks selected ingredients against a curated database and separates findings into two screening categories:

**Cancer-related screening**
- Highlights selected ingredients with cancer-related hazard classifications or regulatory concerns.
- Includes evidence categories such as IARC classifications where represented in the database.
- Distinguishes human evidence, animal evidence, and regulatory findings.

**Reproductive and endocrine health screening**
- Highlights selected ingredients associated with reproductive or endocrine health concerns.
- Communicates the available evidence basis and relevant context.

Each matched ingredient can include:
- Ingredient name
- Category
- Evidence level
- Evidence basis
- Hazard classification
- Regulatory context
- Source organisation
- Reference information

The matching engine uses ingredient names, aliases, and additive codes, with safeguards against common substring false positives.

**Important:** These notices are evidence-aware screening alerts, not diagnoses or proof that consuming a particular product causes cancer, infertility, or hormonal disorders. Hazard classification does not by itself establish the risk associated with a particular exposure.

### 5. Nutri-Score Classification

TATVA includes an optional Random Forest-based Nutri-Score A–E classifier.

- Requires complete nutritional inputs before prediction.
- Reports the feature order used for prediction.
- Uses an external model download and local cache.
- Can operate independently of the core nutrition analysis when the classifier is unavailable.

The classifier is an experimental component and should not be treated as a validated regulatory Nutri-Score implementation.

### 6. Structured Analysis Report

- Review extracted nutritional information.
- View goal-based scores.
- Inspect ingredient screening notices.
- Understand missing or uncertain information.
- Export the analysis as a JSON report.

---

## How It Works

```text
       FOOD LABEL IMAGE
              |
              v
       IMAGE PREPROCESSING
              |
              v
          EasyOCR
              |
              v
       TEXT EXTRACTION
              |
              v
      NUTRIENT PARSING
              |
              v
       USER VERIFICATION
              |
        +-----+------+
        |            |
        v            v
  NUTRITION       INGREDIENT
   ANALYSIS        SCREENING
        |            |
        v            v
  GOAL SCORES    EVIDENCE-BASED
  & OPTIONAL     HEALTH NOTICES
  CLASSIFIER         |
        |            |
        +-----+------+
              |
              v
       STRUCTURED REPORT
              |
              v
          JSON EXPORT
```

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| Frontend | Streamlit |
| OCR | EasyOCR |
| Image Processing | OpenCV, Pillow |
| Data Processing | NumPy, Pandas |
| Machine Learning | Scikit-learn |
| Model Serialization | Joblib |
| Ingredient Screening | Custom Python matching and evidence database |
| Deployment | Streamlit Community Cloud |

## Project Structure

```text
TATVA/
│
├── app.py
│   └── Streamlit application and user interface
│
├── tatva_core.py
│   └── Nutrient parsing, scoring and classifier integration
│
├── ocr_engine.py
│   └── Image processing and OCR extraction
│
├── ingredient_engine/
│   ├── database.py
│   ├── matcher.py
│   └── screening.py
│
├── models/
│   └── README.md
│
├── tests/
│   ├── test_nutrition.py
│   ├── test_ingredients.py
│   ├── test_integration.py
│   └── test_ocr.py
│
├── requirements.txt
├── requirements-dev.txt
├── runtime.txt
├── AUDIT.md
└── README.md
```

## Run Locally

### Prerequisites

- Python 3.12
- Git
- VS Code or another Python IDE

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/TATVA-Refined.git
cd TATVA-Refined
```

### 2. Create a virtual environment

**Windows PowerShell:**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

### 4. Launch the application

```bash
python -m streamlit run app.py
```

Open the local URL displayed in your terminal, usually:

```text
http://localhost:8501
```

The first OCR scan may take longer because EasyOCR downloads its language model.

## Run Tests

Run the test suite using:

```bash
python -m pytest -q
```

Alternatively, use Python's built-in unittest framework:

```bash
cd tests
python -m unittest -v test_nutrition test_ingredients test_integration test_ocr
```

## Deployment

TATVA is deployed using **Streamlit Community Cloud**.

Live application:

**https://tatva-assist.streamlit.app/**

To deploy your own instance:

1. Push the project to a GitHub repository.
2. Sign in to [Streamlit Community Cloud](https://share.streamlit.io/).
3. Select the repository and `main` branch.
4. Set the main file path to `app.py`.
5. Select Python 3.12 in Advanced Settings.
6. Deploy the application.

## Limitations and Transparency

TATVA is an evolving project. Its current implementation has important limitations:

- Nutrition scores use heuristic rules and are not clinically validated.
- OCR accuracy depends on image quality, label layout, lighting, and text clarity.
- OCR output should be reviewed before relying on the analysis.
- Ingredient database references have not yet been independently verified against all primary sources.
- Ingredient screening covers selected entries, not every food additive or chemical.
- The optional Nutri-Score classifier is not verified in this build; its model file is not packaged with the project.
- The Qwen LoRA model from the upstream repository is not integrated into this build.
- The application does not determine actual ingredient exposure or individual health risk.

Contributions that improve scientific accuracy, reference verification, OCR reliability, and testing are welcome.

## Disclaimer

TATVA is an educational food-label analysis tool. It is not a medical device and does not provide medical advice, diagnosis, or treatment recommendations.

Ingredient hazard classifications and research associations should not be interpreted as proof that consuming a product will cause a particular disease. Actual risk depends on factors such as exposure, quantity, frequency, individual circumstances, and the available scientific evidence.

Always consult qualified healthcare professionals for medical or dietary advice.

## Contributing

Contributions are welcome!

If you find a bug or have an idea for improvement:

1. Fork the repository.
2. Create a feature branch.
3. Make your changes.
4. Add or update relevant tests.
5. Submit a pull request with a clear explanation.

## License

Choose and add an appropriate open-source license before distributing or reusing this project. Until a license is added, standard copyright restrictions apply.

---

<p align="center">
  <strong>TATVA</strong><br/>
  <em>Look beyond the label.</em>
</p>

<p align="center">
  <a href="https://tatva-assist.streamlit.app/">Try the Live Application</a>
</p>
