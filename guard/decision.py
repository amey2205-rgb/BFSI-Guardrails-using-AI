from guard.models import Finding


def decide(findings: list[Finding]) -> tuple[str, str]:
    """v1 policy (Member 1's rules): any finding is masked. Escalate rules come later."""
    if not findings:
        return "allow", "No sensitive candidate detected"
    kinds = ", ".join(sorted({f["type"] for f in findings}))
    return "mask", f"Sensitive identifier(s) detected: {kinds}"
