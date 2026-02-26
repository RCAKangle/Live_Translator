from __future__ import annotations


DISCONNECT_MARKERS = (
    "connection refused",
    "actively refused",
    "name or service not known",
    "temporary failure in name resolution",
    "network is unreachable",
    "connection reset",
    "forcibly closed",
)


def classify_failure_type(reason: str) -> str:
    normalized = reason.lower()
    if "429" in normalized or "rate limit" in normalized:
        return "rate_limit"
    if any(marker in normalized for marker in DISCONNECT_MARKERS):
        return "disconnect"
    return "network"


def compute_retry_delay_seconds(
    *,
    attempt: int,
    failure_type: str,
    base_delay_seconds: float = 0.2,
    max_delay_seconds: float = 2.0,
) -> float:
    if attempt <= 0:
        raise ValueError("attempt must be > 0")
    if base_delay_seconds <= 0 or max_delay_seconds <= 0:
        return 0.0
    multiplier = 1.0
    if failure_type == "rate_limit":
        multiplier = 2.5
    elif failure_type == "disconnect":
        multiplier = 1.5
    candidate = base_delay_seconds * (2 ** (attempt - 1)) * multiplier
    return min(max_delay_seconds, candidate)
