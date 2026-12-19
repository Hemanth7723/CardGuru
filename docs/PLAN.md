# 🏦 India Credit Card Recommender — Master Build Plan & Architecture

> **Framework**: Google ADK (Python) · **LLM Providers**: OpenRouter / Google Gemini / LiteLLM · **Search**: Universal Web Search & Grounding  
> **Workspace**: `e:\cc_recom_agent` · **Knowledge Base**: 133 Verified Cards · **Test Suite**: 81 Passing Tests

---

## 📐 End-to-End Multi-Agent Architecture

```mermaid
flowchart TD
    U([👤 User]) -->|Conversation Turn| OA

    subgraph ADK Multi-Agent System
        OA["🧠 Orchestrator Agent\n(CardGuru / root_agent)\n— greets, manages flow,\n  delegates to specialists"]
        
        PA["📋 Profile Agent\n(ProfileCollector)\n— 15-question intake,\n  builds spending_profile dict"]
        
        RA["🔍 Research Agent\n(CardResearcher)\n— CardInsider, CardExpert,\n  PaisaBazaar, Google Search"]
        
        SCA["⭐ Scoring Agent\n(CardScorer)\n— 7-dimension weighted fit\n  ranks cards 0-100"]
        
        VA["🛡️ Validator Agent\n(CardVerifier)\n— 15 official bank sites (≤3 retries)\n  PDF/DOCX/XLSX MITC & T&C parser\n  assigns CONFIRMED/CORRECTED"]
        
        EXA["💬 Explainer Agent\n(CardExplainer)\n— verified comparison table,\n  T&C warnings, apply links"]

        KBA["🔄 KB Updater Agent\n(CardDB / Background)\n— diffs verified terms,\n  atomic writes cards_db.json,\n  logs changelog.jsonl"]
    end

    OA --> PA
    PA -->|spending_profile| OA
    OA --> RA
    RA -->|live_card_data| OA
    OA --> SCA
    SCA -->|ranked_cards| OA
    OA --> VA
    VA -->|validated_cards| OA
    OA --> EXA
    EXA -->|final_verified_report| U

    EXA -.->|Post-session trigger| KBA
    KBA -->|atomic update| DB[(cards_db.json)]
    KBA -->|append audit| LOG[(changelog.jsonl)]
```

---

## 📁 Complete Project Directory Structure

```
e:\cc_recom_agent\
│
├── README.md                          ← Project overview & quickstart
├── pyproject.toml                     ← Package metadata & dependencies
├── requirements.txt                   ← Pinned project dependencies
├── .env.example                       ← Environment variable template
│
├── cc_agent/                          ← ADK multi-agent package
│   ├── __init__.py
│   ├── agent.py                       ← root_agent definition (CardGuru Orchestrator)
│   │
│   ├── sub_agents/
│   │   ├── __init__.py
│   │   ├── profile_agent.py           ← 15-question conversational intake agent
│   │   ├── research_agent.py          ← Web research agent (CardInsider, CardExpert)
│   │   ├── scoring_agent.py           ← 7-factor weighted scoring & ranking agent
│   │   ├── validator_agent.py         ← Official bank site & document verification agent
│   │   ├── explainer_agent.py         ← Transparent recommendation report agent
│   │   └── kb_updater_agent.py        ← Background database maintenance agent
│   │
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── session_state.py           ← Cross-agent state management tools
│   │   ├── card_ranker.py             ← Multi-factor scoring algorithm tool
│   │   ├── eligibility_checker.py     ← Income & CIBIL score gating tool
│   │   ├── web_scraper.py             ← Scrapes CardInsider, CardExpert, PaisaBazaar
│   │   ├── official_fetcher.py        ← 3-retry HTTP fetcher for official bank domains
│   │   ├── document_reader.py         ← PDF, Word DOCX, and Excel XLSX parser
│   │   ├── validation_store.py        ← Verdict logging & T&C session store
│   │   ├── db_updater.py              ← Atomic JSON patcher & changelog logger
│   │   └── parallel_pipeline.py       ← High-speed parallel evaluation & verification pipeline
│   │
│   └── data/
│       ├── cards_db.json              ← Seed knowledge base of Indian credit cards
│       ├── cards_db_changelog.jsonl   ← Append-only changelog audit trail
│       └── question_bank.json         ← Structured 15-question profile schema
│
├── docs/
│   ├── ARCHITECTURE.md                ← Comprehensive technical specification
│   ├── PLAN.md                        ← Master build plan & system roadmap
│   ├── QUESTION_BANK.md               ← Detailed 15-question intake documentation
│   └── SKILL.md                       ← Antigravity reusable skill definition
│
└── tests/
    ├── conftest.py
    ├── test_scoring.py                ← 12 scoring & eligibility unit tests
    ├── test_tools.py                  ← Session state tool unit tests
    ├── test_validator.py              ← 20 official fetcher & document reader tests
    └── test_db_updater.py             ← Atomic diff & patch verification tests
```

---

## 🎯 Scoring Algorithm Weights (7 Dimensions)

| Dimension | Weight | Target Criteria |
|---|---|---|
| `category_match` | **25%** | Card reward acceleration alignment with user's top 3 spend categories |
| `monthly_spend_fit` | **20%** | Expected reward return vs. fee overhead based on monthly spend |
| `fee_feasibility` | **15%** | Likelihood of organic spend crossing the annual fee reversal milestone |
| `reward_type_match` | **15%** | Cashback vs. reward points vs. airline miles alignment |
| `travel_perks_fit` | **10%** | Complimentary lounge visits, guest allowances, and forex markup rates |
| `fuel_benefit_fit` | **8%** | 1% fuel surcharge waiver and oil company co-branding (BPCL, IOCL, HPCL) |
| `eligibility_match` | **7%** | Minimum income threshold and CIBIL credit score clearance |

---

## 🛡️ Official Bank Verification & Resilience Specification

### 1. Approved Official Domains
Only official bank domains are queried by `CardVerifier`:
`hdfcbank.com`, `sbicard.com`, `icicibank.com`, `axisbank.com`, `kotak.com`, `indusind.com`, `rblbank.com`, `idfcfirstbank.com`, `aubank.in`, `federalbank.co.in`, `yesbank.in`, `sc.com`, `hsbc.co.in`, `americanexpress.com`, `scapia.com`, `rbi.org.in`.

### 2. Retry Mechanics
- **Max Retries**: 3 attempts per URL.
- **Back-off Intervals**: 1s → 2s → 4s.
- **Bot Mitigation**: Rotates User-Agent headers across Chrome, Safari, and Firefox.
- **Fail-Safe**: If an official page is unreachable after 3 attempts, the card is marked `UNVERIFIED` with a user-facing warning rather than halting the recommendation pipeline.

### 3. Document Parsing Engine
- **PDF**: `pdfplumber` (primary) + `PyPDF2` (fallback) for multi-column MITC terms.
- **DOCX**: `python-docx` for clauses and tables.
- **XLSX / XLS / CSV**: `pandas` + `openpyxl` / `xlrd` for fee schedules.
- **Keyword Proximity**: Uses `section_hint` targeting (`"annual fee"`, `"interest rate"`, `"lounge"`, `"forex"`, `"fuel"`) to extract relevant clauses without exceeding LLM context windows.

---

## ⚡ High-Speed Execution & Latency Optimizations

To ensure sub-3 second responses and zero conversational lag:
1. **Single-Turn Intake Questionnaire**: All 15 questions presented in 1 organized prompt instead of 8+ interactive round-trips.
2. **Parallel Pipeline (`execute_parallel_pipeline`)**: Evaluates, filters, ranks, and concurrently verifies top cards using `asyncio.gather`.
3. **Concurrent Bank Verification**: Official bank page validation runs in parallel across candidates rather than sequentially.
4. **Post-Session Background Updates**: Database diffing and changelog writes run completely asynchronously without blocking the user.

---

## 🔄 Background Knowledge Base Maintenance

The `CardDB` agent runs silently after the user interaction ends:
1. **Diff Engine**: Pinpoints field-level discrepancies (`numeric_drift`, `list_changed`, `was_null_now_set`).
2. **Atomic Writes**: Uses `tempfile.mkstemp` and `os.replace` to prevent corrupted JSON writes.
3. **Audit Logging**: Appends structured JSON lines to `cards_db_changelog.jsonl` recording event timestamp, card ID, modified fields, reason, and source URL.

