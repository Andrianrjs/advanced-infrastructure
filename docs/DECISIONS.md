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

## Business (`docs/BUSINESS.md`) · Clémence Marco

**Our numbers.** Measured on 2 Dec with `python docs/business_numbers.py` (from the repository root, under a
minute). It imports the product's code and replays the same random draws as `run.py` on the three worlds above,
then reads the simulator's hidden truth. Simulated: the size of the effect is ours, not Popote's.

| What we measured | Seed 42 | Seed 7 | Seed 123 | Average |
| --- | --- | --- | --- | --- |
| Customers who do not reorder within 30 days, no coupon | 45.8 % | 46.2 % | 45.6 % | 46 % |
| Cost per kept customer, even spread | 208 € | 274 € | 213 € | 232 € |
| Cost per kept customer, model | 32 € | 48 € | 28 € | 36 € |
| Coupons to customers who stay anyway, even spread | 57.6 % | 56.0 % | 56.4 % | 57 % |
| Model trained on 1 week: gate Qini, customers kept | 1.28, 56.0 | 0.86, 32.9 | 4.44, 58.4 | 49.1 kept |
| Model trained on 2 weeks: gate Qini, customers kept | 0.99, 46.2 | 2.71, 30.1 | **−0.90**, 72.3 | gate fails once |
| Customers kept if nobody were held out | 64.0 | 46.0 | 73.8 | 61.3 (against 58.5) |
| True last euro: coupons, spend a week | 484, 3,872 € | 440, 3,520 € | 503, 4,024 € | 476, 3,805 € |
| True value at the last euro | +5,308 € | +2,885 € | +5,856 € | +4,683 € |
| Model's own stop (predicted uplift above 8 %): coupons | 1,136 | 1,385 | 1,214 | 1,245 (9,960 €) |
| True value at the model's own stop | +2,352 € | **−645 €** | +2,043 € | +1,250 € |
| Wrong by half, coupon effect +17.5 points: gate Qini | 0.90 | **−1.38** | 0.99 | fails once |
| Wrong by half, coupon effect: kept per 1,000 €, value | 11.0, +202 € | 6.8, −643 € | 13.9, +785 € | 10.6, +115 € |
| Wrong by half, a kept customer worth 50 €: value | +1,145 € | +65 € | +1,565 € | +925 € |
| Ramp, model on 50 % of the budget: value | +1,470 € | +1,195 € | +2,005 € | +1,557 € |
| Ramp, model on 90 % of the budget: value | +3,780 € | +2,255 € | +4,595 € | +3,543 € |
| Coupon effect 20 points: gap measured in weeks 1-4, value | 2.9 pts, +880 € | 2.9 pts, −265 € | 0.3 pts, +1,085 € | 2.0 pts, +567 € |
| Coupon effect 15 points: gap measured in weeks 1-4, value | 2.4 pts, −60 € | 2.3 pts, −900 € | −0.3 pts, −10 € | 1.5 pts, −323 € |
| Coupon effect 35 points (ours): gap measured in weeks 1-4 | 4.9 pts | 4.5 pts | 2.3 pts | 3.9 pts |

What surprised us: the model ranks customers well but overestimates the effect lower down the ranking. Its own
scores say coupons pay up to about 10,000 € a week; the truth we planted says the curve flattens near 3,800 €.

The "ten times more customers" lines are about ten times our simulated world: 200,000 customers, and a budget
that grows with them (20,000 € a week). Their costs are estimated from the numbers above, not run.

### B1 · The experiment is today's even spread, logged, and the model waits for its outcomes

Date and session: after Thomas's feedback on PLAN.md (before S7, 23 Nov); numbers and the 30-day delay on 2 Dec.

**The decision.** Weeks 1 to 4 keep the even spread and log it, with 20 % held out. The model is trained on weeks
1 to 3 and gated on week 4; since a reorder is known 30 days later, it can run from week 9 at Popote, not week 5 as
in the simulation. Weeks 5 to 8 stay on the even spread, logged.

**The options we dropped.** A random slice paid on top of the budget: costs extra money for data the even spread
already gives for free. Two weeks of data: the gate fails in one world out of three. A shorter outcome (reorder
within 7 days) to start sooner: it would measure something else than "customer kept" at 30 days.

**Our number.** Extra cost 0 €; value stays at −1,122 € a week until week 8; gate passed 3 times out of 3 with three
weeks of training, failed once with two. Cumulative value positive from week 13 (with the ramp of B4).

**The bad consequence we accept.** Eight weeks on the even spread forgo about 40,000 € of value (8 × 4,970 €)
before the model touches the budget.

**What breaks first.** The gate's verdict on a single week: only 250 customers get a coupon, so the Qini curve is
noisy. We would see it as a gate that flips between pass and fail from one week to the next.

**The number that would change our mind.** The gap in 30-day reorder rate between coupon receivers and the others
over weeks 1 to 4: 3.9 points at our planted effect, 2 points if the coupon moves persuadables by 20 points, where
the model barely pays. Below 2 points, we extend the experiment by four weeks before the model touches the budget.

**With ten times more customers.** 2,500 coupons a week make the gate's curve far less noisy: two weeks of training
would likely do, and the model would run one week sooner, about 50,000 € of value (estimated).

### B2 · A held-out group of 20 %, every week, for good

Date and session: planned in PLAN.md on 16 Nov; priced on 2 Dec.

**The decision.** Each week 20 % of eligible customers, drawn again at random, get no coupon whatever the model
says. Every "customer kept" is measured against them.

**The options we dropped.** No held-out group: a kept customer and a customer who was never leaving look the same.
Before and after: the season and the weather move reorders as much as coupons do. 50 % held out: twice the cost
for a precision we do not need.

**Our number.** 58.5 customers kept against 61.3 with nobody held out: about 280 € a week, the price of knowing.

**What breaks first.** The send including held-out customers by mistake: the comparison is lost for that week. We
would see held-out IDs among the week's recipients (drill 3, in OPERATIONS.md).

**The number that would change our mind.** If two months in a row the gap between coupon receivers and held-out
customers stays clearly above zero with 10 % held out, we cut to 10 % and save about 140 € a week.

**With ten times more customers.** 20 % would cost about 2,800 € a week. 5 % still holds out 2,500 customers a week,
enough to measure, for about 700 € a week (estimated).

### B3 · The last euro is read on the measured curve, not on the model's scores

Date and session: 2 Dec, from the product's numbers. It reverses PLAN.md (16 Nov), which aimed for about 150
coupons a week.

**The decision.** We keep 2,000 € a week while the model ramps up, then raise the budget in steps of 500 € and stop
when the measured Qini curve says the last 8 € keeps less than 0.08 customer.

**The options we dropped.** Trust the model's own stop (predicted uplift × 100 € above 8 €): it would spend about
10,000 € a week, and lose money in one world. Keep 2,000 € for ever: in our worlds it leaves about +830 € a week on
the table (+4,683 € at the true last euro against +3,850 €). Send fewer coupons, as PLAN.md planned: at 2,000 €
every coupon still pays.

**Our number.** True last euro at 476 coupons, 3,805 € a week, on average; the model's own stop at 1,245 coupons.

**What breaks first.** A step up read on too few customers: the curve is noisy coupon by coupon. We would see the
measured slope jump up and down between two steps of 500 €, so each step is read over at least two weeks.

**The number that would change our mind.** The measured slope at each step: above 0.08 customer per coupon we take
the next step; below, we go back one step.

**With ten times more customers.** Steps of 5,000 € a week, each readable in one week; no extra cost to run. The
budget question becomes a pacing question through the week (level 3).

### B4 · The model takes the budget in two steps, 50 % then 90 %

Date and session: 2 Dec, from session 3 (a model replaces a rule only if it still wins on real customers) and
session 6 (a new version reaches part of the customers first).

**The decision.** From week 9 the model spends 50 % of the budget and the even spread 50 %, both read against the
held-out group. When that month's outcomes are in and the model's half keeps more customers per 1,000 €, it takes
90 %. The last 10 % stay on the even spread for good: the rule to beat, and random data to retrain on.

**The options we dropped.** 100 % at once: one bad month costs the whole budget, and nothing is left to compare
with. A first step at 10 %: 25 coupons keep about 6 customers, too few to tell from noise. 100 % in the end: the
next model would only learn from its own choices.

**Our number.** +1,557 € a week at 50 %, +3,543 € at 90 %, against +3,850 € at 100 %.

**The bad consequence we accept.** The month at 50 % gives up about 9,200 € against 100 % at once, and the 10 % kept
random about 300 € a week for good.

**What breaks first.** The two halves read on one month of outcomes are noisy; we would see the model's half beat
the even spread's half by less than the range across our three worlds.

**The number that would change our mind.** After the month at 50 %, if the model's half keeps fewer customers per
1,000 € than the even spread's half, the model goes back to 0 % and is retrained.

**With ten times more customers.** 10 % of the budget is 250 coupons, enough to read: the ramp can follow the
course, 10 % then 50 % then 90 %, for one more month of ramp and no extra cost to run.

## Architecture and cloud (`docs/ARCHITECTURE.md`, `docs/CLOUD.md`) · Ugo Reboullet

**Our numbers.** Measured on 3 Dec on a MacBook (Docker Desktop, 8 CPUs, 4 GB for Docker), seed 42.

| What we measured | Value | Where and how |
| --- | --- | --- |
| the job, 20,000 customers | 2.7 to 3.0 s (3 runs) | `docker compose run` in `packaged_app/`, `run.py` timed inside the container |
| its peak memory | 211 MiB | same runs, the process's peak memory (`ru_maxrss`) |
| `docker compose up`, until the box exits | 5 s | timed in the terminal |
| memory at rest | 0: the box exits after its run | `docker compose up` prints "exited with code 0" |
| the job with ten times more customers (200,000, budget 20,000 €) | 12.4 s, 330 MiB peak | same, with the job's size constants × 10 |
| the image | 874 MB on disk, 186 MB compressed | `docker images`, `docker save \| gzip` (the laptop's arm64 image) |
| the decisions table | 5,000 rows: 250 coupon, 991 held_out, 3,759 none; 285 KB | `packaged_app/outputs/decisions_week5.csv` |
| the decisions table with ten times more customers | 50,000 rows, 2.9 MB | same ×10 run |
| cost per month on Google Cloud | 0 € in the free tiers, about 0.12 $ without | `docs/CLOUD.md`, pricing pages read on 3 Dec |

The first box to suffer is the only one, `lasteuro`: at ×10 its peak memory goes from 211 to 330 MiB (`ru_maxrss`),
the number closest to a limit (512 MiB in the cloud plan).

### A1 · One weekly job that writes files and stops: no service, no Redis, no queue

Date and session: 30 Nov (level 1, after Thomas's feedback), written up on 3 Dec; sessions 1, 2 and 4.

**The decision.** The product is one container that runs once a week, writes its files and exits.

**The options we dropped.** A service always on with Redis for the scores (session 1): nobody reads a score while
waiting, and Redis would run every hour for a table read once a week. A queue and workers that send the offers
(session 4): marketing's tool sends them, so we have nothing to send (level 2). A pipeline with an orchestrator
(session 2): the five steps take 3 s in one process.

**Our number.** 2.7 to 3.0 s and 211 MiB, once a week.

**What breaks first.** The job fails or does not start on Sunday night: no table dated this week on Monday. We
would see no successful run in the job's history, and the even spread goes out (`docs/OPERATIONS.md`).

**With ten times more customers.** Same shape: 12.4 s and 330 MiB measured with 200,000 customers.

### A2 · The decisions table has one row per eligible customer

Date and session: 3 Dec, from the decisions table of session 2 and `docs/BUSINESS.md`. Changed in
`packaged_app/lasteuro/run.py`.

**The decision.** Each run writes `customer_id`, `week`, `action` (`coupon`, `none`, `held_out`), `uplift_score` and
`model_version` for every eligible customer, not only for the 250 recipients.

**The options we dropped.** Only the recipients (the table before 3 Dec): nobody could check that no held-out
customer got a coupon (drill 3), or find the held-out group a month later to measure it. A database table
(Postgres, as in session 2): a box always on for one table a week.

**Our number.** Before: 250 rows, the recipients only. After: 5,000 rows a week, 285 KB: 250 coupon, 991 held_out,
3,759 none.

**What breaks first.** A send reading last week's table. In the simulation `week` is always 5; at Popote it would
hold the calendar week, and the send would refuse a table that is not this week's.

**With ten times more customers.** 50,000 rows, 2.9 MB a week (measured): still a file.

### A3 · On Google Cloud: a Cloud Run job started by Cloud Scheduler, its files in a bucket

Date and session: 3 Dec; session 6 (the cloud, Thomas's lab 7 demo).

**The decision.** A Cloud Run job started by Cloud Scheduler on Sundays at 23:00, writing to a versioned Cloud
Storage bucket, in `europe-west1`. Nothing public (settings in `docs/CLOUD.md`).

**The options we dropped.** A VM always on: paid 24 hours a day for a job of 3 s a week, and patched by us. A Cloud
Run service: it needs a URL and a web server for a job nobody calls. Cloud SQL for the tables: it bills while it
runs, busy or not (lab 7, `cloud/README.md`).

**Our number.** 0 € a month inside the free tiers, about 0.12 $ without (last row of our numbers).

**What breaks first.** An image built on the Mac (arm64): the job never starts, "exec format error" in its logs
(lab 7). The image is built with `--platform linux/amd64`.

**With ten times more customers.** Same services: 330 MiB measured, still under the job's 512 MiB, still inside the
free tier.

## Operations (`docs/OPERATIONS.md`) · Enzo Meret

**Our numbers.** Measured on 3 Dec with `python docs/operations_drills.py` (python3 on a Mac, not in the container,
seed 42), unless said otherwise.

| What we measured | Value | Where and how |
| --- | --- | --- |
| `python run.py`, the job's command | 2.7 to 2.8 s | the baseline of the script, 3 runs; 2.7 to 3.0 s in the container (A1) |
| drill 1, the job cannot write: from the crash to a send that passes the check | 1.5 s of work (the alert's delay, Monday 06:00, is a rule, not measured) | the script, drill 1 |
| value of that week: even spread against the model | −1,035 € against +4,290 € | same drill, simulated truth, seed 42 |
| drill 2, a second run | same table (sha256 `8a5c54ca804e`), 5,000 rows, 0 duplicates | the script, drill 2 |
| drill 3, 30 held-out customers in the send | detected in 1 to 2 ms, before any coupon leaves | the script, drill 3 |
| drill 4, late deliveries all 0 | worst PSI 4.788 against 0.004; value 510 € against 4,290 € | the script, drill 4 |
| drill 5, the gate per group, 3 worlds | whole 3 of 3, established 3 of 3, new 2 of 3 | the script, drill 5 |
| drill 6, the logs lost and restored | 20,000 rows, same sha256, 0.02 s | the script, drill 6 (laptop disk) |
| the table check on 50,000 rows | 2 ms | a table built for the test, ×10 size |

### O1 · The send reads a check of the table, not the job's green light

Date and session: 3 Dec; session 4 (a rerun must be harmless), session 7 (the worst failures are green but wrong).

**The decision.** Before any send, `check_table` and `check_send` read the table and the list: dated this week, one
row per customer, at most 250 coupons, no held-out customer in the send, no customer who had a coupon last week. No
valid table, no send. The send is keyed on (customer, week), so running it twice changes nothing.

**The options we dropped.** Trust the job's exit code: in drill 4 the job stays green and the value falls from 4,290 € to
510 €. Check the logs by eye after the send: the coupons have left.

**Our number.** 1 to 2 ms for a table of 5,000 rows, 2 ms for 50,000; drills 2 and 3 are caught, "500 coupons sent,
budget allows 250" and "30 held-out customers in the send".

**What breaks first.** The check lives in `docs/operations_drills.py`, not in the product: nothing runs it on Monday
yet. We would see a send going out on a table nobody read. It has to move into `run.py` (Rajesy).

**With ten times more customers.** Same check, 2 ms on 50,000 rows (measured).

### O2 · When the job fails, the even spread of this week goes out, never last week's list

Date and session: 3 Dec; session 4 (the fallback is chosen before the failure and written down).

**The decision.** No table dated this week by Monday 06:00: we build the even spread from this week's eligible
customers, 250 random coupons, and it must pass the same `check_table` as the model's table.

**The options we dropped.** Send last week's list again: of its 250 customers, 16 are in this week's held-out group
and 60 are in this week's eligible customers, who would get a coupon two weeks in a row. Send nothing: that week costs
the 4,970 € a week the model is worth against the even spread (B4) and the experiment loses a week of data.

**Our number.** Even spread −1,035 €, model +4,290 € for the same week (seed 42): a missed week costs about 5,300 €.

**What breaks first.** The fallback is built by hand on Monday morning. We would see a send later than 06:00; it must
become a mode of `run.py` that does not need the model (`even_spread` exists in `allocate.py`).

**With ten times more customers.** 2,500 coupons at 20,000 €: a week without the model costs about ten times more,
about 53,000 € at the same value per coupon (an estimate, not measured).

### O3 · A new model must beat a bar fixed in advance, for each group of customers

Date and session: 3 Dec; session 3 (an average hides a group), session 6 (the gate is set before the test, read per
group).

**The decision.** Qini above 0 on the week just closed, for everyone and for each group: new customers (under 3 months)
and established ones. A group that fails stays on the even spread. The bar is not changed after seeing the numbers.

**The options we dropped.** The gate on everyone only (today's `run.py`): it can pass while a group loses. A bar
chosen after the result: every model passes.

**Our number.** Seeds 42, 7 and 123: whole 3.54, 2.03, 3.78; established 2.95, 2.72, 3.65; new 0.28, −0.69, 0.07, with
only 6, 16 and 14 new customers receiving a coupon.

**The bad consequence we accept.** The new customers stay on the even spread longer: with 6 to 16 coupon receivers,
no bar can be read on them.

**What breaks first.** The new group's curve: it flips from one world to the next. We would see it fail in one world
out of three, as with seed 7.

**With ten times more customers.** About ten times more new customers with a coupon (60 to 160), enough to read.

### O4 · The experiment logs have two copies, and one restore is done before the first send

Date and session: 3 Dec; session 4 (a backup nobody restored is not a backup).

**The decision.** `experiment.csv` is kept in the versioned bucket and copied each week into a bucket of another
project; before the first send we delete a copy and restore it, then once a quarter.

**The options we dropped.** One bucket with versioning only: deleting the bucket deletes the versions. Rebuilding the
logs: four weeks of random coupons cannot be replayed.

**Our number.** 20,000 rows, 0.7 MB, restored with the same sha256 `591d691a0a75` in 0.02 s (laptop disk). The restore
from Cloud Storage is not measured: nothing is deployed.

**What breaks first.** The second copy's schedule, forgotten. We would see a copy older than a week in the other
bucket.

**With ten times more customers.** 200,000 rows a week for the experiment, still a file of a few MB.
