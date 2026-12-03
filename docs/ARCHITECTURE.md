# Architecture (on localhost)

Owner: Ugo Reboullet   Group: 1 · The Last Euro   Modules picked: the uplift model and its weekly allocation
(card C), the held-out group (session 3)

## The product in two sentences

Marketing uses it once a week to decide which customers get one of the 250 coupons of the 2,000 € budget: the
customers a coupon actually brings back (uplift), not the ones most likely to leave. The uplift model alone would
grade itself; with the held-out group, every euro is measured against customers who got nothing.

## The functional view (step 3)

| Step | Who starts it | Data it needs | How fresh |
| --- | --- | --- | --- |
| Pick the week's eligible customers, hold 20 % of them out | every Sunday night | the customer list: orders, deliveries, complaints, notifications | last week |
| Learn how much a coupon moves each customer | every Sunday night | the experiment log: who got a coupon at random, who reordered | outcomes known 30 days after the coupon |
| Check the model beats today's rule (the gate) | every Sunday night | one experiment week kept out of the training | same |
| Spend the 2,000 € down the ranking | every Sunday night | the ranking, the budget, last week's recipients, the held-out group | this week |
| Send the coupons | marketing, Monday morning | the week's decisions table | this week's only |
| Did it pay? | marketing, every month | 30-day reorders: coupon receivers against the held-out group | 30 days after the send |

In `packaged_app/` the customers and their reaction to a coupon are simulated inside the job: Popote has never
sent coupons at random, so this data does not exist yet (`docs/BUSINESS.md`).

## The system view (high level)

```
   customer data  (simulated inside the job in packaged_app/)
        |
        | read, once a week (Sunday night)
        v
   +---------------------------------------------------------------+
   | lasteuro: the weekly job                                       |
   | simulate -> 4 weeks of experiment -> train -> gate -> allocate |
   +---------------------------------------------------------------+
        |
        | writes files, then stops
        v
   outputs/: experiment log, decisions table, Qini curve, summary
        |
        | pulled by marketing, Monday morning
        v
   marketing's send  (outside the product)
```

## The detailed architecture (low level)

```
   Popote (not built by us)        laptop (docker compose): nothing public, no port published
   .........................       ............................................................
   : warehouse (session 2)  :      : lasteuro container (1 copy, runs then exits)              :
   : customer data          :- - ->:   run.py --writes--> packaged_app/outputs/ (bind mount)   :
   : (simulated instead)    : read :   model and customers: in memory only                     :
   :                        :      :.............................|.............................:
   : marketing's send       :<- - - - - - - - - - - - - - - - - -   pulled, Monday morning
   :........................:
```

- **Load balancer:** none. One copy of one job, and nobody calls it. Two copies must never run the same week:
  the second would replace the first one's table.
- **Orchestrator:** none. The five steps run in order inside one process (`packaged_app/lasteuro/run.py`): each
  step waits for the one before because it is the next line of code, and the whole run takes 3 s. If a step
  fails before the allocation, the job stops with an error and writes no new decisions table. Schedule: by hand on the laptop; at
  Popote, every Sunday at 23:00 (`docs/CLOUD.md`), which leaves the night to rerun before the Monday send.
- **Where each piece of data lives:**

  | Data | Where | After a restart | After `docker compose down -v` |
  | --- | --- | --- | --- |
  | customers and their hidden reaction to a coupon | memory, rebuilt from the seed each run | rebuilt, identical (seed 42) | same |
  | the uplift model | memory, retrained each run | retrained | same |
  | experiment log, decisions table, Qini curve, summary | files in `packaged_app/outputs/` | kept | kept: a bind mount is not a volume |

- **Public and private:** nothing is public. The compose file publishes no port, the job calls no other box and
  no box calls it. Only its files leave it, through the outputs folder.
- **Every arrow:**

  | Arrow | Pulled or pushed | If lost | If it arrives twice |
  | --- | --- | --- | --- |
  | customer data → job | pulled by the job | no table this week: the even spread goes out (`docs/OPERATIONS.md`) | read twice: harmless |
  | job → outputs | pushed (the job writes) | last week's table stays; at Popote its `week` column (the calendar week) makes the send refuse it | a rerun replaces the files, never appends |
  | outputs → marketing's send | pulled by marketing | the even spread goes out | the send must not give two coupons: one per customer and week (drill 2, `docs/OPERATIONS.md`) |

`world/` and `platform/hub/` are in the repository but the compose file does not start them.

## Box by box

**`lasteuro`, the weekly job.**

- What it does: simulates 20,000 customers with a hidden true effect of the coupon, runs four weeks of random
  coupons with 20 % held out, trains the two-model uplift model on weeks 1 to 3, gates it on week 4 (Qini above 0)
  and allocates week 5's 2,000 €. It comes from card C (the coupon budget optimiser), the held-out group
  (session 3), the batch job and its decisions table (session 2) and the gate (session 6).
- Whom it calls, who calls it: nobody. Its contract is the decisions table: `customer_id`, `week`, `action`
  (`coupon`, `none`, `held_out`), `uplift_score`, `model_version`, one row per eligible customer, like the decisions
  table of session 2.
- What it keeps: nothing. Everything is in memory and rebuilt at each run.
- When it is down: no customer sees anything, nobody waits on it. Marketing has no table for Monday and the even
  spread goes out: the week's value falls from about +3,850 € to −1,122 € (`docs/BUSINESS.md`).

**`outputs/`, the files.**

- What it holds: `experiment.csv` (the experiment log), `decisions_week5.csv` (the decisions table), `qini.png`
  (the Qini curve shown at the oral), `summary.json`.
- Who writes and reads it: `lasteuro` writes, marketing reads.
- What it keeps: files on the laptop's disk. They survive a restart and `docker compose down -v`, and the next run
  replaces them.
- When it is lost: on the laptop a rerun rebuilds everything (same seed). At Popote the experiment log could not
  be rebuilt: four weeks of random coupons cannot be replayed, so it lives in a versioned bucket
  (`docs/CLOUD.md`).

## How to start it

- The one command is in the root `README.md` (`cd packaged_app`, `docker compose up --build`). It starts one box,
  `lasteuro`, with no port: it runs for about 3 s, writes `packaged_app/outputs/` and exits. There is nothing to
  open in a browser; the result is `outputs/qini.png` and `outputs/decisions_week5.csv`.
- What does not work yet: no scheduler on the laptop (started by hand); the data is simulated, with no link to
  Popote's orders; one run decides one simulated week (week 5); the ramp (50 % then 90 % of the budget) and the
  gate read per group of customers (`docs/BUSINESS.md`) are not in the job.
