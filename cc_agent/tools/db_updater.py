"""
DB Updater Tools — Read, diff, patch, and write the cards_db.json knowledge base.

These tools are used exclusively by the KB Updater Agent which runs as a
background task AFTER the user has received their recommendation.

Design principles:
  - Atomic writes (write-to-temp then rename) to avoid corrupt JSON on crash
  - Field-level diff so only changed values are logged and patched
  - Append-only changelog (cards_db_changelog.jsonl) for full audit history
  - New cards are only added if they pass a minimum completeness check
  - No field is silently deleted — removals must be explicit and logged
"""
import json
import os
import re
import time
import tempfile
import shutil
from copy import deepcopy
from datetime import datetime, timezone
from typing import Optional, Any

from google.adk.tools import ToolContext

# ── Paths ─────────────────────────────────────────────────────────────────────
_THIS_DIR   = os.path.dirname(os.path.abspath(__file__))
DB_PATH     = os.path.normpath(os.path.join(_THIS_DIR, "..", "data", "cards_db.json"))
LOG_PATH    = os.path.normpath(os.path.join(_THIS_DIR, "..", "data", "cards_db_changelog.jsonl"))

# Minimum fields a new card entry must have before being written to the DB
REQUIRED_CARD_FIELDS = {
    "card_id", "card_name", "issuer", "annual_fee",
    "reward_type", "best_for_categories",
}

# Fields whose values are compared for numeric drift detection
NUMERIC_FIELDS = {
    "annual_fee", "fee_waiver_spend", "min_income_monthly", "min_cibil",
    "cashback_rate_primary", "lounge_visits_per_year", "forex_markup_pct",
}

# ── Internal helpers ───────────────────────────────────────────────────────────

def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _slugify(name: str) -> str:
    """Turns 'HDFC Millennia Credit Card' → 'hdfc_millennia_credit_card'."""
    name = name.lower().strip()
    name = re.sub(r"[^a-z0-9]+", "_", name)
    return name.strip("_")


def _atomic_write_json(path: str, data: Any) -> None:
    """Writes JSON atomically: write temp file, then os.replace."""
    dir_name = os.path.dirname(path)
    fd, tmp_path = tempfile.mkstemp(dir=dir_name, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.write("\n")
        os.replace(tmp_path, path)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def _append_log(entry: dict) -> None:
    """Appends one JSON line to the changelog file."""
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


# ── Public Tool Functions ─────────────────────────────────────────────────────

def read_cards_db(
    tool_context: Optional[ToolContext] = None,
) -> list:
    """
    Reads and returns the full cards_db.json as a Python list.

    Returns:
        List of card dicts. Empty list if file doesn't exist or is corrupt.
    """
    if not os.path.exists(DB_PATH):
        return []
    try:
        with open(DB_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return []


def diff_card(
    existing_card: dict,
    updated_card: dict,
    tool_context: Optional[ToolContext] = None,
) -> dict:
    """
    Computes a field-level diff between the existing DB record and an updated card.

    Only reports fields that have CHANGED. Ignores fields present only in
    `updated_card` that are entirely new (those are handled by `apply_card_update`).

    Args:
        existing_card: Current record from cards_db.json.
        updated_card:  New data from research/validation agents.

    Returns:
        dict with keys:
          card_id (str), has_changes (bool),
          changes (list of {field, old_value, new_value, change_type})
          new_fields (list of {field, value})   ← fields not in existing
    """
    card_id   = existing_card.get("card_id", updated_card.get("card_id", "unknown"))
    changes   = []
    new_fields = []

    all_keys = set(existing_card.keys()) | set(updated_card.keys())

    for key in all_keys:
        old_val = existing_card.get(key)
        new_val = updated_card.get(key)

        if key not in existing_card:
            new_fields.append({"field": key, "value": new_val})
            continue

        if key not in updated_card:
            # Field present in DB but missing from update — do NOT remove it
            continue

        if old_val == new_val:
            continue

        # Classify the change type
        if key in NUMERIC_FIELDS:
            try:
                old_num = float(old_val) if old_val is not None else None
                new_num = float(new_val) if new_val is not None else None
                if old_num is not None and new_num is not None:
                    pct = abs(new_num - old_num) / max(abs(old_num), 1) * 100
                    change_type = f"numeric_drift_{pct:.1f}pct"
                else:
                    change_type = "value_changed"
            except (TypeError, ValueError):
                change_type = "value_changed"
        elif isinstance(old_val, list) and isinstance(new_val, list):
            added   = [x for x in new_val if x not in old_val]
            removed = [x for x in old_val if x not in new_val]
            change_type = f"list_changed(+{len(added)}/-{len(removed)})"
        elif old_val is None and new_val is not None:
            change_type = "was_null_now_set"
        elif old_val is not None and new_val is None:
            change_type = "was_set_now_null"
        else:
            change_type = "value_changed"

        changes.append({
            "field": key,
            "old_value": old_val,
            "new_value": new_val,
            "change_type": change_type,
        })

    return {
        "card_id":     card_id,
        "card_name":   existing_card.get("card_name", updated_card.get("card_name", "")),
        "has_changes": bool(changes or new_fields),
        "changes":     changes,
        "new_fields":  new_fields,
    }


def get_pending_updates(
    tool_context: Optional[ToolContext] = None,
) -> dict:
    """
    Compares session-state validated_cards + live_card_data against cards_db.json
    and returns a pending-update manifest.

    Returns:
        dict:
          cards_to_update (list): existing cards with changed fields
          cards_to_add    (list): brand-new cards not in DB
          cards_unchanged (list): card_ids with no differences
          db_card_count   (int):  current number of entries in DB
    """
    db_cards = read_cards_db()
    db_index = {c["card_id"]: c for c in db_cards}

    # Gather candidate cards from session state
    candidates = []
    if tool_context:
        for key in ("validated_cards", "live_card_data"):
            raw = tool_context.state.get(key, [])
            # validated_cards wraps the card under a "card" or "verified_data" key
            for item in raw:
                if isinstance(item, dict):
                    card = (
                        item.get("verified_data")
                        or item.get("card")
                        or item
                    )
                    if isinstance(card, dict) and card.get("card_name"):
                        candidates.append(card)

    # De-duplicate candidates by card_id
    seen: set[str] = set()
    unique_candidates: list[dict] = []
    for card in candidates:
        cid = card.get("card_id") or _slugify(card.get("card_name", "unknown"))
        card.setdefault("card_id", cid)
        if cid not in seen:
            seen.add(cid)
            unique_candidates.append(card)

    to_update   = []
    to_add      = []
    unchanged   = []

    for card in unique_candidates:
        cid = card["card_id"]
        if cid in db_index:
            diff = diff_card(db_index[cid], card)
            if diff["has_changes"]:
                to_update.append(diff)
            else:
                unchanged.append(cid)
        else:
            # New card — check completeness before scheduling for insertion
            missing = REQUIRED_CARD_FIELDS - set(card.keys())
            to_add.append({
                "card_id": cid,
                "card_name": card.get("card_name", "Unknown"),
                "card": card,
                "ready_to_add": not bool(missing),
                "missing_required_fields": list(missing),
            })

    return {
        "cards_to_update": to_update,
        "cards_to_add":    to_add,
        "cards_unchanged": unchanged,
        "db_card_count":   len(db_cards),
        "candidate_count": len(unique_candidates),
    }


def apply_card_update(
    card_id: str,
    field_patches: dict,
    source_url: str,
    reason: str,
    tool_context: Optional[ToolContext] = None,
) -> dict:
    """
    Applies field-level patches to an existing card record in cards_db.json.
    Only the fields listed in `field_patches` are overwritten — no other
    fields are touched.

    Args:
        card_id:       Unique card ID to patch.
        field_patches: Dict of {field_name: new_value} to apply.
        source_url:    URL that is the authority for these values.
        reason:        Human-readable explanation (e.g. "annual_fee corrected
                       by validator — official site shows ₹1,499 not ₹999").

    Returns:
        dict: {success, card_id, fields_updated, skipped_fields, message}
    """
    db_cards = read_cards_db()
    index    = {c["card_id"]: i for i, c in enumerate(db_cards)}

    if card_id not in index:
        return {
            "success": False,
            "card_id": card_id,
            "message": f"card_id '{card_id}' not found in DB.",
        }

    pos  = index[card_id]
    card = deepcopy(db_cards[pos])

    fields_updated = []
    skipped_fields = []
    log_changes    = []

    for field, new_val in field_patches.items():
        old_val = card.get(field)
        if old_val == new_val:
            skipped_fields.append(field)
            continue
        card[field]   = new_val
        fields_updated.append(field)
        log_changes.append({"field": field, "old": old_val, "new": new_val})

    if not fields_updated:
        return {
            "success":        True,
            "card_id":        card_id,
            "fields_updated": [],
            "skipped_fields": skipped_fields,
            "message":        "No changes needed — all values already match.",
        }

    # Stamp the record with update metadata
    card["last_updated"]    = _now_iso()
    card["last_updated_by"] = "kb_updater_agent"
    card["last_source_url"] = source_url

    db_cards[pos] = card
    _atomic_write_json(DB_PATH, db_cards)

    # Append to changelog
    _append_log({
        "event":          "card_updated",
        "timestamp":      _now_iso(),
        "card_id":        card_id,
        "card_name":      card.get("card_name"),
        "reason":         reason,
        "source_url":     source_url,
        "changes":        log_changes,
        "agent":          "kb_updater_agent",
    })

    return {
        "success":        True,
        "card_id":        card_id,
        "fields_updated": fields_updated,
        "skipped_fields": skipped_fields,
        "message":        f"Updated {len(fields_updated)} field(s) for '{card_id}'.",
    }


def add_new_card(
    card_data: dict,
    source_url: str,
    reason: str,
    tool_context: Optional[ToolContext] = None,
) -> dict:
    """
    Appends a brand-new card to cards_db.json.

    Args:
        card_data:  Full card dict. Must include all REQUIRED_CARD_FIELDS.
        source_url: URL of the authoritative source for this card.
        reason:     Why this card is being added (e.g. "New card discovered
                    during research for travel category").

    Returns:
        dict: {success, card_id, message, missing_fields}
    """
    # Auto-generate card_id if absent
    if not card_data.get("card_id") and card_data.get("card_name"):
        card_data["card_id"] = _slugify(card_data["card_name"])

    missing = REQUIRED_CARD_FIELDS - set(card_data.keys())
    if missing:
        return {
            "success":        False,
            "card_id":        card_data.get("card_id", "unknown"),
            "message":        f"Cannot add card — missing required fields: {sorted(missing)}",
            "missing_fields": sorted(missing),
        }

    db_cards = read_cards_db()
    existing_ids = {c["card_id"] for c in db_cards}
    card_id = card_data["card_id"]

    if card_id in existing_ids:
        return {
            "success": False,
            "card_id": card_id,
            "message": f"Card '{card_id}' already exists. Use apply_card_update() to patch it.",
            "missing_fields": [],
        }

    # Stamp metadata
    card_data["last_updated"]    = _now_iso()
    card_data["last_updated_by"] = "kb_updater_agent"
    card_data["last_source_url"] = source_url

    db_cards.append(card_data)
    _atomic_write_json(DB_PATH, db_cards)

    _append_log({
        "event":      "card_added",
        "timestamp":  _now_iso(),
        "card_id":    card_id,
        "card_name":  card_data.get("card_name"),
        "reason":     reason,
        "source_url": source_url,
        "agent":      "kb_updater_agent",
    })

    return {
        "success":        True,
        "card_id":        card_id,
        "message":        f"New card '{card_data.get('card_name')}' added to DB.",
        "missing_fields": [],
    }


def get_db_stats(
    tool_context: Optional[ToolContext] = None,
) -> dict:
    """
    Returns quick statistics about the current cards_db.json.

    Returns:
        dict: total_cards, issuers (list), reward_types (dict),
              cards_with_tnc (int), last_updated_cards (list of 5 most recent)
    """
    db_cards = read_cards_db()
    if not db_cards:
        return {"total_cards": 0, "issuers": [], "reward_types": {}}

    issuers      = sorted({c.get("issuer", "Unknown") for c in db_cards})
    reward_types: dict[str, int] = {}
    for c in db_cards:
        rt = c.get("reward_type", "unknown")
        reward_types[rt] = reward_types.get(rt, 0) + 1

    # Sort by last_updated descending
    sorted_cards = sorted(
        [c for c in db_cards if c.get("last_updated")],
        key=lambda x: x["last_updated"],
        reverse=True,
    )
    recently_updated = [
        {"card_id": c["card_id"], "card_name": c.get("card_name"), "updated": c["last_updated"]}
        for c in sorted_cards[:5]
    ]

    return {
        "total_cards":         len(db_cards),
        "issuers":             issuers,
        "reward_types":        reward_types,
        "recently_updated":    recently_updated,
        "db_path":             DB_PATH,
        "changelog_path":      LOG_PATH,
    }


def mark_db_update_complete(
    summary: str,
    tool_context: Optional[ToolContext] = None,
) -> str:
    """
    Records a session-state flag that the DB update run is finished
    and logs a summary entry to the changelog.

    Args:
        summary: Human-readable summary of what was updated this run.
    """
    _append_log({
        "event":     "update_run_complete",
        "timestamp": _now_iso(),
        "summary":   summary,
        "agent":     "kb_updater_agent",
    })
    if tool_context:
        tool_context.state["db_update_complete"] = True
        tool_context.state["db_update_summary"]  = summary
    return f"DB update run complete. Summary: {summary}"

