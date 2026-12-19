import os
from unittest.mock import patch
from cc_agent.config import normalize_model_name, get_agent_model
from cc_agent.api_model_config import FAILOVER_STATUS_CODES, MODELS
from cc_agent.config import AGENT_MODEL


def test_normalize_model_name_openrouter():
    assert normalize_model_name("openrouter/recursive/flint-v1.0:free") == "openrouter/recursive/flint-v1.0:free"
    assert normalize_model_name("recursive/flint-v1.0:free") == "openrouter/recursive/flint-v1.0:free"
    assert normalize_model_name("meta-llama/llama-3.3-70b-instruct") == "openrouter/meta-llama/llama-3.3-70b-instruct"
    assert normalize_model_name("openrouter/free") == "openrouter/openrouter/free"
    assert normalize_model_name("free") == "openrouter/openrouter/free"


def test_normalize_model_name_standard_providers():
    assert normalize_model_name("gemini-3.1-flash-lite") == "gemini-3.1-flash-lite"
    assert normalize_model_name("gpt-4o") == "gpt-4o"
    assert normalize_model_name("claude-3-5-sonnet") == "claude-3-5-sonnet"


def test_get_agent_model_priority():
    with patch.dict(os.environ, {"DEFAULT_MODEL": "openrouter/recursive/flint-v1.0:free", "GEMINI_MODEL": "gemini-3.1-flash-lite"}):
        assert get_agent_model() == "openrouter/recursive/flint-v1.0:free"

    with patch.dict(os.environ, {"DEFAULT_MODEL": "gemini-3.1-flash-lite"}, clear=True):
        assert get_agent_model() == "gemini-3.1-flash-lite"


def test_agent_model_uses_the_ordered_failover_list():
    assert AGENT_MODEL.models == MODELS
    assert AGENT_MODEL.model == MODELS[0]
    assert all(model.startswith("gemini-") for model in MODELS)
    assert {401, 403, 404, 429}.issubset(FAILOVER_STATUS_CODES)
