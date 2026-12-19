"""
Eligibility Checker Tool — Validates if a user meets a card's requirements.
"""
from typing import Optional
from google.adk.tools import ToolContext

INCOME_BRACKET_MAP = {
    "entry": 25000,
    "mid_low": 37500,
    "mid": 75000,
    "high": 150000,
    "premium": 250000,
}

CIBIL_BRACKET_MAP = {
    "excellent": 775,
    "good": 725,
    "fair": 675,
    "poor": 600,
    "unknown": 650,
}


def check_eligibility(
    profile: dict,
    card: dict,
    tool_context: Optional[ToolContext] = None,
) -> dict:
    """
    Checks if a user is eligible for a given credit card.
    
    Args:
        profile: User spending profile dict.
        card: Credit card data dict.
    
    Returns:
        Dict with keys: eligible (bool), reasons (list of strings), 
        warnings (list of strings).
    """
    reasons = []
    warnings = []
    eligible = True

    # ── Secured / FD-backed card exemption ────────────────────────────────────
    # Secured credit cards are backed 100% by a Fixed Deposit (FD).
    # Banks do NOT require income proof, salary slips, or past credit history.
    is_secured = card.get("is_secured", False) or card.get("fd_backed", False) or card.get("card_type") == "secured"
    if is_secured:
        warnings.append(
            "Secured card: 100% guaranteed approval backed by a Fixed Deposit "
            "(no income proof or credit score required)."
        )
        return {
            "eligible": True,
            "card_name": card.get("card_name", "Unknown"),
            "reasons": [],
            "warnings": warnings,
        }
    
    # Income check
    user_income = INCOME_BRACKET_MAP.get(profile.get("income_bracket", "entry"), 0)
    card_min_income = card.get("min_income_monthly", 0)
    
    if user_income < card_min_income:
        eligible = False
        reasons.append(
            f"Income requirement not met: card needs ₹{card_min_income:,}/month, "
            f"user earns ~₹{user_income:,}/month"
        )
    elif user_income < card_min_income * 1.2:
        warnings.append(
            f"Income is close to the minimum — approval not guaranteed "
            f"(₹{user_income:,} vs ₹{card_min_income:,} required)"
        )
    
    # CIBIL check
    user_cibil = CIBIL_BRACKET_MAP.get(profile.get("cibil_bracket", "unknown"), 650)
    card_min_cibil = card.get("min_cibil", 700)
    
    if user_cibil < card_min_cibil:
        eligible = False
        reasons.append(
            f"Credit score too low: card needs ~{card_min_cibil}+, "
            f"user has ~{user_cibil}"
        )
    elif user_cibil < card_min_cibil + 25:
        warnings.append(
            f"Credit score is borderline — consider applying after 3-6 months "
            f"of improving your CIBIL score"
        )
    
    # Student check
    if profile.get("employment_type") == "student":
        if card.get("student_eligible", False) is False:
            eligible = False
            reasons.append("This card is not available for students")
    
    # No credit history check
    if profile.get("cibil_bracket") == "unknown" or profile.get("cibil_bracket") == "poor":
        if card.get("requires_existing_credit", False):
            eligible = False
            reasons.append("This card requires an existing credit history")
        
        if card.get("min_cibil", 700) >= 750:
            eligible = False
            reasons.append("Premium card requires established credit history (750+ CIBIL)")
    
    return {
        "eligible": eligible,
        "card_name": card.get("card_name", "Unknown"),
        "reasons": reasons,
        "warnings": warnings,
    }


def filter_eligible_cards(
    profile: dict,
    cards: list,
    tool_context: Optional[ToolContext] = None,
) -> list:
    """
    Filters a list of cards to only those the user is eligible for.
    
    Args:
        profile: User spending profile.
        cards: List of card dicts.
    
    Returns:
        Tuple: (eligible_cards, ineligible_summary)
    """
    eligible = []
    ineligible_count = 0
    
    for card in cards:
        result = check_eligibility(profile, card)
        if result["eligible"]:
            card["eligibility_warnings"] = result.get("warnings", [])
            eligible.append(card)
        else:
            ineligible_count += 1
    
    if tool_context:
        tool_context.state["eligible_cards"] = eligible
    
    return eligible

