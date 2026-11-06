"""Where `churn` gets a customer's profile: CACHE-ASIDE with Redis (the profile store).

get_profile(customer_id) returns two things: the profile (a dict) and where it came from:
"legacy" or "cache".

  1. look in Redis first, under the key "profile:<customer id>";
  2. found (a "hit")    -> return it, with "cache"        (a few milliseconds);
  3. not found ("miss") -> ask the legacy system (4 slow calls, about 1 second), keep the profile
                           in Redis with a time-to-live (TTL), return it, with "legacy".

Redis stores text: the profile goes in as JSON text (json.dumps) and comes back with json.loads.
You may edit this file (try another TTL_SECONDS): then run  docker compose restart churn
"""
import json
import os
import time

import redis

import legacy

# The profile store (Redis, in memory). Short timeouts (1 s): if Redis is down, we want to know fast.
store = redis.Redis.from_url(os.environ.get("REDIS_URL", "redis://redis:6379/0"), decode_responses=True,
                             socket_connect_timeout=1, socket_timeout=1)
TTL_SECONDS = 24 * 3600   # one day: build_profiles.py runs every night, a profile never lives longer
SKIP_REDIS_SECONDS = 10   # after a Redis failure, don't even try it for 10 s
skip_until = 0.0


def key(customer_id):
    return f"profile:{customer_id}"


def ask_redis(command, *args, **kwargs):
    """Run one Redis command. If Redis is down, answer None and leave it alone for a while:
    a dead cache must not make us slower than no cache at all (finding a stopped box can take seconds)."""
    global skip_until
    if time.monotonic() < skip_until:
        return None
    try:
        return command(*args, **kwargs)
    except redis.RedisError as e:
        skip_until = time.monotonic() + SKIP_REDIS_SECONDS
        legacy.log(f"redis unavailable ({e}): going to the legacy system for the next {SKIP_REDIS_SECONDS} s")
        return None


def get_profile(customer_id):
    # 1. Look aside, in the store, first.
    text = ask_redis(store.get, key(customer_id))
    if text is not None:
        return json.loads(text), "cache"
    # 2. A miss (or Redis is down): ask the legacy system (about 1 s), then keep the answer for next time.
    profile = legacy.fetch_profile(customer_id)
    ask_redis(store.set, key(customer_id), json.dumps(profile), ex=TTL_SECONDS)
    return profile, "legacy"
