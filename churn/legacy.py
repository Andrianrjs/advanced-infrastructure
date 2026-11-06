"""How `churn` talks to the legacy order system. You do not need to edit this file.

fetch_profile(customer_id) makes the 4 slow calls (customer, orders, deliveries, tickets) and turns the
answers into a PROFILE with world/features.py: the few numbers the churn model needs about the
customer. That is about 1 second, every time, for every lookup.
"""
import os
import sys
import time
from datetime import datetime

import httpx

sys.path.insert(0, os.environ.get("WORLD_DIR", "/world"))
from data_access import load  # noqa: E402  (lives in /world)
from features import build_profile  # noqa: E402
from metrics import log  # noqa: E402,F401  (profile.py and build_profiles.py use legacy.log)

LEGACY_URL = os.environ.get("LEGACY_URL", "http://legacy:8010")
TRIES = 3   # the legacy system sometimes answers 503: try again, up to 3 times in total
TODAY = datetime.fromisoformat(load("customers.json")["today"]).date()   # the world's today (6 Nov 2026)
client = httpx.Client(base_url=LEGACY_URL, timeout=10)


class NotFound(Exception):
    pass


def get(path):
    """One call to the legacy system, with a retry when it says 503 (busy) or does not answer."""
    for attempt in range(1, TRIES + 1):
        try:
            r = client.get(path)
        except httpx.TransportError as e:
            if attempt == TRIES:
                raise
            log(f"legacy did not answer on {path} ({e}), try {attempt + 1}")
            time.sleep(0.05)
            continue
        if r.status_code == 404:
            raise NotFound(path)
        if r.status_code == 503 and attempt < TRIES:
            log(f"legacy 503 on {path}, try {attempt + 1}")
            time.sleep(0.05)
            continue
        r.raise_for_status()
        return r.json()


def list_customer_ids():
    return [c["customer_id"] for c in get("/customers")]


def fetch_profile(customer_id):
    """4 calls to the legacy system -> one profile (a small dict that can be stored as JSON)."""
    customer = get(f"/customers/{customer_id}")
    orders = get(f"/customers/{customer_id}/orders")
    deliveries = get(f"/customers/{customer_id}/deliveries")
    tickets = get(f"/customers/{customer_id}/tickets")
    profile = build_profile(customer, orders, deliveries, tickets, TODAY)
    profile["read_from_legacy_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return profile
