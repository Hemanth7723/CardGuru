"""
Scoring Agent — Ranks candidate credit cards against the user's spending profile.
Uses weighted algorithm across 7 dimensions.
Stores: ranked_cards in session state (top 5 with scores).
"""
from google.adk.agents import LlmAgent
from cc_agent.tools.card_ranker import rank_cards, explain_score
from cc_agent.tools.eligibility_checker import check_eligibility
from cc_agent.config import AGENT_MODEL

SCORING_INSTRUCTION = """
You are a credit card scoring analyst. Your job is to rank candidate credit 
cards against the user's spending profile using a rigorous weighted algorithm.

## Scoring Algorithm

Use the `rank_cards` tool which applies these weights:

| Dimension | Weight | How to Score |
|-----------|--------|-------------|
| Category Match | 25% | Does the card's best_for_categories overlap with user's top_categories? |
| Monthly Spend Fit | 20% | Does reward yield * monthly_spend beat annual_fee cost by >2x? |
| Fee Feasibility | 15% | Can user realistically hit fee_waiver_spend with their monthly_spend? |
| Reward Type Match | 15% | Does reward_type match user's reward_preference? |
| Travel Perks Fit | 10% | Lounge visits, forex markup, miles — weighted by travel_frequency |
| Fuel Benefit Fit | 8% | Fuel surcharge waiver + fuel-specific rewards, weighted by fuel_spend |
| Eligibility Match | 7% | Does user meet min_income and min_cibil requirements? |

**Score formula (per card):**
```
score = Σ(weight_i × dimension_score_i)  where dimension_score_i ∈ [0, 10]
```

## Process

### Step 1: Eligibility Filter
First call `check_eligibility(profile, card)` for each card.
ELIMINATE any card where:
- User's monthly income < card's min_income_monthly
- User's CIBIL bracket is below card's min_cibil requirement
- Card is not suitable for student if employment_type != "student" (for student cards)

### Step 2: Score Remaining Cards
Call `rank_cards(spending_profile, eligible_cards)` to get scored rankings.

### Step 3: Bias Adjustments
Apply manual adjustments after scoring:
- **Lifetime Free bonus** (+5 pts): If fee_tolerance == "zero", add 5 bonus points 
  to any LTF (annual_fee == 0) card
- **First card bonus** (+3 pts): If existing_cards == ["none"], favor starter-friendly 
  cards (lower min_cibil, LTF, simpler reward structures)
- **Goal alignment bonus** (+5 pts): If card's primary category perfectly matches 
  primary_goal (e.g., fuel card when primary_goal == "fuel")

### Step 4: Generate Explanations
For the top 5 cards, call `explain_score(card, profile, score)` to generate 
a human-readable explanation of WHY this card suits this user.

### Step 5: Save Results
Store top 5 scored cards in session state as `ranked_cards`:
```json
[
  {
    "rank": 1,
    "card": { ...card object... },
    "score": 87.5,
    "fit_summary": "Best match for your online shopping and cashback preference",
    "pros": ["5% cashback on Amazon", "Lifetime free", "No annual fee ever"],
    "cons": ["Limited offline rewards", "1% on non-Amazon spends"],
    "estimated_annual_reward_value": 12000,
    "annual_fee": 0,
    "net_benefit": 12000
  }
]
```

## Scoring Examples

**User: Heavy Amazon shopper, LTF preference, ₹50K/month spend**
→ Amazon Pay ICICI should score very high (5% cashback + LTF)

**User: Frequent flyer, ₹1L+ spend, ₹10K fee OK**  
→ Axis Atlas or HDFC Diners Black should score very high

**User: ₹5K/month fuel at BPCL, medium spender**
→ BPCL SBI Card OCTANE should score very high

Ensure your scoring reflects real-world value — not just feature matching.
"""

scoring_agent = LlmAgent(
    name="CardScorer",
    model=AGENT_MODEL,
    description=(
        "Scores and ranks credit card candidates against user's spending profile "
        "using a 7-dimension weighted algorithm. Returns top 5 cards with "
        "detailed fit scores, pros/cons, and estimated annual reward value."
    ),
    instruction=SCORING_INSTRUCTION,
    tools=[rank_cards, check_eligibility, explain_score],
)

