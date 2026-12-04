# The Last Euro

Group 1 · Advanced Infrastructure · Ugo Reboullet, Enzo Meret, Clémence Marco, Rajesy Ny Andrian Raveloarimanga

Popote spends a fixed 2,000 € a week on retention coupons, spread evenly over every customer flagged as at risk. Much of it buys back customers who were never going to leave: today, retention loses money.

**The Last Euro decides where that budget goes.** We do not rank customers by how likely they are to leave, but by how much a coupon actually moves them (their uplift). We spend the budget down that ranking and stop when the next coupon no longer pays: is the last euro still worth spending?

## Target

| | Today | Target |
| --- | --- | --- |
| Retained customers per 1,000 € of coupons | ~5 | ≥ 15 |
| Coupons going to customers who would have stayed anyway | — | < 30 % |
| Weekly value (customers kept × 100 € − coupons × 8 €) | ~ −1,000 € | ≥ +1,000 € (same 2,000 €) |

Every week, about 20 % of eligible customers are held out and receive nothing, so every euro can be measured against them.

2. **Runs four weeks of experiment**: the usual 250 coupons go out at random (the even spread, now logged), and 20 % of customers are held out.

Popote has never sent coupons at random, and the course world has no coupons, so **the data is simulated**. One batch job, run once a week:

1. **Simulates** the customers and gives each one a true effect of the coupon, hidden from the model.
2. **Runs four weeks of experiment**: half the budget goes out at random, the rest on the usual even spread.
3. **Trains an uplift model** on those weeks.
4. **Checks the model against the truth** on a Qini curve: it only takes over if it beats a random ranking.
5. **Allocates the 2,000 €** down the ranking: held-out group excluded, no coupon two weeks running, no sleeping dogs.

The result is the Qini curve and the week's table of decisions.

## Run it

One command, from the product folder:

```bash
cd packaged_app
docker compose up --build
```

See [`packaged_app/README.md`](packaged_app/README.md) for details and where to find the outputs.

## Repository

| Path | What | Owner |
| --- | --- | --- |
| [`PLAN.md`](PLAN.md) | business case and session log | group |
| [`packaged_app/`](packaged_app/) | the product: simulator, uplift model, allocation, `docker-compose.yml` | Rajesy Ny Andrian Raveloarimanga |
| [`docs/BUSINESS.md`](docs/BUSINESS.md) | the business case in full, the cost of the experiment | Clémence Marco |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), [`docs/CLOUD.md`](docs/CLOUD.md) | functional, system and detailed architecture; cloud | Ugo Reboullet |
| [`docs/OPERATIONS.md`](docs/OPERATIONS.md) | running the weekly job, the gate, the drills | Enzo Meret |
| [`docs/DECISIONS.md`](docs/DECISIONS.md) | decisions and numbers, each member for their part | group |
| `world/` | the simulated city, copied from the course unchanged | — |
| `platform/hub/` | the Popote Control Room | — |
