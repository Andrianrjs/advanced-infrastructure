"""Fill the profile store BEFORE the first lookup (a "batch job", like a nightly run).

Run it inside the churn box:  docker compose exec churn python build_profiles.py
Only some customers:          docker compose exec churn python build_profiles.py --limit 500
More at the same time:        docker compose exec churn python build_profiles.py --workers 64

It reads customers from the legacy system ONCE each and writes one profile per customer into Redis,
with a time-to-live. 2,000 customers x 4 slow calls one after the other would take about 35 minutes,
so it asks for WORKERS customers at the same time (threads): about a minute with 32.
A real legacy system has a limit too (this one struggles above 40 calls at once): ask its owners
before you hit it this hard.
"""
import argparse
import json
import random
import time
from concurrent.futures import ThreadPoolExecutor

import legacy
from profile import TTL_SECONDS, key, store  # the same store and keys as profile.py

WORKERS = 32
SEED = 1   # --limit picks the same customers every time


def build_one(customer_id, tries=2):
    """Read one customer from the legacy system and store the profile. Return True if it is stored."""
    for attempt in range(1, tries + 1):
        try:
            profile = legacy.fetch_profile(customer_id)
            store.set(key(customer_id), json.dumps(profile), ex=TTL_SECONDS)
            return True
        except Exception as e:  # one failing customer must not stop the job: report it, try once more, go on
            legacy.log(f"{customer_id}: not stored ({e}), attempt {attempt} of {tries}")
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None, help="how many customers to load (default: all)")
    ap.add_argument("--workers", type=int, default=WORKERS, help="how many customers at the same time")
    a = ap.parse_args()

    start = time.perf_counter()
    ids = sorted(legacy.list_customer_ids())
    if a.limit is not None:
        ids = random.Random(SEED).sample(ids, min(a.limit, len(ids)))
    with ThreadPoolExecutor(max(1, a.workers)) as pool:
        stored = sum(pool.map(build_one, ids))
    seconds = time.perf_counter() - start
    print(f"{stored} of {len(ids)} profiles written to Redis in {seconds:.1f} s ({a.workers} at a time)")
    print(f"keys in Redis now: {store.dbsize()}")


if __name__ == "__main__":
    main()
