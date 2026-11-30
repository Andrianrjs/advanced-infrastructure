# The Last Euro

Group 1 · Advanced Infrastructure · Ugo Reboullet, Enzo Meret, Clémence Marco, Rajesy Ny Andrian Raveloarimanga

Popote spends a fixed 2,000 € a week on retention coupons, spread evenly over every customer flagged as at risk. Much of it buys back customers who were never going to leave: today, retention loses money.

**The Last Euro decides where that budget goes.** We do not rank customers by how likely they are to leave, but by how much a coupon actually moves them. We allocate the budget down that ranking and stop when the next coupon no longer pays: is the last euro still worth spending?

## Target

| | Today | Target |
| --- | --- | --- |
| Retained customers per 1,000 € of coupons | ~5 | ≥ 15 |
| Coupons going to customers who would have stayed anyway | — | < 30 % |
| Weekly value (customers kept × 100 € − coupons × 8 €) | negative | ~ +600 € |

Every week, about 20 % of eligible customers are held out and receive nothing, so every euro can be measured against them.

## Run it

One command, from the product folder:

```bash
cd packaged_app
docker compose up --build
```

See [`packaged_app/README.md`](packaged_app/README.md) for details.

## Repository

| Path | What | Owner |
| --- | --- | --- |
| [`PLAN.md`](PLAN.md) | business case and session log | group |
| [`packaged_app/`](packaged_app/) | the product: `docker-compose.yml`, services, README | Ugo Reboullet |
| [`docs/BUSINESS.md`](docs/BUSINESS.md) | the business case in full | Clémence Marco |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), [`docs/CLOUD.md`](docs/CLOUD.md) | functional, system and detailed architecture; cloud | Enzo Meret |
| [`docs/OPERATIONS.md`](docs/OPERATIONS.md) | running and monitoring the product | Rajesy Ny Andrian Raveloarimanga |
| [`docs/DECISIONS.md`](docs/DECISIONS.md) | decisions and numbers, each member for their part | group |
| `world/` | the simulated city, copied from the course unchanged | — |
| `platform/hub/` | the Popote Control Room | — |