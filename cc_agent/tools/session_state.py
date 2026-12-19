"""
Session State Helpers — Shared tools for reading/writing ADK session state.
Used by profile_agent and explainer_agent.
"""
from typing import Any, Optional
from google.adk.tools import ToolContext


def save_profile(
    profile_data: dict,
    profile_complete: bool = False,
    tool_context: Optional[ToolContext] = None,
) -> str:
    """
    Saves the user's spending profile to session state.
    
    Args:
        profile_data: Dictionary of profile key-value pairs to merge/save.
        profile_complete: Set True when all 15 questions are answered.
        tool_context: ADK tool context for session state access.
    
    Returns:
        Confirmation string.
    """
    if tool_context is None:
        return "Error: No tool context available."
    
    existing = tool_context.state.get("spending_profile", {})
    existing.update(profile_data)
    tool_context.state["spending_profile"] = existing
    
    if profile_complete:
        tool_context.state["profile_complete"] = True
    
    keys_saved = list(profile_data.keys())
    return f"Profile updated. Keys saved: {keys_saved}. Complete: {profile_complete}"


def get_spending_profile(
    tool_context: Optional[ToolContext] = None,
) -> dict:
    """
    Retrieves the current spending profile from session state.
    
    Returns:
        The spending_profile dict, or empty dict if not yet set.
    """
    if tool_context is None:
        return {}
    return tool_context.state.get("spending_profile", {})


def get_question_index(
    tool_context: Optional[ToolContext] = None,
) -> int:
    """
    Returns the current question index (0-14) tracking profile intake progress.
    """
    if tool_context is None:
        return 0
    return tool_context.state.get("question_index", 0)


def advance_question(
    tool_context: Optional[ToolContext] = None,
) -> str:
    """
    Advances the question index by 1. Call after each answered question.
    
    Returns:
        New question index.
    """
    if tool_context is None:
        return "Error: No tool context."
    
    current = tool_context.state.get("question_index", 0)
    tool_context.state["question_index"] = current + 1
    return f"Advanced to question {current + 1}"


def get_ranked_cards(
    tool_context: Optional[ToolContext] = None,
) -> list:
    """
    Retrieves the scored and ranked card list from session state.
    
    Returns:
        List of ranked card dicts (set by scoring_agent).
    """
    if tool_context is None:
        return []
    return tool_context.state.get("ranked_cards", [])


def save_card_data(
    cards: list,
    tool_context: Optional[ToolContext] = None,
) -> str:
    """
    Saves the fetched live card data to session state.
    
    Args:
        cards: List of card data dicts fetched by research_agent.
    
    Returns:
        Confirmation string.
    """
    if tool_context is None:
        return "Error: No tool context."
    tool_context.state["live_card_data"] = cards
    return f"Saved {len(cards)} cards to session state."

