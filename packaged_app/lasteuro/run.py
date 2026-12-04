"""The Last Euro, level 1.

Simulates Popote's customers, runs four weeks of random coupons, trains the uplift model on
weeks 1 to 3, gates it on week 4, then allocates week 5's 2,000 € and checks the result
against the truth the simulator planted.
"""
import json
import os
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from allocate import COUPON_COST, CUSTOMER_VALUE, allocate, even_spread
from simulate import FEATURES, HIDDEN, draw_outcomes, make_customers
from uplift import TwoModelUplift, qini_coefficient, qini_curve

SEED = int(os.environ.get("SEED", "42"))
N_CUSTOMERS = 20_000
ELIGIBLE_PER_WEEK = 5_000
WEEKLY_BUDGET = 2_000.0
HOLDOUT_SHARE = 0.20
EXPERIMENT_WEEKS = 4
OUT = Path(os.environ.get("OUTPUT_DIR", "outputs"))


def new_seed(rng):
    return int(rng.integers(1_000_000_000))


def draw_week(customers, week, rng, last_recipients):
    """The week's eligible customers, the held-out group, and who may receive a coupon."""
    eligible = customers.sample(ELIGIBLE_PER_WEEK, random_state=new_seed(rng)).copy()
    eligible["week"] = week
    eligible["holdout"] = (rng.random(len(eligible)) < HOLDOUT_SHARE).astype(int)
    can_receive = (eligible.holdout == 0) & ~eligible.customer_id.isin(last_recipients)
    return eligible, can_receive


def experiment_week(customers, week, rng, last_recipients):
    eligible, can_receive = draw_week(customers, week, rng, last_recipients)
    chosen = even_spread(eligible[can_receive], WEEKLY_BUDGET, new_seed(rng))
    eligible["treated"] = eligible.customer_id.isin(chosen.customer_id).astype(int)
    eligible["stayed"] = draw_outcomes(eligible, eligible.treated.to_numpy(), rng)
    return eligible, set(chosen.customer_id)


def evaluate(chosen):
    """Expected result of a week's coupons, read from the simulator's hidden truth."""
    n = len(chosen)
    spent = n * COUPON_COST
    kept = float(chosen.true_uplift.sum())
    return {
        "coupons": n,
        "spent_eur": spent,
        "expected_customers_kept": round(kept, 1),
        "kept_per_1000_eur": round(kept / spent * 1000, 1) if spent else 0.0,
        "share_to_customers_who_stay_anyway": round(float(chosen.segment.isin(["sure_thing", "sleeping_dog"]).mean()), 3) if n else 0.0,
        "share_persuadables": round(float((chosen.segment == "persuadable").mean()), 3) if n else 0.0,
        "value_eur": round(kept * CUSTOMER_VALUE - spent),
    }


def plot(pool, test, test_score, n_chosen):
    fig, (truth, observed) = plt.subplots(1, 2, figsize=(13, 5))

    true = pool.true_uplift.to_numpy()
    by_model = true[np.argsort(-pool.uplift_score.to_numpy())]
    x = np.arange(len(true) + 1)
    truth.plot(x, np.concatenate([[0], np.cumsum(np.sort(true)[::-1])]), ":", label="perfect ranking (planted truth)")
    truth.plot(x, np.concatenate([[0], np.cumsum(by_model)]), label="our uplift model")
    truth.plot(x, x * true.mean(), "--", label="random (even spread)")
    truth.axvline(WEEKLY_BUDGET // COUPON_COST, color="grey", lw=0.8, label="budget: 250 coupons")
    if n_chosen:
        truth.axvline(n_chosen, color="red", lw=0.8, label=f"last euro: {n_chosen} coupons")
    truth.set(xlim=(0, 1000), xlabel="coupons sent, down the ranking", ylabel="customers kept (expected)",
              title="Week 5: does the model find the truth we planted?")
    truth.legend()

    q = qini_curve(test_score, test.treated.to_numpy(), test.stayed.to_numpy())
    share = np.linspace(0, 1, len(q))
    observed.plot(share, q, label="our uplift model")
    observed.plot(share, share * q[-1], "--", label="random ranking")
    observed.set(xlabel="share of week 4 customers, down the ranking", ylabel="extra customers kept (observed)",
                 title="Week 4 gate: Qini curve on observed outcomes")
    observed.legend()

    fig.tight_layout()
    fig.savefig(OUT / "qini.png", dpi=150)


def report(summary):
    gate = summary["gate"]
    verdict = "passed, the model takes over" if gate["passed"] else "failed, the even spread goes on"
    print(f"\nGate (week 4 Qini): {gate['qini_week4']} -> {verdict}\n")
    print(f"{'week 5':<38}{'model':>10}{'even spread':>14}")
    for key, value in summary["week5_model"].items():
        print(f"{key:<38}{value:>10}{summary['week5_even_spread'][key]:>14}")
    print(f"\nCorrelation true vs predicted uplift: {summary['true_vs_predicted_correlation']}")
    print(f"Outputs written to {OUT}/\n")


def main():
    rng = np.random.default_rng(SEED)
    OUT.mkdir(parents=True, exist_ok=True)
    customers = make_customers(N_CUSTOMERS, rng)

    # Weeks 1 to 4: the coupons go out at random, the held-out group gets nothing.
    weeks, last = [], set()
    for week in range(1, EXPERIMENT_WEEKS + 1):
        data, last = experiment_week(customers, week, rng, last)
        weeks.append(data)
    experiment = pd.concat(weeks, ignore_index=True)
    experiment.drop(columns=HIDDEN).to_csv(OUT / "experiment.csv", index=False)

    # Train on weeks 1 to 3, gate on week 4: the model must beat a random ranking.
    train = experiment[experiment.week < EXPERIMENT_WEEKS]
    test = experiment[experiment.week == EXPERIMENT_WEEKS]
    model = TwoModelUplift().fit(train[FEATURES], train.treated, train.stayed)
    test_score = model.predict(test[FEATURES])
    qini = qini_coefficient(test_score, test.treated.to_numpy(), test.stayed.to_numpy())
    gate_passed = qini > 0

    # Week 5: the model takes over if it passed the gate, otherwise the even spread goes on.
    week5, can_receive = draw_week(customers, EXPERIMENT_WEEKS + 1, rng, last)
    week5["uplift_score"] = model.predict(week5[FEATURES])
    pool = week5[can_receive]
    even = even_spread(pool, WEEKLY_BUDGET, new_seed(rng))
    decisions = allocate(pool, WEEKLY_BUDGET) if gate_passed else even

    # The decisions table: one row per eligible customer, with its action, the week and who decided.
    week5["action"] = "none"
    week5.loc[week5.holdout == 1, "action"] = "held_out"
    week5.loc[week5.customer_id.isin(decisions.customer_id), "action"] = "coupon"
    week5["model_version"] = f"uplift-weeks1-3-seed{SEED}" if gate_passed else "even_spread"
    week5[["customer_id", "week", "action", "uplift_score", "model_version"]].to_csv(
        OUT / "decisions_week5.csv", index=False)

    summary = {
        "seed": SEED,
        "gate": {"qini_week4": round(qini, 4), "passed": bool(gate_passed)},
        "week5_model": evaluate(decisions),
        "week5_even_spread": evaluate(even),
        "true_vs_predicted_correlation": round(float(np.corrcoef(pool.true_uplift, pool.uplift_score)[0, 1]), 3),
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    plot(pool, test, test_score, len(decisions) if gate_passed else 0)
    report(summary)


if __name__ == "__main__":
    main()
