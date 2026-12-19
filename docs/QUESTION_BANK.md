# 📋 Credit Card Recommender — 15-Question Intake Bank

This questionnaire is run interactively by the **Profile Agent** (`ProfileCollector`).
Answers populate the `spending_profile` session dictionary which powers the scoring and ranking engine.

---

## 🗂️ Intake Structure

| Block | Questions | Purpose | Stored Profile Key |
|---|---|---|---|
| **Block 1: Eligibility & Demographics** | Q1–Q3 | Filters cards by income & CIBIL score thresholds | `income_bracket`, `employment_type`, `cibil_bracket` |
| **Block 2: Monthly Spending Habits** | Q4–Q6 | Establishes spending volume, key merchants, and online/offline ratio | `monthly_spend`, `top_categories`, `spend_mode` |
| **Block 3: Travel & Lifestyle** | Q7–Q9 | Determines lounge tier, airline mile partners, and zero forex need | `travel_frequency`, `travel_type`, `lounge_priority` |
| **Block 4: Fuel & Commute** | Q10–Q11 | Identifies co-branded fuel bunk benefits (BPCL, IOCL, HPCL) | `fuel_spend_monthly`, `fuel_brand` |
| **Block 5: Financial Preferences** | Q12–Q13 | Filters by annual fee tolerance and preferred reward currency | `fee_tolerance`, `reward_preference` |
| **Block 6: Existing Cards & Goals** | Q14–Q15 | Checks portfolio diversification and sets primary scoring bias | `existing_cards`, `primary_goal` |

---

## 🧾 Detailed Questions & Scoring Tags

### Block 1: Eligibility & Demographics

#### Q1. What is your approximate monthly take-home income?
- **Below ₹25,000** (`income_bracket: entry`) — Targets entry-level / secured / zero-fee cards
- **₹25,000 – ₹50,000** (`income_bracket: mid_low`) — Standard cashback & shopping cards
- **₹50,000 – ₹1,00,000** (`income_bracket: mid`) — Mid-tier rewards, domestic lounge access
- **₹1,00,000 – ₹2,00,000** (`income_bracket: high`) — Premium travel and milestone rewards
- **Above ₹2,00,000** (`income_bracket: premium`) — Super-premium / luxury cards (Infinia, Magnus, DCB)

#### Q2. What is your employment type?
- **Salaried (Private Sector)** (`employment_type: salaried_pvt`)
- **Salaried (Government / PSU)** (`employment_type: salaried_govt`)
- **Self-employed / Business Owner** (`employment_type: self_employed`)
- **Freelancer / Consultant** (`employment_type: freelancer`)
- **Student** (`employment_type: student`)

#### Q3. Do you have an existing CIBIL credit score?
- **Excellent (750+)** (`cibil_bracket: excellent`) — Eligible for top-tier cards
- **Good (700–749)** (`cibil_bracket: good`) — Eligible for mainstream cards
- **Fair (650–699)** (`cibil_bracket: fair`) — Starter / mid-tier cards with caution
- **Poor (Below 650)** (`cibil_bracket: poor`) — Secured FD-backed or credit-builder cards
- **I don't know / No credit history** (`cibil_bracket: unknown`) — First-card friendly issuers

---

### Block 2: Monthly Spending Habits

#### Q4. What is your total average card spend per month?
- **Below ₹10,000** (`monthly_spend: very_low`)
- **₹10,000 – ₹25,000** (`monthly_spend: low`)
- **₹25,000 – ₹50,000** (`monthly_spend: medium`)
- **₹50,000 – ₹1,00,000** (`monthly_spend: high`)
- **Above ₹1,00,000** (`monthly_spend: very_high`)

#### Q5. Which categories do you spend the MOST on? (Select up to 3)
- 🛒 Groceries / Supermarkets (`groceries`)
- 🍽️ Dining & Food Delivery (Zomato/Swiggy) (`dining`)
- 📦 Online Shopping (Amazon, Flipkart) (`online_shopping`)
- ✈️ Travel (Flights, Hotels, Cabs) (`travel`)
- ⛽ Fuel / Petrol (`fuel`)
- 🏥 Healthcare / Medical (`healthcare`)
- 🎬 Entertainment (Movies, OTT) (`entertainment`)
- 🧾 Utility Bills (Electricity, Water, DTH) (`utility_bills`)
- 📚 Education / Courses (`education`)
- 🛍️ Fashion & Lifestyle Retail (`fashion`)

#### Q6. What proportion of your spending is online vs offline?
- **Mostly Online (70%+)** (`spend_mode: online_heavy`)
- **Mix of Both (roughly 50/50)** (`spend_mode: mixed`)
- **Mostly Offline (70%+)** (`spend_mode: offline_heavy`)

---

### Block 3: Travel & Lifestyle

#### Q7. How often do you travel by air in a year?
- **Rarely (0–2 times)** (`travel_frequency: rare`)
- **Occasionally (3–6 times)** (`travel_frequency: occasional`)
- **Frequently (7–12 times)** (`travel_frequency: frequent`)
- **Very Frequently (12+ times)** (`travel_frequency: very_frequent`)

#### Q8. Do you travel mostly domestically, internationally, or both?
- **Mostly Domestic** (`travel_type: domestic`)
- **Mostly International** (`travel_type: international`) — Prioritizes 0%–2% forex markup
- **Both equally** (`travel_type: both`)
- **I don't travel by air** (`travel_type: none`)

#### Q9. How important is airport lounge access to you?
- **Must-have / Very Important** (`lounge_priority: high_priority`)
- **Nice to have, but not mandatory** (`lounge_priority: medium_priority`)
- **Not important** (`lounge_priority: low_priority`)

---

### Block 4: Fuel & Commute

#### Q10. What is your approximate monthly fuel spend?
- **I don't spend on fuel / EV** (`fuel_spend_monthly: none`)
- **Below ₹2,000** (`fuel_spend_monthly: low`)
- **₹2,000 – ₹5,000** (`fuel_spend_monthly: medium`)
- **₹5,000 – ₹10,000** (`fuel_spend_monthly: high`)
- **Above ₹10,000** (`fuel_spend_monthly: very_high`)

#### Q11. Which fuel station brand do you primarily visit?
- **BPCL (Bharat Petroleum)** (`fuel_brand: bpcl`) → Matches BPCL SBI Card Octane
- **IOCL (Indian Oil)** (`fuel_brand: iocl`) → Matches IndianOil RBL/HDFC
- **HPCL (Hindustan Petroleum)** (`fuel_brand: hpcl`) → Matches HPCL ICICI/BOB
- **Any bunk / No preference** (`fuel_brand: any`)
- **Not applicable** (`fuel_brand: none`)

---

### Block 5: Financial Preferences

#### Q12. What is your annual fee tolerance?
- **Lifetime Free (LTF) only** (`fee_tolerance: zero`)
- **Up to ₹1,000 / year** (`fee_tolerance: low`)
- **₹1,000 – ₹3,000 / year** (`fee_tolerance: medium`)
- **₹3,000 – ₹10,000 / year** (`fee_tolerance: high`)
- **No limit** (`fee_tolerance: unlimited`)

#### Q13. What type of rewards do you prefer?
- **💵 Direct Cashback (statement credit)** (`reward_preference: cashback`)
- **🎁 Reward Points (vouchers / merchandise)** (`reward_preference: points`)
- **✈️ Airline Miles & Hotel Points** (`reward_preference: miles`)
- **🤷 Maximize whatever gives the highest net return** (`reward_preference: any`)

---

### Block 6: Existing Cards & Goals

#### Q14. Do you already hold cards with any of these issuers?
- **None (First credit card)** (`existing_cards: none`)
- **HDFC Bank** (`existing_cards: [hdfc]`)
- **SBI Card** (`existing_cards: [sbi]`)
- **ICICI Bank** (`existing_cards: [icici]`)
- **Axis Bank** (`existing_cards: [axis]`)
- **Other / Multiple Banks** (`existing_cards: [other]`)

#### Q15. What is your #1 PRIMARY goal with this new card?
- **💸 Maximum cash savings on daily expenses** (`primary_goal: savings`)
- **🛒 Best rewards on online shopping** (`primary_goal: ecommerce`)
- **✈️ Free flights, hotel stays, and airport lounge perks** (`primary_goal: travel`)
- **⛽ Fuel savings & surcharge waivers** (`primary_goal: fuel`)
- **🏗️ Building / repairing credit score** (`primary_goal: credit_building`)
- **💳 A simple zero-fee starter card** (`primary_goal: simplicity`)
- **👑 Premium lifestyle & dining privileges** (`primary_goal: lifestyle`)
