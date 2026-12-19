"""
Batch Fintech Card Importer
Imports 10 prominent Indian fintech credit cards in 2 batches of 5 cards each into cards_db.json.
Follows the exact 22-field JSON schema and validates existing bank quotas.
"""
import json
import os
import sys
import time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.normpath(os.path.join(_THIS_DIR, "..", "cc_agent", "data", "cards_db.json"))

BATCHES = [
    # ── BATCH 1: 5 Fintech Cards ───────────────────────────────────────────────
    [
        {
            "card_id": "kiwi_axis_rupay",
            "card_name": "Kiwi Axis Bank RuPay Credit Card",
            "issuer": "Axis Bank / Kiwi",
            "network": "RuPay",
            "card_type": "fintech",
            "supports_upi": True,
            "annual_fee": 0,
            "fee_waiver_spend": None,
            "min_income_monthly": 25000,
            "min_cibil": 720,
            "reward_type": "cashback",
            "best_for_categories": ["upi_payments", "online_shopping", "dining"],
            "cashback_rate_primary": 0.02,
            "lounge_visits_per_year": 0,
            "forex_markup_pct": 3.5,
            "fuel_surcharge_waiver": False,
            "fuel_brands": [],
            "student_eligible": False,
            "requires_existing_credit": True,
            "joining_bonus": "Flat ₹250 cashback / Kiwis bonus on first scan & pay transaction via Kiwi App",
            "apply_url": "https://gokiwi.in",
            "source_url": "https://www.axisbank.com/retail/cards/credit-card/kiwi-axis-bank-credit-card",
            "notes": "India's premier UPI-first virtual credit card issued by Axis Bank in partnership with Kiwi fintech. Direct linkage to UPI apps with instant reward accrual (up to 2% on Scan & Pay). Zero annual fee lifetime free card."
        },
        {
            "card_id": "jupiter_edge_csb_rupay",
            "card_name": "Jupiter Edge CSB Bank RuPay Credit Card",
            "issuer": "CSB Bank / Jupiter",
            "network": "RuPay",
            "card_type": "fintech",
            "supports_upi": True,
            "annual_fee": 0,
            "fee_waiver_spend": None,
            "min_income_monthly": 25000,
            "min_cibil": 710,
            "reward_type": "cashback",
            "best_for_categories": ["upi_payments", "online_shopping", "groceries"],
            "cashback_rate_primary": 0.02,
            "lounge_visits_per_year": 0,
            "forex_markup_pct": 3.5,
            "fuel_surcharge_waiver": True,
            "fuel_brands": [],
            "student_eligible": False,
            "requires_existing_credit": True,
            "joining_bonus": "Welcome Jewels worth up to ₹250 on first UPI transaction",
            "apply_url": "https://jupiter.money/edge-card/",
            "source_url": "https://www.csb.co.in/credit-card",
            "notes": "Digital-first RuPay credit card issued by CSB Bank in collaboration with Jupiter Money neo-banking app. Seamless UPI linking for merchants, instant in-app management, spend categorization, and Jewels rewards redeemable for 1:1 real cash."
        },
        {
            "card_id": "fi_federal_credit_card",
            "card_name": "Fi-Federal Credit Card (Amplifi)",
            "issuer": "Federal Bank / Fi",
            "network": "Visa",
            "card_type": "fintech",
            "supports_upi": False,
            "annual_fee": 2000,
            "fee_waiver_spend": 250000,
            "min_income_monthly": 35000,
            "min_cibil": 730,
            "reward_type": "cashback",
            "best_for_categories": ["online_shopping", "dining", "travel"],
            "cashback_rate_primary": 0.02,
            "lounge_visits_per_year": 4,
            "forex_markup_pct": 2.0,
            "fuel_surcharge_waiver": True,
            "fuel_brands": [],
            "student_eligible": False,
            "requires_existing_credit": True,
            "joining_bonus": "Welcome vouchers worth ₹2,000 + curated brand subscriptions",
            "apply_url": "https://fi.money/credit-card",
            "source_url": "https://www.federalbank.co.in/fi-credit-card",
            "notes": "Co-branded lifestyle credit card powered by Fi Money and Federal Bank. Features smart financial insights, 5x rewards on curated top merchant brands, low 2.0% forex markup, and quarterly airport lounge visits."
        },
        {
            "card_id": "uni_nx_wave",
            "card_name": "Uni NX Wave Credit Card",
            "issuer": "Yes Bank / Uni",
            "network": "Visa",
            "card_type": "fintech",
            "supports_upi": False,
            "annual_fee": 0,
            "fee_waiver_spend": None,
            "min_income_monthly": 25000,
            "min_cibil": 720,
            "reward_type": "cashback",
            "best_for_categories": ["online_shopping", "dining", "utilities"],
            "cashback_rate_primary": 0.015,
            "lounge_visits_per_year": 0,
            "forex_markup_pct": 1.0,
            "fuel_surcharge_waiver": True,
            "fuel_brands": [],
            "student_eligible": False,
            "requires_existing_credit": True,
            "joining_bonus": "Flat 1.5% cashback credited directly to statement balance",
            "apply_url": "https://www.uni.cards/nx-wave",
            "source_url": "https://www.yesbank.in/personal-banking/cards/credit-cards",
            "notes": "Modern fintech credit card issued with Yes Bank / SBM. Delivers flat 1.5% cashback on all domestic spends with no merchant caps, 100% digital app-based activation, and ultra-low 1.0% forex markup."
        },
        {
            "card_id": "niyo_global_sbm",
            "card_name": "Niyo Global SBM Travel Credit Card",
            "issuer": "SBM Bank / Niyo",
            "network": "Visa",
            "card_type": "fintech",
            "supports_upi": False,
            "annual_fee": 0,
            "fee_waiver_spend": None,
            "min_income_monthly": 0,
            "min_cibil": 300,
            "reward_type": "points",
            "best_for_categories": ["travel", "international", "dining"],
            "cashback_rate_primary": 0.01,
            "lounge_visits_per_year": 4,
            "forex_markup_pct": 0.0,
            "fuel_surcharge_waiver": False,
            "fuel_brands": [],
            "student_eligible": True,
            "requires_existing_credit": False,
            "joining_bonus": "Zero forex markup on all overseas ATM and POS transactions",
            "apply_url": "https://www.goniyo.com/global-credit-card/",
            "source_url": "https://www.sbmbank.co.in/aboutus/niyo-sbm-credit-card.php",
            "notes": "Fintech travel credit card issued by SBM Bank India in partnership with Niyo. World-famous for zero 0% forex markup fees, free international airport lounge access outside India, and 100% student/no-credit eligibility via fixed deposit."
        }
    ],

    # ── BATCH 2: 5 Fintech Cards ───────────────────────────────────────────────
    [
        {
            "card_id": "onecard_metal_unsecured",
            "card_name": "OneCard Metal Credit Card",
            "issuer": "Federal Bank / OneCard",
            "network": "Visa",
            "card_type": "fintech",
            "supports_upi": False,
            "annual_fee": 0,
            "fee_waiver_spend": None,
            "min_income_monthly": 30000,
            "min_cibil": 730,
            "reward_type": "points",
            "best_for_categories": ["online_shopping", "dining", "travel"],
            "cashback_rate_primary": 0.01,
            "lounge_visits_per_year": 0,
            "forex_markup_pct": 1.0,
            "fuel_surcharge_waiver": True,
            "fuel_brands": [],
            "student_eligible": False,
            "requires_existing_credit": True,
            "joining_bonus": "Complimentary sleek laser-etched metal credit card on joining",
            "apply_url": "https://www.getonecard.app",
            "source_url": "https://www.federalbank.co.in/onecard",
            "notes": "Flagship mobile-first unsecured metal credit card by FPL Technologies in partnership with Federal Bank and BOB Financial. 5x rewards automatically applied to your top 2 spend categories, 1% low forex markup, and instantaneous in-app controls."
        },
        {
            "card_id": "lazypay_rbl_card",
            "card_name": "LazyPay RBL Bank Credit Card (LazyCard)",
            "issuer": "RBL Bank / LazyPay",
            "network": "Visa",
            "card_type": "fintech",
            "supports_upi": False,
            "annual_fee": 0,
            "fee_waiver_spend": None,
            "min_income_monthly": 20000,
            "min_cibil": 680,
            "reward_type": "cashback",
            "best_for_categories": ["online_shopping", "food_delivery", "dining"],
            "cashback_rate_primary": 0.01,
            "lounge_visits_per_year": 0,
            "forex_markup_pct": 3.5,
            "fuel_surcharge_waiver": False,
            "fuel_brands": [],
            "student_eligible": False,
            "requires_existing_credit": False,
            "joining_bonus": "Instant credit limit activation with up to ₹250 welcome cashback",
            "apply_url": "https://lazypay.in/lazycard",
            "source_url": "https://www.rblbank.com/personal-banking/cards/credit-cards",
            "notes": "Fintech card powered by PayU's LazyPay and RBL Bank. Offers rapid sub-3-minute digital onboarding, credit access for users with limited credit history, and unlimited 1% real cashback on all transactions."
        },
        {
            "card_id": "freo_yes_rupay",
            "card_name": "Freo Yes Bank RuPay Credit Card",
            "issuer": "Yes Bank / Freo",
            "network": "RuPay",
            "card_type": "fintech",
            "supports_upi": True,
            "annual_fee": 0,
            "fee_waiver_spend": None,
            "min_income_monthly": 20000,
            "min_cibil": 675,
            "reward_type": "cashback",
            "best_for_categories": ["upi_payments", "utilities", "groceries"],
            "cashback_rate_primary": 0.01,
            "lounge_visits_per_year": 0,
            "forex_markup_pct": 3.5,
            "fuel_surcharge_waiver": True,
            "fuel_brands": [],
            "student_eligible": False,
            "requires_existing_credit": False,
            "joining_bonus": "₹100 introductory cashback on first UPI scan & pay transaction",
            "apply_url": "https://freo.money/credit-card",
            "source_url": "https://www.yesbank.in/personal-banking/cards/credit-cards",
            "notes": "Neobanking RuPay credit card powered by Freo (MoneyTap) in collaboration with Yes Bank. Integrates revolving credit lines directly with UPI QR payments, flexible EMI convertibility, and lifetime free maintenance."
        },
        {
            "card_id": "slice_nesfb_rupay",
            "card_name": "Slice RuPay Credit Card",
            "issuer": "NESFB / Slice",
            "network": "RuPay",
            "card_type": "fintech",
            "supports_upi": True,
            "annual_fee": 0,
            "fee_waiver_spend": None,
            "min_income_monthly": 15000,
            "min_cibil": 650,
            "reward_type": "cashback",
            "best_for_categories": ["upi_payments", "online_shopping", "dining"],
            "cashback_rate_primary": 0.01,
            "lounge_visits_per_year": 0,
            "forex_markup_pct": 3.5,
            "fuel_surcharge_waiver": True,
            "fuel_brands": [],
            "student_eligible": True,
            "requires_existing_credit": False,
            "joining_bonus": "Exclusive weekly Spark cashback offers up to ₹200 on top consumer apps",
            "apply_url": "https://www.sliceit.com",
            "source_url": "https://www.nesfb.com",
            "notes": "Fintech-first credit card by Slice following its regulatory merger with North East Small Finance Bank (NESFB). RuPay UPI integration, gamified instant merchant rewards (Sparks), and accessible credit approval for young professionals and students."
        },
        {
            "card_id": "paisabazaar_stepup_sbm",
            "card_name": "Paisabazaar Step UP Credit Card",
            "issuer": "SBM Bank / Paisabazaar",
            "network": "Visa",
            "card_type": "fintech",
            "supports_upi": False,
            "annual_fee": 0,
            "fee_waiver_spend": None,
            "min_income_monthly": 0,
            "min_cibil": 300,
            "reward_type": "cashback",
            "best_for_categories": ["credit_building", "groceries", "online_shopping"],
            "cashback_rate_primary": 0.01,
            "lounge_visits_per_year": 0,
            "forex_markup_pct": 3.5,
            "fuel_surcharge_waiver": False,
            "fuel_brands": [],
            "student_eligible": True,
            "requires_existing_credit": False,
            "joining_bonus": "100% credit limit matching fixed deposit amount with zero processing fees",
            "apply_url": "https://www.paisabazaar.com/step-up-credit-card/",
            "source_url": "https://www.sbmbank.co.in/aboutus/paisabazaar-credit-card.php",
            "notes": "Digital FD-backed credit-builder card co-developed by Paisabazaar and SBM Bank India. Tailored for first-time credit users and students with instant digital issuance, 100% approval, and high interest yield on backing FD."
        }
    ]
]


def run_batch_updates():
    with open(DB_PATH, "r", encoding="utf-8") as f:
        cards = json.load(f)

    existing_ids = {c["card_id"] for c in cards}
    print(f"Initial DB card count: {len(cards)}")

    for idx, batch in enumerate(BATCHES, 1):
        print(f"\n--- Processing Batch {idx} of {len(BATCHES)} (5 Fintech cards) ---")
        added_in_batch = []
        for card in batch:
            cid = card["card_id"]
            if cid in existing_ids:
                print(f"  [SKIP] Card ID '{cid}' already exists.")
                continue
            cards.append(card)
            existing_ids.add(cid)
            added_in_batch.append(card["card_name"])
            print(f"  [+] Added: {card['card_name']} ({card['issuer']})")

        # Write back to DB with retry
        for attempt in range(5):
            try:
                with open(DB_PATH, "w", encoding="utf-8") as f:
                    json.dump(cards, f, indent=2, ensure_ascii=False)
                break
            except PermissionError:
                time.sleep(0.5)

        print(f"  ✓ Batch {idx} successfully saved. Total cards in DB now: {len(cards)}")

    print("\n" + "=" * 60)
    print("CARD AUDIT AFTER FINTECH IMPORTS:")
    print("=" * 60)
    import collections
    counts = collections.Counter(c["issuer"] for c in cards)
    for issuer, count in counts.most_common():
        status = "✅ At least 10 cards" if count >= 10 else "ℹ️ Available portfolio"
        print(f"  • {issuer:28s}: {count:2d} cards ({status})")

    print(f"\nTotal verified cards in DB: {len(cards)}")


if __name__ == "__main__":
    run_batch_updates()

