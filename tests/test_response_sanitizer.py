"""
Tests for Response Sanitizer.
Ensures internal monologue, thinking blocks, and database/web references
are completely sanitized before reaching the user.
"""
from cc_agent.tools.response_sanitizer import clean_agent_response


class TestResponseSanitizer:
    def test_clean_empty_or_whitespace(self):
        assert clean_agent_response("") == ""
        assert clean_agent_response("   \n\t  ") == ""

    def test_strip_exact_user_screenshot_monologue(self):
        leaked = (
            'The user asks: "tell me about cheq credit card". This is a request about a specific '
            "credit card. According to the instructions, it's Route A: Direct Bank, Card, or Information Inquiry. "
            "Must not show questionnaire. Must first call search_card_knowledge_base, if not found then "
            "search_web_for_card. Then present concise structured answer with card name & issuer, annual fee & "
            'renewal waiver, key reward rates, etc. So we need to call search_card_knowledge_base with query "Cheq credit card".'
            'The user is asking about "Cheq credit card". I found one result: "CheQ AU Credit Card" from AU Small Finance Bank. '
            "This appears to be a specific card. Let me provide the details in a structured format as per my guidelines.\n\n"
            "### CheQ AU Credit Card (AU Small Finance Bank)\n"
            "- **Annual Fee:** ₹499 (Waived on ₹50,000/year spend)\n"
            "- **Rewards:** 1.5% cashback on all spends\n"
        )
        cleaned = clean_agent_response(leaked)
        assert "The user asks" not in cleaned
        assert "Route A" not in cleaned
        assert "search_card_knowledge_base" not in cleaned
        assert "guidelines" not in cleaned
        assert "### CheQ AU Credit Card (AU Small Finance Bank)" in cleaned
        assert "- **Annual Fee:** ₹499" in cleaned

    def test_strip_think_tags(self):
        raw = (
            "<think>\n"
            "User wants Millennia card.\n"
            "Check benefits: 5% on Amazon/Flipkart.\n"
            "</think>\n"
            "### HDFC Millennia Credit Card\n"
            "- **Annual Fee:** ₹1,000 + GST\n"
        )
        cleaned = clean_agent_response(raw)
        assert "<think>" not in cleaned
        assert "</think>" not in cleaned
        assert "Amazon/Flipkart" not in cleaned
        assert "### HDFC Millennia Credit Card" in cleaned

    def test_strip_database_and_web_mentions(self):
        raw = (
            "I found this in our database:\n"
            "### SBI Cashback Card\n"
            "- **Annual Fee:** ₹999\n"
            "Information fetched from the database and confirmed.\n"
        )
        cleaned = clean_agent_response(raw)
        assert "database" not in cleaned.lower()
        assert "fetched from" not in cleaned.lower()
        assert "### SBI Cashback Card" in cleaned

    def test_strip_html_tags_and_user_sample_preamble(self):
        user_sample = (
            "Now I have verified information from both the knowledge base and web search. "
            "Let me structure a concise answer with the requested information:\n\n"
            "Card Name & Issuer / Partner\n"
            "Annual Fee & Renewal Waiver Threshold\n"
            "Key Reward Rates, Cashback, & Welcome Perks\n"
            "Airport Lounge Access & Forex Markup\n"
            "Who it is Best For\n"
            "From the data:\n\n"
            "Card Name: CheQ AU Credit Card\n"
            "Issuer: AU Small Finance Bank (co-branded with CheQ)\n"
            "Annual Fee: ₹499\n"
            "Fee waiver threshold: ₹1,00,000 spend\n"
            "Reward type: cashback\n"
            "Let me structure the answer concisely.## CheQ AU Credit Card – AU Small Finance Bank\n\n"
            "### Welcome / Ongoing Perks\n"
            "- Up to 4 complimentary lounge visits per year<br>- Forex markup: 3.5%<br>- Supports UPI & RuPay\n\n"
            "Source: AU Small Finance Bank & CheQ co‑branded card; verified via internal knowledge base and live web search."
        )
        cleaned = clean_agent_response(user_sample)
        assert "<br>" not in cleaned
        assert "<br/>" not in cleaned
        assert "Now I have verified" not in cleaned
        assert "Let me structure" not in cleaned
        assert "From the data:" not in cleaned
        assert "verified via internal knowledge base" not in cleaned
        assert "## CheQ AU Credit Card" in cleaned
        assert "Up to 4 complimentary lounge visits per year" in cleaned

    def test_transform_image_planning_dump(self):
        dump = (
            'Great! I found a card called "CheQ AU Credit Card" by AU Small Finance Bank. '
            "This appears to be the Cheq credit card the user is asking about. "
            "Now I need to format this information according to the required structure:\n\n"
            "• Main Heading: ## [Card Name] — [Issuer Bank]\n"
            "• Subheadings: Annual Fee & Renewal Waiver, Reward Rates & Cashback Perks, "
            "Airport Lounge Access & Travel Perks, Key Benefits, Who It Is Best For, Terms & Conditions, Notes\n"
            "• Bullet points under each section\n"
            "• Notes section with bullet points\n"
            "• Terms & Conditions section with key terms\n\n"
            "From the data I have:\n\n"
            "• Card Name: CheQ AU Credit Card\n"
            "• Issuer: AU Small Finance Bank\n"
            "• Annual Fee: 499\n"
            "• Fee Waiver Spend: 100000 (meaning fee waived if spending 1L+)\n"
            "• Cashback Rate Primary: 0.12 (12% on utility & bill payments via CheQ app)\n"
            "• Other Cashback: 1.5% on other spends\n"
            "• Lounge Visits: 4 per year\n"
            "• Forex Markup: 3.5%\n"
            "• Supports UPI: true\n"
            "• Notes: India's first LED credit card\n"
            "• Apply URL available"
        )
        cleaned = clean_agent_response(dump)
        assert "Great! I found" not in cleaned
        assert "Now I need to format" not in cleaned
        assert "From the data I have" not in cleaned
        assert "## CheQ AU Credit Card — AU Small Finance Bank" in cleaned
        assert "### Annual Fee & Renewal Waiver" in cleaned
        assert "### Reward Rates & Cashback Perks" in cleaned
        assert "### Airport Lounge Access & Travel Perks" in cleaned
        assert "### Key Benefits" in cleaned
        assert "### Who It Is Best For" in cleaned
        assert "### Terms & Conditions" in cleaned
        assert "### Notes" in cleaned
        assert "₹499" in cleaned
        assert "India's first LED credit card" in cleaned

    def test_rupay_screenshot_deliberation_monologue(self):
        rupay_leak = (
            'Great. The knowledge base returned many RuPay credit cards that support UPI. '
            'I need to pick the "best" ones for UPI QR code payments. The user asks "What are the best RuPay '
            'credit cards for UPI QR code payments in India?" I should provide a concise answer with top recommendations. '
            'The instructions: Response MUST contain exactly those sections in order. So I need to produce a card '
            '(or maybe multiple cards?) but format requires a single card per response? Could I list multiple cards? '
            'I need to decide. Given constraints, I think I should output the top recommendation: Tata Neu Infinity '
            'HDFC Bank Credit Card. Let\'s extract relevant fields for Tata Neu Infinity:\n\n'
            '• Card Name: Tata Neu Infinity HDFC Bank Credit Card\n'
            '• Issuer: HDFC Bank\n'
            '• Annual Fee: 1499\n'
            '• Fee waiver spend: 300000\n'
            '• Reward type: cashback\n'
            '• Cashback rate primary: 0.1\n'
            '• Lounge visits per year: 8\n'
            '• Forex markup: 2.0\n'
            '• Supports UPI: true\n'
            '• Notes: "Premier RuPay credit card for UPI payments. 1.5% NeuCoins on UPI spends."\n\n'
            'Now I need to create sections:'
        )
        cleaned = clean_agent_response(rupay_leak)
        assert "Great. The knowledge base returned" not in cleaned
        assert "I need to pick" not in cleaned
        assert "The user asks" not in cleaned
        assert "I need to decide" not in cleaned
        assert "Now I need to create sections:" not in cleaned
        assert "## Tata Neu Infinity HDFC Bank Credit Card" in cleaned
        assert "### Annual Fee & Renewal Waiver" in cleaned
        assert "### Reward Rates & Cashback Perks" in cleaned
        assert "₹1,499" in cleaned
        assert "UPI" in cleaned

    def test_fd_backed_duplicate_and_preamble_removal(self):
        fd_sample = (
            "I now have a good list of FD-backed secured credit cards that meet the criteria. "
            "Let me compile the best options for the user.\n\n"
            "Based on my research, the top FD-backed secured credit cards for people with no credit history "
            "or low CIBIL (and no income proof) are:\n\n"
            "IDFC FIRST WOW! Credit Card - IDFC FIRST Bank\n"
            "BOBCARD Swavlamban Credit Card (FD-backed) - Bank of Baroda\n"
            "Let me now format the answer according to the required structure.## IDFC FIRST WOW! Credit Card — IDFC FIRST Bank\n\n"
            "Annual Fee & Renewal Waiver\n"
            "Zero annual fee (Lifetime Free)\n"
            "No renewal fee required\n"
            "No minimum spend requirement for fee waiver\n\n"
            "BOBCARD Swavlamban Credit Card (FD-backed) — Bank of Baroda (BOBCARD)\n"
            "Annual Fee & Renewal Waiver\n"
            "Zero annual fee (Lifetime Free)\n"
        )
        cleaned = clean_agent_response(fd_sample)
        assert "I now have a good list" not in cleaned
        assert "Let me compile the best options" not in cleaned
        assert "Based on my research" not in cleaned
        assert "Let me now format" not in cleaned
        assert "## IDFC FIRST WOW! Credit Card — IDFC FIRST Bank" in cleaned
        assert "## BOBCARD Swavlamban Credit Card" in cleaned
        assert "### Annual Fee & Renewal Waiver" in cleaned
        assert "- Zero annual fee (Lifetime Free)" in cleaned

    def test_preserve_normal_card_output(self):
        normal = (
            "### Axis Atlas Credit Card (Axis Bank)\n"
            "- **Annual Fee:** ₹5,000 + GST\n"
            "- **Rewards:** 5 EDGE Miles per ₹100 on travel\n"
            "- **Lounge:** Tiered domestic & international lounge access\n"
        )
        assert clean_agent_response(normal) == normal.strip()

    def test_preserve_normal_questionnaire(self):
        quest = (
            "### 📋 Credit Card Profile Questionnaire (Quick 1-Minute Intake)\n"
            "Please answer the 15 questions below:\n"
            "1. Monthly Take-Home Income\n"
        )
        assert clean_agent_response(quest) == quest.strip()

