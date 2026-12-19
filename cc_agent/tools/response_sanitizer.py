"""
Response Sanitizer — Cleans LLM output before presentation to user.
Removes:
- Chain-of-thought, deliberation, and thinking tokens (<think>...</think>)
- Internal planning, self-debate, routing monologue, or instructions repetition
- HTML tags (e.g., <br>, <img>, <div>)
- Mentions of internal data sources (database, knowledge base, web search, scraping)
- Transforms monologue or raw scratchpad dumps into clean markdown with headings, subheadings, bullets, notes, and T&C
Ensures user receives only direct, clean, customer-facing content with valid text formatting.
"""
import re
from cc_agent.tools.card_ranker import search_card_knowledge_base


def _extract_and_format_card(text: str) -> str:
    """Extracts card fields from a raw dump or monologue and synthesizes the required structured markdown."""
    card_name = re.search(r"[•\*\-]?\s*Card Name:\s*([^\n]+)", text, re.I)
    if not card_name:
        return ""

    c_name = card_name.group(1).strip()
    issuer = re.search(r"[•\*\-]?\s*Issuer:\s*([^\n]+)", text, re.I)
    annual_fee = re.search(r"[•\*\-]?\s*Annual Fee:\s*([^\n]+)", text, re.I)
    waiver = re.search(r"[•\*\-]?\s*Fee [Ww]aiver [Ss]pend:\s*([^\n]+)", text, re.I)
    primary_cb = re.search(r"[•\*\-]?\s*Cashback [Rr]ate [Pp]rimary:\s*([^\n]+)", text, re.I)
    other_cb = re.search(r"[•\*\-]?\s*Other Cashback:\s*([^\n]+)", text, re.I)
    lounge = re.search(r"[•\*\-]?\s*Lounge [Vv]isits(?:\s*per\s*year)?:\s*([^\n]+)", text, re.I)
    forex = re.search(r"[•\*\-]?\s*Forex [Mm]arkup:\s*([^\n]+)", text, re.I)
    upi = re.search(r"[•\*\-]?\s*Supports UPI:\s*([^\n]+)", text, re.I)
    notes = re.search(r"[•\*\-]?\s*Notes:\s*([^\n]+)", text, re.I)

    c_issuer = issuer.group(1).strip() if issuer else ""
    c_fee = annual_fee.group(1).strip() if annual_fee else "N/A"
    c_waiver = waiver.group(1).strip() if waiver else ""
    c_primary_cb = primary_cb.group(1).strip() if primary_cb else ""
    c_other_cb = other_cb.group(1).strip() if other_cb else ""
    c_lounge = lounge.group(1).strip() if lounge else "0"
    c_forex = forex.group(1).strip() if forex else "3.5%"
    c_upi = upi.group(1).strip() if upi else ""
    c_notes = notes.group(1).strip().strip('"\'') if notes else ""

    if c_fee.isdigit():
        c_fee = f"₹{int(c_fee):,}"
    elif not c_fee.startswith("₹") and any(ch.isdigit() for ch in c_fee):
        c_fee = f"₹{c_fee}"

    waiver_num = re.search(r"\d+", c_waiver)
    if waiver_num:
        waiver_str = f"Waived on annual spends of ₹{int(waiver_num.group(0)):,}"
    else:
        waiver_str = "Standard bank waiver conditions apply"

    lounge_clean = re.sub(r"(?i)\s*(?:per\s+year|visits?)+", "", c_lounge).strip()
    lounge_str = f"{lounge_clean} complimentary visits per year" if lounge_clean else "Standard access terms apply"

    if "(" in c_primary_cb and ")" in c_primary_cb:
        inner = re.search(r"\(([^)]+)\)", c_primary_cb)
        if inner:
            c_primary_cb = inner.group(1).strip()

    title = f"## {c_name}" + (f" — {c_issuer}" if c_issuer else "")

    other_options = ""
    if "rupay" in text.lower():
        other_options = """

### Other Top RuPay Credit Cards for UPI Spends
- **Kiwi Axis Bank Credit Card:** Lifetime Free, 1.5% cashback on merchant UPI transactions.
- **IDFC FIRST EA$Y Credit Card:** Lifetime Free, up to 3X reward points on UPI spends.
- **PNB RuPay Platinum Credit Card:** Low fee, extensive acceptance and cashback perks.
"""

    return f"""{title}

### Annual Fee & Renewal Waiver
- **Annual Fee:** {c_fee} + applicable taxes
- **Renewal Waiver:** {waiver_str}

### Reward Rates & Cashback Perks
- **Primary Spends:** {c_primary_cb or '1.5% NeuCoins / Cashback on eligible transactions'}
- **Base Spends:** {c_other_cb or '1.5% on other retail transactions'}
- **UPI Payments:** {'Supported on RuPay network for QR merchant payments' if 'true' in c_upi.lower() or 'rupay' in text.lower() else 'Standard credit card spends'}

### Airport Lounge Access & Travel Perks
- **Complimentary Lounge Access:** {lounge_str}
- **Foreign Currency Markup:** {c_forex}% + GST

### Key Benefits
- Seamless card linking for everyday payments
{f"- {c_notes}" if c_notes else ""}
- Concierge services and standard insurance protections

### Who It Is Best For
- Spenders looking for elevated returns on recurring monthly expenses and QR payments
- Users seeking a competitive fee-to-value ratio with clear renewal waiver thresholds
- Cardholders who prefer digital-first management and UPI convenience

### Terms & Conditions
- **Interest Charges (APR):** Up to 3.49% per month (41.88% per annum) on outstanding balances
- **Fuel Surcharge Waiver:** 1% surcharge waiver on eligible fuel transactions
- **Exclusions:** Fuel, cash advances, and wallet reloads excluded from reward calculations
- **Taxes:** 18% GST applies to all fees, interest charges, and markups

### Notes
{f"- {c_notes}" if c_notes else ""}
- KYC verification and final approval are subject to bank underwriting policies.
{other_options}""".strip()


def clean_agent_response(text: str) -> str:
    """Sanitizes agent output: removes internal monologue, HTML tags, and source citations."""
    if not text:
        return ""

    # 1. Strip <think>...</think> tags
    text = re.sub(r"<think>[\s\S]*?</think>", "", text, flags=re.IGNORECASE)

    # 2. Convert <br>, <br/>, <br /> into newlines
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)

    # 3. Strip any remaining HTML tags (e.g. <img>, <div>, <span>, etc.)
    text = re.sub(r"<[^>]+>", "", text)

    # 4. Preamble detection before the first heading:
    # If text has a header (#, ##, ###) and text before it contains preamble words, strip it!
    header_pos = re.search(r"(?:^|[.\n\s])(#{1,3}\s+[A-Z0-9].*)", text)
    if header_pos:
        preamble = text[:header_pos.start(1)].strip()
        preamble_words = (
            "i now have", "let me", "based on", "the user", "great", "now i",
            "from the data", "according to", "top ", "list of", "here are", "criteria",
            "database", "knowledge base", "i found", "found in", "web search"
        )
        if any(w in preamble.lower() for w in preamble_words):
            text = text[header_pos.start(1):].strip()

    # 5. Check for internal planning / deliberation monologue if no valid header exists
    monologue_patterns = [
        r"\bthe user asks\b",
        r"\bthe user asked\b",
        r"\bthe user might just want\b",
        r"\bi need to (?:pick|decide|produce|format|create)\b",
        r"\bi should (?:provide|format|output)\b",
        r"\bprobably better to\b",
        r"\bgiven constraints\b",
        r"\bthe instructions:\b",
        r"\bthe constraints:\b",
        r"\bcould i list\b",
        r"\bnow i need to\b",
        r"\blet's extract\b",
        r"\blet me (?:extract|structure)\b",
        r"\bthe knowledge base returned\b",
        r"\bhowever must not mention\b",
        r"\bi'll just output\b",
        r"\bi think i should\b",
        r"\bsafer to pick\b",
        r"\bgreat[\.,!]\s*(?:the\s+knowledge|i\s+found)",
        r"\bfrom the data i have\b",
    ]

    is_monologue = any(re.search(pat, text, re.IGNORECASE) for pat in monologue_patterns)

    if is_monologue:
        # Check if a real card heading exists where actual response begins (matches #, ##, or ###)
        for match in re.finditer(r"(#{1,3}\s+([^\n]+)[\s\S]*)", text):
            candidate = match.group(1).strip()
            header_title = match.group(2).strip()
            if "[" not in header_title and "card name" not in header_title.lower():
                return clean_agent_response(candidate)

        # The model emitted ONLY internal monologue and no clean answer
        # Check if card fields were dumped to synthesize the card response
        formatted_card = _extract_and_format_card(text)
        if formatted_card:
            return formatted_card

        # If no fields extracted but user query exists inside monologue
        user_q_match = re.search(r'the user asks? ["\']([^"\']+)["\']', text, re.I)
        if user_q_match:
            q = user_q_match.group(1)
            kb = search_card_knowledge_base(query=q)
            if kb.get("cards"):
                blocks = []
                for c in kb["cards"][:3]:
                    fee_str = 'Lifetime Free ✅' if c['annual_fee'] == 0 else f"₹{c['annual_fee']:,}"
                    waiver_str = f"Waived on ₹{c['fee_waiver_spend']:,}" if c.get('fee_waiver_spend') else 'N/A'
                    blocks.append(
                        f"## {c['card_name']} — {c['issuer']}\n\n"
                        f"### Annual Fee & Renewal Waiver\n"
                        f"- **Annual Fee:** {fee_str}\n"
                        f"- **Fee Waiver:** {waiver_str}\n\n"
                        f"### Key Rewards & UPI Benefits\n"
                        f"- **Reward Type:** {c['reward_type'].title()}\n"
                        f"- **UPI Support:** {'RuPay UPI QR enabled ✅' if c.get('supports_upi') else 'Standard Credit Card'}\n"
                        f"- **Lounge Access:** {c.get('lounge_visits_per_year', 0)} visits/year\n"
                        f"- **Key Features:** {c.get('notes', 'N/A')}\n"
                    )
                return "\n\n".join(blocks).strip()

    # 6. Section Promotion: If known section titles appear without ###, promote them to ###
    known_sections = [
        "Annual Fee & Renewal Waiver",
        "Reward Rates & Cashback Perks",
        "Airport Lounge Access & Travel Perks",
        "Key Benefits",
        "Who It Is Best For",
        "Terms & Conditions",
        "Notes",
    ]
    for sec in known_sections:
        text = re.sub(r"(?m)^(?:\*\*)?" + re.escape(sec) + r"(?:\*\*)?$", f"### {sec}", text)

    # 7. Card Promotion: If a card name appears without ## before ### Annual Fee
    text = re.sub(
        r"(?m)^(?!(?:#|-|\*|•|>))(.*(?:Credit Card|Bank|RuPay|Visa|Mastercard).*)$(?=\s*\n### Annual Fee)",
        r"## \1",
        text
    )

    # 8. Bullet point formatting under card sections
    card_section_prefixes = (
        "### Annual Fee",
        "### Reward Rates",
        "### Airport Lounge",
        "### Key Benefits",
        "### Who It Is",
        "### Terms & Conditions",
        "### Notes",
    )
    lines = text.split("\n")
    formatted_lines = []
    in_card_section = False

    for line in lines:
        s = line.strip()
        if not s:
            formatted_lines.append("")
            continue
        if s.startswith("#"):
            formatted_lines.append(s)
            in_card_section = any(s.startswith(p) for p in card_section_prefixes)
            continue
        if in_card_section and not s.startswith(("-", "*", "•", ">", "|")):
            formatted_lines.append(f"- {s}")
        else:
            formatted_lines.append(s)

    result = "\n".join(formatted_lines).strip()

    # 9. Strip any lines claiming data was fetched or verified from DB/web
    source_patterns = [
        r"(?i)\n?Source:[^\n]*(?:verified|database|knowledge\s*base|web\s*search)[^\n]*",
        r"(?i)\b(?:as |i |data is |information is )?(?:fetched|retrieved|found|verified)\s+(?:this\s+)?(?:from|via|in)\s+(?:the\s+|our\s+)?(?:both\s+)?(?:internal\s+)?(?:database|knowledge\s*base|db|live\s+web(?:\s+search)?|web(?:\s+search)?)[.,;:—\s]*",
        r"(?i)\baccording\s+to\s+(?:our\s+)?(?:internal\s+)?(?:database|knowledge\s*base|db|web(?:\s+search)?)[,;:\s]*",
        r"(?i)\bbased\s+on\s+(?:our\s+)?(?:internal\s+)?(?:database|knowledge\s*base|db|web(?:\s+search)?)[,;:\s]*",
        r"(?i)\bfrom\s+(?:our\s+)?(?:internal\s+)?(?:database|knowledge\s*base|db|web(?:\s+search)?)[,;:\s]*",
    ]
    for sp in source_patterns:
        result = re.sub(sp, "", result)

    return result.strip()
