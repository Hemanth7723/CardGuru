"""
Global Configuration for CardGuru Multi-Agent System.
Loads environment variables from .env with fallback defaults.
Supports Google Gemini, OpenRouter, and any LiteLLM-compatible provider.
"""
import os
from dotenv import load_dotenv

# Set LiteLLM to use local model cost map to prevent remote fetch latency/timeouts
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "true")

# Load .env file automatically
load_dotenv()


def normalize_model_name(model_name: str) -> str:
    """
    Normalizes model names for Google ADK / LiteLLM registry.
    Handles OpenRouter meta-routers (openrouter/free -> openrouter/openrouter/free)
    and prepends 'openrouter/' for third-party author models (e.g. recursive/flint-v1.0:free).
    """
    if not model_name:
        return ""
    m = model_name.strip()

    # Meta-router shortcuts
    if m in ("openrouter/free", "free"):
        return "openrouter/openrouter/free"
    if m in ("openrouter/auto", "auto"):
        return "openrouter/openrouter/auto"

    # Already has a recognized ADK / LiteLLM prefix
    known_prefixes = (
        "openrouter/",
        "openai/",
        "anthropic/",
        "groq/",
        "deepseek/",
        "ollama/",
        "vertex_ai/",
        "gemini-",
        "gemma-",
        "claude-",
        "gpt-",
    )
    if any(m.startswith(prefix) for prefix in known_prefixes):
        return m

    # If OpenRouter is specified or key exists, or has author/model format
    if os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENROUTER_MODEL") or "/" in m:
        return f"openrouter/{m}"

    return m


def get_agent_model() -> str:
    """
    Returns the current globally configured agent model.
    Priority:
    1. DEFAULT_MODEL (Explicit override by user, e.g. openrouter/openrouter/free or gemini-3.1-flash-lite)
    2. OPENROUTER_MODEL (if OPENROUTER_API_KEY is configured and no DEFAULT_MODEL is specified)
    3. GEMINI_MODEL (if GEMINI_API_KEY is configured)
    4. Fallback default: 'gemini-3.1-flash-lite'
    """
    raw_model = (
        os.getenv("DEFAULT_MODEL")
        or (os.getenv("OPENROUTER_MODEL") if os.getenv("OPENROUTER_API_KEY") else None)
        or os.getenv("GEMINI_MODEL")
        or "gemini-3.1-flash-lite"
    )
    return normalize_model_name(raw_model)


# Centralized Agent Model Configuration. Every agent shares this failover chain.
from cc_agent.api_model_config import get_failover_model

AGENT_MODEL = get_failover_model()
