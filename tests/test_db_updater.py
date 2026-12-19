"""
Tests for DB Updater tools:
  - read/write cards_db.json (atomic write, corrupt-file recovery)
  - diff_card: field-level diffing, numeric drift detection, list merging
  - apply_card_update: patches correct fields, skips unchanged, writes changelog
  - add_new_card: completeness gate, duplicate rejection, atomic write
  - get_pending_updates: diff against session state candidates
  - get_db_stats: summary statistics
"""
import json
import os
import tempfile
import pytest
from unittest.mock import patch
from copy import deepcopy

# We patch DB_PATH and LOG_PATH so tests never touch the real file
import cc_agent.tools.db_updater as dbu


# ── Fixtures ──────────────────────────────────────────────────────────────────

SAMPLE_CARDS = [
    {
        "card_id": "amazon_pay_icici",
        "card_name": "Amazon Pay ICICI Credit Card",
        "issuer": "ICICI Bank",
        "network": "Visa",
        "annual_fee": 0,
        "fee_waiver_spend": None,
        "min_income_monthly": 25000,
        "min_cibil": 700,
        "reward_type": "cashback",
        "best_for_categories": ["online_shopping", "groceries"],
        "cashback_rate_primary": 0.05,
        "lounge_visits_per_year": 0,
        "forex_markup_pct": 3.5,
        "fuel_surcharge_waiver": True,
        "fuel_brands": [],
        "apply_url": "https://www.icicibank.com/...",
        "source_url": "https://cardexpert.in/...",
        "notes": "5% on Amazon Prime",
    },
    {
        "card_id": "sbi_cashback",
        "card_name": "SBI Cashback Credit Card",
        "issuer": "SBI Card",
        "network": "Visa",
        "annual_fee": 999,
        "fee_waiver_spend": 200000,
        "min_income_monthly": 30000,
        "min_cibil": 700,
        "reward_type": "cashback",
        "best_for_categories": ["online_shopping"],
        "cashback_rate_primary": 0.05,
        "lounge_visits_per_year": 0,
        "forex_markup_pct": 3.5,
        "fuel_surcharge_waiver": True,
        "fuel_brands": [],
        "apply_url": "https://www.sbicard.com/...",
        "source_url": "https://cardexpert.in/...",
        "notes": "",
    },
]


@pytest.fixture
def temp_db(tmp_path):
    """Provides a temporary DB file pre-populated with SAMPLE_CARDS."""
    db_file  = tmp_path / "cards_db.json"
    log_file = tmp_path / "cards_db_changelog.jsonl"
    db_file.write_text(json.dumps(SAMPLE_CARDS, indent=2), encoding="utf-8")
    log_file.write_text("", encoding="utf-8")

    with (
        patch.object(dbu, "DB_PATH",  str(db_file)),
        patch.object(dbu, "LOG_PATH", str(log_file)),
    ):
        yield db_file, log_file


# ── read_cards_db ─────────────────────────────────────────────────────────────

class TestReadCardsDb:
    def test_reads_existing_db(self, temp_db):
        cards = dbu.read_cards_db()
        assert len(cards) == 2
        assert cards[0]["card_id"] == "amazon_pay_icici"

    def test_returns_empty_list_for_missing_file(self, tmp_path):
        with patch.object(dbu, "DB_PATH", str(tmp_path / "nonexistent.json")):
            assert dbu.read_cards_db() == []

    def test_returns_empty_list_for_corrupt_json(self, tmp_path):
        bad = tmp_path / "bad.json"
        bad.write_text("{ not valid json }", encoding="utf-8")
        with patch.object(dbu, "DB_PATH", str(bad)):
            assert dbu.read_cards_db() == []


# ── diff_card ─────────────────────────────────────────────────────────────────

class TestDiffCard:
    def test_no_changes_when_identical(self):
        card = deepcopy(SAMPLE_CARDS[0])
        result = dbu.diff_card(card, card)
        assert result["has_changes"] is False
        assert result["changes"] == []

    def test_detects_numeric_field_change(self):
        old = deepcopy(SAMPLE_CARDS[1])   # annual_fee = 999
        new = deepcopy(SAMPLE_CARDS[1])
        new["annual_fee"] = 1499
        result = dbu.diff_card(old, new)
        assert result["has_changes"] is True
        change = next(c for c in result["changes"] if c["field"] == "annual_fee")
        assert change["old_value"] == 999
        assert change["new_value"] == 1499
        assert "numeric_drift" in change["change_type"]

    def test_detects_new_field(self):
        old = deepcopy(SAMPLE_CARDS[0])
        new = deepcopy(SAMPLE_CARDS[0])
        new["interest_rate_monthly"] = "3.75%"
        result = dbu.diff_card(old, new)
        assert result["has_changes"] is True
        new_field = next(f for f in result["new_fields"] if f["field"] == "interest_rate_monthly")
        assert new_field["value"] == "3.75%"

    def test_detects_list_change(self):
        old = deepcopy(SAMPLE_CARDS[0])
        new = deepcopy(SAMPLE_CARDS[0])
        new["best_for_categories"] = ["online_shopping", "groceries", "dining"]
        result = dbu.diff_card(old, new)
        assert result["has_changes"] is True
        change = next(c for c in result["changes"] if c["field"] == "best_for_categories")
        assert "list_changed" in change["change_type"]

    def test_does_not_flag_fields_missing_from_update(self):
        """Fields in DB but absent from the update dict should NOT be flagged."""
        old = deepcopy(SAMPLE_CARDS[0])
        new = {"card_id": "amazon_pay_icici", "card_name": "Amazon Pay ICICI Credit Card"}
        result = dbu.diff_card(old, new)
        # Only card_name present in new → no changes (it matches)
        assert result["has_changes"] is False

    def test_null_to_value_change_type(self):
        old = deepcopy(SAMPLE_CARDS[0])
        old["joining_bonus"] = None
        new = deepcopy(SAMPLE_CARDS[0])
        new["joining_bonus"] = "₹500 voucher"
        result = dbu.diff_card(old, new)
        change = next(c for c in result["changes"] if c["field"] == "joining_bonus")
        assert change["change_type"] == "was_null_now_set"


# ── apply_card_update ─────────────────────────────────────────────────────────

class TestApplyCardUpdate:
    def test_patches_field_and_writes_db(self, temp_db):
        db_file, log_file = temp_db
        result = dbu.apply_card_update(
            card_id="sbi_cashback",
            field_patches={"annual_fee": 1499},
            source_url="https://www.sbicard.com/...",
            reason="Validator corrected annual_fee from ₹999 to ₹1,499",
        )
        assert result["success"] is True
        assert "annual_fee" in result["fields_updated"]

        # Verify the file was actually updated
        written = json.loads(db_file.read_text())
        sbi = next(c for c in written if c["card_id"] == "sbi_cashback")
        assert sbi["annual_fee"] == 1499
        assert sbi["last_updated_by"] == "kb_updater_agent"

    def test_skips_unchanged_fields(self, temp_db):
        result = dbu.apply_card_update(
            card_id="sbi_cashback",
            field_patches={"annual_fee": 999},   # same as existing value
            source_url="https://www.sbicard.com/...",
            reason="Test",
        )
        assert result["success"] is True
        assert "annual_fee" in result["skipped_fields"]
        assert result["fields_updated"] == []

    def test_returns_error_for_unknown_card_id(self, temp_db):
        result = dbu.apply_card_update(
            card_id="nonexistent_card",
            field_patches={"annual_fee": 0},
            source_url="https://example.com",
            reason="Test",
        )
        assert result["success"] is False
        assert "not found" in result["message"]

    def test_changelog_entry_written(self, temp_db):
        db_file, log_file = temp_db
        dbu.apply_card_update(
            card_id="sbi_cashback",
            field_patches={"annual_fee": 1499},
            source_url="https://www.sbicard.com/...",
            reason="Validator correction",
        )
        lines = log_file.read_text().strip().splitlines()
        assert len(lines) == 1
        entry = json.loads(lines[0])
        assert entry["event"] == "card_updated"
        assert entry["card_id"] == "sbi_cashback"
        assert any(c["field"] == "annual_fee" for c in entry["changes"])

    def test_multiple_fields_patched_atomically(self, temp_db):
        db_file, _ = temp_db
        result = dbu.apply_card_update(
            card_id="sbi_cashback",
            field_patches={"annual_fee": 1499, "min_income_monthly": 35000, "notes": "Updated"},
            source_url="https://www.sbicard.com/...",
            reason="Multi-field update",
        )
        assert result["success"] is True
        assert len(result["fields_updated"]) == 3
        written = json.loads(db_file.read_text())
        sbi = next(c for c in written if c["card_id"] == "sbi_cashback")
        assert sbi["annual_fee"] == 1499
        assert sbi["min_income_monthly"] == 35000


# ── add_new_card ──────────────────────────────────────────────────────────────

class TestAddNewCard:
    NEW_CARD = {
        "card_id": "hdfc_millennia",
        "card_name": "HDFC Bank Millennia Credit Card",
        "issuer": "HDFC Bank",
        "annual_fee": 1000,
        "reward_type": "cashback",
        "best_for_categories": ["online_shopping", "dining"],
        "cashback_rate_primary": 0.05,
        "min_income_monthly": 35000,
        "min_cibil": 700,
    }

    def test_adds_new_card_successfully(self, temp_db):
        db_file, _ = temp_db
        result = dbu.add_new_card(
            card_data=deepcopy(self.NEW_CARD),
            source_url="https://cardexpert.in/hdfc-millennia/",
            reason="Discovered during travel research session",
        )
        assert result["success"] is True
        written = json.loads(db_file.read_text())
        assert any(c["card_id"] == "hdfc_millennia" for c in written)
        assert len(written) == 3  # was 2 + new

    def test_rejects_duplicate_card_id(self, temp_db):
        result = dbu.add_new_card(
            card_data={"card_id": "amazon_pay_icici", "card_name": "X",
                       "issuer": "Y", "annual_fee": 0, "reward_type": "cashback",
                       "best_for_categories": []},
            source_url="https://x.com",
            reason="Test",
        )
        assert result["success"] is False
        assert "already exists" in result["message"]

    def test_rejects_incomplete_card(self, temp_db):
        incomplete = {"card_id": "partial_card", "card_name": "Partial Card"}
        result = dbu.add_new_card(
            card_data=incomplete,
            source_url="https://x.com",
            reason="Test",
        )
        assert result["success"] is False
        assert "missing required fields" in result["message"]
        assert len(result["missing_fields"]) > 0

    def test_auto_generates_card_id_from_name(self, temp_db):
        card = deepcopy(self.NEW_CARD)
        del card["card_id"]
        card["card_name"] = "Kotak 811 Credit Card"
        result = dbu.add_new_card(
            card_data=card,
            source_url="https://kotak.com",
            reason="Auto-ID test",
        )
        assert result["success"] is True
        assert result["card_id"] == "kotak_811_credit_card"

    def test_changelog_entry_for_new_card(self, temp_db):
        _, log_file = temp_db
        dbu.add_new_card(
            card_data=deepcopy(self.NEW_CARD),
            source_url="https://cardexpert.in/",
            reason="New card test",
        )
        entry = json.loads(log_file.read_text().strip().splitlines()[-1])
        assert entry["event"] == "card_added"
        assert entry["card_id"] == "hdfc_millennia"


# ── get_db_stats ──────────────────────────────────────────────────────────────

class TestGetDbStats:
    def test_returns_correct_total(self, temp_db):
        stats = dbu.get_db_stats()
        assert stats["total_cards"] == 2

    def test_lists_issuers(self, temp_db):
        stats = dbu.get_db_stats()
        assert "ICICI Bank" in stats["issuers"]
        assert "SBI Card" in stats["issuers"]

    def test_reward_type_counts(self, temp_db):
        stats = dbu.get_db_stats()
        assert stats["reward_types"].get("cashback", 0) == 2

    def test_empty_db_returns_safe_defaults(self, tmp_path):
        empty = tmp_path / "empty.json"
        empty.write_text("[]", encoding="utf-8")
        with patch.object(dbu, "DB_PATH", str(empty)):
            stats = dbu.get_db_stats()
        assert stats["total_cards"] == 0


# ── slugify helper ────────────────────────────────────────────────────────────

class TestSlugify:
    def test_basic_slugify(self):
        assert dbu._slugify("HDFC Millennia Credit Card") == "hdfc_millennia_credit_card"

    def test_special_chars_stripped(self):
        slug = dbu._slugify("Amazon Pay ICICI (Visa)")
        assert "(" not in slug
        assert " " not in slug

    def test_numbers_preserved(self):
        assert "811" in dbu._slugify("Kotak 811 Credit Card")

