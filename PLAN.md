# Business case — The Last Euro

Group: 1   Members: Ugo Reboullet, Enzo Meret, Clémence Marco, Rajesy Ny Andrian Raveloarimanga

## The idea and its twist

Popote spends a fixed 2,000 € a week on retention coupons. Today that budget is spread over
everyone flagged as at risk, so a large part of it buys back customers who were never going to
leave. Our product decides where that budget goes.

Modules: the churn model (card C, module 1) and the pipeline over orders, deliveries and
complaints (module 2), joined by a held-out group that prices every euro (module 3).

The twist: we do not rank customers by risk, we rank them by how much a coupon moves them. The
field calls this uplift. It splits customers into four groups: persuadables (the coupon changes
their mind: our target), sure things (stay anyway), lost causes (leave anyway) and sleeping dogs
(a contact makes them leave). Only persuadables are worth a coupon; sleeping dogs must never get one.

A hesitant customer an 8 € coupon brings back is worth 100 €. We allocate the budget down the
uplift ranking and we stop when the next coupon no longer pays. The product is named after that
question: is the last euro still worth spending?

Another group taking the same card will predict who leaves. We decide where the money works.

## The pain (step 1)

About 15 customers in 100 stop ordering each month, and each one is worth about 100 € of future
margin (illustrative, to be confirmed on Popote's data in BUSINESS.md).

The marketing lead owns the problem. Every week she has 2,000 €, about 250 coupons at 8 €, and no
way to tell which of them changed anything. She spreads them evenly over the at-risk list. On our
working assumption that this keeps around 10 customers a week, the budget returns 1,000 € of
margin for 2,000 € spent: today, retention loses money.

The decision that changes: which customers get a coupon this week, and when to stop spending.
Who makes it: marketing, every week. Baseline: an even spread over the at-risk list.

The data does not exist yet. Popote has never sent coupons at random, and the course world has
orders, deliveries and complaints but no coupons and no redemptions. We simulate them: our
generator gives each customer a true effect of the coupon, hidden from the model, so we can check
that the model finds it.

## The KPIs (step 2)

Business metric: retained customers per 1,000 € of coupons, measured against a held-out group.
Today about 5. Target at least 15, by sending fewer and better-chosen coupons (about 150 a week,
1,200 €, for roughly 18 customers kept).

Model metric: the Qini curve, customers kept as we go down our ranking compared with a random
ranking. The model is useful only if its curve sits above random. The "last euro" is the point
where the curve flattens.

Guardrail: share of coupons going to customers who would have stayed anyway, read from the
held-out group. Target below 30 %. The weekly budget is never overspent, no customer receives a
coupon two weeks running, and no customer predicted as a sleeping dog gets one.

How we would show it moved: each week about 20 % of eligible customers are held out and receive
nothing. We compare the 30-day reorder rate of the two groups, and we compare four weeks of our
allocation against four weeks of the even spread.

Value line: customers kept × 100 € − coupons sent × 8 €. Today about −1,000 € a week
(10 × 100 € − 250 × 8 €), target around +600 € a week (18 × 100 € − 150 × 8 €).

## How we start: four weeks of experiment

An uplift model learns from customers who got a coupon at random and customers who did not. On
day 1 Popote has neither, so the first four weeks are an experiment.

Weeks 1 to 4: 1,000 € a week (125 coupons) goes at random to eligible customers; the other
1,000 € stays on the usual even spread, so marketing keeps its baseline. The held-out group
receives nothing.

What it costs: during these weeks the budget is still spent without a model, so the value line
stays around today's −1,000 € a week (working assumption: random coupons keep about as many
customers as the even spread). The real cost is time: four weeks before the model can earn its
+600 €.

When the model takes over: week 5, only if it passes the gate. Trained on weeks 1 to 3, its Qini
curve on week 4 must sit above the random ranking. If it does not, we keep experimenting one more
week.

## The bricks we think we'll use

Simulator (new): the customers, their hidden true effect of the coupon, the four weeks of random
coupons and their redemptions. It runs inside `packaged_app/`.

Churn model (S1): the risk score, used as one feature of the uplift model.

Warehouse and pipeline (S2): builds the features from orders, deliveries and complaints.

Uplift model: learns who the coupon moves from the experiment weeks (two models, treated versus
not treated, or Uber's open-source CausalML library).

Weekly allocation: spends the budget down the ranking under the constraints (budget, no coupon
two weeks running, held-out group excluded, no sleeping dogs). With a single 8 € coupon this
knapsack problem reduces to sorting by expected gain and stopping when the next coupon pays less
than 8 €.

A/B test and held-out group (S3): prices every euro. Without it we cannot tell a kept customer
from a customer who never left.

What we dropped: Redis. A weekly allocation is a batch job that writes a table; Redis buys speed
nobody needs. It comes back only if something reads an offer while a customer waits (the
checkout showing the coupon).

If time (level 2): a queue (S4) that sends offers in waves with an idempotency key, the checkout
reading the offer from Redis, and a dashboard with the Qini curve, spend so far and the held-out
comparison.

Model loop (S6, S7), if time: a new model ships only if it beats the old one on the Qini curve.

## Who owns what

`packaged_app/`: Rajesy Ny Andrian Raveloarimanga.

`docs/BUSINESS.md`: to be confirmed.

`docs/ARCHITECTURE.md` and `docs/CLOUD.md`: to be confirmed.

`docs/OPERATIONS.md`: to be confirmed.

`docs/DECISIONS.md` is shared: each member writes the decisions of their own part.

---

## Session log

Three lines after each session: what we learnt that's worth bringing into the product · what to
watch out for (what could break, cost or age) · what we change in the plan, if anything.

S3 ·

S4 ·

S5 ·

S6 ·

S7 ·

S8 ·