import hashlib
import hmac
import json
import os
from datetime import UTC, datetime
from pathlib import Path


def session_token(session_id: str) -> str:
    key = os.environ.get("GUARD_LOG_KEY", "dev-only-key").encode()
    return hmac.new(key, session_id.encode(), hashlib.sha256).hexdigest()[:16]


def log_decision(session_id: str, result: dict) -> None:
    record = {
        "time": datetime.now(UTC).isoformat(timespec="seconds"),
        "session": session_token(session_id),
        "action": result["action"],
        "types": sorted({f["type"] for f in result["findings"]}),
        "count": len(result["findings"]),
        "rule_version": result["rule_version"],
        "reason": result["reason"],
        "latency_ms": result.get("latency_ms"),
    }
    try:
        path = Path(os.environ.get("GUARD_LOG", "logs/decisions.jsonl"))
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n")
    except OSError:
        pass
