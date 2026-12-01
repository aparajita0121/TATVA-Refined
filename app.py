from __future__ import annotations

import json

import pandas as pd
import streamlit as st
from PIL import Image

from ingredient_engine import EVIDENCE_LABELS
from ocr_engine import read_label_text
from tatva_core import (
    DEFAULTS, NUTRIENTS, analyze_nutrition, extract_nutrients_with_notes, verdict_for_score,
)

st.set_page_config(
    page_title="TATVA | Nutrition Intelligence",
    page_icon="🥗",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Manrope:wght@500;600;700;800&display=swap');
:root { --ink:#25352d; --muted:#718078; --green:#247a56; --mint:#e8f4ec; --cream:#fbfaf5; --line:#e5e9df; --amber:#8a5a00; }
.stApp { background:var(--cream); color:var(--ink); font-family:'DM Sans',sans-serif; }
.block-container { max-width:1180px; padding-top:2rem; padding-bottom:3rem; }
h1,h2,h3 { font-family:'Manrope',sans-serif; color:var(--ink); }
.hero { padding:2rem 2.2rem; border:1px solid var(--line); border-radius:26px;
        background:linear-gradient(120deg,#f0f7ee,#fff8ed); margin-bottom:1.2rem; }
.eyebrow { text-transform:uppercase; letter-spacing:2px; color:var(--green); font-size:12px; font-weight:800; }
.hero h1 { font-size:clamp(2.4rem,5vw,4rem); margin:.25rem 0; letter-spacing:-2px; }
.hero p { color:#5c6c62; max-width:720px; font-size:1.05rem; }
.panel { background:white; border:1px solid var(--line); border-radius:20px; padding:1.1rem 1.25rem; }
.score { font-family:'Manrope',sans-serif; font-size:2.5rem; font-weight:800; color:var(--green); }
.small { color:var(--muted); font-size:.88rem; }
.finding { background:white; border:1px solid var(--line); border-left:4px solid var(--green); border-radius:14px; padding:.9rem 1.1rem; margin-bottom:.8rem; }
.finding.uncertain { border-left-color:#c79a2b; }
.tag { display:inline-block; font-size:11px; font-weight:700; letter-spacing:.4px; padding:2px 8px; border-radius:999px; background:var(--mint); color:var(--green); margin-right:6px; }
.tag.warn { background:#fff3d6; color:var(--amber); }
div[data-testid="stMetric"] { background:white; border:1px solid var(--line); padding:1rem; border-radius:16px; }
.stButton button, .stFormSubmitButton button { border-radius:12px; font-weight:700; }
hr { border-color:var(--line); }
</style>
""", unsafe_allow_html=True)

# Session state. ocr_version is part of every widget key, so a new OCR run
# produces fresh widgets with the parsed values and no stale edits leak in.
st.session_state.setdefault("ocr_text", "")
st.session_state.setdefault("ocr_notes", [])
st.session_state.setdefault("ocr_version", 0)
st.session_state.setdefault("nutrients", dict(DEFAULTS))
st.session_state.setdefault("report", None)
st.session_state.setdefault("ingredients", "")

st.markdown("""
<div class="hero">
  <div class="eyebrow">Food label intelligence · TATVA</div>
  <h1>Eat with <span style="color:#247a56">clarity.</span></h1>
  <p>Scan a packaged-food nutrition label, review the extracted values, and understand how the product aligns with your nutrition goals.</p>
  <div>🥬 OCR extraction &nbsp; · &nbsp; 🤖 Trained Nutri-Score model &nbsp; · &nbsp; 📊 Goal-based insights &nbsp; · &nbsp; 🔬 Ingredient evidence notices</div>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.title("About TATVA")
    st.write("TATVA combines OCR, a trained Nutri-Score classifier, transparent nutrition rules and a structured ingredient evidence database.")
    st.caption("Educational information only — not medical advice.")
    st.divider()
    st.markdown("**Model note**")
    st.caption("The Nutri-Score classifier was evaluated at approximately 74.6% accuracy on the repository's held-out evaluation set. A prediction is not a guarantee.")

scan_tab, results_tab, guide_tab = st.tabs(["📷 Scan a label", "📊 Your report", "🌱 Label guide"])

with scan_tab:
    left, right = st.columns([1, 1.05], gap="large")
    with left:
        st.subheader("1. Upload a nutrition label")
        uploaded = st.file_uploader("Choose a clear image", type=["png", "jpg", "jpeg", "webp"])
        if uploaded:
            try:
                image = Image.open(uploaded).convert("RGB")
                st.image(image, caption="Uploaded label", use_container_width=True)
            except Exception as exc:
                image = None
                st.error(f"Could not open this image: {exc}")
            if image is not None and st.button("Read label with OCR", type="primary", use_container_width=True):
                try:
                    with st.spinner("Reading the label. The first scan can take longer while EasyOCR loads..."):
                        text = read_label_text(image)
                    parsed, notes = extract_nutrients_with_notes(text)
                    st.session_state.ocr_text = text
                    st.session_state.nutrients = {**DEFAULTS, **parsed}
                    st.session_state.ocr_notes = notes
                    st.session_state.ocr_version += 1
                    st.session_state.report = None
                    if text.strip():
                        st.success("OCR complete. Review the extracted values before scoring.")
                    else:
                        st.warning("No readable text was found. Try a sharper, well-lit image or enter values manually.")
                except Exception as exc:
                    st.error(f"OCR failed on this image: {exc}. Enter the values manually.")

    with right:
        st.subheader("2. Review nutrition values")
        st.caption("Blank fields were not found on the label. Enter them from the package. OCR can misread digits, so verify every field.")
        with st.form("nutrition_form"):
            c1, c2 = st.columns(2)
            edited: dict[str, float | None] = {}
            version = st.session_state.ocr_version
            for i, (key, label, unit) in enumerate(NUTRIENTS):
                col = c1 if i % 2 == 0 else c2
                with col:
                    edited[key] = st.number_input(
                        f"{label} ({unit})",
                        min_value=0.0, max_value=10000.0,
                        value=st.session_state.nutrients.get(key),
                        step=0.5, key=f"nut_{key}_{version}",
                    )
            ingredients = st.text_area(
                "Ingredients list (optional)",
                value=st.session_state.ingredients,
                height=110,
                placeholder="Paste the ingredients list from the package...",
            )
            submitted = st.form_submit_button("Analyse nutrition", type="primary", use_container_width=True)
        if submitted:
            st.session_state.nutrients = edited
            st.session_state.ingredients = ingredients
            with st.spinner("Calculating goal scores and checking the classifier..."):
                st.session_state.report = analyze_nutrition(edited, ingredients)
            st.success("Your report is ready. Open the Your report tab.")

        if st.session_state.ocr_notes:
            with st.expander("Parser notes: please check these", expanded=True):
                for note in st.session_state.ocr_notes:
                    st.caption(f"• {note}")

    with st.expander("View raw OCR text"):
        st.text(st.session_state.ocr_text or "No OCR text yet.")

with results_tab:
    st.subheader("Your nutrition report")
    report = st.session_state.report
    if not report:
        st.info("Upload a label, read it with OCR, verify the values, and select Analyse nutrition.")
    else:
        if report["missing"]:
            st.warning(
                "Not found or left blank: " + ", ".join(report["missing"]) + ". "
                "Scores are marked provisional because these inputs are missing. "
                "Enter the values from the package for a reliable result."
            )
        if report["serving_size_assumed"]:
            st.info("No serving size was entered, so per-serving values were treated as per 100 g. Enter the serving size for accurate per-100 g figures.")

        scores = report["scores"]
        cols = st.columns(3)
        for col, key, title in zip(cols, ["muscle_gain", "weight_loss", "overall"],
                                   ["Muscle gain", "Weight management", "Overall balance"]):
            score = scores[key]
            label, _ = verdict_for_score(score)
            badge = " <span class='tag warn'>PROVISIONAL</span>" if report["scores_provisional"] else ""
            with col:
                st.markdown(
                    f'<div class="panel"><div class="small">{title}</div>'
                    f'<div class="score">{score}<span style="font-size:1rem">/100</span></div>'
                    f'<b>{label}</b>{badge}</div>',
                    unsafe_allow_html=True,
                )
        st.caption("Goal scores are transparent heuristic estimates, not clinically validated measures.")

        st.markdown("### Trained Nutri-Score classifier")
        ml = report["ml"]
        if ml.get("available"):
            a, b = st.columns([1, 2])
            with a:
                conf = ml.get("confidence")
                conf_text = f"{conf:.1f}%" if conf is not None else "N/A"
                st.markdown(
                    f'<div class="panel"><div class="small">PREDICTED GRADE</div>'
                    f'<div class="score">{ml["grade"]}</div>'
                    f'<div class="small">Model confidence: {conf_text}</div></div>',
                    unsafe_allow_html=True,
                )
            with b:
                st.write("Grade probabilities")
                probs = ml.get("probabilities", {})
                if probs:
                    st.bar_chart(pd.DataFrame({"Probability (%)": probs}).sort_index())
            st.caption("The repository reports about 74.6% accuracy on its evaluation split. Performance may differ on labels outside that dataset.")
        else:
            st.warning("The Nutri-Score classifier was not run. Goal scores are still available.")
            st.caption(ml.get("reason", "Classifier unavailable."))

        st.markdown("### Nutrients per serving")
        display = []
        for key, label, unit in NUTRIENTS:
            value = report["nutrients"].get(key)
            display.append({"Nutrient": label,
                            "Amount": "Not on label" if value is None else f"{value:g} {unit}"})
        st.dataframe(pd.DataFrame(display), hide_index=True, use_container_width=True)

        x, y = st.columns(2)
        with x:
            st.markdown("#### What looks positive")
            for item in report["good"] or ["No clear positive signal from the entered values."]:
                st.markdown(f"- {item}")
        with y:
            st.markdown("#### What to watch")
            for item in report["watch"] or ["No major flags from the entered values."]:
                st.markdown(f"- {item}")

        st.markdown("### Ingredient evidence")
        screen = report["ingredient_screen"]
        if not screen["input_present"]:
            st.info("Paste the ingredients list on the Scan tab to run ingredient screening.")
        elif not screen["cancer"] and not screen["reproductive"]:
            st.success("No ingredients from TATVA's screening list were matched. This does not establish that a product is risk-free.")

        for section_key, heading, explainer in [
            ("cancer", "Cancer-related ingredient notices",
             "Evidence levels describe hazard classifications. They do not measure the risk from a typical serving."),
            ("reproductive", "Reproductive and endocrine notices",
             "These are evidence-limited concerns. Observational associations are not proof of cause."),
        ]:
            items = screen[section_key]
            if not items:
                continue
            st.markdown(f"**{heading}**")
            st.caption(explainer)
            for item in items:
                uncertain = item["confidence"] == "uncertain"
                match_note = ("Possible match — please verify the ingredient" if uncertain
                              else f"Matched: “{item['matched_text']}”")
                tag_class = "tag warn" if uncertain else "tag"
                verified = "Source not yet verified" if not item["source_verified"] else "Source checked"
                st.markdown(
                    f'<div class="finding {"uncertain" if uncertain else ""}">'
                    f'<div><span class="{tag_class}">{match_note}</span>'
                    f'<span class="tag">{EVIDENCE_LABELS[item["evidence_level"]]}</span></div>'
                    f'<b style="font-size:1.05rem">{item["name"]}</b>'
                    f'<div class="small">{item["category"]}</div>'
                    f'<p style="margin:.5rem 0">{item["concern"]}</p>'
                    f'<div class="small"><b>Evidence basis:</b> {item["evidence_basis"]}<br>'
                    f'<b>Regulatory context:</b> {item["regulatory_status"]}<br>'
                    f'<b>Source:</b> {item["source_org"]} — {item["reference_hint"]} '
                    f'<span class="tag warn">{verified}</span></div></div>',
                    unsafe_allow_html=True,
                )

        st.download_button(
            "Download report (JSON)",
            data=json.dumps(report, indent=2, ensure_ascii=False),
            file_name="tatva_nutrition_report.json",
            mime="application/json",
        )
        st.caption("TATVA scores and notices are educational estimates based on the entered values. They are not a medical diagnosis or a validated individual health assessment.")

with guide_tab:
    st.subheader("How to get a reliable scan")
    st.markdown("""
    1. Photograph the nutrition table straight-on, in good light.
    2. Keep the full table inside the frame and avoid glare.
    3. Check whether the label reports values per 100 g or per serving.
    4. Check the parser notes and every field against the package before analysis.
    5. Compare the serving size with the amount you actually eat.
    """)
    st.info("OCR can confuse similar characters (for example, 0 and 8). Blank fields mean the value was not found, not that it is zero.")
    st.markdown("**Understanding the classifier:** the Random Forest predicts a Nutri-Score grade (A–E). The goal scores are separate transparent calculations, not predictions from that classifier.")

st.divider()
st.markdown("<div style='text-align:center;color:#718078'>TATVA · Understand labels. Make informed choices.</div>", unsafe_allow_html=True)
