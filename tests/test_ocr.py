import unittest

import _path  # noqa: F401


class OcrDependencyTests(unittest.TestCase):
    """OCR needs OpenCV/EasyOCR, which are not available in every environment, so these skip cleanly."""

    def test_module_imports_when_dependencies_present(self):
        try:
            import ocr_engine  # noqa: F401
        except ImportError as exc:  # pragma: no cover - environment dependent
            self.skipTest(f"OCR dependencies not installed: {exc}")
        self.assertTrue(callable(ocr_engine.read_label_text))


if __name__ == "__main__":
    unittest.main()
