"""churn: Popote's customer service API. Customer id -> churn risk, segment and what marketing does.

  GET /customers/C-0042/risk
  -> {"customer_id": "C-0042", "churn_risk": 0.93, "segment": "at_risk", "action": "send a 20% coupon",
      "profile_source": "legacy", "timings_ms": {"profile": 1012.4, "model": 0.4, "total": 1013.1}, ...}

The churn model (world/churn/model.json, XGBoost on one CPU core) needs a few numbers about the
customer: days since the last order, orders in 30 and 90 days, late deliveries, complaints... That
PROFILE comes from profile.get_profile(customer_id): the file you edit. The model answers in well
under a millisecond. Where the profile comes from decides whether a lookup takes 1 ms or 1 s.

Contract: CONTRACTS.md, section 2. /health and /metrics: section 1.
"""
import json
import os
import sys
import threading
import time
from pathlib import Path

import httpx
import numpy as np
import redis
import xgboost as xgb
from fastapi import FastAPI, HTTPException

import legacy
import profile
from metrics import log, metrics

WORLD = Path(os.environ.get("WORLD_DIR", "/world"))
sys.path.insert(0, str(WORLD))
from features import ACTIONS, segment, to_row  # noqa: E402  (lives in /world)

META = json.loads((WORLD / "churn" / "metadata.json").read_text())
booster = xgb.Booster()
booster.load_model(WORLD / "churn" / "model.json")
booster.set_param({"nthread": 1})   # one customer at a time: one CPU core is enough
MODEL = f"{META['name']} {META['version']}"

app = FastAPI(title="Popote churn: churn risk and segment")
redis_status = {"name": "redis", "ok": False, "detail": "not checked yet"}


def watch_redis():
    """Every 2 s, look at the profile store (in the background: a stopped Redis can take seconds)."""
    watcher = redis.Redis.from_url(os.environ.get("REDIS_URL", "redis://redis:6379/0"),
                                   socket_connect_timeout=1, socket_timeout=1)
    while True:
        try:
            keys = watcher.dbsize()
            memory = watcher.info("memory")["used_memory_human"]
            redis_status.update(ok=True, detail=f"{keys} keys, {memory}B", keys=keys)
        except redis.RedisError as e:
            redis_status.update(ok=False, detail=f"down: {e}", keys=None)
        time.sleep(2)


threading.Thread(target=watch_redis, daemon=True).start()


@app.get("/health")
def health():
    return {"ok": True, "service": "churn", "version": "1.0", "session": 1, "where": "laptop",
            "model": MODEL, "profile_module": profile.__file__}


@app.get("/metrics")
def get_metrics():
    return metrics.snapshot(deps=[dict(redis_status)], model=MODEL)


@app.get("/customers/{customer_id}/risk")
def risk(customer_id: str):
    t0 = time.perf_counter()
    try:
        p, source = profile.get_profile(customer_id)
    except legacy.NotFound:
        raise HTTPException(404, f"no customer {customer_id}")
    except httpx.HTTPError as e:
        ms = (time.perf_counter() - t0) * 1000
        metrics.record(ms, ok=False)
        log(f"{customer_id} FAILED after {ms:.0f} ms: the legacy system did not answer ({e})")
        raise HTTPException(502, f"the legacy order system did not answer: {e}")
    t1 = time.perf_counter()
    churn = float(booster.inplace_predict(np.array([to_row(p)]))[0])
    seg = segment(p, churn)
    t2 = time.perf_counter()

    timings = {"profile": round((t1 - t0) * 1000, 1), "model": round((t2 - t1) * 1000, 2),
               "total": round((t2 - t0) * 1000, 1)}
    metrics.record(timings["total"], cache_hit=source == "cache",
                   recent={"customer_id": customer_id, "ms": timings["total"], "source": source,
                           "churn_risk": round(churn, 3), "segment": seg})
    log(f"{customer_id} {source:6} {timings['total']:8.1f} ms  risk {churn:.2f} {seg}")
    return {"customer_id": customer_id, "churn_risk": round(churn, 3), "segment": seg,
            "profile_source": source, "timings_ms": timings, "name": p["name"], "district": p["district"],
            "action": ACTIONS[seg], "model": MODEL, "profile": p}
