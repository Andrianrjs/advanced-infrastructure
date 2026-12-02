# Business case

Owner: Clémence Marco   Group: 1 · The Last Euro

Steps 1 and 2 of the method: whose problem is it, what does it cost Popote today, what does our product change,
and how will we know.

Our idea is card C of the kickoff, **the coupon budget optimiser**: 2,000 € a week, spend it where it changes
behaviour. Its hard question is ours: **is the 250th coupon still worth its 8 €, and how would you see it?** Our
answer is in "The last euro" below. Our twist: we rank customers by how much a coupon moves them (uplift), not by
how likely they are to leave.

**Every number on this page comes from simulated data.** Popote has never sent coupons at random, and the course
world has orders, deliveries and complaints but no coupons and no redemptions. Our simulator
(`packaged_app/lasteuro/simulate.py`) creates 20,000 customers (ten times the course world's 2,000) and gives each
one a true effect of the 8 € coupon, hidden from the model. The method is real; the size of the effect is ours.
Each number is the average of three simulated worlds (seeds 42, 7 and 123), with the range in brackets, measured
on 2 Dec with `python docs/business_numbers.py`.

## The pain

- **Who has it: the marketing lead.** Every week she has 2,000 € of retention coupons, 250 coupons at 8 €. She
  spreads them evenly over the at-risk list and has no way to tell which coupons changed anything.
- **The at-risk list:** in the course, the churn model flags about half the customers (score above 0.7 in lab 2).
  The budget buys 250 coupons, far fewer than that, so today's even spread is a random draw from the list. Our
  simulator stands for it with 5,000 customers drawn each week.
- **What it costs today:** the even spread keeps **8.8 customers a week** (7.3 to 9.6) for 2,000 €. That is
  **4.4 kept per 1,000 €**, **232 € per kept customer** for a customer worth 100 €, and a weekly value of
  **−1,122 €** (−1,270 to −1,035), about −58,000 € a year. Today, retention loses money.
- **Why:** "we paid a coupon to a happy customer" (session 2): 57 % of the coupons go to customers who would have
  stayed anyway. Customers a coupon can bring back (persuadables) are only 12 % of the base, so a spread that does
  not look for them rarely finds them.
- **How many leave:** 46 % of customers with no coupon do not reorder within 30 days in our simulator. In the
  course, 39 % of the churn model's training examples did not order in the next 30 days
  (`world/churn/MODEL_CARD.md`). The "15 in 100 a month" of `PLAN.md` is the course's illustrative example: no
  calculation here uses it.

The four kinds of customers in our simulated world (seed 42):

| Group | Share | Stays without a coupon | What the 8 € coupon does |
| --- | --- | --- | --- |
| Persuadables | 12 % | 40 % | +35 points: our target |
| Sure things | 47 % | 85 % | nothing: a coupon is a gift |
| Lost causes | 31 % | 5 % | nothing: a coupon is wasted |
| Sleeping dogs | 10 % | 75 % | −5 points: a contact makes them leave |

## The decision your product changes

- **The decision:** which customers get a coupon this week, and when to stop spending. Marketing makes it, once
  a week, before the Monday send.
- **Baseline (today, without our product):** a rule, the even spread over the at-risk list, with no ranking.
- **With our product:** a table of decisions for the week, ranked by uplift, how much the coupon moves each
  customer. Hard rules filter before the ranking: held-out customers and last week's recipients are left out, and a
  customer predicted as a sleeping dog never gets one (the expected gain is negative).
- What marketing should receive: one row per eligible customer with its action (coupon, none, held out), the week
  and the model version, so a table from another week is refused. Today `decisions_week5.csv` lists only the
  recipients and their score.
- **What it costs to run:** one job a week, about a minute on a laptop CPU, no GPU and no LLM call: 0 € per
  decision. The cheaper answer is the even spread, and it is also our fallback.

## How we'll know it works

| | What | Today (even spread) | Target | Our product (simulated) |
| --- | --- | --- | --- | --- |
| Business metric | customers kept per 1,000 € of coupons, against the held-out group | 4.4 | ≥ 15 | **29.2** (20.6 to 35.6) |
| Business metric | coupon spend per customer kept, below the 100 € a kept customer is worth | 232 € | < 100 € | **36 €** (28 € to 48 €) |
| Guardrail | share of coupons going to customers who would have stayed anyway | 57 % | < 30 % | **16 %** (10 % to 20 %) |
| Guardrail | the weekly budget is never overspent | — | 0 € over | 0 € over: the allocation stops at 250 coupons |
| Guardrail | the same customers don't get every coupon | — | no coupon two weeks running | enforced: last week's recipients are left out |
| Weekly value | customers kept × 100 € − coupons × 8 € | −1,122 € | ≈ +600 € (`PLAN.md`, 16 Nov) | **+3,850 €** (+2,130 to +5,130) |
| Model metric | Qini coefficient on a week the model never saw | 0 (random) | > 0 | **3.1** (2.0 to 3.8), gate passed 3 times out of 3 |

**How we prove it: a held-out group.** Every week 20 % of eligible customers are drawn at random and receive
nothing, whatever the model says. We score them too, take the customers the model ranks on top in both groups,
and compare their 30-day reorder rate: the gap is the effect of the coupon, in customers kept. The draw is new
each week, so no customer is left out for good. Without this group, a customer we kept and a customer who was
never leaving look the same. "Customer kept" has one definition, this one, used by every report.

## The experiment: what it costs, and when the model takes over

An uplift model learns from customers who got a coupon at random and customers who did not. On day 1 Popote has
neither, so we start with an experiment.

- **Weeks 1 to 4:** the even spread goes on. It does not rank anyone, so it already is a random allocation: we
  only log who was eligible, who got a coupon, who was held out and who reordered within 30 days.
- **Extra money: 0 €.** Marketing spends what it spends today. The value stays at today's −1,122 € a week: a loss
  Popote makes anyway.
- **The truth comes 30 days late.** Whether a customer reordered is known 30 days after the coupon, so week 4's
  outcomes are in around week 8. In the simulation the model runs in week 5; at Popote it can run from **week 9**.
  Weeks 5 to 8 keep the even spread, logged: no extra cost, four more weeks of data for the first retrain.
- **The real price is the wait.** Each week on the even spread instead of the model forgoes about **4,970 €** of
  value (+3,850 € instead of −1,122 €).
- **The gate.** Trained on weeks 1 to 3, the model must beat a random ranking on week 4 (Qini above 0), which is
  beating today's rule. If it fails, the even spread goes on and the model is retrained with more weeks: failing
  costs nothing compared with today.
- **Why four weeks of training and gate data:** a model trained on a single week already keeps 49 customers, far
  above the even spread. But only 250 customers a week get a coupon, so the gate reads a noisy curve: trained on
  two weeks, the model failed the gate in one world out of three (Qini −0.9 on seed 123) although it kept 72
  customers. With three weeks of training and one gate week, it passed three times out of three. We chose this on
  simulated worlds; on Popote's data the length and the bar are fixed before week 4 and not changed after.
- **Then a ramp, not a switch (session 3).** A model replaces a rule only if it still wins on real customers. From
  week 9 the model spends half the budget and the even spread the other half, both read against the held-out
  group: **+1,557 € a week** (+1,195 to +2,005). Once that month's outcomes are in and the model's half keeps more
  customers per 1,000 €, it takes 90 %: **+3,543 € a week** (+2,255 to +4,595). We skip a 10 % first step: 25
  coupons keep about 6 customers, too few to tell from noise.
- **Payback:** counted from day 1, the cumulative value turns positive in **week 13**: −8,970 € after eight weeks of
  even spread, +6,230 € over four weeks at 50 %, then +3,543 € a week. Compared with today, every week from week 9
  is better.

Two costs stay after the takeover:

- **The held-out group, about 280 € a week.** The model chooses among 80 % of eligible customers, not 100 %: it
  keeps 58.5 customers instead of 61.3 (−2.8 customers × 100 €). It is the price of knowing what each euro buys.
- **The 10 % left on the even spread, about 300 € a week** (+3,543 € instead of +3,850 €). Once the model chooses
  who gets a coupon, the new data are no longer random, and an uplift model retrained on them learns from its own
  choices. These 25 random coupons are what the next model trains on, and the rule it must beat.

## The last euro: where the Qini curve flattens

- **The Qini curve** shows customers kept as we spend down the ranking, compared with a random ranking (the
  straight line). The first coupons go to the customers the coupon moves most, so the curve rises fast, then
  slower and slower.
- **The last euro is the point where the curve flattens:** where the next 8 € coupon keeps less than 0.08 customer
  (8 € ÷ 100 €). Past that point, each coupon loses money. The product's rule: a coupon goes out only if
  predicted uplift × 100 € − 8 € is above 0.
- **Is the 250th coupon still worth its 8 €? Yes, in our worlds.** In all three the true value keeps rising past
  250 coupons: the budget runs out before the last euro. The 50 last coupons keep 0.17 customer each on average; in
  one world (seed 7) they dip to 0.07, just under 0.08, then the next ones climb back to 0.12: the curve is noisy
  coupon by coupon, so the last euro is read on a stretch of it, not on one coupon.
  Screenshot: `packaged_app/outputs/qini.png`, left panel: the model's curve is still climbing at 250 coupons.
- **Where it does flatten:** in our worlds the true value peaks at **about 475 coupons, 3,800 € a week**, and at
  least 3,520 € in every world, for **+4,680 € a week** (+2,885 € to +5,856 €).
- **How we would see it: on the measured curve, not on the model's own scores.** The model ranks customers well
  but overestimates the effect lower down: its scores say coupons still pay up to about 1,245 coupons, 9,960 € a
  week. Spending that much would bring the true value down to +1,250 € on average, and below zero in one world
  (−645 €). A model grading itself says "pass": the held-out group is the judge.

**What we recommend to marketing:** keep 2,000 € while the model ramps up. Then raise the budget in steps of
500 € and read the slope of the measured Qini curve at each step, over at least two weeks of outcomes; stop when
the last 8 € keeps less than 0.08 customer. This reverses `PLAN.md` (16 Nov), which aimed for fewer coupons (about
150 a week): at 2,000 € every coupon still pays.

## The value line

- **In words:** customers kept × 100 € − coupons sent × 8 €. "Kept" is always measured against the held-out
  group. We count every coupon sent at 8 €, used or not, which is pessimistic: an unused coupon costs nothing.

| Assumption | Value | Source |
| --- | --- | --- |
| Value of a kept customer | 100 € of future margin | the course's example (kickoff, slide 6); to be measured on Popote's orders |
| Cost of a coupon | 8 €, a fixed amount | the course's example (kickoff, slide 6); close to the course's 20 % coupon on a 42.60 € basket (session 1), 8.50 € |
| Weekly budget | 2,000 € (250 coupons) | card C of the kickoff |
| Effect of a coupon on a persuadable | +35 points of 30-day reorder | assumed: written in our simulator |
| Effect on a sleeping dog | −5 points | assumed: written in our simulator |
| Customers no model can learn | 15 % | assumed: simulator noise, so the model cannot be perfect |
| Eligible customers a week | 5,000 of 20,000 | simulator (`run.py`), standing for the at-risk list |
| Held-out share | 20 % | our choice: enough to measure, about 280 € a week |

**Wrong by half.** We halved the two assumptions we are least sure of, one at a time:

- **The effect of the coupon (+17.5 points instead of +35), the one we are least sure of.** The model keeps
  21 customers a week (14 to 28), 10.6 per 1,000 €: below our target of 15, but still about six times the even
  spread (1.9 per 1,000 €). The value falls to +115 € a week on average, and goes negative in one world (−643 €),
  where the gate also fails and the even spread goes on. It barely pays: the model stops paying below about 17
  points (+567 € a week at 20 points, −323 € at 15).
  **What we must prove first** is the size of the effect. Weeks 1 to 4 measure it as the gap in reorder rate
  between customers who got a coupon and those who did not: 3.9 points at our planted effect, about 2 points or
  less if the coupon moves persuadables by 20 points or less. On 1,000 coupons that gap is noisy (0.3 to 2.9 points
  for the same effect), so it does not decide alone: **below 2 points, we extend the experiment by four weeks
  before the model touches the budget.** No target goes to marketing before that.
- **The value of a kept customer (50 € instead of 100 €).** The same 250 coupons still pay: +925 € a week on
  average (+65 € to +1,565 €), positive in all three worlds. The even spread falls to −1,562 €.

## Risks

- **Personal data.** The model uses order recency, orders in 90 days, average basket, late deliveries, complaints,
  tenure and whether notifications are on. No name, address or payment data; the phone or e-mail used to send the
  coupon stays in marketing's tool. The decisions table holds a customer ID, a score and an action. This is
  profiling for direct marketing: a customer can object, and must then leave the eligible list for good (a filter
  to add before the ranking: the product does not have it yet). A customer who asks to be erased is removed from
  the experiment logs too; one row less does not change the comparison. The logs are kept 13 months, then deleted.
- **Fairness.** Late deliveries and complaints push a customer up the ranking, so districts with more late
  deliveries get more coupons. That is fair compensation, but it can be gamed: customers who learn that complaining
  earns a coupon. We compare the complaint rate of recipients with the held-out group's, each month. Over six
  months, customers may also learn to wait for a coupon before ordering: we would see customers who got one take
  longer to reorder when none comes; the rule of no coupon two weeks running limits it. Loyal customers (sure
  things) never get one: that is the job of a loyalty programme, not of a retention budget.
- **New customers.** They have little history, so the model knows them less well, and an average can hide one
  group (session 3). The gate is also read per group, new customers (under three months) and established ones:
  the model is used only for a group where its Qini is above 0. With few new customers getting a coupon each week,
  their curve is noisy: until it can be read, they stay on the even spread.
- **If the model is wrong.** The customer sees a coupon or no coupon, nothing breaks. Popote's worst case is coupons
  wasted on customers who stay anyway, or sent to sleeping dogs. Three limits hold it: the gate falls back to the
  even spread (today's result), the budget is never overspent, and the held-out group shows the loss within 30
  days. At worst we lose what Popote loses today.
- **If the weekly job fails or runs on stale data.** The fallback is chosen now: the even spread goes out, and
  marketing is told. Never last week's list, which would send a second coupon to the same customers. A job can end
  "green" on stale inputs (session 7): no decisions table dated this week, no model send. A renamed field that turns
  late deliveries into zeros would reshuffle the ranking without an error: data tests (session 2) must stop the run
  first. Our simulated job has none; they come with Popote's real tables.
- **A customer who orders between the table and the send** still gets a coupon. We accept it: the mistake costs
  8 €.
- **The experiment logs are the one thing we cannot rebuild.** A model can be retrained; four weeks of random
  coupons cannot be replayed. They need a backup that has been restored at least once.
