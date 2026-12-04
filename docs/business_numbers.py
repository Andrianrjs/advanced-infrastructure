"""The numbers of docs/BUSINESS.md, computed with the product's own code. Writes nothing.

Run from the repository root (under a minute, needs the packages of packaged_app/lasteuro/requirements.txt):

    python docs/business_numbers.py

Same random draws as packaged_app/lasteuro/run.py, on the three worlds of DECISIONS.md (seeds 42, 7, 123).
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "packaged_app" / "lasteuro"))

import numpy as np
import pandas as pd

import simulate
from allocate import COUPON_COST, CUSTOMER_VALUE, allocate, even_spread
from run import EXPERIMENT_WEEKS, N_CUSTOMERS, WEEKLY_BUDGET, draw_week, evaluate, experiment_week, new_seed
from simulate import FEATURES, make_customers
from uplift import TwoModelUplift, qini_coefficient

SEEDS = [42, 7, 123]
MAX_COUPONS = int(WEEKLY_BUDGET // COUPON_COST)
BREAK_EVEN = COUPON_COST / CUSTOMER_VALUE  # a coupon pays if it keeps more than 0.08 customer


def world(seed):
    """The flow of run.py: four weeks of random coupons, a model trained on weeks 1 to 3, week 5's pool."""
    rng = np.random.default_rng(seed)
    customers = make_customers(N_CUSTOMERS, rng)
    weeks, last = [], set()
    for week in range(1, EXPERIMENT_WEEKS + 1):
        data, last = experiment_week(customers, week, rng, last)
        weeks.append(data)
    experiment = pd.concat(weeks, ignore_index=True)
    model, qini = train_and_gate(experiment, EXPERIMENT_WEEKS)
    week5, can_receive = draw_week(customers, EXPERIMENT_WEEKS + 1, rng, last)
    week5["uplift_score"] = model.predict(week5[FEATURES])
    pool = week5[can_receive]
    even = even_spread(pool, WEEKLY_BUDGET, new_seed(rng))
    without_holdout = week5[~week5.customer_id.isin(last)]
    return customers, experiment, qini, pool, even, without_holdout


def train_and_gate(experiment, gate_week):
    """Train on the weeks before gate_week, read the Qini coefficient on gate_week."""
    train = experiment[experiment.week < gate_week]
    test = experiment[experiment.week == gate_week]
    model = TwoModelUplift().fit(train[FEATURES], train.treated, train.stayed)
    qini = qini_coefficient(model.predict(test[FEATURES]), test.treated.to_numpy(), test.stayed.to_numpy())
    return model, qini


def kept_by_model(model, pool):
    scored = pool.copy()
    scored["uplift_score"] = model.predict(scored[FEATURES])
    return evaluate(allocate(scored, WEEKLY_BUDGET))["expected_customers_kept"]


def value(kept, coupons, customer_value=CUSTOMER_VALUE):
    return round(kept * customer_value - coupons * COUPON_COST)


def base_numbers(seed):
    customers, experiment, qini, pool, even, without_holdout = world(seed)
    model, even_res = evaluate(allocate(pool, WEEKLY_BUDGET)), evaluate(even)
    control = experiment[experiment.treated == 0]
    ranked = pool.sort_values("uplift_score", ascending=False)
    true_gain = np.cumsum(ranked.true_uplift.to_numpy() * CUSTOMER_VALUE - COUPON_COST)
    peak = int(np.argmax(true_gain)) + 1
    model_stop = ranked[ranked.uplift_score > BREAK_EVEN]
    half_value = ranked[ranked.uplift_score * CUSTOMER_VALUE / 2 > COUPON_COST].head(MAX_COUPONS)
    half_value_kept = float(half_value.true_uplift.sum())
    row = {
        "share persuadables in the world": round((customers.segment == "persuadable").mean(), 3),
        "no reorder within 30 days, no coupon": round(1 - control.stayed.mean(), 3),
        "gate: week 4 Qini (> 0 passes)": round(qini, 2),
        "kept, model": model["expected_customers_kept"],
        "kept, even spread": even_res["expected_customers_kept"],
        "kept per 1,000 EUR, model": model["kept_per_1000_eur"],
        "kept per 1,000 EUR, even spread": even_res["kept_per_1000_eur"],
        "stay anyway, model": model["share_to_customers_who_stay_anyway"],
        "stay anyway, even spread": even_res["share_to_customers_who_stay_anyway"],
        "value EUR, model": model["value_eur"],
        "value EUR, even spread": even_res["value_eur"],
        "cost EUR per kept customer, model": round(WEEKLY_BUDGET / model["expected_customers_kept"]),
        "cost EUR per kept customer, even spread": round(WEEKLY_BUDGET / even_res["expected_customers_kept"]),
        # The last euro: where the curve flattens.
        "true uplift of coupons 201-250": round(float(ranked.true_uplift.iloc[200:250].mean()), 3),
        "true last euro: coupons": peak,
        "true last euro: EUR a week": peak * COUPON_COST,
        "true last euro: value EUR": round(true_gain[peak - 1]),
        "model's own stop: coupons": len(model_stop),
        "model's own stop: EUR a week": len(model_stop) * COUPON_COST,
        "model's own stop: true value EUR": value(float(model_stop.true_uplift.sum()), len(model_stop)),
        # Price of the held-out group once the model runs.
        "kept if nobody were held out": evaluate(allocate(without_holdout, WEEKLY_BUDGET))["expected_customers_kept"],
        # Wrong by half: a kept customer is worth 50 EUR.
        "half value: coupons sent": len(half_value),
        "half value: value EUR, model": value(half_value_kept, len(half_value), CUSTOMER_VALUE / 2),
        "half value: value EUR, even spread": value(even_res["expected_customers_kept"], even_res["coupons"], CUSTOMER_VALUE / 2),
    }
    # The ramp: the model spends a share of the budget, the even spread the rest, on the same pool.
    for share in (0.5, 0.9):
        n_model = int(MAX_COUPONS * share)
        model_arm = allocate(pool, n_model * COUPON_COST)
        rest = pool[~pool.customer_id.isin(model_arm.customer_id)]
        even_arm = even_spread(rest, (MAX_COUPONS - n_model) * COUPON_COST, seed)
        row[f"ramp {share:.0%} model: value EUR"] = value(
            float(model_arm.true_uplift.sum() + even_arm.true_uplift.sum()), len(model_arm) + len(even_arm))
    # Length of the experiment: train on fewer weeks, gate on the next one.
    for gate_week in (2, 3):
        short_model, short_qini = train_and_gate(experiment, gate_week)
        row[f"train {gate_week - 1} week(s): gate Qini"] = round(short_qini, 2)
        row[f"train {gate_week - 1} week(s): kept, model"] = kept_by_model(short_model, pool)
    return row


def half_effect_numbers(seed):
    """Wrong by half: the coupon moves a persuadable by +17.5 points instead of +35."""
    original = simulate.SEGMENTS["persuadable"]["effect"]
    simulate.SEGMENTS["persuadable"]["effect"] = original / 2
    try:
        _, _, qini, pool, even, _ = world(seed)
    finally:
        simulate.SEGMENTS["persuadable"]["effect"] = original
    model, even_res = evaluate(allocate(pool, WEEKLY_BUDGET)), evaluate(even)
    return {
        "half effect: gate Qini": round(qini, 2),
        "half effect: kept, model": model["expected_customers_kept"],
        "half effect: kept per 1,000 EUR, model": model["kept_per_1000_eur"],
        "half effect: value EUR, model": model["value_eur"],
        "half effect: kept, even spread": even_res["expected_customers_kept"],
        "half effect: value EUR, even spread": even_res["value_eur"],
    }


def effect_numbers(seed, effect):
    """What Popote would measure in weeks 1 to 4, and what the model earns, for a given coupon effect."""
    original = simulate.SEGMENTS["persuadable"]["effect"]
    simulate.SEGMENTS["persuadable"]["effect"] = effect
    try:
        _, experiment, qini, pool, _, _ = world(seed)
    finally:
        simulate.SEGMENTS["persuadable"]["effect"] = original
    measured = experiment.groupby("treated").stayed.mean()
    return {
        f"effect {effect:.3f}: measured gap weeks 1-4 (points)": round(100 * (measured[1] - measured[0]), 1),
        f"effect {effect:.3f}: gate Qini": round(qini, 2),
        f"effect {effect:.3f}: value EUR, model": evaluate(allocate(pool, WEEKLY_BUDGET))["value_eur"],
    }


def main():
    table = pd.DataFrame({seed: {**base_numbers(seed), **half_effect_numbers(seed)} for seed in SEEDS})
    table["average"] = table.mean(axis=1).round(2)
    pd.set_option("display.width", 200)
    print(table.to_string())
    # The number that would change our mind: below which coupon effect does the model stop paying?
    effects = pd.DataFrame({seed: {k: v for effect in (0.35, 0.25, 0.20, 0.15) for k, v in effect_numbers(seed, effect).items()}
                            for seed in SEEDS})
    effects["average"] = effects.mean(axis=1).round(2)
    print(effects.to_string())


if __name__ == "__main__":
    main()
