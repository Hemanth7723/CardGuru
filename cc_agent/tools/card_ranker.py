"""
Card Ranker Tool — Weighted scoring algorithm for credit card ranking.
"""
from typing import Optional
from google.adk.tools import ToolContext

# Scoring weights
WEIGHTS = {
    "category_match": 0.25,
    "monthly_spend_fit": 0.20,
    "fee_feasibility": 0.15,
    "reward_type_match": 0.15,
    "travel_perks_fit": 0.10,
    "fuel_benefit_fit": 0.08,
    "eligibility_match": 0.07,
}

# Category-to-card-benefit mapping
CATEGORY_BENEFIT_MAP = {
    "online_shopping": ["online_cashback", "ecommerce_rewards", "amazon", "flipkart"],
    "groceries": ["grocery_cashback", "supermarket_rewards"],
    "dining": ["dining_rewards", "restaurant_cashback"],
    "travel": ["airline_miles", "hotel_points", "lounge_access", "travel_rewards"],
    "fuel": ["fuel_surcharge_waiver", "fuel_cashback", "fuel_rewards"],
    "healthcare": ["healthcare_rewards"],
    "entertainment": ["ott_benefits", "entertainment_rewards"],
    "utility_bills": ["utility_cashback"],
    "upi_payments": ["upi", "rupay", "merchant_qr", "tata_neu", "bhim"],
    "credit_building": ["fixed_deposit", "secured", "fd_backed", "credit_builder"],
}

INCOME_BRACKET_MAP = {
    "entry": 25000,
    "mid_low": 37500,
    "mid": 75000,
    "high": 150000,
    "premium": 250000,
}

CIBIL_BRACKET_MAP = {
    "excellent": 750,
    "good": 725,
    "fair": 675,
    "poor": 600,
    "unknown": 650,
}


def _score_category_match(profile: dict, card: dict) -> float:
    """Score: how well card's best categories match user's top spend categories."""
    user_cats = set(profile.get("top_categories", []))
    card_cats = set(card.get("best_for_categories", []))
    if not user_cats:
        return 5.0
    overlap = len(user_cats & card_cats)
    return min(10.0, overlap * 4.0 + (2.0 if user_cats & card_cats else 0))


def _score_monthly_spend_fit(profile: dict, card: dict) -> float:
    """Score: does reward value exceed annual fee cost?"""
    spend_map = {
        "very_low": 7500, "low": 17500, "medium": 37500,
        "high": 75000, "very_high": 150000,
    }
    monthly_spend = spend_map.get(profile.get("monthly_spend", "low"), 17500)
    annual_spend = monthly_spend * 12
    
    primary_rate = card.get("cashback_rate_primary", 0.01)
    annual_reward = annual_spend * primary_rate
    annual_fee = card.get("annual_fee", 0)
    
    if annual_fee == 0:
        return 8.0 if annual_reward > 3000 else 6.0
    
    ratio = annual_reward / max(annual_fee, 1)
    return min(10.0, ratio * 2.5)


def _score_fee_feasibility(profile: dict, card: dict) -> float:
    """Score: can user realistically waive the annual fee?"""
    fee_tol = profile.get("fee_tolerance", "low")
    annual_fee = card.get("annual_fee", 0)
    fee_waiver = card.get("fee_waiver_spend", None)
    
    if annual_fee == 0:
        return 10.0 if fee_tol == "zero" else 8.0
    
    if fee_tol == "zero":
        return 0.0  # User wants LTF only
    
    spend_map = {
        "very_low": 90000, "low": 210000, "medium": 450000,
        "high": 900000, "very_high": 1800000,
    }
    annual_spend = spend_map.get(profile.get("monthly_spend", "low"), 210000)
    
    if fee_waiver and annual_spend >= fee_waiver:
        return 9.0  # User can waive the fee
    
    # Check if fee is within tolerance
    fee_limit_map = {
        "low": 1000, "medium": 3000, "high": 10000, "unlimited": 999999,
    }
    limit = fee_limit_map.get(fee_tol, 1000)
    return 8.0 if annual_fee <= limit else max(0.0, 5.0 - (annual_fee - limit) / 1000)


def _score_reward_type_match(profile: dict, card: dict) -> float:
    """Score: does card's reward type match user's preference?"""
    pref = profile.get("reward_preference", "any")
    card_type = card.get("reward_type", "points")
    
    if pref == "any":
        return 7.0
    return 10.0 if pref == card_type else 2.0


def _score_travel_perks(profile: dict, card: dict) -> float:
    """Score: travel benefits weighted by user's travel frequency."""
    travel_weight = {
        "rare": 0.1, "occasional": 0.4, "frequent": 0.8, "very_frequent": 1.0,
    }
    weight = travel_weight.get(profile.get("travel_frequency", "rare"), 0.1)
    
    lounge = card.get("lounge_visits_per_year", 0)
    forex = card.get("forex_markup_pct", 3.5)
    
    lounge_score = min(10.0, lounge * 1.5)
    forex_score = max(0.0, 10.0 - forex * 2)  # Lower forex = higher score
    
    raw = (lounge_score * 0.6 + forex_score * 0.4)
    return raw * weight + (1 - weight) * 5.0


def _score_fuel_benefit(profile: dict, card: dict) -> float:
    """Score: fuel benefits weighted by user's fuel spend."""
    fuel_weight = {
        "none": 0.0, "low": 0.2, "medium": 0.5, "high": 0.8, "very_high": 1.0,
    }
    weight = fuel_weight.get(profile.get("fuel_spend_monthly", "none"), 0.0)
    
    has_waiver = card.get("fuel_surcharge_waiver", False)
    user_brand = profile.get("fuel_brand", "any")
    card_brands = card.get("fuel_brands", [])
    
    specific_brand_match = bool(card_brands and user_brand in card_brands)
    generic_brand_match = bool(user_brand == "any" or not card_brands)
    
    base = 6.0 if has_waiver else 0.0
    brand_bonus = 4.0 if specific_brand_match else (1.5 if generic_brand_match and has_waiver else 0.0)
    
    return min(10.0, (base + brand_bonus)) * weight


def rank_cards(
    spending_profile: dict,
    cards: list,
    tool_context: Optional[ToolContext] = None,
) -> list:
    """
    Ranks a list of credit cards against the spending profile.
    
    Args:
        spending_profile: User profile dict from session state.
        cards: List of card dicts (from research_agent).
    
    Returns:
        Sorted list of (score, card) tuples, highest first.
    """
    scored = []
    
    for card in cards:
        scores = {
            "category_match": _score_category_match(spending_profile, card),
            "monthly_spend_fit": _score_monthly_spend_fit(spending_profile, card),
            "fee_feasibility": _score_fee_feasibility(spending_profile, card),
            "reward_type_match": _score_reward_type_match(spending_profile, card),
            "travel_perks_fit": _score_travel_perks(spending_profile, card),
            "fuel_benefit_fit": _score_fuel_benefit(spending_profile, card),
            "eligibility_match": 8.0,  # Pre-filtered by eligibility_checker
        }
        
        total = sum(scores[k] * WEIGHTS[k] * 10 for k in WEIGHTS)
        
        # Bonus adjustments
        if spending_profile.get("fee_tolerance") == "zero" and card.get("annual_fee", 0) == 0:
            total += 5
        if not spending_profile.get("existing_cards", [True]) and card.get("annual_fee", 0) == 0:
            total += 3
        primary_goal = spending_profile.get("primary_goal", "")
        if primary_goal and primary_goal in card.get("best_for_categories", []):
            total += 8
        
        # Secured / FD-backed card scoring
        cibil = spending_profile.get("cibil_bracket", "good")
        is_secured = card.get("is_secured", False) or card.get("fd_backed", False) or card.get("card_type") == "secured"
        if primary_goal in ["credit_building", "secured"] or cibil in ["poor", "unknown"]:
            if is_secured:
                total += 25
            elif card.get("min_cibil", 700) >= 750:
                total -= 20
        elif is_secured and cibil in ["good", "excellent"]:
            total -= 12

        # RuPay / UPI card scoring
        supports_upi = card.get("supports_upi", False) or card.get("network") == "RuPay"
        if primary_goal in ["upi", "rupay", "upi_payments"] or "upi_payments" in spending_profile.get("top_categories", []):
            if supports_upi:
                total += 25
            else:
                total -= 10
        elif supports_upi and spending_profile.get("spend_mode") == "offline_heavy":
            total += 5

        # Co-branded partner bonus
        if card.get("card_type") == "co_branded" and primary_goal in ["ecommerce", "fuel", "savings"]:
            total += 3

        # Fintech card scoring
        is_fintech = card.get("card_type") in ["fintech", "fintech_nbfc"] or "fintech" in card.get("issuer", "").lower()
        if primary_goal in ["fintech", "digital", "modern", "zero_forex", "upi_payments"]:
            if is_fintech:
                total += 6
        
        scored.append({
            "card": card,
            "score": round(min(100.0, total), 1),
            "dimension_scores": scores,
        })
    
    scored.sort(key=lambda x: x["score"], reverse=True)
    
    # Save to session state
    if tool_context:
        tool_context.state["ranked_cards"] = scored[:5]
    
    return scored[:5]


def explain_score(
    card: dict,
    profile: dict,
    score: float,
    tool_context: Optional[ToolContext] = None,
) -> str:
    """
    Generates a human-readable explanation of why a card scored the way it did.
    
    Args:
        card: Card data dict.
        profile: User spending profile.
        score: Composite score (0-100).
    
    Returns:
        A 2-3 sentence explanation string.
    """
    reasons = []
    top_cats = profile.get("top_categories", [])
    card_cats = card.get("best_for_categories", [])
    
    matches = set(top_cats) & set(card_cats)
    if matches:
        reasons.append(f"Great match for your {', '.join(matches)} spending.")
    
    if card.get("annual_fee", 0) == 0 and profile.get("fee_tolerance") == "zero":
        reasons.append("It's lifetime free — exactly what you're looking for.")
    
    if card.get("lounge_visits_per_year", 0) > 0 and profile.get("travel_frequency") in ["frequent", "very_frequent"]:
        reasons.append(f"Includes {card['lounge_visits_per_year']} complimentary lounge visits per year.")
    
    if card.get("fuel_surcharge_waiver") and profile.get("fuel_spend_monthly") not in ["none", "low"]:
        reasons.append("Fuel surcharge waiver saves you money on every refuel.")
    
    if card.get("is_secured") or card.get("fd_backed") or card.get("card_type") == "secured":
        reasons.append("Guaranteed 100% approval backed by a Fixed Deposit — ideal for building or repairing your CIBIL score without income proof.")
    
    if card.get("supports_upi") or card.get("network") == "RuPay":
        reasons.append("RuPay enabled: link directly to UPI apps (GPay, PhonePe, Paytm) to earn rewards on scan-and-pay merchant QR transactions.")
    
    if card.get("card_type") == "co_branded":
        reasons.append(f"Co-branded benefits with {card.get('issuer')} partner network for higher reward multipliers.")
    
    summary = " ".join(reasons) if reasons else "A solid all-round card for your profile."
    return f"Score {score}/100: {summary}"


def search_card_knowledge_base(
    query: str = "",
    issuer: Optional[str] = None,
    card_type: Optional[str] = None,
    tool_context: Optional[ToolContext] = None,
) -> dict:
    """
    Searches the verified knowledge base for credit cards matching a query keyword,
    issuing bank (e.g. 'HSBC', 'HDFC', 'SBI', 'ICICI', 'Axis'), or card category.

    Args:
        query: Search term (e.g. 'HSBC', 'cashback', 'lounge', 'forex', 'travel', 'fuel').
        issuer: Optional issuing bank name filter.
        card_type: Optional card type filter ('secured', 'co_branded', 'fintech_nbfc', 'general').

    Returns:
        Dict with total matching cards and concise list of card details.
    """
    import json
    import os
    _this_dir = os.path.dirname(os.path.abspath(__file__))
    db_path = os.path.normpath(os.path.join(_this_dir, "..", "data", "cards_db.json"))
    
    if not os.path.exists(db_path):
        return {"total": 0, "cards": [], "message": "Knowledge base not found."}
    
    try:
        with open(db_path, "r", encoding="utf-8") as f:
            all_cards = json.load(f)
    except Exception as e:
        return {"total": 0, "cards": [], "error": str(e)}

    q = query.strip().lower() if query else ""
    matches = []

    # Extract meaningful search tokens ignoring generic terms
    stop_words = {"credit", "card", "cards", "bank"}
    tokens = [t for t in q.split() if t not in stop_words]
    if not tokens and q:
        tokens = q.split()

    for c in all_cards:
        c_name = c.get("card_name", "").lower()
        c_issuer = c.get("issuer", "").lower()
        c_type = c.get("card_type", "").lower()
        c_notes = c.get("notes", "").lower()
        c_cats = " ".join(c.get("best_for_categories", [])).lower()
        searchable_text = f"{c_name} {c_issuer} {c_type} {c_notes} {c_cats}"

        if issuer and issuer.lower() not in c_issuer:
            continue
        if card_type:
            ct_filter = card_type.lower()
            if ct_filter == "fintech":
                if c_type not in ["fintech", "fintech_nbfc"]:
                    continue
            elif ct_filter != c_type:
                continue

        # Match entire query substring or all meaningful tokens
        is_match = not q or (q in searchable_text) or (tokens and all(token in searchable_text for token in tokens))
        if is_match:
            matches.append({
                "card_name": c.get("card_name"),
                "issuer": c.get("issuer"),
                "annual_fee": c.get("annual_fee"),
                "fee_waiver_spend": c.get("fee_waiver_spend"),
                "reward_type": c.get("reward_type"),
                "cashback_rate_primary": c.get("cashback_rate_primary"),
                "lounge_visits_per_year": c.get("lounge_visits_per_year"),
                "forex_markup_pct": c.get("forex_markup_pct"),
                "is_secured": c.get("is_secured", False),
                "supports_upi": c.get("supports_upi", False),
                "notes": c.get("notes"),
                "apply_url": c.get("apply_url"),
            })

    return {
        "query": query,
        "total": len(matches),
        "cards": matches,
    }


