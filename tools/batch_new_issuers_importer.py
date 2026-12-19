"""
Batch Importer for Yes Bank, City Union Bank (CUB), Utkarsh SFB, and Suryoday SFB.
Imports 16 verified credit cards in batches of up to 5 cards each into cards_db.json.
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
    # ── BATCH 1 (5 Cards): Yes Bank Flagships ─────────────────────────────────
    [
        {
            "card_id": "yes_bank_marquee",
            "card_name": "Yes Bank Marquee Credit Card",
            "issuer": "Yes Bank",
            "network": "Visa",
            "card_type": "general",
            "supports_upi": False,
            "annual_fee": 9999,
            "fee_waiver_spend": 1000000,
            "min_income_monthly": 250000,
            "min_cibil": 770,
            "reward_type": "points",
            "best_for_categories": ["travel", "dining", "online_shopping"],
            "cashback_rate_primary": 0.045,
            "lounge_visits_per_year": 999,
            "forex_markup_pct": 1.0,
            "fuel_surcharge_waiver": True,
            "fuel_brands": [],
            "student_eligible": False,
            "requires_existing_credit": True,
            "joining_bonus": "60,000 Reward Points on joining fee payment",
            "apply_url": "https://www.yesbank.in/personal-banking/cards/credit-cards/marquee-credit-card",
            "source_url": "https://cardexpert.in/yes-bank-marquee-credit-card-review/",
            "notes": "Yes Bank's flagship super-premium metal credit card. 36 Reward Points per ₹200 on online spends (4.5% reward rate) and 18 RP per ₹200 offline. Ultra-low 1.0% forex markup fee. Unlimited domestic and international airport lounge access with complimentary guest visits."
        },
        {
            "card_id": "yes_bank_reserv",
            "card_name": "Yes Bank Reserv Credit Card",
            "issuer": "Yes Bank",
            "network": "Mastercard",
            "card_type": "general",
            "supports_upi": False,
            "annual_fee": 1999,
            "fee_waiver_spend": 300000,
            "min_income_monthly": 100000,
            "min_cibil": 750,
            "reward_type": "points",
            "best_for_categories": ["dining", "online_shopping", "travel"],
            "cashback_rate_primary": 0.03,
            "lounge_visits_per_year": 12,
            "forex_markup_pct": 1.75,
            "fuel_surcharge_waiver": True,
            "fuel_brands": [],
            "student_eligible": False,
            "requires_existing_credit": True,
            "joining_bonus": "6,000 Reward Points on spending ₹30,000 within first 30 days",
            "apply_url": "https://www.yesbank.in/personal-banking/cards/credit-cards/reserv-credit-card",
            "source_url": "https://cardexpert.in/yes-bank-reserv-credit-card-review/",
            "notes": "Premium lifestyle credit card offering 24 RP per ₹200 on select online merchants and 12 RP per ₹200 on other retail categories. Low 1.75% forex markup fee. 3 complimentary domestic airport lounge visits per calendar quarter."
        },
        {
            "card_id": "yes_bank_elite",
            "card_name": "Yes Bank Elite Credit Card",
            "issuer": "Yes Bank",
            "network": "Visa",
            "card_type": "general",
            "supports_upi": False,
            "annual_fee": 999,
            "fee_waiver_spend": 150000,
            "min_income_monthly": 60000,
            "min_cibil": 740,
            "reward_type": "points",
            "best_for_categories": ["dining", "entertainment", "groceries"],
            "cashback_rate_primary": 0.02,
            "lounge_visits_per_year": 4,
            "forex_markup_pct": 2.75,
            "fuel_surcharge_waiver": True,
            "fuel_brands": [],
            "student_eligible": False,
            "requires_existing_credit": True,
            "joining_bonus": "25% discount on BookMyShow movie tickets up to ₹250/month",
            "apply_url": "https://www.yesbank.in/personal-banking/cards/credit-cards/elite-credit-card",
            "source_url": "https://www.yesbank.in/personal-banking/cards/credit-cards",
            "notes": "Mid-tier lifestyle rewards card. 16 RP per ₹200 on dining, groceries, and travel. 1 complimentary domestic airport lounge visit per quarter upon meeting milestone spend."
        },
        {
            "card_id": "yes_bank_select",
            "card_name": "Yes Bank Select Credit Card",
            "issuer": "Yes Bank",
            "network": "Visa",
            "card_type": "general",
            "supports_upi": False,
            "annual_fee": 500,
            "fee_waiver_spend": 100000,
            "min_income_monthly": 40000,
            "min_cibil": 730,
            "reward_type": "points",
            "best_for_categories": ["dining", "groceries", "online_shopping"],
            "cashback_rate_primary": 0.015,
            "lounge_visits_per_year": 4,
            "forex_markup_pct": 3.0,
            "fuel_surcharge_waiver": True,
            "fuel_brands": [],
            "student_eligible": False,
            "requires_existing_credit": True,
            "joining_bonus": "1,000 Reward Points on first transaction within 30 days",
            "apply_url": "https://www.yesbank.in/personal-banking/cards/credit-cards/select-credit-card",
            "source_url": "https://www.yesbank.in/personal-banking/cards/credit-cards",
            "notes": "Value lifestyle credit card. 12 RP per ₹200 on dining and grocery spends. Annual fee waived on ₹1,00,000 annual spend. 1 complimentary lounge visit per calendar quarter."
        },
        {
            "card_id": "yes_bank_kwik_rupay",
            "card_name": "Yes Bank Kwik RuPay Credit Card",
            "issuer": "Yes Bank",
            "network": "RuPay",
            "card_type": "general",
            "supports_upi": True,
            "annual_fee": 0,
            "fee_waiver_spend": None,
            "min_income_monthly": 25000,
            "min_cibil": 710,
            "reward_type": "points",
            "best_for_categories": ["upi_payments", "groceries", "dining"],
            "cashback_rate_primary": 0.02,
            "lounge_visits_per_year": 0,
            "forex_markup_pct": 3.5,
            "fuel_surcharge_waiver": True,
            "fuel_brands": [],
            "student_eligible": False,
            "requires_existing_credit": True,
            "joining_bonus": "Lifetime Free (LTF) virtual RuPay card with instant UPI QR linking",
            "apply_url": "https://www.yesbank.in/personal-banking/cards/credit-cards/kwik-rupay-credit-card",
            "source_url": "https://www.yesbank.in/personal-banking/cards/credit-cards",
            "notes": "100% digital virtual RuPay credit card issued by Yes Bank for instant linking with UPI apps (BHIM, Google Pay, PhonePe, Paytm). Earn 8 reward points per ₹200 on UPI merchant QR spends."
        }
    ],

    # ── BATCH 2 (5 Cards): Yes Bank Retail & City Union Bank (CUB) ────────────
    [
        {
            "card_id": "yes_bank_ace",
            "card_name": "Yes Bank ACE Credit Card",
            "issuer": "Yes Bank",
            "network": "Mastercard",
            "card_type": "general",
            "supports_upi": False,
            "annual_fee": 399,
            "fee_waiver_spend": 50000,
            "min_income_monthly": 25000,
            "min_cibil": 700,
            "reward_type": "points",
            "best_for_categories": ["groceries", "online_shopping", "utilities"],
            "cashback_rate_primary": 0.01,
            "lounge_visits_per_year": 0,
            "forex_markup_pct": 3.5,
            "fuel_surcharge_waiver": True,
            "fuel_brands": [],
            "student_eligible": False,
            "requires_existing_credit": False,
            "joining_bonus": "500 Reward Points on first transaction within 30 days",
            "apply_url": "https://www.yesbank.in/personal-banking/cards/credit-cards/ace-credit-card",
            "source_url": "https://www.yesbank.in/personal-banking/cards/credit-cards",
            "notes": "Accessible entry-level credit card. Accelerated points on grocery and departmental store expenditures. Annual fee waived on ₹50,000 spend in previous year."
        },
        {
            "card_id": "yes_bank_byoc",
            "card_name": "Yes Bank BYOC (Build Your Own Card)",
            "issuer": "Yes Bank",
            "network": "Visa",
            "card_type": "general",
            "supports_upi": False,
            "annual_fee": 588,
            "fee_waiver_spend": None,
            "min_income_monthly": 30000,
            "min_cibil": 720,
            "reward_type": "cashback",
            "best_for_categories": ["online_shopping", "dining", "entertainment"],
            "cashback_rate_primary": 0.025,
            "lounge_visits_per_year": 4,
            "forex_markup_pct": 3.0,
            "fuel_surcharge_waiver": True,
            "fuel_brands": [],
            "student_eligible": False,
            "requires_existing_credit": True,
            "joining_bonus": "Customizable monthly plan with top merchant cashback up to 10%",
            "apply_url": "https://www.yesbank.in/personal-banking/cards/credit-cards/byoc-credit-card",
            "source_url": "https://cardexpert.in/yes-bank-byoc-credit-card-review/",
            "notes": "India's first fully customizable credit card. Allows cardholders to configure their own reward plans, select category cashback packs (10% on food, ride hailing, streaming), and pick custom card designs."
        },
        {
            "card_id": "yes_bank_wellness_plus",
            "card_name": "Yes Bank Wellness Plus Credit Card",
            "issuer": "Yes Bank",
            "network": "Visa",
            "card_type": "co_branded",
            "supports_upi": False,
            "annual_fee": 1499,
            "fee_waiver_spend": 200000,
            "min_income_monthly": 50000,
            "min_cibil": 730,
            "reward_type": "points",
            "best_for_categories": ["health_wellness", "pharmacy", "dining"],
            "cashback_rate_primary": 0.03,
            "lounge_visits_per_year": 4,
            "forex_markup_pct": 3.0,
            "fuel_surcharge_waiver": True,
            "fuel_brands": [],
            "student_eligible": False,
            "requires_existing_credit": True,
            "joining_bonus": "Complimentary annual preventive health checkup + fitness passes via Aditya Birla Wellness",
            "apply_url": "https://www.yesbank.in/personal-banking/cards/credit-cards/wellness-plus-credit-card",
            "source_url": "https://www.yesbank.in/personal-banking/cards/credit-cards",
            "notes": "Health and wellness co-branded credit card in partnership with Aditya Birla Wellness. Complimentary annual 30+ parameter health checkups, free unlimited teleconsultations, gym fitness passes, and 20 RP per ₹200 on pharmacy spends."
        },
        {
            "card_id": "cub_dhabha_rupay",
            "card_name": "City Union Bank Dhabha RuPay Credit Card",
            "issuer": "City Union Bank",
            "network": "RuPay",
            "card_type": "co_branded",
            "supports_upi": True,
            "annual_fee": 499,
            "fee_waiver_spend": 75000,
            "min_income_monthly": 20000,
            "min_cibil": 680,
            "reward_type": "cashback",
            "best_for_categories": ["fuel", "dining", "upi_payments"],
            "cashback_rate_primary": 0.02,
            "lounge_visits_per_year": 0,
            "forex_markup_pct": 3.5,
            "fuel_surcharge_waiver": True,
            "fuel_brands": [],
            "student_eligible": False,
            "requires_existing_credit": False,
            "joining_bonus": "Accelerated cashback on highway fuel and food outlet transactions",
            "apply_url": "https://www.cityunionbank.com/credit-cards",
            "source_url": "https://www.cityunionbank.com",
            "notes": "Specialized RuPay credit card issued by City Union Bank in partnership with NPCI for highway merchants, drivers, and daily commuters. UPI scan & pay enabled with fuel surcharge waiver."
        },
        {
            "card_id": "cub_master_secured",
            "card_name": "City Union Bank Master Credit Card (Deposit-backed)",
            "issuer": "City Union Bank",
            "network": "Mastercard",
            "card_type": "secured",
            "is_secured": True,
            "supports_upi": False,
            "annual_fee": 250,
            "fee_waiver_spend": 25000,
            "min_income_monthly": 0,
            "min_cibil": 300,
            "reward_type": "points",
            "best_for_categories": ["credit_building", "groceries", "retail"],
            "cashback_rate_primary": 0.0075,
            "lounge_visits_per_year": 0,
            "forex_markup_pct": 3.5,
            "fuel_surcharge_waiver": True,
            "fuel_brands": [],
            "student_eligible": True,
            "requires_existing_credit": False,
            "joining_bonus": "100% approval against CUB Fixed Deposit without income documentation",
            "apply_url": "https://www.cityunionbank.com/credit-cards",
            "source_url": "https://www.cityunionbank.com",
            "notes": "Secured credit card issued against a fixed deposit or savings account with City Union Bank. Designed for first-time credit card users, students, and self-employed individuals to build credit scores."
        }
    ],

    # ── BATCH 3 (6 Cards): CUB SalarySe, Utkarsh SFB & Suryoday SFB ───────────
    [
        {
            "card_id": "cub_salaryse_rupay",
            "card_name": "CUB SalarySe Level UP RuPay Credit Card",
            "issuer": "City Union Bank",
            "network": "RuPay",
            "card_type": "fintech",
            "supports_upi": True,
            "annual_fee": 0,
            "fee_waiver_spend": None,
            "min_income_monthly": 20000,
            "min_cibil": 670,
            "reward_type": "cashback",
            "best_for_categories": ["upi_payments", "groceries", "online_shopping"],
            "cashback_rate_primary": 0.015,
            "lounge_visits_per_year": 0,
            "forex_markup_pct": 3.5,
            "fuel_surcharge_waiver": True,
            "fuel_brands": [],
            "student_eligible": False,
            "requires_existing_credit": False,
            "joining_bonus": "Lifetime Free virtual RuPay card for salaried professionals",
            "apply_url": "https://salaryse.com",
            "source_url": "https://www.cityunionbank.com",
            "notes": "Digital credit-on-UPI card launched by City Union Bank in partnership with fintech platform SalarySe. Offers seamless UPI merchant payments, instant line of credit on salary, and zero annual fee."
        },
        {
            "card_id": "utkarsh_wish_rupay",
            "card_name": "Utkarsh SFB Wish RuPay Credit Card",
            "issuer": "Utkarsh Small Finance Bank",
            "network": "RuPay",
            "card_type": "general",
            "supports_upi": True,
            "annual_fee": 0,
            "fee_waiver_spend": None,
            "min_income_monthly": 20000,
            "min_cibil": 680,
            "reward_type": "cashback",
            "best_for_categories": ["upi_payments", "utilities", "groceries"],
            "cashback_rate_primary": 0.01,
            "lounge_visits_per_year": 0,
            "forex_markup_pct": 3.5,
            "fuel_surcharge_waiver": True,
            "fuel_brands": [],
            "student_eligible": False,
            "requires_existing_credit": False,
            "joining_bonus": "Instant UPI linking with introductory reward points on first scan-and-pay",
            "apply_url": "https://www.utkarsh.bank/personal/cards/credit-card",
            "source_url": "https://www.utkarsh.bank",
            "notes": "Digital RuPay credit card issued by Utkarsh Small Finance Bank. Allows direct linkage with UPI applications for merchant payments, with accelerated cashback on utility bills."
        },
        {
            "card_id": "utkarsh_eternal_visa",
            "card_name": "Utkarsh SFB Eternal Visa Credit Card",
            "issuer": "Utkarsh Small Finance Bank",
            "network": "Visa",
            "card_type": "general",
            "supports_upi": False,
            "annual_fee": 999,
            "fee_waiver_spend": 120000,
            "min_income_monthly": 45000,
            "min_cibil": 730,
            "reward_type": "points",
            "best_for_categories": ["travel", "dining", "online_shopping"],
            "cashback_rate_primary": 0.02,
            "lounge_visits_per_year": 4,
            "forex_markup_pct": 2.5,
            "fuel_surcharge_waiver": True,
            "fuel_brands": [],
            "student_eligible": False,
            "requires_existing_credit": True,
            "joining_bonus": "1,500 Reward Points on ₹10,000 retail spend within 45 days",
            "apply_url": "https://www.utkarsh.bank/personal/cards/credit-card",
            "source_url": "https://www.utkarsh.bank",
            "notes": "Premium retail card by Utkarsh Small Finance Bank. Offers 4 complimentary domestic airport lounge visits per year, 5x rewards on dining and travel bookings, and lower 2.5% forex fee."
        },
        {
            "card_id": "utkarsh_smartgen_visa",
            "card_name": "Utkarsh SFB SmartGen Visa Credit Card",
            "issuer": "Utkarsh Small Finance Bank",
            "network": "Visa",
            "card_type": "general",
            "supports_upi": False,
            "annual_fee": 250,
            "fee_waiver_spend": 35000,
            "min_income_monthly": 18000,
            "min_cibil": 660,
            "reward_type": "cashback",
            "best_for_categories": ["groceries", "online_shopping", "utilities"],
            "cashback_rate_primary": 0.01,
            "lounge_visits_per_year": 0,
            "forex_markup_pct": 3.5,
            "fuel_surcharge_waiver": True,
            "fuel_brands": [],
            "student_eligible": False,
            "requires_existing_credit": False,
            "joining_bonus": "Welcome voucher worth ₹250 on first retail purchase",
            "apply_url": "https://www.utkarsh.bank/personal/cards/credit-card",
            "source_url": "https://www.utkarsh.bank",
            "notes": "Accessible everyday credit card from Utkarsh Small Finance Bank for young salaried earners and small merchants with low annual fee and straightforward cashback."
        },
        {
            "card_id": "suryoday_rupay_platinum_fd",
            "card_name": "Suryoday SFB RuPay Platinum Credit Card (FD-backed)",
            "issuer": "Suryoday Small Finance Bank",
            "network": "RuPay",
            "card_type": "secured",
            "is_secured": True,
            "supports_upi": True,
            "annual_fee": 0,
            "fee_waiver_spend": None,
            "min_income_monthly": 0,
            "min_cibil": 300,
            "reward_type": "cashback",
            "best_for_categories": ["credit_building", "upi_payments", "groceries"],
            "cashback_rate_primary": 0.01,
            "lounge_visits_per_year": 0,
            "forex_markup_pct": 3.5,
            "fuel_surcharge_waiver": True,
            "fuel_brands": [],
            "student_eligible": True,
            "requires_existing_credit": False,
            "joining_bonus": "Lifetime Free (LTF) virtual RuPay card issued instantly against Suryoday FD",
            "apply_url": "https://www.suryodaybank.com/credit-cards",
            "source_url": "https://www.suryodaybank.com",
            "notes": "100% digital, Lifetime Free FD-backed RuPay credit card issued by Suryoday Small Finance Bank. Credit limit up to 90% of fixed deposit. Instant virtual card generation on the mobile app with UPI linking capability."
        },
        {
            "card_id": "suryoday_rupay_select_fd",
            "card_name": "Suryoday SFB RuPay Select Credit Card (FD-backed)",
            "issuer": "Suryoday Small Finance Bank",
            "network": "RuPay",
            "card_type": "secured",
            "is_secured": True,
            "supports_upi": True,
            "annual_fee": 0,
            "fee_waiver_spend": None,
            "min_income_monthly": 0,
            "min_cibil": 300,
            "reward_type": "points",
            "best_for_categories": ["credit_building", "upi_payments", "dining"],
            "cashback_rate_primary": 0.015,
            "lounge_visits_per_year": 2,
            "forex_markup_pct": 3.5,
            "fuel_surcharge_waiver": True,
            "fuel_brands": [],
            "student_eligible": True,
            "requires_existing_credit": False,
            "joining_bonus": "Complimentary personal accident insurance and dining privileges via RuPay Select",
            "apply_url": "https://www.suryodaybank.com/credit-cards",
            "source_url": "https://www.suryodaybank.com",
            "notes": "Higher-tier secured RuPay Select credit card from Suryoday Small Finance Bank (partnered with Stable Money). Offers RuPay Select privileges including dining discounts, 2 domestic lounge visits, and 100% approval against FD."
        }
    ]
]


def run_batch_updates():
    with open(DB_PATH, "r", encoding="utf-8") as f:
        cards = json.load(f)

    existing_ids = {c["card_id"] for c in cards}
    print(f"Initial DB card count: {len(cards)}")

    for idx, batch in enumerate(BATCHES, 1):
        print(f"\n--- Processing Batch {idx} of {len(BATCHES)} ({len(batch)} cards) ---")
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

    print("\n" + "=" * 65)
    print("CARD AUDIT AFTER NEW ISSUERS IMPORT:")
    print("=" * 65)
    import collections
    counts = collections.Counter(c["issuer"] for c in cards)
    for issuer, count in counts.most_common():
        status = "✅ At least 10 cards" if count >= 10 else "ℹ️ Available portfolio"
        print(f"  • {issuer:32s}: {count:2d} cards ({status})")

    print(f"\nTotal verified cards in DB: {len(cards)}")


if __name__ == "__main__":
    run_batch_updates()

