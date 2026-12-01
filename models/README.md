# Model cache

The Nutri-Score classifier (`food_classifier.pkl`) is downloaded on first prediction into `models/cache/`. The file is git-ignored and is not included in this ZIP.

- Source: `TATVA_MODEL_URL` (defaults to the upstream TATVAAI repository).
- Integrity: set `TATVA_MODEL_SHA256` to the file's SHA-256. Downloads and cached copies that do not match are rejected. Leaving it unset means the file is trusted as-is, and since the file is a pickle, that is a real risk.
- Failures are cached for the life of the process, so a missing or broken model does not trigger a new download on every scan. Restart the app to retry.

The upstream Qwen LoRA adapter is intentionally not packaged: its config targets Qwen2.5-1.5B-Instruct, and its weights file is a Git LFS pointer rather than real weights.
