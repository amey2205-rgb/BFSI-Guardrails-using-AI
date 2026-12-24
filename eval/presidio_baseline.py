"""Optional Microsoft Presidio baseline wrapper."""
from __future__ import annotations


def detect(text: str) -> list[dict]:
    try:
        from presidio_analyzer import AnalyzerEngine
    except ImportError as exc:
        raise RuntimeError("Install optional evaluation dependencies: pip install -r requirements-eval.txt") from exc
    analyzer = AnalyzerEngine()
    results = analyzer.analyze(text=text, language="en")
    return [{"type": item.entity_type, "start": item.start, "end": item.end,
             "score": float(item.score)} for item in results]
