from collections.abc import Callable

from guard.models import Finding


def mask_text(text: str, findings: list[Finding], namer: Callable[[Finding], str] | None = None) -> str:
    counts: dict[str, int] = {}
    parts: list[str] = []
    pos = 0
    for f in sorted(findings, key=lambda f: (f["start"], -f["end"])):
        if f["start"] < pos or f["end"] <= f["start"] or f["end"] > len(text):
            continue
        counts[f["type"]] = counts.get(f["type"], 0) + 1
        parts.append(text[pos:f["start"]])
        parts.append(namer(f) if namer else f"<{f['type'].upper()}_{counts[f['type']]}>")
        pos = f["end"]
    parts.append(text[pos:])
    return "".join(parts)
