from guard.detectors import engine as rules
from guard.models import Finding

_CONFIDENCE = {"high": 0.95, "medium": 0.6, "low": 0.3}


def _normalise_with_map(text: str) -> tuple[str, list[int]]:
    chars: list[str] = []
    origin: list[int] = []
    for i, ch in enumerate(text):
        for out in rules.normalise(ch):
            chars.append(out)
            origin.append(i)
    return "".join(chars), origin


def detect(text: str) -> list[Finding]:
    """Adapter over engine.find_sensitive; offsets map back to the original text."""
    norm, origin = _normalise_with_map(text)
    return [
        {
            "type": f["type"],
            "start": origin[f["start"]],
            "end": origin[f["end"] - 1] + 1,
            "checksum_ok": f["checksum_ok"],
            "cue": f["cue"],
            "confidence": _CONFIDENCE[f["confidence"]],
        }
        for f in rules.find_sensitive(norm)
    ]
