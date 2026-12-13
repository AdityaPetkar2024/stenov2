"""Deterministic slot filling driven by the procedure card."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

CARD_DIR = Path(__file__).resolve().parents[4] / "procedures"


@lru_cache
def load_card(card_id: str = "elec_billing_bescom_ka") -> dict:
    return json.loads((CARD_DIR / f"{card_id}.json").read_text(encoding="utf-8"))


def state(fields: dict[str, dict], card_id: str = "elec_billing_bescom_ka") -> dict:
    """fields: {key: {value, confirmed, origin}}"""
    card = load_card(card_id)
    req = card["required_fields"]
    missing = [f["key"] for f in req if not fields.get(f["key"], {}).get("value")]
    readback = [f for f in req if f.get("readback") and fields.get(f["key"], {}).get("value")]
    unconfirmed = [f["key"] for f in readback if not fields[f["key"]].get("confirmed")]
    ready = card.get("ready_fields", [f["key"] for f in req])
    return {
        "card_id": card_id,
        "card_label": card.get("label", {}),
        "needs_bill_photo": card.get("needs_bill_photo", False),
        "show_missing": [k for k in card.get("show_missing", missing) if k in missing],
        "ready": all(fields.get(k, {}).get("value") for k in ready),
        "missing_fields": missing,
        "next_field": missing[0] if missing else None,
        "readback_fields": [{"key": f["key"], "digit_by_digit": f.get("digit_by_digit", False),
                             "value": fields[f["key"]]["value"]} for f in readback],
        "unconfirmed_readback": unconfirmed,
        "complete": not missing,
    }
