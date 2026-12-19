---
name: cc-recommender-india
description: |
  Comprehensive skill for orchestrating, maintaining, and deploying the India
  Credit Card Recommender Agent using Google ADK. Covers 15-question intake
  profiling, multi-source web research (CardInsider, CardExpert), official
  bank document validation (PDF/DOCX/XLSX), transparent explanations, and
  post-session background database maintenance.
---

# India Credit Card Recommender — Agent Skill Guide

## Overview

This skill guides you through the full operational lifecycle of the **multi-agent credit card recommendation system** for Indian consumers built with the **Google Agent Development Kit (ADK)** and **Gemini 3.8 Flash**.

### Key System Capabilities
1. **Interactive 15-Question Profiling**: Extracts demographic eligibility, categorized spending habits, travel lifestyle, fuel brands, fee tolerance, and core financial objectives.
2. **Deep Web Research**: Fetches live offers from high-authority Indian portals: **CardInsider**, **CardExpert**, **PaisaBazaar**, **BankBazaar**, etc.
3. **Multi-Factor Fit Scoring**: Dynamically calculates suitability across 7 key weighting pillars.
4. **Official Document & Bank Validation**: Cross-checks scraped attributes against 15 approved bank domains (`hdfcbank.com`, `sbicard.com`, etc.) with up to 3 automatic retries and native parsing for **PDFs**, **Word DOCX**, and **Excel sheets**.
5. **Audited Explanations**: Generates transparent comparison matrices with explicit T&C disclosures (APR interest rates, exclusions, waiver rules) and verification badges (✅, ⚠️, ❌).
6. **Asynchronous KB Maintenance**: Silently diffs, patches, and logs discovered card terms to `cards_db.json` and `cards_db_changelog.jsonl` after the user interaction completes.

---

## Prerequisites & Installation

```bash
# Core framework & multi-model dependencies
pip install google-adk google-genai litellm openai mcp httpx beautifulsoup4 pydantic python-dotenv pytest

# Document & spreadsheet parsing
pip install pdfplumber PyPDF2 python-docx pandas openpyxl xlrd
```

Environment variables (`.env`):
```env
# Centralized Model Selection (supports OpenRouter, Gemini, OpenAI, Claude)
DEFAULT_MODEL=openrouter/free

# OpenRouter Key & Model
OPENROUTER_API_KEY=your-openrouter-key-here
OPENROUTER_MODEL=openrouter/free

# Google Gemini API Key
GEMINI_API_KEY=your-gemini-api-key-here
GEMINI_MODEL=gemini-3.1-flash-lite
```

---

## Agent Pipeline Matrix

```
Orchestrator Agent (CardGuru / root_agent)
├── 1. Profile Agent (ProfileCollector)     — 15-question intake
├── 2. Research Agent (CardResearcher)      — CardInsider / CardExpert research
├── 3. Scoring Agent (CardScorer)           — 7-dimension weighted fit algorithm
├── 4. Validator Agent (CardVerifier)       — Official bank site verification & PDF/DOCX parsing
├── 5. Explainer Agent (CardExplainer)      — Recommendation report with T&C disclosures
└── 6. KB Updater Agent (CardDB)            — [Background] Updates cards_db.json after session
```

---

## Scoring Dimension Weights

| Dimension | Weight | Description |
|---|---|---|
| `category_match` | **25%** | Card reward acceleration alignment with user's top 3 spend categories |
| `monthly_spend_fit`| **20%** | Annualized reward value vs. card fee overhead |
| `fee_feasibility` | **15%** | Probability of reaching milestone spend to waive annual fee |
| `reward_type_match`| **15%** | Direct cashback vs. reward points vs. airline miles preference |
| `travel_perks_fit` | **10%** | Domestic/international lounge access & foreign currency markup (forex) |
| `fuel_benefit_fit` | **8%** | 1% surcharge waiver and brand loyalty (BPCL, IOCL, HPCL) |
| `eligibility_match`| **7%** | Income bracket and CIBIL credit score threshold clearance |

---

## Official Bank Verification Protocol

The **Validator Agent** (`CardVerifier`) acts as the gatekeeper before any card recommendation is shown:

- **Approved Domain Gate**: Only queries official bank domains (e.g., `hdfcbank.com`, `sbicard.com`, `icicibank.com`, `axisbank.com`, `rbi.org.in`).
- **Resilience Strategy**: Executes up to 3 retry attempts with exponential delays (1s, 2s, 4s) and rotating User-Agents upon receiving network timeouts, 429 rate limits, or 5xx server codes.
- **Document Extraction**: Downloads and extracts Most Important Terms & Conditions (MITC) and Schedule of Charges:
  - `section_hint="annual fee"`
  - `section_hint="interest rate"`
  - `section_hint="reward points"`
  - `section_hint="lounge"`
  - `section_hint="fuel surcharge"`
  - `section_hint="forex"`
- **Verdicts Logged**: Every attribute receives a verdict:
  - `CONFIRMED`: Research matches bank documentation.
  - `CORRECTED`: Research was inaccurate; official bank figure replaces it.
  - `DISCREPANCY`: Significant conflict requiring explicit user warning.
  - `UNVERIFIED`: Bank page unreachable after all retries.

---

## Background Knowledge Base Maintenance

The **KB Updater Agent** (`CardDB`) runs silently after the user conversation completes:

1. **Diff Engine**: Identifies changes across numeric values, list fields, and null/set states.
2. **Atomic Writes**: Uses safe temporary file creation and replacement (`tempfile.mkstemp` + `os.replace`) to ensure zero database corruption risks.
3. **Changelog Auditing**: Appends structured JSON lines to `cc_agent/data/cards_db_changelog.jsonl` detailing timestamp, field, previous value, new value, reason, and source URL.

---

## Local Development & Testing

```bash
# Run interactive Web UI
adk web

# Run CLI interaction
adk run cc_agent

# Run full test suite
python -m pytest tests/ -v
```
