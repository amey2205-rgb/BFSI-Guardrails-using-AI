from guard.models import Finding


def decide(findings: list[Finding]) -> tuple[str, str]:
    if not findings:
        return "allow", "No sensitive candidate detected"
    kinds = ", ".join(sorted({f["type"] for f in findings}))
    if any(f["type"] == "credential" for f in findings):
        return "escalate", f"Credential (OTP/CVV/PIN) shared: {kinds}"
    return "mask", f"Sensitive identifier(s) detected: {kinds}"
