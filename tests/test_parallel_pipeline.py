"""
Tests for Parallel Recommendation Pipeline.
"""
from unittest.mock import patch
import pytest
from cc_agent.tools.parallel_pipeline import (
    execute_parallel_pipeline,
    _async_run_parallel_pipeline,
    _load_seed_cards,
)
from cc_agent.tools.validation_store import mark_validation_complete


class MockToolContext:
    def __init__(self):
        self.state = {}


@pytest.fixture
def sample_profile():
    return {
        "income_bracket": "mid",
        "employment_type": "salaried_pvt",
        "cibil_bracket": "good",
        "monthly_spend": "medium",
        "top_categories": ["online_shopping", "groceries"],
        "spend_mode": "online_heavy",
        "travel_frequency": "rare",
        "travel_type": "domestic",
        "lounge_priority": "low_priority",
        "fuel_spend_monthly": "low",
        "fuel_brand": "any",
        "fee_tolerance": "zero",
        "reward_preference": "cashback",
        "existing_cards": ["none"],
        "primary_goal": "ecommerce",
    }


def test_load_seed_cards():
    cards = _load_seed_cards()
    assert isinstance(cards, list)
    assert len(cards) > 0
    assert any(c["card_id"] == "amazon_pay_icici" for c in cards)


def test_execute_parallel_pipeline_requires_profile():
    ctx = MockToolContext()
    res = execute_parallel_pipeline(tool_context=ctx)
    assert res["success"] is False
    assert "Spending profile not found" in res["error"]


def test_execute_parallel_pipeline_success(sample_profile):
    ctx = MockToolContext()
    ctx.state["spending_profile"] = sample_profile

    mock_validated = [
        {
            "rank": 1,
            "card_name": "Amazon Pay ICICI Credit Card",
            "issuer": "ICICI Bank",
            "score": 92.5,
            "validation_status": "VERIFIED",
            "official_source_url": "https://www.icicibank.com/personal-banking/cards/credit-cards/amazon-pay-credit-card",
            "corrections_applied": [],
            "discrepancies": [],
            "verified_data": {},
            "tnc_summary": {
                "interest_rate_monthly": "3.50% - 3.75%",
                "interest_rate_annual": "42% - 45% APR",
            },
            "tnc_source_url": "",
            "tnc_document_format": "pdf/html",
        }
    ]

    def mock_async_run(profile, tool_context=None):
        if tool_context:
            tool_context.state["validated_cards"] = mock_validated
            tool_context.state["ranked_cards"] = [{"card": mock_validated[0]}]
            mark_validation_complete(tool_context=tool_context)
        return {
            "success": True,
            "cards_evaluated": 69,
            "cards_verified_parallel": 1,
            "validated_cards_count": 1,
            "top_cards": ["Amazon Pay ICICI Credit Card"],
        }

    with patch("cc_agent.tools.parallel_pipeline._async_run_parallel_pipeline", side_effect=mock_async_run), \
         patch("cc_agent.tools.parallel_pipeline.asyncio.run", side_effect=lambda coro: mock_async_run(sample_profile, ctx)):
        res = execute_parallel_pipeline(tool_context=ctx)
        assert res["success"] is True
        assert res["validated_cards_count"] > 0
        assert len(res["top_cards"]) > 0

        # Ensure state was populated for CardExplainer
        assert "validated_cards" in ctx.state
        assert len(ctx.state["validated_cards"]) > 0
        assert ctx.state.get("validation_complete") is True

        # Check structure of validated card
        top_card = ctx.state["validated_cards"][0]
        assert "card_name" in top_card
        assert "validation_status" in top_card
        assert "tnc_summary" in top_card
        assert "interest_rate_monthly" in top_card["tnc_summary"]

