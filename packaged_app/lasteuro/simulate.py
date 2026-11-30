"""Simulated Popote customers, with the true effect of a coupon written in and hidden from the model.

The course world has orders, deliveries and complaints but no coupons, so we generate them.
"""
import numpy as np
import pandas as pd

FEATURES = [
    "recency_days", "orders_90d", "avg_basket",
    "late_deliveries_90d", "complaints_90d", "tenure_months", "notifications_on",
]
HIDDEN = ["segment", "p_stay_no_coupon", "p_stay_coupon", "true_uplift"]

# Chance of ordering again within 30 days without a coupon, and what the 8 € coupon adds.
SEGMENTS = {
    "persuadable": {"stay": 0.40, "effect": 0.35},    # the coupon changes their mind
    "sure_thing": {"stay": 0.85, "effect": 0.00},     # stay anyway
    "lost_cause": {"stay": 0.05, "effect": 0.00},     # leave anyway
    "sleeping_dog": {"stay": 0.75, "effect": -0.05},  # a contact makes them leave
}
NOISE_SHARE = 0.15  # customers whose segment follows no rule: the model cannot learn them


def assign_segments(df, rng):
    seg = np.full(len(df), "sure_thing", dtype=object)
    troubled = (df.late_deliveries_90d + df.complaints_90d >= 2) & df.recency_days.between(15, 45)
    seg[troubled.to_numpy()] = "persuadable"
    seg[((df.notifications_on == 0) & (df.orders_90d >= 4)).to_numpy()] = "sleeping_dog"
    seg[(df.recency_days > 60).to_numpy()] = "lost_cause"
    noisy = rng.random(len(df)) < NOISE_SHARE
    seg[noisy] = rng.choice(list(SEGMENTS), noisy.sum())
    return seg


def make_customers(n, rng):
    df = pd.DataFrame({
        "customer_id": np.arange(n),
        "recency_days": rng.integers(1, 90, n),
        "orders_90d": rng.poisson(4, n),
        "avg_basket": rng.normal(25, 8, n).clip(8, 80).round(2),
        "late_deliveries_90d": rng.poisson(0.8, n),
        "complaints_90d": rng.poisson(0.3, n),
        "tenure_months": rng.integers(1, 48, n),
        "notifications_on": (rng.random(n) < 0.8).astype(int),
    })
    df["segment"] = assign_segments(df, rng)
    base = df.segment.map(lambda s: SEGMENTS[s]["stay"]).to_numpy()
    effect = df.segment.map(lambda s: SEGMENTS[s]["effect"]).to_numpy()
    df["p_stay_no_coupon"] = np.clip(base + rng.normal(0, 0.05, n), 0.01, 0.99)
    df["p_stay_coupon"] = np.clip(df.p_stay_no_coupon + effect, 0.0, 1.0)
    df["true_uplift"] = df.p_stay_coupon - df.p_stay_no_coupon
    return df


def draw_outcomes(df, treated, rng):
    """1 if the customer orders again within 30 days."""
    p = np.where(treated == 1, df.p_stay_coupon, df.p_stay_no_coupon)
    return (rng.random(len(df)) < p).astype(int)
