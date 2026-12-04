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
Today about 5. Target at least 15, by sending the same 250 coupons (2,000 €) to better-chosen
customers: at least 30 customers kept a week. We no longer aim for fewer coupons: at 2,000 € every
coupon still pays, and the budget is raised in steps of 500 € on the measured curve (DECISIONS.md B3).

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
(10 × 100 € − 250 × 8 €), target at least +1,000 € a week (30 × 100 € − 250 × 8 €).

## How we start: four weeks of experiment

An uplift model learns from customers who got a coupon at random and customers who did not. On
day 1 Popote has neither, so the first four weeks are an experiment.

Weeks 1 to 4: the usual even spread goes on. It sends coupons with no ranking, so it is already a
random allocation: we log who got one and hold out 20 % of eligible customers.

What it costs: nothing extra in money, since marketing spends what it spends today. The value line
stays around −1,000 € a week for four weeks: the real cost is time before the model can earn its
keep.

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

`docs/BUSINESS.md` and the session log below: Clémence Marco.

`docs/ARCHITECTURE.md` and `docs/CLOUD.md`: Ugo Reboullet.

`docs/OPERATIONS.md`: Enzo Meret.

`docs/DECISIONS.md` is shared: each member writes the decisions of their own part.

---

## Session log

Three lines after each session: what we learnt that's worth bringing into the product · what to
watch out for (what could break, cost or age) · what we change in the plan, if anything.

The entries for S3 to S7 were written up on 2 Dec, from the slides and labs of each session; the numbers measured
on the product are in the 2 Dec entry only.

**S3 · Tue 17 Nov · Services: APIs, latency, monitoring and scaling (lab 3)**

- Worth bringing in: a model replaces a rule only if it wins twice, first offline, then on a share of real
  customers, ramped up only if it still wins (slide 35). Our rule to beat is the even spread.
- To watch out for: an input that goes quiet. If last week's reorders fail to load, the job still writes a table
  and nothing looks wrong (slide 51).
- What we change: the model will not take the whole budget at once; part of it stays on the even spread.
- Production plan: no customer waits on us. Our one promise is to marketing: the week's decisions table, checked,
  before the Monday send. Missing or built on stale data: the even spread goes out and marketing is told.

**S4 · Wed 18 Nov · Resilience: queues, failures, recovery, infrastructure as code (lab 4)**

- Worth bringing in: a rerun must be harmless (slide 16): one row per customer and week, replaced, never appended.
- To watch out for: the send crashes after the coupons go out and before "sent" is recorded; the rerun sends again,
  two coupons in one week. The key is the customer and the week (slide 17). And the experiment logs are the one
  thing we cannot rebuild: a backup nobody has restored is not a backup (slide 41).
- What we change: no queue, nobody waits (slide 6). The fallback is chosen before the outage: the even spread; the
  way back: rerun the week (slide 31).

**S5 · Thu 19 Nov · Chat, search and RAG: tools, guard, judge, cost per unit (labs 5 and 6)**

- Worth bringing in: know the price per unit and the cheaper answer (slide 74). Our product calls no LLM, 0 € per
  decision; the cheaper answer, the even spread, is our fallback.
- To watch out for: a model grading itself says "pass" (slide 28). The uplift model's own scores are not the
  judge: the held-out group is. Money limits live in the code, not in a score (slide 21).
- What we change: nothing in the product. Rules already filter before the ranking (slide 44): held-out customers
  and last week's recipients are removed before the model sorts.

**S6 · Fri 20 Nov · Train, ship, retrain: MLOps and the cloud (lab 7)**

- Worth bringing in: split by time and a gate written before the test, checked per group (slides 7 and 29). Ours:
  train on weeks 1 to 3, test on week 4, beat the even spread, and no group (new or established customers) where
  the model does worse than random.
- To watch out for: the truth comes 30 days late (slide 21): week 4's reorders are known around week 8. Once the
  model chooses who gets a coupon, the new data are no longer random.
- Our model plan: retrain each month on the outcomes, gated against the current model; a new version gets part of
  the budget first (slide 31), with a way back to the previous table.

**S7 · Mon 23 Nov · Synthesis and exam prep, after Thomas's feedback on this plan**

- Worth bringing in: the feedback. Uplift needs an experiment Popote never ran, and its data do not exist: simulate
  a world with a known effect and show on the Qini curve that the model finds it. "Two or three modules, finished"
  (slide 62): level 1, done well.
- To watch out for: the worst failures look green (slide 23), a job that ends OK on last week's data. No decisions
  table dated this week, no model send (slide 24).
- What we change: Redis, the queue and the nightly pipeline are dropped; four weeks of experiment come before the
  model; "customer kept" has one definition, against the held-out group (slide 30).

**2 Dec · The product runs on three simulated worlds**

- Worth bringing in: the model keeps 29 customers per 1,000 € against 4.4 for the even spread, and passes the gate
  in all three worlds.
- To watch out for: the model's own scores overestimate the effect: they would spend about 10,000 € a week where
  the true last euro is near 3,800 €. Halve the coupon's effect and it falls to +115 € a week.
- What we change: we no longer aim for fewer coupons (about 150 a week, above): at 2,000 € every coupon still
  pays, so we keep the budget and raise it step by step on the measured curve. With 30-day outcomes the model runs
  from week 9, on 50 % of the budget, then 90 % (`docs/BUSINESS.md`, `docs/DECISIONS.md` B1 to B4).

**3 Dec · Operations, the drills**

- Worth bringing in: we broke the product six ways and timed each (`docs/operations_drills.py`, about 15 s, python3 on a
  Mac, not in the container). A job that cannot write stops in 1.4 s and leaves last week's table, dated week 4, which
  `check_table` refuses; the even spread of this week passes the same check. A second run gives the same table. 30
  held-out customers in the send are caught in 2 ms. Late deliveries all 0 keep the job green and cut the value from
  4,290 € to 510 €; the PSI check (4.788 against 0.004) stops it.
- To watch out for: these checks are not in the product yet. The gate is global in `run.py`; per group, new customers
  fail in one world out of three (6 to 16 coupon receivers). The even spread, never last week's list, is the fallback.
- What we change: the checks and a per-group gate move into `run.py` (Rajesy); the experiment logs get a second copy
  and a restore before the first send (`docs/OPERATIONS.md`, `docs/DECISIONS.md` O1 to O4).
