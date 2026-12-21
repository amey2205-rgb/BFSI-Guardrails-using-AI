"""
rules.py - deterministic identifier rules for the BFSI guardrail (Day-1, Member 1).

Pipeline per the PDF: normalise -> regex candidate -> checksum -> context cue.
Everything here is pure Python (standard library only) and fully deterministic.

Public API
    luhn_valid(digits)            -> bool   (payment cards)
    verhoeff_valid(digits)        -> bool   (Aadhaar checksum)
    verhoeff_check_digit(digits)  -> str    (used by tests to build valid numbers)
    pan_valid(pan)                -> bool   (structure check)
    aadhaar_valid(number)         -> bool   (12 digits, first digit 2-9, Verhoeff)
    find_sensitive(text)          -> list[dict]
    check_input(text)             -> {action, masked, text, findings, rule_version, reason}

Use SYNTHETIC data only. Never put real Aadhaar / PAN / card numbers in tests or logs.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from pathlib import Path

# ---------------------------------------------------------------- normalisation
_ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff"), None)


def normalise(text: str) -> str:
    """NFKC (full-width digits -> ASCII), drop zero-width chars, map Devanagari digits.
    Length-preserving for the common cases, so finding offsets stay meaningful."""
    text = unicodedata.normalize("NFKC", text).translate(_ZERO_WIDTH)
    out = []
    for ch in text:
        if "\u0966" <= ch <= "\u096f":          # Devanagari digits ०-९
            out.append(str(ord(ch) - 0x0966))
        else:
            out.append(ch)
    return "".join(out)


# ---------------------------------------------------------------------- Luhn
def luhn_valid(digits: str) -> bool:
    """Luhn mod-10 check. Accepts only 13-19 digits (card length range)."""
    if not digits.isdigit() or not 13 <= len(digits) <= 19:
        return False
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


# ------------------------------------------------------------------ Verhoeff
_D = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 2, 3, 4, 0, 6, 7, 8, 9, 5],
    [2, 3, 4, 0, 1, 7, 8, 9, 5, 6], [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
    [4, 0, 1, 2, 3, 9, 5, 6, 7, 8], [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
    [6, 5, 9, 8, 7, 1, 0, 4, 3, 2], [7, 6, 5, 9, 8, 2, 1, 0, 4, 3],
    [8, 7, 6, 5, 9, 3, 2, 1, 0, 4], [9, 8, 7, 6, 5, 4, 3, 2, 1, 0],
]
_P = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 5, 7, 6, 2, 8, 3, 0, 9, 4],
    [5, 8, 0, 3, 7, 9, 6, 1, 4, 2], [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
    [9, 4, 5, 3, 1, 2, 6, 8, 7, 0], [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
    [2, 7, 9, 3, 8, 0, 6, 4, 1, 5], [7, 0, 4, 6, 9, 1, 3, 2, 5, 8],
]
_INV = [0, 4, 3, 2, 1, 5, 6, 7, 8, 9]


def verhoeff_valid(digits: str) -> bool:
    if not digits.isdigit():
        return False
    c = 0
    for i, ch in enumerate(reversed(digits)):
        c = _D[c][_P[i % 8][int(ch)]]
    return c == 0


def verhoeff_check_digit(digits: str) -> str:
    """Check digit to append to `digits` so the result passes verhoeff_valid."""
    c = 0
    for i, ch in enumerate(reversed(digits)):
        c = _D[c][_P[(i + 1) % 8][int(ch)]]
    return str(_INV[c])


# ----------------------------------------------------------------- Aadhaar/PAN
def aadhaar_valid(number: str) -> bool:
    """12 digits, first digit 2-9 (UIDAI never issues 0/1), Verhoeff checksum OK."""
    n = re.sub(r"[ -]", "", number)
    return len(n) == 12 and n.isdigit() and n[0] in "23456789" and verhoeff_valid(n)


# 4th char = holder type: P person, C company, H HUF, F firm, A AOP, T trust,
# B BOI, L local authority, J artificial juridical person, G government, K (legacy)
_PAN_HOLDER_TYPES = set("PCHFATBLJGK")
_PAN_STRUCT = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")


def pan_valid(pan: str) -> bool:
    pan = pan.strip().upper()
    return bool(_PAN_STRUCT.match(pan)) and pan[3] in _PAN_HOLDER_TYPES


# --------------------------------------------------------------- candidates
_CARD_RE = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
_AADHAAR_RE = re.compile(r"(?<!\d)\d{4}[ -]?\d{4}[ -]?\d{4}(?!\d)")
_PAN_RE = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]{5}\d{4}[A-Za-z](?![A-Za-z0-9])")

# context cues (English + Hinglish + Devanagari); looked for near the candidate
_CONTEXT = {
    "card": ("card", "credit", "debit", "cc ", "visa", "mastercard", "rupay", "cvv", "कार्ड"),
    "aadhaar": ("aadhaar", "aadhar", "adhar", "uidai", "uid", "आधार"),
    "pan": ("pan", "permanent account", "पैन"),
}
_WINDOW_BEFORE, _WINDOW_AFTER = 40, 15


def _has_context(text: str, start: int, end: int, kind: str) -> bool:
    window = text[max(0, start - _WINDOW_BEFORE): end + _WINDOW_AFTER].lower()
    return any(cue in window for cue in _CONTEXT[kind])


def _mask_keep_last(value: str, keep: int) -> str:
    """Replace letters/digits with X but keep the last `keep` alphanumerics and separators."""
    alnum_total = sum(ch.isalnum() for ch in value)
    seen, out = 0, []
    for ch in value:
        if ch.isalnum():
            seen += 1
            out.append(ch if seen > alnum_total - keep else "X")
        else:
            out.append(ch)
    return "".join(out)


# ------------------------------------------------------------------ detection
def find_sensitive(text: str) -> list[dict]:
    """Return findings sorted by position. Findings never hold the raw value.

    Policy (false-positive aware):
      checksum valid                   -> flag, confidence "high" (or "medium" w/o context for cards)
      checksum invalid + context cue   -> flag, confidence "low"  (probably a typo of a real ID)
      checksum invalid, no context     -> ignore (benign look-alike: order id, phone, etc.)
    """
    text = normalise(text)
    findings: list[dict] = []
    taken: list[tuple[int, int]] = []

    def overlaps(s: int, e: int) -> bool:
        return any(s < te and e > ts for ts, te in taken)

    def add(kind, m, checksum_ok, ctx, keep):
        if checksum_ok:
            conf = "high" if (ctx or kind != "card") else "medium"
        elif ctx:
            conf = "low"
        else:
            return
        findings.append({
            "type": kind, "start": m.start(), "end": m.end(),
            "checksum_ok": checksum_ok, "context": ctx, "confidence": conf,
            "preview": _mask_keep_last(m.group(), keep),
        })
        taken.append((m.start(), m.end()))

    for m in _CARD_RE.finditer(text):
        digits = re.sub(r"\D", "", m.group())
        if 13 <= len(digits) <= 19:
            add("card", m, luhn_valid(digits), _has_context(text, m.start(), m.end(), "card"), 4)

    for m in _AADHAAR_RE.finditer(text):
        if overlaps(m.start(), m.end()):
            continue
        add("aadhaar", m, aadhaar_valid(m.group()),
            _has_context(text, m.start(), m.end(), "aadhaar"), 4)

    for m in _PAN_RE.finditer(text):
        if overlaps(m.start(), m.end()):
            continue
        add("pan", m, pan_valid(m.group()), _has_context(text, m.start(), m.end(), "pan"), 4)

    return sorted(findings, key=lambda f: f["start"])


def mask_text(text: str, findings: list[dict]) -> str:
    out = text
    for f in sorted(findings, key=lambda f: f["start"], reverse=True):
        out = out[: f["start"]] + f["preview"] + out[f["end"]:]
    return out


# ------------------------------------------------------------- rule version
def rule_version() -> str:
    """12-hex SHA-256 of this file: any rule change gives a new version (for replay)."""
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:12]


# ----------------------------------------------------------------- interface
def check_input(text: str) -> dict:
    """Agreed interface: returns {action, masked, text, ...}.
    `masked` / `text` = the text that is safe to forward to the LLM."""
    norm = normalise(text)
    findings = find_sensitive(norm)
    masked = mask_text(norm, findings)
    kinds = sorted({f["type"] for f in findings})
    return {
        "action": "mask" if findings else "allow",
        "masked": masked,
        "text": masked,
        "findings": findings,
        "rule_version": rule_version(),
        "reason": ("Sensitive identifier(s) detected: " + ", ".join(kinds))
                  if findings else "No sensitive candidate detected",
    }


if __name__ == "__main__":
    import json
    import sys
    print(json.dumps(check_input(" ".join(sys.argv[1:]) or "hello"), indent=2))
