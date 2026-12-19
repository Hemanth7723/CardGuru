# 🏛️ System Architecture: India Credit Card Recommender

Built using the **Google Agent Development Kit (ADK)** in Python with **LiteLLM / OpenRouter / Google Gemini**, **Universal Live Web Search**, and a modular multi-agent topology.

---

## 1. High-Level Agent Topology & Execution Models

The system supports two complementary execution flows based on the operational need:

### A. Intent-Based Routing (Direct Inquiry vs. Full Intake)

```
[User Query] ──▶ [CardGuru Orchestrator]
                      │
                      ├── [Route A: Direct Card / Bank Inquiry] (e.g. "Cheq credit card", "Axis cards")
                      │     ├── search_card_knowledge_base (Token search in 133-card DB)
                      │     └── [Fallback if not in DB] ──▶ search_web_for_card (Live Web Search)
                      │     └── Returns crisp, direct credit card specifications (Zero filler/questionnaire)
                      │
                      └── [Route B: Recommendation Request] (e.g. "Recommend a card for me")
                            ├── [ProfileCollector] (All 15 questions in 1 turn)
                            ├── [execute_parallel_pipeline]
                            │     ├── Seed DB Filter & 7-Dimension Python Scoring (<5ms)
                            │     └── Async Concurrent Official Bank Verification (asyncio.gather ~1.5s)
                            ├── [CardExplainer] ──▶ Verified Recommendation Report
                            └── [CardDB Background Worker] ──▶ Atomic DB updates & audit logging
```

---

## 2. Agent Responsibilities & Delegation Matrix

| Agent | Name | Model | Mode | Primary Responsibility |
|---|---|---|---|---|
| **Orchestrator** | `CardGuru` | `AGENT_MODEL` (Centralized) | Interactive | Analyzes intent (Route A vs Route B vs Route C), manages tools, and handles direct inquiries. |
| **Profile Agent** | `ProfileCollector` | `AGENT_MODEL` (Centralized) | Interactive | Walks the user through the 15-question intake in 1 turn. |
| **Research Agent** | `CardResearcher` | `AGENT_MODEL` (Centralized) | Tool-Assisted | Live web card search and scraping from trusted financial portals (CardExpert, CardInsider, PaisaBazaar). |
| **Scoring Agent** | `CardScorer` | `AGENT_MODEL` (Centralized) | Computational | Filters eligibility (income & CIBIL) and ranks candidates using a 7-factor weighted algorithm. |
| **Validator Agent** | `CardVerifier` | `AGENT_MODEL` (Centralized) | Verification | Gated on 20+ official bank domains. Retries failed HTTP requests up to 3 times, downloads and parses T&C documents (PDF, DOCX, XLSX), and assigns verification verdicts (`CONFIRMED`, `CORRECTED`, `DISCREPANCY`, `UNVERIFIED`). |
| **Explainer Agent** | `CardExplainer` | `AGENT_MODEL` (Centralized) | Presentation | Synthesizes verified data into clean comparisons, highlights critical T&C clauses (APRs, caps, exclusions), and shows verification badges. |
| **KB Updater Agent**| `CardDB` | `AGENT_MODEL` (Centralized) | Background | Runs **asynchronously** after the user conversation ends. Diffs verified card data against `cards_db.json`, writes atomic patches, adds complete new cards, and records audit trails in `cards_db_changelog.jsonl`. |

---

## 3. Knowledge Base Universe (133 Verified Cards)

Every major commercial bank in India maintains **at least 10 cards** in `cards_db.json`:
- **HDFC Bank**: 10 cards
- **SBI Card**: 10 cards
- **ICICI Bank**: 10 cards
- **Axis Bank**: 10 cards (+1 co-branded Kiwi)
- **Kotak Mahindra Bank**: 10 cards
- **Bank of Baroda (BOBCARD)**: 10 cards
- **IndusInd Bank**: 10 cards
- **IDFC FIRST Bank**: 10 cards
- **Yes Bank**: 10 cards (+2 co-branded Uni, Freo)
- **AU Small Finance Bank**: 6 cards (including CheQ AU Credit Card)
- **Federal Bank**: 5 cards (+3 co-branded Fi, OneCard, Scapia)
- **American Express India**: 5 cards (Complete consumer lineup)
- **RBL Bank**: 4 cards (+1 co-branded LazyPay)
- **HSBC India**: 4 cards (Complete retail portfolio)
- **City Union Bank (CUB)**: 3 cards
- **Utkarsh Small Finance Bank**: 3 cards
- **Suryoday Small Finance Bank**: 2 cards
- **Fintech Partner Issuances**: 13 cards

---

## 4. Shared State Flow in ADK Session

```python
session_state = {
    # Step 1: Profile Collector
    "spending_profile": {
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
        "primary_goal": "travel"
    },
    "question_index": 15,
    "profile_complete": True,

    # Step 2: Research Agent / Knowledge Base
    "live_card_data": [ ... candidate cards from cards_db.json or web ... ],

    # Step 3: Scoring Agent
    "ranked_cards": [ ... 5-8 cards ranked 0-100 by weighted algorithm ... ],

    # Step 4: Validator Agent
    "validation_results": [
        {
            "card_name": "Axis Atlas",
            "attribute": "annual_fee",
            "claimed_value": 5000,
            "official_value": 5000,
            "verdict": "CONFIRMED",
            "official_url": "https://www.axisbank.com/...",
            "notes": "Verified from MITC schedule"
        }
    ],

    # Step 5: Explainer Agent
    "recommendation_report": "... markdown report presented to user ..."
}
```

---

## 5. Caching and App Configuration

To eliminate uncached prompt overhead and resolve agent handoff warnings:
- Wrapped in `google.adk.apps.App` with `name="CardGuruApp"`.
- Configured with `ContextCacheConfig()` to maintain distinct context caches across sub-agent transfers.
- Native async session initialization via `await runner.session_service.create_session(...)`.
