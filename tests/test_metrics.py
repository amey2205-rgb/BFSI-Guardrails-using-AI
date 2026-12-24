from eval.metrics import classification_metrics, latency_metrics


def test_classification_metrics():
    result = classification_metrics([True, True, False, False], [True, False, True, False])
    assert (result["tp"], result["tn"], result["fp"], result["fn"]) == (1, 1, 1, 1)
    assert result["precision"] == 0.5 and result["recall"] == 0.5 and result["f1"] == 0.5


def test_latency_metrics_empty_and_values():
    assert latency_metrics([])["count"] == 0
    result = latency_metrics([1, 2, 3, 4, 5])
    assert result["mean_ms"] == 3 and result["max_ms"] == 5
