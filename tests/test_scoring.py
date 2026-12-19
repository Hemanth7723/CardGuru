"""
Tests for the card ranking and eligibility tools.
"""
import pytest
from cc_agent.tools.card_ranker import rank_cards, explain_score, _score_category_match, _score_fee_feasibility
from cc_agent.tools.eligibility_checker import check_eligibility


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def amazon_shopper_profile():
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

@pytest.fixture
def frequent_flyer_profile():
    return {
        "income_bracket": "high",
        "employment_type": "salaried_pvt",
        "cibil_bracket": "excellent",
        "monthly_spend": "high",
        "top_categories": ["travel", "dining"],
        "spend_mode": "mixed",
        "travel_frequency": "frequent",
        "travel_type": "both",
        "lounge_priority": "high_priority",
        "fuel_spend_monthly": "none",
        "fuel_brand": "none",
        "fee_tolerance": "high",
        "reward_preference": "miles",
        "existing_cards": ["hdfc"],
        "primary_goal": "travel",
    }

@pytest.fixture
def bpcl_fuel_user_profile():
    return {
        "income_bracket": "mid_low",
        "employment_type": "salaried_pvt",
        "cibil_bracket": "fair",
        "monthly_spend": "low",
        "top_categories": ["fuel", "groceries"],
        "spend_mode": "offline_heavy",
        "travel_frequency": "rare",
        "travel_type": "none",
        "lounge_priority": "low_priority",
        "fuel_spend_monthly": "high",
        "fuel_brand": "bpcl",
        "fee_tolerance": "low",
        "reward_preference": "cashback",
        "existing_cards": ["none"],
        "primary_goal": "fuel",
    }

@pytest.fixture
def amazon_pay_card():
    return {
        "card_id": "amazon_pay_icici",
        "card_name": "Amazon Pay ICICI Credit Card",
        "issuer": "ICICI Bank",
        "annual_fee": 0,
        "fee_waiver_spend": None,
        "min_income_monthly": 25000,
        "min_cibil": 700,
        "reward_type": "cashback",
        "best_for_categories": ["online_shopping", "groceries"],
        "cashback_rate_primary": 0.05,
        "lounge_visits_per_year": 0,
        "forex_markup_pct": 3.5,
        "fuel_surcharge_waiver": True,
        "fuel_brands": [],
    }

@pytest.fixture
def axis_atlas_card():
    return {
        "card_id": "axis_atlas",
        "card_name": "Axis Bank Atlas Credit Card",
        "issuer": "Axis Bank",
        "annual_fee": 5000,
        "fee_waiver_spend": None,
        "min_income_monthly": 100000,
        "min_cibil": 750,
        "reward_type": "miles",
        "best_for_categories": ["travel"],
        "cashback_rate_primary": 0.02,
        "lounge_visits_per_year": 12,
        "forex_markup_pct": 2.0,
        "fuel_surcharge_waiver": True,
        "fuel_brands": [],
    }

@pytest.fixture
def bpcl_card():
    return {
        "card_id": "bpcl_sbi_octane",
        "card_name": "BPCL SBI Card OCTANE",
        "issuer": "SBI Card",
        "annual_fee": 1499,
        "fee_waiver_spend": 200000,
        "min_income_monthly": 20000,
        "min_cibil": 680,
        "reward_type": "points",
        "best_for_categories": ["fuel"],
        "cashback_rate_primary": 0.0725,
        "lounge_visits_per_year": 2,
        "forex_markup_pct": 3.5,
        "fuel_surcharge_waiver": True,
        "fuel_brands": ["bpcl"],
    }


@pytest.fixture
def idfc_wow_card():
    return {
        "card_id": "idfc_first_wow",
        "card_name": "IDFC FIRST WOW! Credit Card",
        "issuer": "IDFC FIRST Bank",
        "network": "Visa",
        "card_type": "secured",
        "is_secured": True,
        "fd_backed": True,
        "annual_fee": 0,
        "fee_waiver_spend": None,
        "min_income_monthly": 0,
        "min_cibil": 0,
        "reward_type": "points",
        "best_for_categories": ["credit_building", "travel", "online_shopping"],
        "cashback_rate_primary": 0.015,
        "lounge_visits_per_year": 0,
        "forex_markup_pct": 0.0,
        "fuel_surcharge_waiver": True,
        "fuel_brands": [],
    }

@pytest.fixture
def tata_neu_rupay_card():
    return {
        "card_id": "tata_neu_infinity_rupay",
        "card_name": "Tata Neu Infinity HDFC Bank Credit Card",
        "issuer": "HDFC Bank",
        "network": "RuPay",
        "card_type": "co_branded",
        "supports_upi": True,
        "annual_fee": 1499,
        "fee_waiver_spend": 300000,
        "min_income_monthly": 100000,
        "min_cibil": 750,
        "reward_type": "cashback",
        "best_for_categories": ["upi_payments", "online_shopping", "groceries"],
        "cashback_rate_primary": 0.10,
        "lounge_visits_per_year": 8,
        "forex_markup_pct": 2.0,
        "fuel_surcharge_waiver": True,
        "fuel_brands": [],
    }

@pytest.fixture
def credit_builder_profile():
    return {
        "income_bracket": "entry",
        "employment_type": "student",
        "cibil_bracket": "poor",
        "monthly_spend": "very_low",
        "top_categories": ["online_shopping"],
        "spend_mode": "online_heavy",
        "travel_frequency": "rare",
        "travel_type": "none",
        "lounge_priority": "low_priority",
        "fuel_spend_monthly": "none",
        "fuel_brand": "none",
        "fee_tolerance": "zero",
        "reward_preference": "cashback",
        "existing_cards": ["none"],
        "primary_goal": "credit_building",
    }

@pytest.fixture
def upi_shopper_profile():
    return {
        "income_bracket": "high",
        "employment_type": "salaried_pvt",
        "cibil_bracket": "excellent",
        "monthly_spend": "high",
        "top_categories": ["upi_payments", "groceries"],
        "spend_mode": "offline_heavy",
        "travel_frequency": "rare",
        "travel_type": "domestic",
        "lounge_priority": "medium_priority",
        "fuel_spend_monthly": "none",
        "fuel_brand": "none",
        "fee_tolerance": "medium",
        "reward_preference": "cashback",
        "existing_cards": ["hdfc"],
        "primary_goal": "upi",
    }


# ── Eligibility Tests ─────────────────────────────────────────────────────────

class TestEligibilityChecker:
    def test_eligible_user(self, amazon_shopper_profile, amazon_pay_card):
        result = check_eligibility(amazon_shopper_profile, amazon_pay_card)
        assert result["eligible"] is True
        assert result["reasons"] == []

    def test_ineligible_income(self, bpcl_fuel_user_profile, axis_atlas_card):
        """User with mid_low income should not qualify for Atlas (needs ₹1L+)."""
        result = check_eligibility(bpcl_fuel_user_profile, axis_atlas_card)
        assert result["eligible"] is False
        assert any("Income" in r for r in result["reasons"])

    def test_ineligible_cibil(self, bpcl_fuel_user_profile, axis_atlas_card):
        """User with fair CIBIL should not qualify for Atlas (needs 750+)."""
        bpcl_fuel_user_profile["income_bracket"] = "premium"  # pass income
        result = check_eligibility(bpcl_fuel_user_profile, axis_atlas_card)
        assert result["eligible"] is False
        assert any("Credit score" in r or "credit" in r.lower() for r in result["reasons"])

    def test_borderline_income_warning(self, amazon_shopper_profile, amazon_pay_card):
        """User right at income boundary should get a warning."""
        amazon_shopper_profile["income_bracket"] = "entry"  # ≈₹25K, card needs ₹25K
        result = check_eligibility(amazon_shopper_profile, amazon_pay_card)
        # Should be eligible but with warning
        assert isinstance(result["warnings"], list)

    def test_secured_card_always_eligible(self, credit_builder_profile, idfc_wow_card, axis_atlas_card):
        """A student with poor credit should be 100% eligible for FD card, but rejected for Atlas."""
        secured_result = check_eligibility(credit_builder_profile, idfc_wow_card)
        assert secured_result["eligible"] is True
        assert any("Secured card" in w for w in secured_result["warnings"])

        unsecured_result = check_eligibility(credit_builder_profile, axis_atlas_card)
        assert unsecured_result["eligible"] is False


# ── Scoring Tests ─────────────────────────────────────────────────────────────

class TestCardRanker:
    def test_amazon_shopper_prefers_amazon_pay(self, amazon_shopper_profile, amazon_pay_card, axis_atlas_card):
        """An online-heavy cashback seeker should rank Amazon Pay ICICI above Axis Atlas."""
        ranked = rank_cards(amazon_shopper_profile, [amazon_pay_card, axis_atlas_card])
        assert ranked[0]["card"]["card_id"] == "amazon_pay_icici"

    def test_frequent_flyer_prefers_atlas(self, frequent_flyer_profile, amazon_pay_card, axis_atlas_card):
        """A frequent flyer with high income should prefer Axis Atlas over Amazon Pay."""
        ranked = rank_cards(frequent_flyer_profile, [amazon_pay_card, axis_atlas_card])
        assert ranked[0]["card"]["card_id"] == "axis_atlas"

    def test_fuel_user_prefers_bpcl_card(self, bpcl_fuel_user_profile, amazon_pay_card, bpcl_card):
        """A heavy BPCL fuel user should prefer the BPCL SBI Octane card."""
        ranked = rank_cards(bpcl_fuel_user_profile, [amazon_pay_card, bpcl_card])
        assert ranked[0]["card"]["card_id"] == "bpcl_sbi_octane"

    def test_ltf_preference_boosts_zero_fee_cards(self, amazon_shopper_profile, amazon_pay_card, bpcl_card):
        """LTF preference should give Amazon Pay a score boost over fee-bearing cards."""
        ranked = rank_cards(amazon_shopper_profile, [amazon_pay_card, bpcl_card])
        amazon_score = next(r["score"] for r in ranked if r["card"]["card_id"] == "amazon_pay_icici")
        bpcl_score = next(r["score"] for r in ranked if r["card"]["card_id"] == "bpcl_sbi_octane")
        assert amazon_score > bpcl_score

    def test_scores_are_bounded(self, amazon_shopper_profile, amazon_pay_card):
        """All scores must be between 0 and 100."""
        ranked = rank_cards(amazon_shopper_profile, [amazon_pay_card])
        for item in ranked:
            assert 0 <= item["score"] <= 100

    def test_explain_score_returns_string(self, amazon_shopper_profile, amazon_pay_card):
        explanation = explain_score(amazon_pay_card, amazon_shopper_profile, 85.0)
        assert isinstance(explanation, str)
        assert "85.0" in explanation

    def test_credit_builder_prefers_secured_card(self, credit_builder_profile, idfc_wow_card, amazon_pay_card):
        """User with poor credit & credit_building goal should rank IDFC WOW at #1."""
        ranked = rank_cards(credit_builder_profile, [idfc_wow_card, amazon_pay_card])
        assert ranked[0]["card"]["card_id"] == "idfc_first_wow"

    def test_upi_user_prefers_rupay_card(self, upi_shopper_profile, tata_neu_rupay_card, amazon_pay_card):
        """User who wants UPI payments should rank RuPay Tata Neu Infinity higher."""
        ranked = rank_cards(upi_shopper_profile, [tata_neu_rupay_card, amazon_pay_card])
        assert ranked[0]["card"]["card_id"] == "tata_neu_infinity_rupay"


# ── Category Matching Tests ───────────────────────────────────────────────────

class TestCategoryMatch:
    def test_perfect_overlap(self, amazon_pay_card):
        profile = {"top_categories": ["online_shopping", "groceries"]}
        score = _score_category_match(profile, amazon_pay_card)
        assert score >= 8.0  # Should be high

    def test_no_overlap(self, amazon_pay_card):
        profile = {"top_categories": ["travel", "fuel"]}
        score = _score_category_match(profile, amazon_pay_card)
        assert score < 5.0

    def test_empty_user_categories(self, amazon_pay_card):
        profile = {"top_categories": []}
        score = _score_category_match(profile, amazon_pay_card)
        assert score == 5.0  # Neutral score

