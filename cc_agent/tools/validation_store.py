"""
Validation Store — Tools for saving and querying validation results
in ADK session state. Used by the Validator Agent.
"""
from typing import Optional
from google.adk.tools import ToolContext


# Validation verdict constants
VERDICT_CONFIRMED   = "CONFIRMED"      # Matches official source
VERDICT_CORRECTED   = "CORRECTED"      # Research data was wrong; corrected value used
VERDICT_UNVERIFIED  = "UNVERIFIED"     # Official source couldn't be reached after retries
VERDICT_DISCREPANCY = "DISCREPANCY"    # Official data contradicts research data — flag to user


def save_validation_result(
    card_name: str,
    field: str,
    research_value,
    official_value,
    verdict: str,
    source_url: str,
    notes: str = "",
    tool_context: Optional[ToolContext] = None,
) -> str:
    """
    Persists a single field-level validation result to session state.

    Args:
        card_name:       Name of the credit card being validated.
        field:           Field being validated (e.g. "annual_fee", "cashback_rate").
        research_value:  Value as fetched by research_agent (may be stale).
        official_value:  Value from official bank source (authoritative).
        verdict:         One of CONFIRMED / CORRECTED / UNVERIFIED / DISCREPANCY.
        source_url:      URL of the official source document/page.
        notes:           Human-readable explanation of the finding.

    Returns:
        Confirmation string.
    """
    if tool_context is None:
        return "Error: No tool context."

    entry = {
        "card_name": card_name,
        "field": field,
        "research_value": research_value,
        "official_value": official_value,
        "verdict": verdict,
        "source_url": source_url,
        "notes": notes,
    }

    store = tool_context.state.get("validation_results", [])
    store.append(entry)
    tool_context.state["validation_results"] = store
    return f"Saved validation result: {card_name} / {field} → {verdict}"


def save_tnc_data(
    card_name: str,
    tnc_sections: dict,
    source_url: str,
    tool_context: Optional[ToolContext] = None,
) -> str:
    """
    Stores parsed T&C / MITC data for a card in session state.

    Args:
        card_name:    Card name.
        tnc_sections: Dict of section_name → extracted_text.
                      Keys: "interest_rates", "fees", "rewards_tnc",
                             "forex", "lounge_tnc", "exclusions", "full_text"
        source_url:   URL of the T&C document.

    Returns:
        Confirmation string.
    """
    if tool_context is None:
        return "Error: No tool context."

    tnc_store = tool_context.state.get("tnc_data", {})
    tnc_store[card_name] = {
        "source_url": source_url,
        "sections": tnc_sections,
    }
    tool_context.state["tnc_data"] = tnc_store
    return f"Saved T&C data for {card_name} ({len(tnc_sections)} sections)."


def get_validation_summary(
    tool_context: Optional[ToolContext] = None,
) -> dict:
    """
    Returns a summary of all validation results grouped by verdict type.

    Returns:
        dict: {
            confirmed: int, corrected: int,
            discrepancies: int, unverified: int,
            results: list[dict]
        }
    """
    if tool_context is None:
        return {}

    results = tool_context.state.get("validation_results", [])
    counts = {
        "confirmed":    sum(1 for r in results if r["verdict"] == VERDICT_CONFIRMED),
        "corrected":    sum(1 for r in results if r["verdict"] == VERDICT_CORRECTED),
        "discrepancies":sum(1 for r in results if r["verdict"] == VERDICT_DISCREPANCY),
        "unverified":   sum(1 for r in results if r["verdict"] == VERDICT_UNVERIFIED),
        "total":        len(results),
        "results":      results,
    }
    return counts


def get_tnc_for_card(
    card_name: str,
    tool_context: Optional[ToolContext] = None,
) -> dict:
    """
    Retrieves stored T&C data for a specific card.

    Returns:
        The tnc_data dict for the card, or empty dict if not found.
    """
    if tool_context is None:
        return {}
    tnc_store = tool_context.state.get("tnc_data", {})
    return tnc_store.get(card_name, {})


def mark_validation_complete(
    tool_context: Optional[ToolContext] = None,
) -> str:
    """Sets session state flag indicating validation phase is done."""
    if tool_context is None:
        return "Error: No tool context."
    tool_context.state["validation_complete"] = True
    return "Validation phase marked as complete."

