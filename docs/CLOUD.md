# Cloud plan

Owner: Ugo Reboullet   Cloud provider: Google Cloud, region `europe-west1` (Belgium), so customer data stays in
the EU

Nothing is deployed: this is the plan. Our answer to the S7 curveball: one job a week, nothing public, files in a
bucket, about 0 € a month. Prices read on Google's pricing pages on 3 Dec 2026 (below).

## Box by box

| Box | Managed service or run by you | Which service | Scale to zero or always on | Public or private | Cost per month |
| --- | --- | --- | --- | --- | --- |
| the weekly job (`lasteuro`) | managed | Cloud Run job: 1 vCPU, 512 MiB, 1 task, 10 min timeout, 1 retry | scale to zero: it exists only while it runs | private: no URL | 0 € (free tier) |
| the trigger | managed | Cloud Scheduler, Sundays 23:00 Europe/Paris | — | private | 0 € (3 jobs free) |
| the files: experiment logs, decisions tables, Qini curves | managed | Cloud Storage bucket, Standard, object versioning on | stored, nothing runs | private | < 0.01 $ |
| the image (186 MB compressed, measured on the laptop's arm64 build) | managed | Artifact Registry | stored | private | 0 € (under the free 0.5 GiB) |

The bucket is mounted in the job as a folder at `/app/outputs` (a Cloud Storage volume, as in lab 7), so `run.py`
writes its files there unchanged. The image is built for `linux/amd64`, as Cloud Run needs (lab 7).

Why managed: the job works about 3 s a week. A machine of our own (a VM) would be paid 24 hours a day and
patched by us for that. What we lose: we cannot log into the machine; the job's logs are all we have.

At Popote the job would read the week's customer data from Popote's warehouse (session 2), already run and paid by
the data team: not in this bill.

## The network

- The public front door: none. Nothing listens; no customer and no browser calls the product.
- Private, each with its own service account:
  - Cloud Scheduler may start the job (`roles/run.invoker`), nothing else;
  - the job may read and write this one bucket (`roles/storage.objectUser`), nothing else;
  - marketing's send may only read the bucket (`roles/storage.objectViewer`).

```
   PUBLIC                    |   PRIVATE: our Google Cloud project, europe-west1
                             |
   nothing                   |   Cloud Scheduler --Sunday 23:00, starts--> Cloud Run job "lasteuro"
                             |                                                  |  image from Artifact Registry
                             |                                                  |  writes the week's files
                             |                                                  v
                             |   marketing's send --reads (read-only)----> bucket: experiment logs,
                             |                                                     decisions tables, Qini curves
```

## Scale to zero, cold starts

- Every box may sleep: the job only exists during its run, the bucket and the registry are storage.
- The first caller after a sleep is the scheduler, on Sunday night: the job waits a few seconds for its container
  to start (not measured: nothing is deployed). Nobody waits on it; the send is on Monday morning.
- Nothing must stay on: no minimum instance, so no cost for a whole month.

## The cost

Prices read on 3 Dec 2026, in USD as the pages show them:

| Service | Price | Free each month | Page |
| --- | --- | --- | --- |
| Cloud Run jobs | 0.000018 $ per vCPU-second, 0.000002 $ per GiB-second; each run billed at least one minute | 240,000 vCPU-seconds, 450,000 GiB-seconds | https://cloud.google.com/run/pricing |
| Cloud Scheduler | 0.10 $ per job per month | 3 jobs per billing account | https://cloud.google.com/scheduler/pricing |
| Cloud Storage, Standard, one region | 0.000027397 $ per GiB-hour, about 0.020 $ per GiB-month | the 5 GB free applies to US regions only | https://cloud.google.com/storage/pricing |
| Artifact Registry | 0.000136986 $ per GiB-hour, about 0.10 $ per GiB-month | 0.5 GiB per billing account | https://cloud.google.com/artifact-registry/pricing |

Cloud Run: `europe-west1` is in tier 1, the prices above ("Niveaux de prix régionaux" on the same page). Storage
and Artifact Registry: the pages show Iowa's prices by default; for a few MB the region changes nothing.

- **The job:** about 5 runs a month (one each Sunday, plus a rerun) × 1 billed minute = 300 vCPU-seconds and
  150 GiB-seconds, far under the free tier. Without it: 0.006 $.
- **The bucket:** about 1.1 MB a run (the four files of `outputs/`), about 57 MB after a year with every version
  kept: under 0.01 $ a month.
- **Total: 0 € a month inside the free tiers, about 0.12 $ without any.** The biggest line would be the scheduler
  (0.10 $) if the 3 free jobs were already used. It fits in 300 € a month.
- **What stops the bill:** the job's own limits (1 task, 1 retry, 10 min timeout), a scheduler that fires once a
  week, and the teardown (delete the job, the scheduler, the bucket, the image; export the experiment logs first: they
  cannot be rebuilt).
- **What only warns:** a budget of 10 € with e-mails at 50, 90 and 100 %. A budget alerts, it does not stop the
  spending (lab 7, `cloud/README.md`).

## What we would watch

| Number on the dashboard | Alert |
| --- | --- |
| last successful run of the job | no success by Monday 06:00: the even spread goes out (`docs/OPERATIONS.md`) |
| this week's decisions table: its week, its 250 coupons, no held-out customer among them | table not dated this week, more coupons than the budget, or a held-out customer in the send |
| cost of the month | the budget e-mail at 50 % of 10 € |

If the bill doubled, first look at the billing report by service. The likely cause is the job running far more
than once a week (a wrong schedule, retries in a loop): check its executions. Next, old images piling up in
Artifact Registry: delete all but the last two.
