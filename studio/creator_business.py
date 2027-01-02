"""Local-first creator business records for LUNAVIKO.

This module tracks creator activity; it does not connect to banks, handle payments,
promise earnings, or make legal/tax determinations. Keep records local and never
store passwords, payment credentials, government IDs, or private customer data.
"""
from __future__ import annotations

import json
import math
import os
import tempfile
from datetime import date
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
TRANSACTION_TYPES = {"income", "expense"}
INCOME_STATUSES = {"estimated", "received"}
EXPENSE_STATUSES = {"planned", "paid"}
OPPORTUNITY_STATUSES = {"unverified", "verified", "applied", "declined", "closed"}


def empty_business_data() -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "transactions": [],
        "content_metrics": [],
        "asset_licenses": [],
        "opportunities": [],
        "digital_assets": [],
        "client_projects": [],
        "sponsorship_drafts": [],
    }


def _atomic_save(path: str | Path, payload: dict[str, Any]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        with open(temporary, "r", encoding="utf-8") as handle:
            checked = json.load(handle)
        if checked != payload:
            raise ValueError("Business record failed JSON round-trip validation")
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def load_business_data(path: str | Path) -> dict[str, Any]:
    target = Path(path)
    if not target.exists():
        return empty_business_data()
    with target.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict) or data.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Unsupported or invalid creator business data schema")
    for key in ("digital_assets", "client_projects", "sponsorship_drafts"):
        data.setdefault(key, [])
    for key in ("transactions", "content_metrics", "asset_licenses", "opportunities", "digital_assets", "client_projects", "sponsorship_drafts"):
        if not isinstance(data.get(key), list):
            raise ValueError(f"Invalid creator business data: {key} must be a list")
    return data


def save_business_data(path: str | Path, data: dict[str, Any]) -> None:
    if not isinstance(data, dict) or data.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Unsupported or invalid creator business data schema")
    for key in ("digital_assets", "client_projects", "sponsorship_drafts"):
        data.setdefault(key, [])
    for key in ("transactions", "content_metrics", "asset_licenses", "opportunities", "digital_assets", "client_projects", "sponsorship_drafts"):
        if not isinstance(data.get(key), list):
            raise ValueError(f"{key} must be a list")
    _atomic_save(path, data)


def _text(value: str, field: str) -> str:
    value = str(value or "").strip()
    if not value:
        raise ValueError(f"{field} is required")
    return value


def _amount(value: int | float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("amount must be a positive number")
    amount = float(value)
    if not math.isfinite(amount) or amount <= 0:
        raise ValueError("amount must be a finite positive number")
    return round(amount, 2)


def add_transaction(
    data: dict[str, Any], *, kind: str, amount: int | float, currency: str,
    description: str, status: str, occurred_on: str | None = None,
) -> dict[str, Any]:
    if kind not in TRANSACTION_TYPES:
        raise ValueError("kind must be income or expense")
    allowed = INCOME_STATUSES if kind == "income" else EXPENSE_STATUSES
    if status not in allowed:
        raise ValueError(f"status for {kind} must be one of: {', '.join(sorted(allowed))}")
    currency = _text(currency, "currency").upper()
    if len(currency) != 3 or not currency.isalpha():
        raise ValueError("currency must be a three-letter code such as INR")
    record = {
        "kind": kind, "amount": _amount(amount), "currency": currency,
        "description": _text(description, "description"), "status": status,
        "date": occurred_on or date.today().isoformat(),
    }
    date.fromisoformat(record["date"])
    data.setdefault("transactions", []).append(record)
    return record


def add_content_metrics(
    data: dict[str, Any], *, content_id: str, platform: str, views: int,
    watch_time_minutes: float, subscribers_gained: int = 0,
    measured_on: str | None = None,
) -> dict[str, Any]:
    if any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in (views, subscribers_gained)):
        raise ValueError("views and subscribers_gained must be non-negative integers")
    if isinstance(watch_time_minutes, bool) or not isinstance(watch_time_minutes, (int, float)):
        raise ValueError("watch_time_minutes must be a non-negative number")
    if not math.isfinite(float(watch_time_minutes)) or watch_time_minutes < 0:
        raise ValueError("watch_time_minutes must be a non-negative number")
    record = {
        "content_id": _text(content_id, "content_id"),
        "platform": _text(platform, "platform"),
        "views": views, "watch_time_minutes": round(float(watch_time_minutes), 2),
        "subscribers_gained": subscribers_gained,
        "measured_on": measured_on or date.today().isoformat(),
    }
    date.fromisoformat(record["measured_on"])
    data.setdefault("content_metrics", []).append(record)
    return record


def add_asset_license(
    data: dict[str, Any], *, asset_name: str, asset_type: str, source: str,
    license_name: str, permitted_use: str, attribution_required: bool = False,
    attribution_text: str = "", proof_reference: str = "",
) -> dict[str, Any]:
    if not isinstance(attribution_required, bool):
        raise ValueError("attribution_required must be true or false")
    if attribution_required and not attribution_text.strip():
        raise ValueError("attribution_text is required when attribution is required")
    record = {
        "asset_name": _text(asset_name, "asset_name"),
        "asset_type": _text(asset_type, "asset_type"),
        "source": _text(source, "source"),
        "license": _text(license_name, "license_name"),
        "permitted_use": _text(permitted_use, "permitted_use"),
        "attribution_required": attribution_required,
        "attribution_text": attribution_text.strip(),
        "proof_reference": proof_reference.strip(),
    }
    data.setdefault("asset_licenses", []).append(record)
    return record


def add_opportunity(
    data: dict[str, Any], *, name: str, category: str, source_url: str,
    checked_on: str, status: str = "unverified", notes: str = "",
) -> dict[str, Any]:
    if status not in OPPORTUNITY_STATUSES:
        raise ValueError(f"status must be one of: {', '.join(sorted(OPPORTUNITY_STATUSES))}")
    date.fromisoformat(checked_on)
    record = {
        "name": _text(name, "name"), "category": _text(category, "category"),
        "source_url": _text(source_url, "source_url"), "checked_on": checked_on,
        "status": status, "notes": notes.strip(),
    }
    data.setdefault("opportunities", []).append(record)
    return record


def summarize_transactions(data: dict[str, Any]) -> dict[str, dict[str, float]]:
    """Summarize each currency separately; never mix estimates with received income."""
    summary: dict[str, dict[str, float]] = {}
    for item in data.get("transactions", []):
        currency = item["currency"]
        bucket = summary.setdefault(currency, {
            "estimated_income": 0.0, "received_income": 0.0,
            "planned_expenses": 0.0, "paid_expenses": 0.0,
        })
        if item["kind"] == "income":
            key = "estimated_income" if item["status"] == "estimated" else "received_income"
        else:
            key = "planned_expenses" if item["status"] == "planned" else "paid_expenses"
        bucket[key] = round(bucket[key] + float(item["amount"]), 2)
    return summary
