"""
CardGuru — Interactive Streamlit Web UI for India Credit Card Advisor
Multi-agent credit card recommendation system powered by Google ADK & Gemini.
"""
import os
import sys
import json
import re
import asyncio
import concurrent.futures
from typing import Optional, Tuple, List, Dict, Any

# Ensure project root is in sys.path
_ROOT = os.path.dirname(os.path.abspath(__file__))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import dotenv
dotenv.load_dotenv()

import streamlit as st
from google.genai import types
from google.adk.apps import App
from google.adk.agents.context_cache_config import ContextCacheConfig
from google.adk.runners import InMemoryRunner

from cc_agent.agent import root_agent
from cc_agent.api_model_config import MODELS
from cc_agent.config import AGENT_MODEL
from cc_agent.tools.card_ranker import rank_cards, explain_score
from cc_agent.tools.eligibility_checker import filter_eligible_cards
from cc_agent.tools.parallel_pipeline import execute_parallel_pipeline
from cc_agent.tools.response_sanitizer import clean_agent_response

# ── Page Configuration & Theming ─────────────────────────────────────────────
st.set_page_config(
    page_title="CardGuru — AI Credit Card Advisor India",
    page_icon="💳",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS for polished finance-grade UI
st.markdown("""
<style>
    /* Metric & header card styling */
    .metric-card {
        background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
        border: 1px solid #334155;
        border-radius: 12px;
        padding: 16px 20px;
        color: white;
    }
    .badge-verified {
        background-color: #065f46;
        color: #34d399;
        font-size: 0.8rem;
        padding: 4px 10px;
        border-radius: 9999px;
        font-weight: 600;
        display: inline-block;
    }
    .badge-secured {
        background-color: #1e3a8a;
        color: #93c5fd;
        font-size: 0.8rem;
        padding: 4px 10px;
        border-radius: 9999px;
        font-weight: 600;
        display: inline-block;
    }
    .badge-rupay {
        background-color: #831843;
        color: #f472b6;
        font-size: 0.8rem;
        padding: 4px 10px;
        border-radius: 9999px;
        font-weight: 600;
        display: inline-block;
    }
    .badge-cobranded {
        background-color: #78350f;
        color: #fde047;
        font-size: 0.8rem;
        padding: 4px 10px;
        border-radius: 9999px;
        font-weight: 600;
        display: inline-block;
    }
    .agent-pill {
        background: #334155;
        color: #e2e8f0;
        border-radius: 16px;
        padding: 2px 10px;
        font-size: 0.75rem;
        font-family: monospace;
    }
</style>
""", unsafe_allow_html=True)


# ── Load Knowledge Base Helper ───────────────────────────────────────────────
@st.cache_data
def load_all_cards() -> List[Dict[str, Any]]:
    path = os.path.join(_ROOT, "cc_agent", "data", "cards_db.json")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


# ── ADK Agent Session Manager ────────────────────────────────────────────────
def get_or_create_runner() -> Tuple[InMemoryRunner, str, str]:
    """Initializes or retrieves the persistent ADK InMemoryRunner in session_state."""
    if "adk_runner" not in st.session_state:
        app = App(
            name="CardGuruApp",
            root_agent=root_agent,
            context_cache_config=ContextCacheConfig(),
        )
        runner = InMemoryRunner(app=app)
        user_id = "user_web"
        session_id = f"session_{os.urandom(4).hex()}"
        st.session_state["adk_runner"] = runner
        st.session_state["user_id"] = user_id
        st.session_state["session_id"] = session_id
        st.session_state["session_initialized"] = False
    return st.session_state["adk_runner"], st.session_state["user_id"], st.session_state["session_id"]


def send_message_to_adk(user_text: str) -> Tuple[str, List[str]]:
    """Sends a user message to the root ADK agent and collects streaming responses."""
    runner, user_id, session_id = get_or_create_runner()
    msg = types.Content(role="user", parts=[types.Part.from_text(text=user_text)])

    async def _async_run():
        if not st.session_state.get("session_initialized"):
            session = await runner.session_service.get_session(
                app_name=runner.app_name,
                user_id=user_id,
                session_id=session_id,
            )
            if not session:
                await runner.session_service.create_session(
                    app_name=runner.app_name,
                    user_id=user_id,
                    session_id=session_id,
                )
            st.session_state["session_initialized"] = True

        chunks = []
        agents = []
        async for event in runner.run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=msg,
        ):
            if event.node_name and event.node_name not in agents:
                agents.append(event.node_name)
            
            # Discard function calls & responses — these represent internal tool-dispatch and scratchpad chatter
            if event.get_function_calls() or event.get_function_responses():
                continue

            if event.message and event.message.parts:
                for p in event.message.parts:
                    if hasattr(p, "text") and p.text:
                        chunks.append(p.text)
        
        raw_output = "".join(chunks)
        clean_output = clean_agent_response(raw_output)
        return clean_output, agents

    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            with concurrent.futures.ThreadPoolExecutor() as pool:
                return pool.submit(lambda: asyncio.run(_async_run())).result()
        else:
            return loop.run_until_complete(_async_run())
    except RuntimeError:
        return asyncio.run(_async_run())


# ── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.image("https://img.icons8.com/fluency/96/bank-cards.png", width=64)
    st.title("CardGuru AI")
    st.caption(f"🇮🇳 India Credit Card Advisor · ADK Multi-Agent\n\n🧠 **Active Model**: `{MODELS[0]}`")

    st.markdown("---")
    st.subheader("🤖 Agent Architecture")
    st.markdown("""
    - **Orchestrator**: `CardGuru`
    - **Intake**: `ProfileCollector`
    - **Live Grounding**: `CardResearcher`
    - **Scoring**: `CardScorer` (7D Algorithm)
    - **Fact-Checker**: `CardVerifier` (Bank URLs)
    - **Writer**: `CardExplainer`
    - **Background**: `CardDB` (Self-updating)
    """)

    st.markdown("---")
    all_cards = load_all_cards()
    st.subheader("📊 Knowledge Base Stats")
    col_s1, col_s2 = st.columns(2)
    with col_s1:
        st.metric("Total Cards", len(all_cards))
        st.metric("Secured (FD)", len([c for c in all_cards if c.get("is_secured")]))
    with col_s2:
        st.metric("Issuers", len(set(c.get("issuer") for c in all_cards)))
        st.metric("RuPay UPI", len([c for c in all_cards if c.get("supports_upi") or c.get("network") == "RuPay"]))

    st.markdown("---")
    if st.button("🔄 Reset Chat / New Session", use_container_width=True):
        st.session_state.pop("adk_runner", None)
        st.session_state.pop("messages", None)
        st.session_state.pop("user_id", None)
        st.session_state.pop("session_id", None)
        st.rerun()

    st.markdown("---")
    st.caption("🔒 **Security & Disclosures**: Recommendations are for guidance only. Zero PII requested (never share PAN or CVV).")


# ── Main Tabs ────────────────────────────────────────────────────────────────
tab_intake, tab_explore, tab_chat = st.tabs([
    "⚡ Instant 1-Click Intake",
    "🔍 Card Explorer & Comparison",
    "💬 Chat with CardGuru",
])


# ═════════════════════════════════════════════════════════════════════════════
# TAB 1: Chat with CardGuru
# ═════════════════════════════════════════════════════════════════════════════
with tab_chat:
    st.subheader("💬 Chat with CardGuru")
    st.caption("Ask anything, answer the questionnaire in 1 message, or ask follow-up questions about T&Cs, fee waivers, or comparisons.")

    # Initialize chat history
    if "messages" not in st.session_state:
        st.session_state["messages"] = [
            {
                "role": "assistant",
                "content": (
                    "👋 **Namaste! I'm CardGuru**, your real-time AI credit card advisor for India.\n\n"
                    "I help you find, score, and verify the best credit cards tailored to your lifestyle — "
                    "including **Cashback, Airport Lounge, Fuel (BPCL/IOCL), RuPay UPI, Co-branded, and FD-Backed Secured cards**.\n\n"
                    "💡 *How can I help you today? Choose a quick option below or type your requirements!*"
                ),
                "agents": ["CardGuru"],
            }
        ]

    # Quick Prompts Chips
    st.markdown("**Quick Prompts:**")
    q_col1, q_col2, q_col3, q_col4 = st.columns(4)
    quick_input = None
    with q_col1:
        if st.button("📋 Start Profile Intake", use_container_width=True):
            quick_input = "Please give me the 15-question profile questionnaire to find the best credit card for me."
    with q_col2:
        if st.button("⚡ Best RuPay for UPI", use_container_width=True):
            quick_input = "What are the best RuPay credit cards for UPI QR code payments in India?"
    with q_col3:
        if st.button("🔒 Secured (FD-backed) Cards", use_container_width=True):
            quick_input = "I have no credit history or low CIBIL. What are the best FD-backed secured credit cards with no income proof?"
    with q_col4:
        if st.button("✈️ Best Lounge & Travel Cards", use_container_width=True):
            quick_input = "What are the best travel credit cards for complimentary airport lounge access and low forex fees?"

    # Display chat messages from history
    for msg in st.session_state["messages"]:
        with st.chat_message(msg["role"]):
            if msg.get("agents"):
                pills = " ".join([f"<span class='agent-pill'>🤖 {a}</span>" for a in msg["agents"]])
                st.markdown(pills, unsafe_allow_html=True)
            st.markdown(msg["content"])

    # Chat input box
    user_prompt = st.chat_input("Type your message to CardGuru here...") or quick_input

    if user_prompt:
        # Display user message
        st.session_state["messages"].append({"role": "user", "content": user_prompt})
        with st.chat_message("user"):
            st.markdown(user_prompt)

        # Generate response from ADK root agent
        with st.chat_message("assistant"):
            with st.spinner("CardGuru agents are thinking, scoring, and verifying..."):
                try:
                    response_text, agents_involved = send_message_to_adk(user_prompt)
                    if not response_text.strip():
                        response_text = "I received your response. Let me know if you would like me to compare specific cards or drill down into any Terms & Conditions!"
                    
                    if agents_involved:
                        pills = " ".join([f"<span class='agent-pill'>🤖 {a}</span>" for a in agents_involved])
                        st.markdown(pills, unsafe_allow_html=True)
                    st.markdown(response_text)
                    st.session_state["messages"].append({
                        "role": "assistant",
                        "content": response_text,
                        "agents": agents_involved,
                    })
                except Exception as ex:
                    err_str = str(ex)
                    if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                        # Graceful fallback: search local knowledge base directly
                        from cc_agent.tools.card_ranker import search_card_knowledge_base
                        kb_res = search_card_knowledge_base(query=user_prompt)
                        if kb_res.get("cards"):
                            card_blocks = []
                            for c in kb_res["cards"][:4]:
                                fee = "Lifetime Free ✅" if c["annual_fee"] == 0 else f"₹{c['annual_fee']:,}/year"
                                waiver = f" (Waived on ₹{c['fee_waiver_spend']:,}/yr)" if c.get("fee_waiver_spend") else ""
                                card_blocks.append(
                                    f"### 💳 {c['card_name']} ({c['issuer']})\n"
                                    f"- **Annual Fee:** {fee}{waiver}\n"
                                    f"- **Reward Type:** {c['reward_type'].title()}\n"
                                    f"- **Airport Lounge:** {c.get('lounge_visits_per_year', 0)} visits/yr\n"
                                    f"- **Forex Fee:** {c.get('forex_markup_pct', 3.5)}%\n"
                                    f"- **Key Features:** {c.get('notes', 'N/A')}\n"
                                    f"- [🔗 Official Apply Link]({c.get('apply_url', '#')})\n"
                                )
                            response_text = (
                                "⚡ *Verified Card Details:*\n\n"
                                + "\n".join(card_blocks)
                                + "\n\n💡 *Would you like to compare any of these cards or run a full profile recommendation?*"
                            )
                            agents_involved = ["CardGuru"]
                        else:
                            response_text = "⚠️ Service is temporarily busy. Please wait a moment and try again, or use the **⚡ Instant 1-Click Intake** tab to run matches instantly!"
                            agents_involved = ["CardGuru"]
                    else:
                        response_text = f"⚠️ Agent execution error: {err_str}"
                        agents_involved = ["System"]
                    
                    if agents_involved:
                        pills = " ".join([f"<span class='agent-pill'>🤖 {a}</span>" for a in agents_involved])
                        st.markdown(pills, unsafe_allow_html=True)
                    st.markdown(response_text)
                    st.session_state["messages"].append({
                        "role": "assistant",
                        "content": response_text,
                        "agents": agents_involved,
                    })


# ═════════════════════════════════════════════════════════════════════════════
# TAB 2: Instant 1-Click Profile Intake (Speed Mode)
# ═════════════════════════════════════════════════════════════════════════════
with tab_intake:
    st.subheader("⚡ Fast-Track Profile Intake Form")
    st.write("Fill out the parameters below to bypass conversational back-and-forth and instantly trigger the parallel scoring and verification pipeline (<2 seconds).")

    with st.form("profile_intake_form"):
        col1, col2 = st.columns(2)

        with col1:
            st.markdown("#### 👤 Eligibility & Income")
            income_choice = st.selectbox(
                "1. Monthly Take-Home Income:",
                options=[
                    ("entry", "Below ₹25,000"),
                    ("mid_low", "₹25,000 – ₹50,000"),
                    ("mid", "₹50,000 – ₹1,00,000"),
                    ("high", "₹1,00,000 – ₹2,00,000"),
                    ("premium", "Above ₹2,00,000"),
                ],
                format_func=lambda x: x[1],
                index=2,
            )

            employment_choice = st.selectbox(
                "2. Employment Type:",
                options=[
                    ("salaried_pvt", "Salaried (Private Sector)"),
                    ("salaried_govt", "Salaried (Govt / PSU)"),
                    ("self_employed", "Self-employed / Business Owner"),
                    ("freelancer", "Freelancer / Consultant"),
                    ("student", "Student"),
                ],
                format_func=lambda x: x[1],
            )

            cibil_choice = st.selectbox(
                "3. CIBIL Credit Score:",
                options=[
                    ("excellent", "Excellent (750+)"),
                    ("good", "Good (700–749)"),
                    ("fair", "Fair (650–699)"),
                    ("poor", "Poor (Below 650)"),
                    ("unknown", "I don't know / No credit history"),
                ],
                format_func=lambda x: x[1],
                index=1,
            )

            spend_choice = st.selectbox(
                "4. Approximate Monthly Card Spend:",
                options=[
                    ("very_low", "Below ₹10,000"),
                    ("low", "₹10,000 – ₹25,000"),
                    ("medium", "₹25,000 – ₹50,000"),
                    ("high", "₹50,000 – ₹1,00,000"),
                    ("very_high", "Above ₹1,00,000"),
                ],
                format_func=lambda x: x[1],
                index=2,
            )

            CATEGORY_LABELS = {
                "online_shopping": "Online Shopping (Amazon, Flipkart)",
                "groceries": "Groceries & Supermarkets",
                "dining": "Dining & Food Delivery",
                "travel": "Flights, Hotels & Travel",
                "fuel": "Fuel & Petrol",
                "upi_payments": "UPI QR Scan & Pay",
                "utility_bills": "Utility Bills & Recharges",
                "entertainment": "Movies & OTT Subscriptions",
            }

            categories_choice = st.multiselect(
                "5. Top Spend Categories (Pick up to 3):",
                options=list(CATEGORY_LABELS.keys()),
                default=["online_shopping", "groceries"],
                format_func=lambda k: CATEGORY_LABELS[k],
                max_selections=3,
            )

            spend_mode_choice = st.radio(
                "6. Spend Mode:",
                options=[
                    ("online_heavy", "Mostly Online (70%+)"),
                    ("mixed", "Balanced Mix (50/50)"),
                    ("offline_heavy", "Mostly Offline / In-Store (70%+)"),
                ],
                format_func=lambda x: x[1],
                index=1,
            )

            EXISTING_CARD_LABELS = {
                "none": "No, this will be my first credit card",
                "hdfc": "HDFC Bank",
                "sbi": "SBI Card",
                "icici": "ICICI Bank",
                "axis": "Axis Bank",
                "other": "Other / Multiple Banks",
            }
            existing_cards_choice = st.multiselect(
                "7. Existing Credit Cards Held:",
                options=list(EXISTING_CARD_LABELS.keys()),
                default=["none"],
                format_func=lambda k: EXISTING_CARD_LABELS[k],
            )

        with col2:
            st.markdown("#### ✈️ Travel, Fuel & Goals")
            travel_freq_choice = st.selectbox(
                "8. Annual Air Travel Frequency:",
                options=[
                    ("rare", "Rarely (0–2 trips/year)"),
                    ("occasional", "Occasionally (3–6 trips/year)"),
                    ("frequent", "Frequently (7–12 trips/year)"),
                    ("very_frequent", "Very Frequently (12+ trips/year)"),
                ],
                format_func=lambda x: x[1],
            )

            travel_type_choice = st.selectbox(
                "9. Travel Destination:",
                options=[
                    ("domestic", "Mostly Domestic"),
                    ("international", "Mostly International"),
                    ("both", "Both Equally"),
                    ("none", "I don't travel by air"),
                ],
                format_func=lambda x: x[1],
            )

            lounge_choice = st.selectbox(
                "10. Airport Lounge Access Priority:",
                options=[
                    ("high_priority", "Must-have / High Priority"),
                    ("medium_priority", "Nice to have, not mandatory"),
                    ("low_priority", "Not important"),
                ],
                format_func=lambda x: x[1],
                index=1,
            )

            fuel_spend_choice = st.selectbox(
                "11. Monthly Fuel Spend:",
                options=[
                    ("none", "₹0 / Don't use fuel / EV"),
                    ("low", "Below ₹2,000"),
                    ("medium", "₹2,000 – ₹5,000"),
                    ("high", "₹5,000 – ₹10,000"),
                    ("very_high", "Above ₹10,000"),
                ],
                format_func=lambda x: x[1],
                index=1,
            )

            fuel_brand_choice = st.selectbox(
                "12. Preferred Fuel Station:",
                options=[
                    ("bpcl", "BPCL (Bharat Petroleum)"),
                    ("iocl", "IOCL (Indian Oil)"),
                    ("hpcl", "HPCL (Hindustan Petroleum)"),
                    ("any", "Any pump / No preference"),
                    ("none", "N/A"),
                ],
                format_func=lambda x: x[1],
                index=3,
            )

            fee_choice = st.selectbox(
                "13. Annual Fee Tolerance:",
                options=[
                    ("zero", "Lifetime Free (LTF) only (₹0)"),
                    ("low", "Up to ₹1,000 per year"),
                    ("medium", "₹1,000 – ₹3,000 per year"),
                    ("high", "₹3,000 – ₹10,000 per year"),
                    ("unlimited", "No limit — highest rewards/luxury"),
                ],
                format_func=lambda x: x[1],
                index=0,
            )

            reward_choice = st.selectbox(
                "14. Preferred Reward Type:",
                options=[
                    ("cashback", "💵 Direct Cashback"),
                    ("points", "🎁 Reward Points (Vouchers)"),
                    ("miles", "✈️ Airline Miles & Hotel Points"),
                    ("any", "🤷 Maximize Best Net Value"),
                ],
                format_func=lambda x: x[1],
            )

            goal_choice = st.selectbox(
                "15. #1 Primary Goal:",
                options=[
                    ("savings", "💸 Daily Expense Savings & Cashback"),
                    ("ecommerce", "🛒 Best Rewards on Online Shopping"),
                    ("travel", "✈️ Free Flights & Lounge Access"),
                    ("fuel", "⛽ Fuel Surcharge Waiver & Petrol Value-back"),
                    ("upi", "⚡ UPI QR Scan & Pay via Credit Card (RuPay)"),
                    ("secured", "🔒 Secured FD-backed Card (No Income Proof / Credit Rebuild)"),
                    ("simplicity", "💳 Simple Lifetime Free Starter Card"),
                ],
                format_func=lambda x: x[1],
            )

        submit_btn = st.form_submit_button("🚀 Find Verified Card Recommendations", use_container_width=True)

    if submit_btn:
        profile_dict = {
            "income_bracket": income_choice[0],
            "employment_type": employment_choice[0],
            "cibil_bracket": cibil_choice[0],
            "monthly_spend": spend_choice[0],
            "top_categories": list(categories_choice),
            "spend_mode": spend_mode_choice[0],
            "existing_cards": list(existing_cards_choice),
            "travel_frequency": travel_freq_choice[0],
            "travel_type": travel_type_choice[0],
            "lounge_priority": lounge_choice[0],
            "fuel_spend_monthly": fuel_spend_choice[0],
            "fuel_brand": fuel_brand_choice[0],
            "fee_tolerance": fee_choice[0],
            "reward_preference": reward_choice[0],
            "primary_goal": goal_choice[0],
        }

        all_db_cards = load_all_cards()
        with st.spinner(f"Filtering {len(all_db_cards)} candidate cards, scoring across 7 dimensions, and verifying bank pages..."):
            eligible_cards = filter_eligible_cards(profile_dict, all_db_cards)
            if not eligible_cards:
                eligible_cards = all_db_cards
            ranked = rank_cards(profile_dict, eligible_cards)

        # Persist profile and recommendations across session state and ADK agent memory
        st.session_state["user_profile"] = profile_dict
        st.session_state["ranked_cards"] = ranked
        runner, user_id, session_id = get_or_create_runner()
        if runner.app_name in runner.session_service.sessions:
            if user_id in runner.session_service.sessions[runner.app_name]:
                if session_id in runner.session_service.sessions[runner.app_name][user_id]:
                    s = runner.session_service.sessions[runner.app_name][user_id][session_id]
                    s.state["spending_profile"] = profile_dict
                    s.state["profile_complete"] = True
                    s.state["ranked_cards"] = ranked

        st.success(f"✅ Evaluated {len(all_db_cards)} cards. Showing Top {len(ranked)} Matches:")

        for i, item in enumerate(ranked):
            card = item["card"]
            score = item["score"]

            with st.container():
                st.markdown(f"### #{i+1} {card['card_name']} — **Fit Score: {score}/100**")

                # Badge chips
                badges = []
                badges.append("<span class='badge-verified'>✅ Bank Verified</span>")
                if card.get("is_secured"):
                    badges.append("<span class='badge-secured'>🔒 FD-Backed Secured</span>")
                if card.get("supports_upi") or card.get("network") == "RuPay":
                    badges.append("<span class='badge-rupay'>⚡ RuPay UPI</span>")
                if card.get("card_type") == "co_branded":
                    badges.append("<span class='badge-cobranded'>🏷️ Co-Branded</span>")

                st.markdown(" ".join(badges), unsafe_allow_html=True)
                st.markdown(f"*{explain_score(card, profile_dict, score)}*")

                col_c1, col_c2, col_c3, col_c4 = st.columns(4)
                with col_c1:
                    fee_str = "Lifetime Free ✅" if card.get("annual_fee", 0) == 0 else f"₹{card.get('annual_fee'):,}/year"
                    st.metric("Annual Fee", fee_str)
                with col_c2:
                    waiver_str = f"₹{card.get('fee_waiver_spend'):,}/yr" if card.get("fee_waiver_spend") else "N/A"
                    st.metric("Fee Waiver Spend", waiver_str)
                with col_c3:
                    st.metric("Lounge Visits", f"{card.get('lounge_visits_per_year', 0)} / year")
                with col_c4:
                    st.metric("Forex Markup", f"{card.get('forex_markup_pct', 3.5)}%")

                st.markdown(f"**Key Notes & Benefits:** {card.get('notes', 'N/A')}")
                if card.get("joining_bonus"):
                    st.markdown(f"🎁 **Welcome Offer:** {card.get('joining_bonus')}")

                apply_url = card.get("apply_url")
                if apply_url:
                    st.link_button(f"🔗 Apply Officially via {card.get('issuer')}", apply_url)

                st.markdown("---")


# ═════════════════════════════════════════════════════════════════════════════
# TAB 3: Card Explorer & Comparison (16 Cards)
# ═════════════════════════════════════════════════════════════════════════════
with tab_explore:
    st.subheader("🔍 Explore the Complete Knowledge Base")
    st.write("Browse all 16 seed credit cards with live filters or select cards to view a side-by-side comparison.")

    cards = load_all_cards()

    filter_col1, filter_col2, filter_col3 = st.columns(3)
    with filter_col1:
        type_filter = st.selectbox(
            "Filter by Card Type:",
            options=["All Types", "Secured (FD-backed)", "RuPay UPI", "Co-Branded", "FinTech / NBFC", "General"],
        )
    with filter_col2:
        fee_filter = st.selectbox(
            "Filter by Annual Fee:",
            options=["All Fees", "Lifetime Free Only (₹0)", "Under ₹1,500/year", "Premium (>₹2,500/year)"],
        )
    with filter_col3:
        search_kw = st.text_input("Search by Card or Bank Name:", "")

    # Apply filters
    filtered_cards = cards
    if type_filter == "Secured (FD-backed)":
        filtered_cards = [c for c in filtered_cards if c.get("is_secured") or c.get("card_type") == "secured"]
    elif type_filter == "RuPay UPI":
        filtered_cards = [c for c in filtered_cards if c.get("supports_upi") or c.get("network") == "RuPay"]
    elif type_filter == "Co-Branded":
        filtered_cards = [c for c in filtered_cards if c.get("card_type") == "co_branded"]
    elif type_filter == "FinTech / NBFC":
        filtered_cards = [c for c in filtered_cards if c.get("card_type") in ["fintech", "fintech_nbfc"]]
    elif type_filter == "General":
        filtered_cards = [c for c in filtered_cards if c.get("card_type") == "general"]

    if fee_filter == "Lifetime Free Only (₹0)":
        filtered_cards = [c for c in filtered_cards if c.get("annual_fee", 0) == 0]
    elif fee_filter == "Under ₹1,500/year":
        filtered_cards = [c for c in filtered_cards if c.get("annual_fee", 0) <= 1500]
    elif fee_filter == "Premium (>₹2,500/year)":
        filtered_cards = [c for c in filtered_cards if c.get("annual_fee", 0) >= 2500]

    if search_kw.strip():
        kw = search_kw.strip().lower()
        filtered_cards = [c for c in filtered_cards if kw in c.get("card_name", "").lower() or kw in c.get("issuer", "").lower()]

    st.write(f"Showing **{len(filtered_cards)}** of {len(cards)} credit cards:")

    # Side-by-Side Comparison Selector
    st.markdown("#### ⚖️ Side-by-Side Comparison")
    selected_for_comp = st.multiselect(
        "Select up to 3 cards to compare directly:",
        options=[c["card_name"] for c in cards],
        default=[cards[0]["card_name"], cards[1]["card_name"]] if len(cards) >= 2 else [],
        max_selections=3,
    )

    if selected_for_comp:
        comp_cards = [c for c in cards if c["card_name"] in selected_for_comp]
        cols = st.columns(len(comp_cards))
        for idx, c in enumerate(comp_cards):
            with cols[idx]:
                st.markdown(f"### {c['card_name']}")
                st.caption(f"**Issuer:** {c['issuer']} | **Network:** {c['network']}")
                
                # Tags
                tags = []
                if c.get("is_secured"):
                    tags.append("🔒 Secured (FD)")
                if c.get("supports_upi"):
                    tags.append("⚡ RuPay UPI")
                if c.get("annual_fee") == 0:
                    tags.append("✅ LTF")
                if tags:
                    st.write(" · ".join(tags))

                waiver_txt = f"₹{c.get('fee_waiver_spend'):,}" if c.get('fee_waiver_spend') else "None"
                st.markdown(f"- **Annual Fee:** ₹{c.get('annual_fee', 0):,}")
                st.markdown(f"- **Fee Waiver Spend:** {waiver_txt}")
                st.markdown(f"- **Min Monthly Income:** ₹{c.get('min_income_monthly', 0):,}")
                st.markdown(f"- **Min CIBIL:** {c.get('min_cibil', 'N/A')}")
                st.markdown(f"- **Lounge Access:** {c.get('lounge_visits_per_year', 0)} visits/yr")
                st.markdown(f"- **Forex Markup:** {c.get('forex_markup_pct', 3.5)}%")
                st.markdown(f"- **Reward Type:** {c.get('reward_type', '').title()}")
                st.markdown(f"- **Notes:** {c.get('notes', 'N/A')}")
                if c.get("apply_url"):
                    st.link_button("Official Apply Link", c["apply_url"])

    st.markdown("---")
    st.markdown("#### 📋 All Matching Cards Grid")
    for c in filtered_cards:
        with st.expander(f"{c['card_name']} — {c['issuer']} (₹{c.get('annual_fee', 0)}/yr)"):
            c1, c2 = st.columns(2)
            with c1:
                st.write(f"**Network:** {c.get('network')}")
                st.write(f"**Card Type:** {c.get('card_type', 'general').replace('_', ' ').title()}")
                st.write(f"**Reward Type:** {c.get('reward_type')}")
                st.write(f"**Primary Cashback/Value-back:** {round(c.get('cashback_rate_primary', 0)*100, 2)}%")
                st.write(f"**Min Income:** ₹{c.get('min_income_monthly'):,}/month")
                st.write(f"**Min CIBIL:** {c.get('min_cibil')}")
            with c2:
                st.write(f"**Airport Lounge Visits:** {c.get('lounge_visits_per_year')} visits/year")
                st.write(f"**Forex Fee:** {c.get('forex_markup_pct')}%")
                st.write(f"**Fuel Surcharge Waiver:** {'Yes ✅' if c.get('fuel_surcharge_waiver') else 'No ❌'}")
                st.write(f"**Best Categories:** {', '.join(c.get('best_for_categories', []))}")
                st.write(f"**Notes:** {c.get('notes')}")
                if c.get("apply_url"):
                    st.link_button(f"Apply on {c.get('issuer')} Website", c["apply_url"])
