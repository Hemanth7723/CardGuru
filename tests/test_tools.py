"""
Tests for session state tools.
"""
import pytest
from cc_agent.tools.session_state import (
    save_profile, get_spending_profile, get_question_index, advance_question,
)


class MockToolContext:
    """Minimal mock of ADK ToolContext for testing."""
    def __init__(self):
        self.state = {}


class TestSessionState:
    def test_save_and_retrieve_profile(self):
        ctx = MockToolContext()
        save_profile({"income_bracket": "mid"}, tool_context=ctx)
        profile = get_spending_profile(tool_context=ctx)
        assert profile["income_bracket"] == "mid"

    def test_profile_merge(self):
        ctx = MockToolContext()
        save_profile({"income_bracket": "mid"}, tool_context=ctx)
        save_profile({"monthly_spend": "high"}, tool_context=ctx)
        profile = get_spending_profile(tool_context=ctx)
        assert profile["income_bracket"] == "mid"
        assert profile["monthly_spend"] == "high"

    def test_profile_complete_flag(self):
        ctx = MockToolContext()
        save_profile({}, profile_complete=True, tool_context=ctx)
        assert ctx.state.get("profile_complete") is True

    def test_question_index_starts_at_zero(self):
        ctx = MockToolContext()
        idx = get_question_index(tool_context=ctx)
        assert idx == 0

    def test_advance_question(self):
        ctx = MockToolContext()
        advance_question(tool_context=ctx)
        advance_question(tool_context=ctx)
        idx = get_question_index(tool_context=ctx)
        assert idx == 2

    def test_no_context_returns_safe_defaults(self):
        profile = get_spending_profile(tool_context=None)
        assert profile == {}
        idx = get_question_index(tool_context=None)
        assert idx == 0


class TestSearchKnowledgeBase:
    def test_search_by_bank_name_hsbc(self):
        from cc_agent.tools.card_ranker import search_card_knowledge_base
        res = search_card_knowledge_base(query="HSBC")
        assert res["total"] >= 3
        card_names = [c["card_name"] for c in res["cards"]]
        assert any("Live+" in name for name in card_names)
        assert any("TravelOne" in name for name in card_names)
        assert any("Platinum" in name for name in card_names)

    def test_search_by_card_type_secured(self):
        from cc_agent.tools.card_ranker import search_card_knowledge_base
        res = search_card_knowledge_base(card_type="secured")
        assert res["total"] >= 2
        card_names = [c["card_name"] for c in res["cards"]]
        assert any("IDFC" in name for name in card_names)
        assert any("OneCard" in name for name in card_names)

    def test_search_empty_query_returns_all(self):
        from cc_agent.tools.card_ranker import search_card_knowledge_base
        res = search_card_knowledge_base(query="")
        assert res["total"] >= 16


class TestCentralizedConfig:
    def test_all_agents_use_centralized_model(self):
        from cc_agent.config import AGENT_MODEL
        from cc_agent.agent import root_agent
        assert root_agent.model == AGENT_MODEL
        for sub in root_agent.sub_agents:
            assert sub.model == AGENT_MODEL, f"Sub-agent {sub.name} model {sub.model} != {AGENT_MODEL}"



