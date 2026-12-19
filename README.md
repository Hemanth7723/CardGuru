# 💳 India Credit Card Recommender Agent

An enterprise-ready **multi-agent AI advisor** built with the [Google Agent Development Kit (ADK)](https://adk.dev) and **Google Gemini** for recommending credit cards tailored to Indian consumers.

The system performs intelligent profiling, scrapes live web data, verifies terms against official bank documents (PDF/DOCX/XLSX), presents transparent recommendations with verification badges, and silently maintains its local knowledge base in the background.

It natively supports **133+ verified credit cards** across all categories:
- 💳 **Cashback & Shopping Cards** (Amazon Pay ICICI, SBI Cashback, HDFC Millennia, Flipkart Axis)
- 🔒 **Secured / FD-Backed Cards** (IDFC FIRST WOW!, OneCard FD, Suryoday, Utkarsh — 100% approval, ₹0 income proof, 0 CIBIL)
- ⚡ **RuPay UPI Cards** (Tata Neu Infinity & Plus, Snap RuPay, Kiwi Axis, Jupiter Edge — scan-and-pay merchant QR with credit rewards)
- 🏷️ **Co-branded Cards** (Airtel Axis, Swiggy HDFC, BPCL SBI Octane, IndianOil RBL, IRCTC BoB)
- ✈️ **Travel & Premium Cards** (Axis Atlas, HDFC Regalia Gold, Scapia Federal, Amex Platinum Travel)
- 🏦 **FinTech / Small Finance Bank Cards** (CheQ AU, Uni NX Wave, Fi-Federal, Niyo Global, Slice, Freo Yes, Step UP)

---

## 🌟 Key Features

- 🎯 **Intelligent Intent-Based Routing**:
  - **Route A (Direct Inquiry)**: Immediate answers for specific card or bank inquiries (e.g., *"What cards does Axis offer?"*, *"Cheq credit card"*). Zero unwanted filler or unsolicited questionnaires.
  - **Route B (Personalized Recommendation)**: 15-question intake in a single turn, fast parallel scoring and bank verification, followed by a complete recommendation report.
  - **Route C (Follow-Up & Maintenance)**: Explains terms, clears doubts, and triggers background knowledge base auditing.
- 🌐 **Live Web Search & Scraping**: Built-in universal search tool ([`search_web_for_card`](file:///e:/cc_recom_agent/cc_agent/tools/web_scraper.py)) that searches the live web for newly released cards without relying on provider-locked APIs.
- ⚖️ **7-Dimension Weighted Scoring Engine**: Ranks candidate cards across category match, spend volume fit, fee feasibility, reward currency, travel perks, fuel perks, and eligibility.
- 🛡️ **Official Bank Document Validator**: Verifies card claims directly against 20+ official bank and issuer domains with automatic 3-attempt retry logic and native PDF/DOCX/Excel parsing.
- 🗄️ **Comprehensive 133-Card Database**: Every major Indian bank (HDFC, SBI, ICICI, Axis, Kotak, BOBCARD, IndusInd, IDFC FIRST, Yes Bank) features **at least 10 cards**, plus extensive coverage of AU Small Finance Bank, Federal Bank, American Express, RBL, HSBC, CUB, Utkarsh, Suryoday, and top fintech partners.
- 🔄 **Post-Session Background Knowledge Base Updater**: Asynchronous sub-agent (`CardDB`) diffs session-discovered card terms and atomically updates `cards_db.json` with audit logging in `cards_db_changelog.jsonl`.
- ⚡ **Gemini Model Failover**: Tries the ordered Gemini model list automatically when a model is unavailable, deprecated, or quota-limited.

---

## 🏗️ Multi-Agent Architecture

```
Orchestrator Agent (CardGuru / root_agent)
│
├── 1. Profile Agent (ProfileCollector)     — 15-question intake, builds spending profile
├── 2. Research Agent (CardResearcher)      — Web search + CardInsider/CardExpert scraping
├── 3. Scoring Agent (CardScorer)           — 7-dimension weighted fit algorithm
├── 4. Validator Agent (CardVerifier)       — Official bank site verification & PDF/DOCX parsing
├── 5. Explainer Agent (CardExplainer)      — Recommendation report with T&C disclosures
└── 6. KB Updater Agent (CardDB)            — [Background] Updates cards_db.json after session
```

---

## 📁 Repository Structure

```
e:\cc_recom_agent\
│
├── cc_agent/
│   ├── agent.py                      ← Orchestrator (CardGuru root_agent)
│   ├── config.py                     ← Centralized model configuration & normalizer
│   ├── __init__.py
│   │
│   ├── data/
│   │   ├── cards_db.json             ← 133 verified credit cards (22-field schema)
│   │   └── question_bank.json        ← 15-question intake bank
│   │
│   ├── sub_agents/
│   │   ├── profile_agent.py          ← Conversational 15-question intake
│   │   ├── research_agent.py         ← Web search & scraping (CardInsider, CardExpert)
│   │   ├── scoring_agent.py          ← Eligibility filtering & weighted scoring
│   │   ├── validator_agent.py        ← Official bank & document verification (PDF/DOCX/XLSX)
│   │   ├── explainer_agent.py        ← Recommendation presentation with T&C highlights
│   │   ├── kb_updater_agent.py       ← Post-session background DB maintenance
│   │   └── __init__.py
│   │
│   ├── tools/
│   │   ├── session_state.py          ← Centralized ADK session state helpers
│   │   ├── card_ranker.py            ← 7-factor scoring & token-based search algorithm
│   │   ├── eligibility_checker.py    ← Income and CIBIL score checks
│   │   ├── web_scraper.py            ← Live web search & trusted portal scraper
│   │   ├── official_fetcher.py       ← 3-retry HTTP fetcher for official bank domains
│   │   ├── document_reader.py        ← PDF, DOCX, Excel, and CSV parser
│   │   ├── validation_store.py       ← Verdict persistence (CONFIRMED, CORRECTED, etc.)
│   │   ├── db_updater.py             ← Atomic JSON patcher & changelog logger
│   │   └── parallel_pipeline.py      ← Fast parallel scoring & verification
│   │
├── docs/
│   ├── ARCHITECTURE.md               ← Detailed multi-agent technical specification
│   ├── PLAN.md                       ← Master build plan & system roadmap
│   ├── QUESTION_BANK.md              ← Comprehensive question bank guide
│   └── SKILL.md                      ← Reusable Antigravity agent skill
│
├── tests/
│   ├── conftest.py
│   ├── test_config.py                ← Centralized model normalizer & priority tests
│   ├── test_scoring.py               ← Scoring & eligibility test suite
│   ├── test_tools.py                 ← Session state & search tests
│   ├── test_validator.py             ← Official fetcher, document parser, & verdict tests
│   ├── test_parallel_pipeline.py     ← Parallel execution pipeline tests
│   └── test_db_updater.py            ← DB patcher, diff engine, & changelog tests
│
├── streamlit_app.py                  ← Full-featured interactive Streamlit web UI
├── pyproject.toml
├── requirements.txt
├── .env.example
└── README.md
```

---

## 🚀 Getting Started

### 1. Prerequisites

- Python 3.11+
- A Gemini API key from **[Google AI Studio](https://aistudio.google.com/app/apikey)**

### 2. Installation & Virtual Environment Setup

```bash
# Clone or navigate to the project directory
cd e:\cc_recom_agent

# Create a Python virtual environment
python -m venv .venv

# Activate the virtual environment:
# ── Windows Command Prompt (cmd.exe):
.venv\Scripts\activate.bat

# ── Windows PowerShell:
.\.venv\Scripts\Activate.ps1

# ── macOS / Linux (bash/zsh):
source .venv/bin/activate

# Install dependencies into virtual environment
pip install -r requirements.txt
```

### 3. Environment Configuration

```bash
cp .env.example .env
```

Edit `.env`:

```env
# Keep the API key here. The ordered Gemini model list lives in cc_agent/api_model_config.py.
GEMINI_API_KEY=your_gemini_api_key_here
```

Edit `MODELS` in `cc_agent/api_model_config.py` to choose the ordered Gemini
models. The default order is:

```python
[
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
    "gemini-4-neon",
    "gemini-4-carbon",
]
```

Each request starts with the first model and moves to the next one when the
provider returns access (401/403), deprecated/not-found (404), quota/rate
limit (429), or transient gateway errors.

### 4. Running the Chatbot & Streamlit Web UI

```bash
# Launch the interactive Streamlit Web UI
streamlit run streamlit_app.py
```

### 5. Running Tests

```bash
python -m pytest tests/ -v
# 81 passed in ~1.5s
```

---

## 🛡️ Compliance & Safety Guardrails

- **Zero PII Exposure**: The bot explicitly prohibits and never requests PAN, Aadhaar, CVV, or full bank account numbers.
- **Official Source Verification**: Critical attributes like annual fees, milestone waiver spends, and forex fees are checked against official bank sources with citation links.
- **Clear Disclaimers**: All recommendations are classified as financial advisory assistance and not formal credit underwriting or financial advice.
