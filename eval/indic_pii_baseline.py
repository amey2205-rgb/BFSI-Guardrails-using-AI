"""Optional Indic-PII baseline adapter.

The package API can differ between releases; this adapter deliberately verifies
available public interfaces and fails clearly instead of fabricating detections.
"""
from __future__ import annotations


def detect(text: str) -> list[dict]:
    try:
        import indic_pii
    except ImportError as exc:
        raise RuntimeError("Install and verify the indic-pii optional package before comparison.") from exc
    candidates = []
    for name in ("detect", "predict", "extract"):
        fn = getattr(indic_pii, name, None)
        if callable(fn):
            candidates.append(fn)
    if not candidates:
        raise RuntimeError(
            "Installed indic_pii package exposes no supported detect/predict/extract function. "
            "Check the package version and update this adapter against its documented API."
        )
    result = candidates[0](text)
    if result is None:
        return []
    if isinstance(result, list):
        return [item if isinstance(item, dict) else {"value": str(item)} for item in result]
    raise RuntimeError(f"Unsupported indic_pii output type: {type(result).__name__}")
