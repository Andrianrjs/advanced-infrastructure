# Business case — The Last Euro

Group: 1   Members: Ugo Reboullet, Enzo Meret, Clémence Marco, Rajesy Ny Andrian Raveloarimanga

## The idea and its twist

Popote spends a fixed 2,000 € a week on retention coupons. Today that budget is spread over
everyone flagged as at risk, so a large part of it buys back customers who were never going to
leave. Our product decides where that budget goes.

Modules: the churn model (card C, module 1) and the nightly pipeline over orders, deliveries and
complaints (module 2), joined by a held-out group that prices every euro (module 3).

The twist: we do not rank customers by risk, we rank them by how much a coupon moves them.
A customer who is leaving but would ignore the offer is worth nothing; a hesitant customer an
8 € coupon brings back is worth 100 €. We allocate the budget down that ranking and we stop
when the next coupon no longer pays. The product is named after that question: is the last euro
still worth spending?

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

## The KPIs (step 2)

Business metric: retained customers per 1,000 € of coupons, measured against a held-out group.
Today about 5. Target at least 15, by sending fewer and better-chosen coupons (about 150 a week,
1,200 €, for roughly 18 customers kept).

Guardrail: share of coupons going to customers who would have stayed anyway, read from the
held-out group. Target below 30 %. The weekly budget is never overspent, and no customer receives
a coupon two weeks running.

How we would show it moved: each week about 20 % of eligible customers are held out and receive
nothing. We compare the 30-day reorder rate of the two groups, and we compare four weeks of our
allocation against four weeks of the even spread.

Value line: customers kept × 100 € − coupons sent × 8 €. Today negative, target around +600 € a week.

## The bricks we think we'll use

Churn model (S1): the risk score, and the base we extend into a measure of how much a coupon
moves a customer.

Profile store, Redis (S1): serves the scores and the last coupon date fast enough for the weekly
allocation.

Warehouse and nightly pipeline (S2): builds the features from orders, deliveries and complaints,
fresh to yesterday.

A/B test and held-out group (S3): prices every euro. Without it we cannot tell a kept customer
from a customer who never left.

Dashboard and notify (S3): marketing sees the week's allocation and the two curves, and the
offers go out.

Queue (S4), if time: sends in waves so a peak does not hit every phone at once.

Model loop (S7), if time: retrains when the measured uplift decays.

## Who owns what

`packaged_app/`: Ugo Reboullet.

`docs/BUSINESS.md`: Clémence Marco.

`docs/ARCHITECTURE.md` and `docs/CLOUD.md`: Enzo Meret.

`docs/OPERATIONS.md`: Rajesy Ny Andrian Raveloarimanga.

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
