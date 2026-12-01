from __future__ import annotations

import numpy as np
from PIL import Image, ImageOps
import cv2
import streamlit as st

@st.cache_resource(show_spinner=False)
def _reader():
    import easyocr
    # CPU mode is the portable choice for Streamlit Cloud and laptops without CUDA.
    return easyocr.Reader(["en"], gpu=False)


def read_label_text(image: Image.Image) -> str:
    image = ImageOps.exif_transpose(image).convert("RGB")
    array = np.asarray(image)
    bgr = cv2.cvtColor(array, cv2.COLOR_RGB2BGR)
    h, w = bgr.shape[:2]
    longest = max(h, w)
    if longest > 1800:
        scale = 1800 / longest
        bgr = cv2.resize(bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    gray = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
    results = _reader().readtext(gray, detail=1)
    items = []
    for box, text, confidence in results:
        if confidence < 0.2 or not text.strip():
            continue
        ys = [point[1] for point in box]
        xs = [point[0] for point in box]
        items.append({"x": min(xs), "y": (min(ys) + max(ys)) / 2, "h": max(ys) - min(ys), "text": text.strip()})
    items.sort(key=lambda item: item["y"])
    if not items:
        return ""
    median_height = sorted(item["h"] for item in items)[len(items) // 2]
    tolerance = max(8, median_height * 0.6)
    rows, current = [], [items[0]]
    for item in items[1:]:
        mean_y = sum(entry["y"] for entry in current) / len(current)
        if abs(item["y"] - mean_y) <= tolerance:
            current.append(item)
        else:
            rows.append(current)
            current = [item]
    rows.append(current)
    return "\n".join("  ".join(entry["text"] for entry in sorted(row, key=lambda item: item["x"])) for row in rows)
