# Decisions

Each member writes the decisions of their own part: what we chose, why, and the numbers behind it.

## Product (`packaged_app/`) · Rajesy Ny Andrian Raveloarimanga

**Level 1 only.** Following the PLAN.md feedback, we build the experiment and prove it works,
rather than a half-built service. No Redis, no queue, no nightly pipeline: a weekly allocation is a
batch job that writes a table. Redis comes back only if a checkout reads an offer while a customer
waits (level 2).

**Simulated data.** Popote has never sent coupons at random and the course world has no coupons.
`simulate.py` creates 20,000 customers and gives each one a segment and a true effect of the 8 €
coupon, hidden from the model:

| Segment | Stays without a coupon | What the coupon adds |
| --- | --- | --- |
| persuadable | 40 % | +35 points |
| sure thing | 85 % | 0 |
| lost cause | 5 % | 0 |
| sleeping dog | 75 % | −5 points |

Segments follow rules on the features (recency, late deliveries, complaints, notifications), except
for 15 % of customers placed at random, whom no model can learn. The world is tuned so that the
even spread keeps about 10 customers for 250 coupons, as in PLAN.md.

**The experiment costs nothing extra.** The even spread already sends coupons with no ranking, so
it is a random allocation: we log it and add a 20 % held-out group. Four weeks of the usual budget
are enough to train on.

**Two-model uplift.** One model on customers who got a coupon, one on those who did not
(gradient boosting); the uplift is the difference. Simpler than CausalML, enough for level 1.

**The gate.** Trained on weeks 1 to 3, the model must beat a random ranking on week 4's Qini curve
(Qini coefficient above 0). If it fails, the even spread goes on.

**The last euro.** A coupon goes out only if uplift × 100 € − 8 € is positive. In every world we ran,
all 250 coupons still paid: the budget runs out before the curve flattens.

**Results on three simulated worlds** (week 5, expected values from the hidden truth):

| | Seed 42 | Seed 7 | Seed 123 | Average |
| --- | --- | --- | --- | --- |
| Gate: week 4 Qini | 3.54 passed | 2.03 passed | 3.78 passed | |
| Customers kept, model | 62.9 | 41.3 | 71.3 | 58.5 |
| Customers kept, even spread | 9.6 | 7.3 | 9.4 | 8.8 |
| Kept per 1,000 €, model | 31.5 | 20.6 | 35.6 | 29.2 |
| Kept per 1,000 €, even spread | 4.8 | 3.6 | 4.7 | 4.4 |
| Coupons to customers who stay anyway, model | 16.8 % | 20.4 % | 9.6 % | 15.6 % |
| Weekly value, model | +4,290 € | +2,130 € | +5,130 € | +3,850 € |
| Weekly value, even spread | −1,035 € | −1,270 € | −1,060 € | −1,122 € |

The model beats the target (15 kept per 1,000 €) and the guardrail (below 30 %) in all three worlds.
These numbers hold for our simulated world, not for Popote: the size of the effect is ours. The
correlation between true and predicted uplift is modest (0.29 on seed 7, 0.48 on seed 123): the
model ranks customers well without estimating each effect precisely, and ranking is what the
allocation needs.

## Business (`docs/BUSINESS.md`) · to be confirmed

## Architecture and cloud (`docs/ARCHITECTURE.md`, `docs/CLOUD.md`) · to be confirmed

## Operations (`docs/OPERATIONS.md`) · to be confirmed
