"""Weekly allocation: spend the budget down the uplift ranking, stop when the next coupon no longer pays."""
COUPON_COST = 8.0        # €
CUSTOMER_VALUE = 100.0   # € of future margin for a kept customer


def allocate(pool, budget):
    ranked = pool.sort_values("uplift_score", ascending=False).copy()
    ranked["expected_gain_eur"] = ranked.uplift_score * CUSTOMER_VALUE - COUPON_COST
    max_coupons = int(budget // COUPON_COST)
    return ranked[ranked.expected_gain_eur > 0].head(max_coupons)


def even_spread(pool, budget, seed):
    """Today's rule: the coupons go to the at-risk list with no ranking."""
    n = min(int(budget // COUPON_COST), len(pool))
    return pool.sample(n, random_state=seed)
