# Operations

Owner: Enzo Meret   Group: 1 · The Last Euro

Step 7 of the method: what breaks, who fixes it at 19:05 on a Friday, and what we drilled. Nothing is deployed
(`docs/CLOUD.md`): the checks below are written and run in `docs/operations_drills.py`, and the product does not run
them yet. Every number says where it was measured.

How to repeat every number of this file (about 15 s, from the repository root):

    python docs/operations_drills.py          # drills 1 to 6; or `python docs/operations_drills.py 1` for one

Measured on 3 Dec on a Mac with python3 (the command `python run.py` that the container runs), not inside the
container: there it takes 2.7 to 3.0 s and 211 MiB (`docs/DECISIONS.md`, A1). Seed 42 unless said otherwise.
At Popote the model starts in week 9 (a coupon's result is known 30 days later); the simulation reads it in week 5.
Below, "this week" is the week of the table.

## What we watch

The product is a job that runs once a week, writes files and stops. Nobody waits on it while it runs: the only
person who waits is marketing, on Monday morning, for a table they can trust. So we watch the table, not a latency.

| Number | Why it matters | Where we read it | Normal value |
| --- | --- | --- | --- |
| Customers kept per 1,000 € spent, against the held-out group (`docs/BUSINESS.md`) | the business metric: is the last euro still paying? | the experiment logs, `experiment.csv` (week by week) | 29 with the model, 4.4 today (average of 3 simulated worlds); seed 42, week 5: 31.5 (`operations_drills.py`, drill 4) |
| Qini of the model on the week just closed, whole and per group (new, established) | does the model rank customers better than random? | `summary.json` (`gate.qini_week4`); per group: drill 5 | whole: 3.54 on seed 42; above 0 is the bar |
| Worst PSI between this week's customer data and the data the model learned on | the data arrived wrong, the job did not notice | the data check, before the model scores anyone | 0.004 (drill 4); above 0.1 look, above 0.25 stop |
| Gap held-out against coupon receivers, in points of reorders | the coupon's effect: it drives the whole value | `experiment.csv`, held-out against treated, each week | about 4 points at our planted effect (`docs/DECISIONS.md`, B1); seed 42, weeks 1 to 4: +5.4 points (drill 3). One week alone is noise: 1.6 to 12.6 points. Under 2 points over 4 weeks, the experiment is extended |
| Last successful run of the job, and its length | no run, no table | Cloud Run executions (`docs/CLOUD.md`) | Sunday 23:00; 2.7 to 3.0 s in the container, timeout 10 min |
| The table: its week, its coupons, its held-out customers in the send | a green job can still write a wrong table | `check_table` and `check_send`, run before the send | week of the table; 250 coupons at most; 0 held-out in the send; 0 customers twice; 0 who had a coupon last week |
| Cost of the month | a loop of retries would show here first | Google Cloud billing, budget 10 €, e-mails at 50, 90, 100 % | 0 € (`docs/CLOUD.md`) |

## Our promise

One service is waited on: the weekly table, by marketing. It is not a web call, so there is no p95 of a latency; the
promise is about the table being there, and being right.

| | What | Value |
| --- | --- | --- |
| SLI | share of weeks where, on Monday 06:00, the table of the week exists, is dated this week and passes `check_table` | read from the job's executions and the check's result, each Monday |
| SLO | 95 % of weeks over 26: at most 1 week in 26 without a valid table at 06:00 | the first quarter will tell if it holds: 4 weeks of data cannot prove a 95 % |
| SLO of the job | 95 % of runs under 60 s | measured: 2.7 to 3.0 s (container, 3 runs); 2.7 to 2.8 s here (python3, 3 runs of drill 2 and the baseline) |
| SLA, to marketing (promise, not signed) | a send never goes out with a table that fails the check; a missed week costs the even spread, never last week's list | tested: drills 1 and 3 |

An error budget of 1 week in 26 is the price of the SLO: a second missed week in the half-year freezes any change to
the job until the cause is closed.

## The three likeliest failures

Each is on the weekly job's path: the trigger, the data, the send. The checks that catch them are written and run in the drill (`operations_drills.py`); the product does not run them yet.

| Failure | How we see it (the alert) | What the customer sees | First action, and who does it |
| --- | --- | --- | --- |
| 1. The job does not run, or crashes (a lost right, a wrong image, a timeout). Drill 1 | no successful run by Monday 06:00; the table on disk is dated last week (`check_table`: "table dated week 4, expected 5"). Alert goes to the on-call e-mail of the group | marketing has no new table. Their customers do not notice: nobody else is waiting. If nothing is done, no coupon goes out this week | **Enzo** (owner of this file) sends the even spread of this week's eligible customers, 250 random coupons, built by the fallback chosen in advance. Never last week's list (below). Then **Ugo** reads the job's logs in Cloud Run and reruns it |
| 2. The data arrives wrong and the job stays green (a column all zeros, a renamed or late table). Drill 4 | worst PSI above 0.25 on a feature; a renamed or missing column makes the job stop on its own (`KeyError`) | a table of the right size, 250 coupons, with the wrong customers: 12.5 customers kept per 1,000 € instead of 31.5 | the data check stops the job before it scores anyone, no table is written, failure 1's fallback goes out. **Rajesy** (code) finds which feature moved; **Clémence** asks Popote's data team what changed upstream |
| 3. The send gives a coupon to the held-out group, or twice to one customer. Drills 2 and 3 | `check_send` before the send: "30 held-out customers in the send", "250 customers sent twice", "500 coupons sent, budget allows 250" | the held-out customers get a coupon: the comparison is spoiled for the week, the control group shrinks. Twice: the budget is spent double | **Clémence**, with Popote's marketing, blocks the send and sends the list of the table's `coupon` rows only. The send is keyed on (customer, week): a second run changes nothing |

Why not last week's list when the job fails (failure 1): the table of week 4 of the simulation has 250 customers
who had a coupon last week. Sent again, 16 of them are in this week's held-out group (they would receive a coupon
by mistake, as in failure 3), and 60 are in this week's eligible customers, all of whom break the rule "no coupon two
weeks in a row" (`check_table`: "250 customers already had a coupon last week"). The even spread of this week's eligible
customers passes the same check.

### What the three drills measured

All the figures come from `python docs/operations_drills.py` on 3 Dec (seed 42, same random draws as `run.py`).
In each drill we cause the failure with a command, watch the check catch it, and read the clock.

**Drill 1: the job crashes.** Stage it: take the right to write from the output folder (`chmod -w`) and run
`python run.py`, as the container does when Cloud Run loses its right on the bucket.

| Step | Time since the crash | What we saw |
| --- | --- | --- |
| the job runs and stops | 1.4 s | exit code 1, `PermissionError` when writing its files; nothing replaced: the old table stays, dated week 4 |
| the check reads the table on disk | 1.4 s | `table dated week 4, expected 5` |
| the even spread is built and checked | 1.5 s | 250 coupons, `check_table` passes |

From the crash to a send that passes the check: 1.5 s of work. The real delay is the alert's: Monday 06:00, after the
Sunday 23:00 start, 7 hours (a rule of the plan, not measured). Value of this week in the simulator: even spread
−1,035 €, model +4,290 € (seed 42; the average of 3 worlds is −1,122 € and +3,850 €, `docs/BUSINESS.md`): a missed
week costs about 5,300 € in this world, which is why the fallback is a written plan and not a decision on Monday.
Not drilled: the same failure in the container and in Cloud Run (Docker is not installed on the machine that
wrote this; on Ugo's, `docker compose run` in `packaged_app/` with the outputs folder read-only does it).

**Drill 2: a second run in the same week.** `run.py` run twice with the same seed: the table is identical
(sha256 `8a5c54ca804e` both times, 5,000 rows, 0 customers twice), the folder holds the same four files, 2.7 s: a rerun
replaces, it never adds. A send that adds to its log each time it runs would send 500 coupons and `check_send` says "250
customers sent twice, 500 coupons sent, budget allows 250". The send keyed on (customer, week) sends 250 after two
runs. In the simulation the seed is fixed; at Popote a rerun redraws only if the week's data changed.

**Drill 3: held-out customers get a coupon.** 30 of the 991 held-out customers replace 30 chosen ones in the send.
`check_send` says "30 held-out customers in the send, 30 recipients the table did not choose" in 2 ms, before any coupon
leaves. If nobody checked, the control group goes from 991 to 961 customers (−3.0 %) for the week, and the job's logs
show nothing. The gap we protect, weeks 1 to 4 together: held-out customers stay 53.7 %, coupon receivers 59.1 %, +5.4 points. A single week is not a reading: 250 coupon receivers move the gap from +1.6 points (week 1) to +12.6 (week 4).

**Drill 4: green but wrong** (failure 2). Late deliveries all
set to 0: worst PSI 4.788, against 0.004 on a normal week; the check stops it in 7 ms. If the job ran anyway: 12.5
customers kept per 1,000 € against 31.5, value 510 € against 4,290 € for the same 250 coupons.

## The file we cannot rebuild

The experiment logs (`experiment.csv`, 20,000 rows, 0.7 MB): four weeks of random coupons and a held-out group. A
model can be retrained, a table can be rerun, these cannot (`docs/BUSINESS.md`).

- Copy 1: the bucket's object versioning (`docs/CLOUD.md`). Copy 2: a weekly copy in a bucket of another project, so
  that deleting the first bucket does not delete it.
- A backup nobody restored is not a backup. Drill 6: copy, delete `experiment.csv`, restore, compare. Result: 20,000
  rows back, sha256 `591d691a0a75` before and after, 0.02 s on a laptop disk. Not drilled: the restore from Cloud
  Storage versions, nothing is deployed. Done once on the real bucket before the first send, then each quarter.

## What ages over six months

| What ages (model, index, prompt, rules, data) | How we notice | Who refreshes it, and how often |
| --- | --- | --- |
| The model: it learned on weeks 1 to 3; customers and the coupon's effect move (a world where the effect is halved pays about +115 € a week, `docs/DECISIONS.md`, B4) | the gap held-out against receivers each week; the Qini on the week just closed; the model stops paying below about 17 points of effect | the weekly job itself retrains on the logged weeks (`docs/ARCHITECTURE.md`); every 4 weeks Enzo reads the gap and the Qini |
| The data: a feature's shape drifts (a new customer mix, a promo) | worst PSI each week; above 0.1 look, above 0.25 stop. Data drift shows at once; a changed effect shows 30 days later | the data check, every run; **Rajesy** when it fires |
| The held-out group and the random 10 % of the budget | the held-out group shrinking week by week (drill 3), or data collected only by the model (the model would learn from its own choices) | **Clémence** keeps 20 % held out and 10 % random for good (`docs/DECISIONS.md`, B2 and B4) |
| The rule of three weeks of training: with 2 weeks the gate fails 1 time in 3, with 3 it passes 3 in 3 (`docs/DECISIONS.md`, B1) | the gate on the first retrain | **Enzo**, after the first 8 weeks |
| The image: the Python base image and the packages (`requirements.txt`) | the monthly build in Artifact Registry | **Ugo**, each quarter; only the last two images are kept |
| The prices and the cost plan | the budget e-mail | **Ugo**, each half-year, on the pricing pages |

No Airflow DAG: the weekly job is the only refresh, and the checks run inside it.

## A new version of the model (or prompt, or rules)

The bar is written before the numbers, and a change after seeing the result is a new bar, not a pass.

- **What it must beat.** The Qini on the week just closed must be above 0 for the whole population **and for each
  group**: new customers (under 3 months of tenure) and established ones, the cut of lab 7's `gate.py`. A group that fails
  stays on the even spread; no group may be worse than the even spread. Then it must keep more customers per 1,000 €
  than the model in place, against the held-out group.
- **Per group, measured (drill 5, week 4, 3 worlds).**

  | Seed | Qini, all | new | established | customers new (coupon receivers) / established (coupon receivers) |
  | --- | --- | --- | --- | --- |
  | 42 | 3.54 | 0.28 | 2.95 | 205 (6) / 4,795 (244) |
  | 7 | 2.03 | −0.69 | 2.72 | 211 (16) / 4,789 (234) |
  | 123 | 3.78 | 0.07 | 3.65 | 206 (14) / 4,794 (236) |

  The whole population passes 3 times out of 3. Established customers pass 3 times out of 3. New customers pass 2 times
  out of 3 and fail with seed 7: with 6 to 16 new customers who got a coupon, their Qini is too noisy to be a
  bar. We would keep the new customers on the even spread until 3 more weeks of data are in.
  **The product does not do this yet:** its gate is global (`run.py`, `qini > 0`; `docs/ARCHITECTURE.md`). The per-group
  gate is in `operations_drills.py` and has to move into `run.py` (Rajesy).
- **How it reaches customers.** Shadow first: scores logged, no coupon follows. Then 50 % of the budget, then 90 %, and
  the last 10 % stays on the even spread for good (`docs/DECISIONS.md`, B4). Each step is read against the held-out
  group before the next.
- **How we go back.** Every row of the table carries its `model_version`. To go back: rerun the weekly job with the
  previous image tag (Artifact Registry keeps the last two) or switch to the even spread, which the table labels
  `even_spread`. If its half keeps fewer customers per 1,000 € than the even spread's half, the model goes back to 0 % (B4). The time of a
  rollback in Cloud Run was not measured: nothing is deployed.

## At ×10

Ten times more customers (200,000, budget 20,000 €): 12.4 s and 330 MiB peak, in the container (`docs/DECISIONS.md`, A1).
The first box to break is the same as for the load: the job's memory, 512 MiB in the plan. Memory goes from 211 MiB to
330 MiB for ×10, about 13 MiB per ×1; by that line the job would stop near ×24 (an extrapolation, not measured). What
gives first under load is the job (memory), then the table check (2 ms on a table of 50,000 rows, measured), and nothing else: no queue, no service, no database.
What starts it again by itself: Cloud Run's one retry, then the next Sunday's schedule. What we change at ×10: the job's
memory to 1 GiB (5 runs of one billed minute are 300 GiB-seconds, far under the free 450,000 GiB-seconds of `docs/CLOUD.md`), and the table of 50,000 rows
(2.9 MB) is still a file. With 2,500 coupons a week, the gate's curve is much less noisy (`docs/DECISIONS.md`, B1).

## Who is on call

Four people, no night shift: the job runs on Sunday night and the alert is read on Monday morning.
Enzo: owner of this file and of the fallback; Ugo: Cloud Run, bucket and image; Rajesy: the job's code and the data
check; Clémence: marketing and Popote's data team. First person to read the alert does the first action of the table.
