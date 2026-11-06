"""legacy: Popote's OLD order system (a fake). Slow on purpose, sometimes busy on purpose.

Popote started with one big application that takes orders, books deliveries and handles complaints.
It still holds every customer's history, and every team that needs to know a customer asks it again.
Every call waits 150 to 350 ms; about 3 calls in 100 answer "503 busy, try again", and more when it
is overloaded (more than 40 calls at the same time). One customer profile = 4 calls = about 1 second.

  GET  /customers                    every customer: id and name (one call)
  GET  /customers/{id}               identity, district, which store serves them, signup date
  GET  /customers/{id}/orders        orders of the last 12 months
  GET  /customers/{id}/deliveries    promised vs actual minutes, for each order
  GET  /customers/{id}/tickets       complaints to support
  POST /admin/new_order/{id}         the customer orders NOW (for the stale-profile experiment)
  GET  /health  GET /metrics

ALL DATA IS SYNTHETIC: world/data/customers.json (mounted read-only at /world). New orders are kept in
memory only: `docker compose restart legacy` forgets them.
"""
import asyncio
import os
import random
import sys
import time
from datetime import datetime

from fastapi import FastAPI, HTTPException

sys.path.insert(0, os.environ.get("WORLD_DIR", "/world"))
from data_access import (legacy_customer, legacy_deliveries, legacy_orders,  # noqa: E402  (lives in /world)
                         legacy_tickets, load_customers)
from metrics import log, metrics  # noqa: E402

SLOW_MS = (int(os.environ.get("SLOW_MIN_MS", 150)), int(os.environ.get("SLOW_MAX_MS", 350)))
ERROR_RATE = float(os.environ.get("ERROR_RATE", 0.03))
OVERLOAD_ABOVE = int(os.environ.get("OVERLOAD_ABOVE", 40))   # calls in flight before it struggles
rng = random.Random(int(os.environ.get("SEED", 2026)))        # seeded: same waits and errors, run after run

app = FastAPI(title="Popote legacy order system (fake, slow on purpose)")
CUSTOMERS, TODAY = load_customers()
in_flight = 0


async def legacy_call(path):
    """The slow part: every call waits, and a few fail. asyncio.sleep lets other calls run meanwhile."""
    global in_flight
    in_flight += 1
    start = time.perf_counter()
    try:
        await asyncio.sleep(rng.uniform(*SLOW_MS) / 1000)
        overload = max(0, in_flight - OVERLOAD_ABOVE) * 0.02
        if rng.random() < ERROR_RATE + overload:
            metrics.record((time.perf_counter() - start) * 1000, ok=False)
            log(f"503 busy on {path} ({in_flight} calls in flight)")
            raise HTTPException(503, "legacy order system busy, try again")
        metrics.record((time.perf_counter() - start) * 1000)
    finally:
        in_flight -= 1


def find(cid):
    if cid not in CUSTOMERS:
        raise HTTPException(404, f"no customer {cid}")
    return CUSTOMERS[cid]


@app.get("/health")
def health():
    return {"ok": True, "service": "legacy", "version": "2009.4", "session": 1, "where": "laptop",
            "customers": len(CUSTOMERS), "slow_ms": SLOW_MS, "error_rate": ERROR_RATE}


@app.get("/metrics")
def get_metrics():
    return metrics.snapshot(in_flight=in_flight)


@app.get("/customers")
async def list_customers():
    await legacy_call("/customers")
    return [{"customer_id": c["id"], "name": f"{c['first_name']} {c['last_name']}"} for c in CUSTOMERS.values()]


@app.get("/customers/{cid}")
async def customer(cid: str):
    await legacy_call(f"/customers/{cid}")
    return legacy_customer(find(cid))


@app.get("/customers/{cid}/orders")
async def orders(cid: str):
    await legacy_call(f"/customers/{cid}/orders")
    return legacy_orders(find(cid))


@app.get("/customers/{cid}/deliveries")
async def deliveries(cid: str):
    await legacy_call(f"/customers/{cid}/deliveries")
    return legacy_deliveries(find(cid))


@app.get("/customers/{cid}/tickets")
async def tickets(cid: str):
    await legacy_call(f"/customers/{cid}/tickets")
    return legacy_tickets(find(cid))


@app.post("/admin/new_order/{cid}")
def new_order(cid: str):
    """The customer just ordered (today, now), and the delivery went fine. The legacy system knows
    at once. Does your profile store?"""
    c = find(cid)
    now = datetime.now().strftime("%H:%M")
    n = sum(len(x["orders"]) for x in CUSTOMERS.values()) + 1
    order = [f"O-{n:06d}", f"{TODAY.isoformat()}T{now}", 42.6, 9, 30, 21]
    c["orders"].append(order)
    log(f"new order {order[0]} for {cid} at {now}")
    return {"recorded": legacy_orders({"orders": [order]})[0], "orders_now": len(c["orders"]),
            "last_order_at": order[1]}
