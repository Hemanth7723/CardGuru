"""Ordered model failover configuration for all ADK agents."""
from google.adk.models import FallbackModel

# Keep Gemini model names here; .env contains only GEMINI_API_KEY.
MODELS = [
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-4-flash",
    "gemini-4-flash-lite",
    "gemini-4-flash-plus",
    "gemini-4-helium",
    "gemini-4-hydrogen",
    "gemini-4-neon",
    "gemini-4-carbon",
]

FAILOVER_STATUS_CODES = frozenset({401, 403, 404, 429, 500, 502, 503, 504})


def get_failover_model() -> FallbackModel:
    """Return a model that tries each configured provider model once in order."""
    return FallbackModel(
        models=MODELS,
        retriable_status_codes=FAILOVER_STATUS_CODES,
    )
