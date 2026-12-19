"""
Tests for the Validator Agent's tools:
  - official_fetcher: retry logic, domain gating
  - document_reader: format detection, section extraction
  - validation_store: CRUD operations, verdict tracking
"""
import pytest
from unittest.mock import patch, MagicMock

from cc_agent.tools.official_fetcher import fetch_official_page, _is_official_domain
from cc_agent.tools.document_reader import (
    _detect_format,
    _parse_pdf,
    _parse_docx,
    find_tnc_document_url,
)
from cc_agent.tools.validation_store import (
    save_validation_result,
    save_tnc_data,
    get_validation_summary,
    get_tnc_for_card,
    mark_validation_complete,
    VERDICT_CONFIRMED,
    VERDICT_CORRECTED,
    VERDICT_DISCREPANCY,
    VERDICT_UNVERIFIED,
)


# ── Mock ToolContext ───────────────────────────────────────────────────────────

class MockToolContext:
    def __init__(self):
        self.state = {}


# ── Official Fetcher Tests ─────────────────────────────────────────────────────

class TestOfficialFetcher:
    def test_official_domain_detection_hdfc(self):
        ok, bank = _is_official_domain("https://www.hdfcbank.com/personal/pay/cards/credit-cards/millennia")
        assert ok is True
        assert bank == "HDFC Bank"

    def test_official_domain_detection_sbi(self):
        ok, bank = _is_official_domain("https://www.sbicard.com/en/personal/credit-cards/cashback/sbi-card-cashback.page")
        assert ok is True
        assert bank == "SBI Card"

    def test_unofficial_domain_rejected(self):
        ok, bank = _is_official_domain("https://www.cardexpert.in/hdfc-millennia-credit-card/")
        assert ok is False
        assert bank == ""

    def test_fetch_unofficial_url_returns_error(self):
        result = fetch_official_page("https://www.paisabazaar.com/credit-card/")
        assert result["success"] is False
        assert "not an official bank domain" in result["error"]
        assert result["is_official"] is False

    @patch("cc_agent.tools.official_fetcher.httpx.Client")
    def test_fetch_success_on_first_attempt(self, mock_client_cls):
        """Successful fetch returns parsed content with attempt_count=1."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "<html><head><title>HDFC Millennia</title></head><body><p>Annual Fee: ₹1000</p></body></html>"
        mock_response.raise_for_status = MagicMock()

        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.get = MagicMock(return_value=mock_response)
        mock_client_cls.return_value = mock_client

        result = fetch_official_page("https://www.hdfcbank.com/personal/pay/cards/credit-cards/millennia")
        assert result["success"] is True
        assert result["attempt_count"] == 1
        assert result["bank_name"] == "HDFC Bank"
        assert "Annual Fee" in result["content"]

    @patch("cc_agent.tools.official_fetcher.httpx.Client")
    @patch("cc_agent.tools.official_fetcher.time.sleep")
    def test_retry_on_500_error(self, mock_sleep, mock_client_cls):
        """Should retry on 500 errors and succeed on 3rd attempt."""
        # First two calls return 500, third returns 200
        responses = [
            MagicMock(status_code=500, text="", raise_for_status=MagicMock()),
            MagicMock(status_code=500, text="", raise_for_status=MagicMock()),
            MagicMock(
                status_code=200,
                text="<html><title>HDFC Millennia</title><body>Card info</body></html>",
                raise_for_status=MagicMock(),
            ),
        ]
        call_count = [0]

        def fake_get(url, headers):
            r = responses[call_count[0]]
            call_count[0] += 1
            return r

        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.get = fake_get
        mock_client_cls.return_value = mock_client

        result = fetch_official_page(
            "https://www.hdfcbank.com/personal/pay/cards/credit-cards/millennia",
            max_retries=3,
        )
        assert result["success"] is True
        assert result["attempt_count"] == 3
        assert mock_sleep.call_count == 2  # slept between attempt 1→2 and 2→3

    @patch("cc_agent.tools.official_fetcher.httpx.Client")
    @patch("cc_agent.tools.official_fetcher.time.sleep")
    def test_fail_after_max_retries(self, mock_sleep, mock_client_cls):
        """Returns success=False after exhausting all retries."""
        import httpx as real_httpx

        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.get = MagicMock(
            side_effect=real_httpx.TimeoutException("timed out")
        )
        mock_client_cls.return_value = mock_client

        result = fetch_official_page(
            "https://www.hdfcbank.com/personal/pay/cards/credit-cards/millennia",
            max_retries=3,
        )
        assert result["success"] is False
        assert "3 attempts" in result["error"]
        assert mock_sleep.call_count == 2


# ── Document Reader Tests ──────────────────────────────────────────────────────

class TestDocumentReader:
    def test_detect_format_pdf_by_extension(self):
        assert _detect_format("https://bank.com/docs/terms.pdf", "") == "pdf"

    def test_detect_format_pdf_by_content_type(self):
        assert _detect_format("https://bank.com/docs/file", "application/pdf") == "pdf"

    def test_detect_format_docx(self):
        fmt = _detect_format(
            "https://bank.com/docs/mitc.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
        assert fmt == "docx"

    def test_detect_format_xlsx(self):
        assert _detect_format("https://bank.com/fees.xlsx", "") == "xlsx"

    def test_detect_format_xls(self):
        assert _detect_format("https://bank.com/fees.xls", "") == "xls"

    def test_detect_format_csv(self):
        assert _detect_format("https://bank.com/data.csv", "") == "csv"

    def test_detect_format_query_params_stripped(self):
        """Query params in URL should not confuse format detection."""
        assert _detect_format("https://bank.com/doc.pdf?v=1&token=abc", "") == "pdf"

    def test_find_tnc_url_from_page_content(self):
        """Should extract PDF links matching T&C patterns from page text."""
        fake_html = """
        Download our Terms and Conditions:
        https://www.hdfcbank.com/content/tnc/millennia-terms-conditions.pdf
        Most Important Terms:
        https://www.hdfcbank.com/content/mitc/millennia-mitc.pdf
        Fee Schedule:
        https://www.hdfcbank.com/content/fees/millennia-fee-schedule.pdf
        """
        result = find_tnc_document_url(fake_html, "HDFC Bank", "HDFC Millennia")
        assert result["found"] is True
        assert len(result["tnc_urls"]) >= 1
        assert len(result["mitc_urls"]) >= 1
        assert len(result["fee_schedule_urls"]) >= 1

    def test_find_tnc_url_no_match(self):
        """Empty page returns found=False."""
        result = find_tnc_document_url("No documents here.", "HDFC Bank", "HDFC Millennia")
        assert result["found"] is False
        assert result["all_doc_urls"] == []


# ── Validation Store Tests ─────────────────────────────────────────────────────

class TestValidationStore:
    def test_save_and_retrieve_confirmed(self):
        ctx = MockToolContext()
        save_validation_result(
            "Amazon Pay ICICI", "annual_fee",
            research_value=0, official_value=0,
            verdict=VERDICT_CONFIRMED,
            source_url="https://www.icicibank.com/...",
            notes="Annual fee confirmed as ₹0 (LTF)",
            tool_context=ctx,
        )
        summary = get_validation_summary(tool_context=ctx)
        assert summary["confirmed"] == 1
        assert summary["corrected"] == 0

    def test_corrected_verdict_counted(self):
        ctx = MockToolContext()
        save_validation_result(
            "SBI Cashback", "annual_fee",
            research_value=999, official_value=1499,
            verdict=VERDICT_CORRECTED,
            source_url="https://www.sbicard.com/...",
            notes="Annual fee is ₹1,499 not ₹999",
            tool_context=ctx,
        )
        summary = get_validation_summary(tool_context=ctx)
        assert summary["corrected"] == 1
        assert summary["confirmed"] == 0

    def test_multiple_verdicts_summed_correctly(self):
        ctx = MockToolContext()
        for verdict in [VERDICT_CONFIRMED, VERDICT_CONFIRMED, VERDICT_CORRECTED,
                        VERDICT_DISCREPANCY, VERDICT_UNVERIFIED]:
            save_validation_result(
                "Card", "field", None, None,
                verdict=verdict, source_url="http://x.com", tool_context=ctx,
            )
        s = get_validation_summary(tool_context=ctx)
        assert s["confirmed"] == 2
        assert s["corrected"] == 1
        assert s["discrepancies"] == 1
        assert s["unverified"] == 1
        assert s["total"] == 5

    def test_save_and_retrieve_tnc(self):
        ctx = MockToolContext()
        sections = {
            "interest_rates": "3.75% per month",
            "fees": "Annual fee ₹1,000",
            "reward_exclusions": "Fuel, EMI excluded",
        }
        save_tnc_data("HDFC Millennia", sections, "https://hdfcbank.com/tnc.pdf", tool_context=ctx)
        retrieved = get_tnc_for_card("HDFC Millennia", tool_context=ctx)
        assert retrieved["sections"]["interest_rates"] == "3.75% per month"
        assert retrieved["source_url"] == "https://hdfcbank.com/tnc.pdf"

    def test_get_tnc_for_missing_card(self):
        ctx = MockToolContext()
        result = get_tnc_for_card("NonExistent Card", tool_context=ctx)
        assert result == {}

    def test_mark_validation_complete(self):
        ctx = MockToolContext()
        assert ctx.state.get("validation_complete") is None
        mark_validation_complete(tool_context=ctx)
        assert ctx.state["validation_complete"] is True

    def test_no_context_safe_defaults(self):
        """All functions must handle None tool_context gracefully."""
        result = get_validation_summary(tool_context=None)
        assert result == {}
        result = get_tnc_for_card("X", tool_context=None)
        assert result == {}

