"""Spending guard and cache for the Google Maps tools.

Every billable Google call goes through `charge()` first. It counts events per
SKU per calendar month in ~/.gw-mcp/maps_usage.json and refuses any call that
would push a SKU past GUARD_FRACTION of its free monthly allowance.

Results are cached in ~/.gw-mcp/maps_cache/ for 30 days (Google's limit for
caching coordinates and route data).
"""

import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

STATE_DIR = Path(os.environ.get("GW_MCP_STATE_DIR", Path.home() / ".gw-mcp"))
USAGE_FILE = STATE_DIR / "maps_usage.json"
CACHE_DIR = STATE_DIR / "maps_cache"
CACHE_TTL_SECONDS = 30 * 24 * 3600
GUARD_FRACTION = float(os.environ.get("MAPS_GUARD_FRACTION", "0.5"))

# Free monthly allowance per SKU (Google Maps Platform price list).
FREE_CAPS = {
    "text_search_ids_only": None,  # unlimited
    "text_search_pro": 5_000,
    "place_details_enterprise": 1_000,
    "route_matrix_essentials": 10_000,  # per element
    "compute_routes_essentials": 10_000,
}


class BudgetExceeded(RuntimeError):
    pass


def _month() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def _load_usage() -> dict:
    if USAGE_FILE.exists():
        data = json.loads(USAGE_FILE.read_text())
        if data.get("month") == _month():
            return data
    return {"month": _month(), "events": {}}


def charge(sku: str, events: int) -> None:
    """Record `events` against `sku`, or raise BudgetExceeded without recording."""
    if events <= 0:
        return
    if sku not in FREE_CAPS:
        raise ValueError(f"Unknown SKU {sku}")
    usage = _load_usage()
    used = usage["events"].get(sku, 0)
    cap = FREE_CAPS[sku]
    if cap is not None:
        limit = int(cap * GUARD_FRACTION)
        if used + events > limit:
            raise BudgetExceeded(
                f"Blocked to avoid charges: {sku} would reach {used + events} of the "
                f"{limit} allowed this month ({int(GUARD_FRACTION * 100)}% of the "
                f"{cap:,} free events). Nothing was sent to Google."
            )
    usage["events"][sku] = used + events
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    USAGE_FILE.write_text(json.dumps(usage, indent=2))


def usage_report() -> dict:
    usage = _load_usage()
    skus = {}
    for sku, cap in FREE_CAPS.items():
        used = usage["events"].get(sku, 0)
        if cap is None:
            skus[sku] = {"used": used, "free_cap": "unlimited"}
            continue
        limit = int(cap * GUARD_FRACTION)
        skus[sku] = {
            "used": used,
            "guard_limit": limit,
            "free_cap": cap,
            "remaining_before_guard": max(limit - used, 0),
        }
    return {"month": usage["month"], "guard_fraction": GUARD_FRACTION, "skus": skus}


def _cache_path(kind: str, key) -> Path:
    raw = json.dumps([kind, key], sort_keys=True, ensure_ascii=False)
    return CACHE_DIR / f"{kind}-{hashlib.sha256(raw.encode()).hexdigest()[:32]}.json"


def cache_get(kind: str, key):
    path = _cache_path(kind, key)
    if not path.exists():
        return None
    entry = json.loads(path.read_text())
    if time.time() - entry["ts"] > CACHE_TTL_SECONDS:
        path.unlink(missing_ok=True)
        return None
    return entry["data"]


def cache_has(kind: str, key) -> bool:
    return cache_get(kind, key) is not None


def cache_put(kind: str, key, data) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    _cache_path(kind, key).write_text(
        json.dumps({"ts": time.time(), "data": data}, ensure_ascii=False)
    )
