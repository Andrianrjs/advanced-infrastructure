"""The drills of docs/OPERATIONS.md: we break the product, watch the check catch it, and time every step.

Run from the repository root (about 1 minute, needs the packages of packaged_app/lasteuro/requirements.txt):

    python docs/operations_drills.py            # all the drills
    python docs/operations_drills.py 1 3        # only drills 1 and 3

Drill 1 the job crashes · 2 the send runs twice · 3 held-out customers get coupons by mistake ·
4 the data arrives wrong · 5 the gate read per group · 6 the experiment logs are lost.

The product is run as a command (`python run.py`, same as the container's CMD) in a temporary folder. Nothing is
written in the repository. Measured on a laptop with python3, not in the container.
The checks (`check_table`, `check_send`) live in this file: the product does not run them yet (docs/OPERATIONS.md).
"""
import hashlib
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True
LASTEURO = Path(__file__).resolve().parent.parent / "packaged_app" / "lasteuro"
sys.path.insert(0, str(LASTEURO))

import numpy as np
import pandas as pd

from allocate import COUPON_COST, CUSTOMER_VALUE, allocate, even_spread
from run import EXPERIMENT_WEEKS, N_CUSTOMERS, WEEKLY_BUDGET, draw_week, evaluate, experiment_week, new_seed
from simulate import FEATURES, make_customers
from uplift import TwoModelUplift, qini_coefficient

MAX_COUPONS = int(WEEKLY_BUDGET // COUPON_COST)
THIS_WEEK = EXPERIMENT_WEEKS + 1          # the simulation always writes week 5; at Popote, the calendar week
NEW_UNDER_MONTHS = 3                      # "new customer": less than three months (docs/BUSINESS.md)
PSI_WATCH, PSI_STOP = 0.1, 0.25           # the usual rule of thumb (lab 7, drift.py)
GATE_BAR = 0.0                            # fixed before the numbers: Qini above 0, for each group


# ---------------------------------------------------------------- the product, as a command, and the timer

def run_product(out_dir, seed=42, env_extra=None):
    """`python run.py` as the container runs it. Returns (exit code, seconds)."""
    env = {**os.environ, "OUTPUT_DIR": str(out_dir), "SEED": str(seed), "PYTHONDONTWRITEBYTECODE": "1", **(env_extra or {})}
    start = time.perf_counter()
    done = subprocess.run([sys.executable, "run.py"], cwd=LASTEURO, env=env, capture_output=True, text=True)
    return done.returncode, time.perf_counter() - start, done.stderr.strip().splitlines()[-1:] or [""]


class Clock:
    """Prints a timeline: seconds since the failure was caused, and what happened."""
    def __init__(self):
        self.start = time.perf_counter()

    def say(self, text):
        print(f"  t+{time.perf_counter() - self.start:5.1f} s  {text}")

    def seconds(self):
        return time.perf_counter() - self.start


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12]


# ---------------------------------------------------------------- the checks marketing's send would run

def check_table(table, expected_week, last_recipients=frozenset()):
    """Before any send: is this table this week's, the right size, and does it respect the rules? [] = fine."""
    problems = []
    coupons = table[table.action == "coupon"]
    if (table.week != expected_week).any():
        problems.append(f"table dated week {sorted(int(w) for w in table.week.unique())}, expected {expected_week}")
    if table.customer_id.duplicated().any():
        problems.append(f"{int(table.customer_id.duplicated().sum())} customers on more than one row")
    if len(coupons) > MAX_COUPONS:
        problems.append(f"{len(coupons)} coupons, budget allows {MAX_COUPONS}")
    if table.model_version.isna().any():
        problems.append("a row with no model version")
    again = set(coupons.customer_id) & set(last_recipients)
    if again:
        problems.append(f"{len(again)} customers already had a coupon last week")
    return problems


def check_send(sent_ids, table):
    """What marketing's tool really sends, against the table. [] = fine."""
    problems = []
    sent = pd.Series(list(sent_ids))
    held = set(table[table.action == "held_out"].customer_id)
    if sent.duplicated().any():
        problems.append(f"{int(sent.duplicated().sum())} customers sent twice")
    if held & set(sent):
        problems.append(f"{len(held & set(sent))} held-out customers in the send")
    if set(sent) - set(table[table.action == "coupon"].customer_id):
        problems.append(f"{len(set(sent) - set(table[table.action == 'coupon'].customer_id))} recipients the table did not choose")
    if len(sent) > MAX_COUPONS:
        problems.append(f"{len(sent)} coupons sent, budget allows {MAX_COUPONS}")
    return problems


# ---------------------------------------------------------------- a baseline run, shared by drills 1, 2, 3, 6

def baseline(tmp):
    base = Path(tmp) / "week5"
    code, seconds, _ = run_product(base)
    table = pd.read_csv(base / "decisions_week5.csv")
    experiment = pd.read_csv(base / "experiment.csv")
    return base, table, experiment, seconds


def drill_1(tmp, base, table, experiment):
    print("\nDRILL 1 · the job crashes on Sunday night; Monday 06:00 there is no table dated this week")
    last_week = set(experiment[(experiment.week == EXPERIMENT_WEEKS) & (experiment.treated == 1)].customer_id)
    folder = Path(tmp) / "drill1"
    folder.mkdir()
    stale = table.copy()
    stale["week"] = EXPERIMENT_WEEKS               # what last Sunday's run wrote (calendar week at Popote)
    stale.to_csv(folder / "decisions_week5.csv", index=False)
    os.chmod(folder, stat.S_IRUSR | stat.S_IXUSR)  # the job loses its right to write (a lost IAM role)

    clock = Clock()
    code, seconds, last_line = run_product(folder)
    clock.say(f"the job ran {seconds:.1f} s and stopped, exit code {code}, {last_line[0].split(":")[0]} when writing its files")
    on_disk = pd.read_csv(folder / "decisions_week5.csv")
    problems = check_table(on_disk, THIS_WEEK)
    clock.say(f"the check reads the table on disk: {problems}")
    os.chmod(folder, stat.S_IRWXU)

    # the fallback chosen in advance: the even spread of this week's eligible customers, never last week's list
    rng = np.random.default_rng(42)
    customers = make_customers(N_CUSTOMERS, rng)
    last = set()
    for week in range(1, EXPERIMENT_WEEKS + 1):
        _, last = experiment_week(customers, week, rng, last)
    week5, can_receive = draw_week(customers, THIS_WEEK, rng, last)
    pool = week5[can_receive]
    fallback = even_spread(pool, WEEKLY_BUDGET, new_seed(rng))
    fall_table = week5[["customer_id", "week"]].copy()
    fall_table["action"] = np.where(week5.holdout == 1, "held_out", "none")
    fall_table.loc[fall_table.customer_id.isin(fallback.customer_id), "action"] = "coupon"
    fall_table["uplift_score"] = np.nan
    fall_table["model_version"] = "even_spread"
    clock.say(f"even spread built: {len(fallback)} coupons; check: {check_table(fall_table, THIS_WEEK, last) or 'passes'}")
    total = clock.seconds()
    print(f"  chronometer: from the crash to a send that passes the check: {total:.1f} s of work (the wait to Monday 06:00 is the alert's delay)")

    # what the wrong fallback would do: send last week's list again
    stale_list = pd.DataFrame({"customer_id": sorted(last_week)})
    again_held = int(stale_list.customer_id.isin(week5[week5.holdout == 1].customer_id).sum())
    in_week5 = int(stale_list.customer_id.isin(week5.customer_id).sum())
    print(f"  last week's list sent again: {len(stale_list)} customers who had a coupon last week;")
    print(f"    {again_held} of them are in this week's held-out group (the control group would be contaminated),")
    print(f"    {in_week5} are in this week's eligible customers, all of them break 'no coupon two weeks in a row'")
    print(f"    check on that list as a table: {check_table(pd.DataFrame({'customer_id': stale_list.customer_id, 'week': THIS_WEEK, 'action': 'coupon', 'model_version': 'stale'}), THIS_WEEK, last_week)}")
    print(f"  value: even spread {evaluate(fallback)['value_eur']} € this week (simulated truth), the model {evaluate(allocate(pool.assign(uplift_score=_score(experiment, pool)), WEEKLY_BUDGET))['value_eur']} €")


def _score(experiment, pool):
    train = experiment[experiment.week < EXPERIMENT_WEEKS]
    model = TwoModelUplift().fit(train[FEATURES], train.treated, train.stayed)
    return model.predict(pool[FEATURES])


def drill_2(tmp, base, table, experiment):
    print("\nDRILL 2 · the job, or the send, runs twice in the same week")
    folder = Path(tmp) / "drill2"
    shutil.copytree(base, folder)
    before = (sha(folder / "decisions_week5.csv"), len(pd.read_csv(folder / "decisions_week5.csv")))
    clock = Clock()
    code, seconds, _ = run_product(folder)                 # the same command, a second time
    after_table = pd.read_csv(folder / "decisions_week5.csv")
    clock.say(f"job rerun in {seconds:.1f} s, exit {code}: table {before[0]} -> {sha(folder / 'decisions_week5.csv')}, "
              f"rows {before[1]} -> {len(after_table)}, files in the folder: {sorted(p.name for p in folder.iterdir())}")
    clock.say(f"one row per customer and week: {int(after_table.customer_id.duplicated().sum())} duplicates; check: {check_table(after_table, THIS_WEEK) or 'passes'}")

    ids = list(after_table[after_table.action == "coupon"].customer_id)
    naive_log = ids + ids                                  # a send that adds to its log each time it runs
    clock.say(f"send run twice and appending: {len(naive_log)} coupons, check: {check_send(naive_log, after_table)}")
    keyed = {}
    for run in range(2):                                   # the send keyed on (customer, week): a second run changes nothing
        for customer in ids:
            keyed[(customer, THIS_WEEK)] = "sent"
    clock.say(f"send keyed on (customer, week), run twice: {len(keyed)} coupons, check: {check_send([c for c, _ in keyed], after_table) or 'passes'}")
    print(f"  chronometer: rerun {seconds:.1f} s; detection by the check is instant; the keyed send needs no action")


def drill_3(tmp, base, table, experiment):
    print("\nDRILL 3 · held-out customers receive a coupon by mistake")
    held = list(table[table.action == "held_out"].customer_id)
    coupons = list(table[table.action == "coupon"].customer_id)
    wrong = coupons[:-30] + held[:30]                      # the send uses the wrong list: 30 held-out for 30 chosen
    clock = Clock()
    clock.say(f"send prepared: {len(wrong)} recipients, 30 of them in the held-out group ({len(held)} customers)")
    problems = check_send(wrong, table)
    clock.say(f"check before the send: {problems}")
    clock.say(f"correct send, same check: {check_send(coupons, table) or 'passes'}")
    print(f"  chronometer: detected in {clock.seconds() * 1000:.0f} ms, before any coupon leaves")
    print(f"  if nobody checked: the control group falls from {len(held)} to {len(held) - 30} customers "
          f"({30 / len(held):.1%}); the damage grows with every wrong coupon, and nothing in the job's logs would show it")
    # the gap we protect: coupon receivers against the held-out group, one week and the four weeks together
    for label, weeks in (("week 4 alone", [EXPERIMENT_WEEKS]), ("weeks 1 to 4", list(range(1, EXPERIMENT_WEEKS + 1)))):
        sel = experiment[experiment.week.isin(weeks)]
        control = sel[sel.holdout == 1].stayed.mean()
        treated = sel[sel.treated == 1].stayed.mean()
        print(f"  {label}: held-out stay {control:.3f}, coupon receivers stay {treated:.3f}, gap {(treated - control) * 100:+.1f} points")


def drill_4(tmp, base, table, experiment):
    print("\nDRILL 4 · the data arrives wrong and the job stays green (late deliveries all 0)")
    rng = np.random.default_rng(42)
    customers = make_customers(N_CUSTOMERS, rng)
    weeks, last = [], set()
    for week in range(1, EXPERIMENT_WEEKS + 1):
        data, last = experiment_week(customers, week, rng, last)
        weeks.append(data)
    exp = pd.concat(weeks, ignore_index=True)
    train = exp[exp.week < EXPERIMENT_WEEKS]
    model = TwoModelUplift().fit(train[FEATURES], train.treated, train.stayed)
    week5, can_receive = draw_week(customers, THIS_WEEK, rng, last)

    def psi(old, new):
        edges = np.unique(np.quantile(old, np.linspace(0, 1, 11)[1:-1]))
        o = np.bincount(np.searchsorted(edges, old, side="right"), minlength=len(edges) + 1) / len(old)
        n = np.bincount(np.searchsorted(edges, new, side="right"), minlength=len(edges) + 1) / len(new)
        o, n = np.maximum(o, 1e-4), np.maximum(n, 1e-4)
        return float(np.sum((n - o) * np.log(n / o)))

    def worst(frame):
        scores = {f: psi(train[f].to_numpy(), frame[f].to_numpy()) for f in FEATURES}
        top = max(scores, key=scores.get)
        return top, scores[top]

    clock = Clock()
    top, value = worst(week5)
    clock.say(f"normal week: worst PSI {value:.3f} ({top}), watch above {PSI_WATCH}, stop above {PSI_STOP}")
    broken = week5.copy()
    broken["late_deliveries_90d"] = 0
    top, value = worst(broken)
    verdict = "STOP, no table written" if value > PSI_STOP else "watch" if value > PSI_WATCH else "ok"
    clock.say(f"broken week: worst PSI {value:.3f} ({top}) -> {verdict}")
    print(f"  chronometer: detected in {clock.seconds() * 1000:.0f} ms, before the model scores anyone")

    pool = week5[can_receive].copy()
    good, bad = pool.copy(), pool.copy()
    good["uplift_score"] = model.predict(good[FEATURES])
    bad_features = bad[FEATURES].copy()
    bad_features["late_deliveries_90d"] = 0
    bad["uplift_score"] = model.predict(bad_features)
    r_good, r_bad = evaluate(allocate(good, WEEKLY_BUDGET)), evaluate(allocate(bad, WEEKLY_BUDGET))
    print(f"  if the job ran anyway (exit 0, a table of the right size): kept per 1,000 € {r_bad['kept_per_1000_eur']} "
          f"against {r_good['kept_per_1000_eur']}; value {r_bad['value_eur']} € against {r_good['value_eur']} € "
          f"(coupons {r_bad['coupons']} against {r_good['coupons']})")
    try:
        week5.drop(columns=["late_deliveries_90d"])[FEATURES]
    except KeyError as error:
        print(f"  a renamed or missing column: the job stops by itself, KeyError {str(error)[:60]}")


def drill_5():
    print("\nDRILL 5 · the gate read per group of customers (new: under 3 months of tenure; established: the rest)")
    print(f"  bar set before the numbers: Qini above {GATE_BAR} for the group, else the group stays on the even spread")
    print(f"  {'seed':>5}{'all':>9}{'new':>9}{'established':>13}   week-4 customers (coupon receivers) new / established")
    for seed in (42, 7, 123):
        rng = np.random.default_rng(seed)
        customers = make_customers(N_CUSTOMERS, rng)
        weeks, last = [], set()
        for week in range(1, EXPERIMENT_WEEKS + 1):
            data, last = experiment_week(customers, week, rng, last)
            weeks.append(data)
        exp = pd.concat(weeks, ignore_index=True)
        train, test = exp[exp.week < EXPERIMENT_WEEKS], exp[exp.week == EXPERIMENT_WEEKS]
        model = TwoModelUplift().fit(train[FEATURES], train.treated, train.stayed)
        test = test.assign(score=model.predict(test[FEATURES]))

        def qini(frame):
            return qini_coefficient(frame.score.to_numpy(), frame.treated.to_numpy(), frame.stayed.to_numpy())

        new = test[test.tenure_months < NEW_UNDER_MONTHS]
        old = test[test.tenure_months >= NEW_UNDER_MONTHS]
        print(f"  {seed:>5}{qini(test):>9.2f}{qini(new):>9.2f}{qini(old):>13.2f}   "
              f"{len(new)} ({int(new.treated.sum())}) / {len(old)} ({int(old.treated.sum())})")


def drill_6(tmp, base, table, experiment):
    print("\nDRILL 6 · the experiment logs are lost (the one file we cannot rebuild)")
    folder = Path(tmp) / "drill6"
    shutil.copytree(base, folder)
    log = folder / "experiment.csv"
    clock = Clock()
    backup = Path(tmp) / "backup" / "experiment.csv"
    backup.parent.mkdir()
    rows, digest, size = len(pd.read_csv(log)), sha(log), log.stat().st_size
    shutil.copy2(log, backup)
    clock.say(f"backup: {rows} rows, {size / 1e6:.1f} MB, sha256 {digest}")
    log.unlink()
    clock.say("experiment.csv deleted (what an overwritten bucket looks like)")
    shutil.copy2(backup, log)
    ok = len(pd.read_csv(log)) == rows and sha(log) == digest
    clock.say(f"restored: {len(pd.read_csv(log))} rows, sha256 {sha(log)}, identical to the original: {ok}")
    print(f"  chronometer: restore in {clock.seconds():.2f} s on a laptop disk (Cloud Storage object versions: not drilled, nothing is deployed)")


def main():
    wanted = set(sys.argv[1:]) or {"1", "2", "3", "4", "5", "6"}
    with tempfile.TemporaryDirectory() as tmp:
        base, table, experiment, seconds = baseline(tmp)
        print(f"Baseline: `python run.py` takes {seconds:.1f} s here; the table has {len(table)} rows, "
              f"{int((table.action == 'coupon').sum())} coupons, {int((table.action == 'held_out').sum())} held_out; "
              f"check on it: {check_table(table, THIS_WEEK) or 'passes'}")
        for number, drill in (("1", drill_1), ("2", drill_2), ("3", drill_3), ("4", drill_4), ("6", drill_6)):
            if number in wanted:
                drill(tmp, base, table, experiment)
        if "5" in wanted:
            drill_5()
        os.chmod(tmp, stat.S_IRWXU)


if __name__ == "__main__":
    main()
