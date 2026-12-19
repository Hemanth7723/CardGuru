"""
Unit test for Session Context Persistence.
Verifies multi-turn history accumulation and tool state preservation across sessions.
"""
from google.genai import types
from google.adk.sessions import InMemorySessionService
from google.adk.events import Event
from cc_agent.tools.session_state import save_profile, get_spending_profile


def test_session_context_persistence_across_turns():
    session_service = InMemorySessionService()
    app_name = "CardGuruApp"
    user_id = "user_web"
    session_id = "session_test_123"

    # 1. Initialize session
    session = session_service._create_session_impl(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
    )
    assert session is not None
    assert session.id == session_id

    # 2. Simulate Turn 1: User asks question, Agent replies
    msg1 = types.Content(role="user", parts=[types.Part.from_text(text="tell me about cheq credit card")])
    e1 = Event(message=msg1)
    session_service.sessions[app_name][user_id][session_id].events.append(e1)

    resp1 = types.Content(role="model", parts=[types.Part.from_text(text="## CheQ AU Credit Card\n- Annual Fee: ₹499")])
    e2 = Event(message=resp1)
    session_service.sessions[app_name][user_id][session_id].events.append(e2)

    # 3. Retrieve session after Turn 1
    s_check1 = session_service._get_session_impl(app_name=app_name, user_id=user_id, session_id=session_id)
    assert len(s_check1.events) == 2
    assert s_check1.events[0].message.role == "user"
    assert s_check1.events[1].message.role == "model"

    # 4. Simulate Turn 2: User asks follow-up referencing previous turn
    msg2 = types.Content(role="user", parts=[types.Part.from_text(text="What is its lounge access?")])
    e3 = Event(message=msg2)
    session_service.sessions[app_name][user_id][session_id].events.append(e3)

    resp2 = types.Content(role="model", parts=[types.Part.from_text(text="It offers 4 complimentary visits/year.")])
    e4 = Event(message=resp2)
    session_service.sessions[app_name][user_id][session_id].events.append(e4)

    # 5. Retrieve session after Turn 2 and verify full chronological context
    s_check2 = session_service._get_session_impl(app_name=app_name, user_id=user_id, session_id=session_id)
    assert len(s_check2.events) == 4
    roles = [ev.message.role for ev in s_check2.events]
    assert roles == ["user", "model", "user", "model"]

    # 6. Verify Tool Context State Persistence across turns
    class MockContext:
        def __init__(self, state_dict):
            self.state = state_dict

    ctx = MockContext(s_check2.state)
    save_profile({"income_bracket": "above_2l", "top_categories": ["travel", "dining"]}, profile_complete=True, tool_context=ctx)
    profile = get_spending_profile(tool_context=ctx)
    assert profile["income_bracket"] == "above_2l"
    assert s_check2.state.get("profile_complete") is True
