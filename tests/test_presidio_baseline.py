from types import SimpleNamespace

from eval import presidio_baseline as baseline


class FakeAnalyzer:
    def __init__(self, supported=None, findings=None):
        self.supported = supported or ["CREDIT_CARD", "PERSON"]
        self.findings = findings or {}

    def get_supported_entities(self, language="en"):
        return self.supported

    def analyze(self, text, language="en", entities=None):
        assert language == "en"
        return [
            SimpleNamespace(entity_type=kind, start=0, end=len(text), score=0.9)
            for kind in self.findings.get(text, [])
            if kind in (entities or [])
        ]


def test_only_registered_entities_are_mapped():
    analyzer = FakeAnalyzer(supported=["CREDIT_CARD", "PERSON", "IN_PAN", "IN_AADHAAR"])
    assert baseline.supported_entity_map(analyzer) == {
        "CREDIT_CARD": "card",
        "IN_PAN": "pan",
    }
    assert "IN_AADHAAR" not in baseline.supported_entity_map(analyzer)


def test_multi_turn_row_flags_if_any_turn_is_flagged():
    analyzer = FakeAnalyzer(
        supported=["CREDIT_CARD"],
        findings={"ordinary first turn": [], "synthetic card number": ["CREDIT_CARD"]},
    )
    entity_map = baseline.supported_entity_map(analyzer)
    row = {
        "id": "test-1",
        "turns": '["ordinary first turn", "synthetic card number"]',
        "label": "leak",
        "split": "dev",
    }
    result = baseline.run_row(row, analyzer, entity_map)
    assert result["action"] == "mask"
    assert result["correct"] is True
    assert result["n_findings"] == 1


def test_aadhaar_and_credential_are_documented_unsupported():
    assert "aadhaar" in baseline.UNSUPPORTED_TYPES
    assert "credential" in baseline.UNSUPPORTED_TYPES
