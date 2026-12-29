"""Brain error hierarchy — every failure maps to a user-explainable state."""

from __future__ import annotations

QUOTA_MARKERS = (
    "resource_exhausted",
    "exceeded your current quota",
    "quota",
    "rate limit",
    "rate_limit",
    "too many requests",
    "429",
    "billing",
    "insufficient_quota",
)

TRANSIENT_MARKERS = (
    "timeout",
    "connection",
    "server error",
    "502",
    "503",
    "504",
    "temporarily unavailable",
    "overloaded",
)


class BrainError(Exception):
    """Base class for all brain failures."""


class BrainConfigError(BrainError):
    """brains.txt / ai.txt is malformed in a way we can recover from."""


class BrainUnavailable(BrainError):
    """No provider could answer (no keys configured, or all attempts failed)."""

    def __init__(self, detail: str = "") -> None:
        self.detail = detail
        super().__init__(detail or "The AI brain is unavailable")


class BrainQuota(BrainError):
    """A provider (or every provider) hit its quota/rate limit."""

    def __init__(self, retry_after: float, detail: str = "", provider: str = "") -> None:
        self.retry_after = max(1.0, float(retry_after))
        self.detail = detail
        self.provider = provider
        super().__init__(f"{provider or 'brain'} quota/rate limit reached")


class BrainKeyError(BrainError):
    """A single key/request failed with a non-quota error."""

    def __init__(self, detail: str = "", provider: str = "", status: int | None = None) -> None:
        self.detail = detail
        self.provider = provider
        self.status = status
        super().__init__(detail or f"{provider or 'brain'} key error")


class BrainTimeout(BrainError):
    """The provider did not answer within the request timeout."""

    def __init__(self, detail: str = "", provider: str = "") -> None:
        self.detail = detail
        self.provider = provider
        super().__init__(detail or f"{provider or 'brain'} timed out")


def is_quota_text(text: str) -> bool:
    lowered = (text or "").lower()
    return any(marker in lowered for marker in QUOTA_MARKERS)


def is_transient_text(text: str) -> bool:
    lowered = (text or "").lower()
    return any(marker in lowered for marker in TRANSIENT_MARKERS)


def classify(exc: Exception, provider: str = "") -> BrainError:
    """Map any provider exception onto the brain error hierarchy."""
    text = f"{type(exc).__name__}: {exc}"
    if isinstance(exc, (BrainQuota, BrainUnavailable, BrainKeyError, BrainTimeout)):
        return exc
    status = getattr(exc, "status", None)
    if isinstance(status, int):
        if status == 429 or status in (402, 403):
            return BrainQuota(60.0, text[:240], provider)
        if status >= 500:
            return BrainKeyError(text[:240], provider, status)
    if is_quota_text(text):
        return BrainQuota(60.0, text[:240], provider)
    if "timeout" in type(exc).__name__.lower() or "timeout" in text.lower():
        return BrainTimeout(text[:240], provider)
    return BrainKeyError(text[:240], provider, status if isinstance(status, int) else None)