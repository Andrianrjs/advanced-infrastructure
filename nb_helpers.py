"""Helpers for s1_lab.ipynb (lab 1). You do not need to read this file, but you may.

The notebook runs on your laptop (a Python venv), outside Docker. It reaches the boxes through their
doors on your laptop: http://127.0.0.1:8001 (churn), :8010 (legacy), :8000 (hub). Redis has no door:
to read it, the helpers run `docker compose exec redis redis-cli ...` in the lab folder, like you
would in a terminal. Every function prints what it did in plain words.
Other ports: set HUB_PORT, CHURN_PORT, LEGACY_PORT before `jupyter lab` (s0_setup.ipynb uses the same).
"""
import json
import os
import random
import re
import shlex
import socket
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import requests
from IPython.display import HTML, Markdown, display

LAB = Path(__file__).resolve().parent          # the lab1 folder (this file lives in it)
COMPOSE_FILE = LAB / "docker-compose.yml"
PORT = {"hub": os.environ.get("HUB_PORT", "8000"), "churn": os.environ.get("CHURN_PORT", "8001"),
        "legacy": os.environ.get("LEGACY_PORT", "8010")}
# CHURN_URL, LEGACY_URL, HUB_URL: only to point the page at other addresses (rarely needed).
CHURN = os.environ.get("CHURN_URL") or f"http://127.0.0.1:{PORT['churn']}"
LEGACY = os.environ.get("LEGACY_URL") or f"http://127.0.0.1:{PORT['legacy']}"
HUB = os.environ.get("HUB_URL") or f"http://127.0.0.1:{PORT['hub']}"
CONTROL_ROOM = f"http://localhost:{PORT['hub']}"
for _k in ("NO_PROXY", "no_proxy"):   # a company proxy must not catch the calls to your own laptop
    os.environ[_k] = ",".join(x for x in (os.environ.get(_k), "127.0.0.1", "localhost") if x)
NAVY, BLUE, CORAL, GREY = "#1E2A5A", "#65B9EA", "#E8845C", "#8A94A6"

RUNS = []      # one row per measurement (the dashboard reads it)
TIMES = {}     # every single lookup time, per measurement
BUILDS = []    # one row per filling of the store
ONE_CALL = {}  # one call to the legacy system


# ---------- small tools ----------
def _run(cmd, timeout=600):
    """Run a program (a list of words, no shell): (exit code, what it printed, what it complained)."""
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0   # Windows: no black window
    try:
        out = subprocess.run(cmd, cwd=LAB, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=timeout, creationflags=flags)
    except FileNotFoundError:
        return 127, "", (f"'{cmd[0]}' not found. Is Docker Desktop started? If it is: close this page, "
                         "open a new terminal, and start jupyter lab again from it.")
    except subprocess.TimeoutExpired:
        return 124, "", f"still running after {timeout} s: stopped waiting"
    return out.returncode, out.stdout.strip(), out.stderr.strip()


def compose(args, show=True):
    """`docker compose ...` for this lab, from wherever Jupyter started: the same as typing it in a
    terminal in the lab1 folder. Print what it says, or return it (show=False)."""
    words = shlex.split(args) if isinstance(args, str) else list(args)
    cmd = ["docker", "compose", "-f", str(COMPOSE_FILE)]
    code, out, err = _run(cmd + words)
    text = "\n".join(t for t in (out, err) if t)
    if not show:
        return text
    print("> docker compose", " ".join(words))
    if text:
        print(text)


def redis(*args):
    """Run one redis-cli command INSIDE the redis box (it has no door on your laptop). Return its answer."""
    code, out, err = _run(["docker", "compose", "-f", str(COMPOSE_FILE), "exec", "-T", "redis", "redis-cli"]
                          + [str(a) for a in args], timeout=60)
    return out if code == 0 else (err or out or f"error {code}")


def sh(command, show=True):
    """Run a command like in a terminal. `compose ...` means `docker compose ...` for this lab."""
    if command.startswith("compose "):
        return compose(command[len("compose "):], show=show)
    code, out, err = _run(shlex.split(command))
    text = "\n".join(t for t in (out, err) if t)
    if not show:
        return text
    if text:
        print(text)


def knock(port, name):
    """Is there a door on your laptop at 127.0.0.1:port? Try to open it, like a client would."""
    try:
        socket.create_connection(("127.0.0.1", int(port)), timeout=1).close()
        print(f"127.0.0.1:{port} ({name}): a door, something answers")
    except OSError:
        print(f"127.0.0.1:{port} ({name}): no door, nothing answers from your laptop")


def answers(url, seconds=30):
    """True as soon as `url` answers, False after `seconds`."""
    end = time.time() + seconds
    while time.time() < end:
        try:
            if requests.get(url, timeout=2).ok:
                return True
        except requests.RequestException:
            pass
        time.sleep(0.5)
    return False


def redis_state():
    """How churn sees the profile store: (ok, detail)."""
    try:
        deps = requests.get(CHURN + "/metrics", timeout=5).json()["deps"]
        r = [d for d in deps if d["name"] == "redis"][0]
        return r["ok"], r["detail"]
    except Exception as e:  # churn itself is down
        return False, f"churn does not answer ({e.__class__.__name__})"


def profiles_in_store():
    text = redis("DBSIZE")
    return int(text) if text.isdigit() else 0


def redis_memory():
    m = re.search(r"used_memory_human:(\S+)", redis("INFO", "memory"))
    return m.group(1) if m else "?"


# ---------- 2. start and check ----------
def check_boxes():
    """Ask every box if it is alive and print a green / red table."""
    rows = []
    for name, url, what in [("hub", HUB + "/health", "the Control Room and the simulated city"),
                            ("churn", CHURN + "/health", "the churn model and its API"),
                            ("legacy", LEGACY + "/health", "the old order system, slow on purpose")]:
        rows.append((name, answers(url, 20), what, f"http://localhost:{PORT[name]}"))
    for _ in range(20):
        ok, detail = redis_state()
        if ok:
            break
        time.sleep(0.5)
    rows.append(("redis", ok, f"the profile store ({detail})", "none: private (this page uses docker compose exec)"))
    code, _, err = _run(["docker", "compose", "-f", str(COMPOSE_FILE), "ps", "-q"], timeout=60)
    rows.append(("docker", code == 0, "this page can drive Docker (restart, stop, exec)",
                 "docker compose, from the lab1 folder" if code == 0 else err[:200]))
    rows.append(("notebook", True, f"this page: Python {sys.version.split()[0]}, on your laptop, outside Docker", ""))
    cells = "".join(
        f"<tr><td><b>{n}</b></td><td style='background:{'#2E9E5B' if up else '#D64545'};color:white;"
        f"text-align:center'><b>{'UP' if up else 'DOWN'}</b></td><td>{w}</td><td>{link}</td></tr>"
        for n, up, w, link in rows)
    display(HTML("<table><tr><th>box</th><th>state</th><th>what it is</th><th>on your laptop</th></tr>"
                 f"{cells}</table>"))
    down = [n for n, up, _, _ in rows if not up]
    if down:
        print("RED:", ", ".join(down), "-> wait 10 seconds and run this cell again. Still red? In a terminal,"
              " in the lab1 folder: docker compose ps, then docker compose up -d")
        if "docker" in down:
            print("docker red: start Docker Desktop, wait until it says Engine running, then run this cell again.")
    else:
        print(f"All green. Open the Control Room next to this page: {CONTROL_ROOM}")


def start_clean():
    """Empty the profile store, switch off the fake traffic, restart the legacy system
    (it forgets the orders added by an earlier run of this page)."""
    redis("FLUSHALL")
    traffic(on=False, show=False)
    compose("restart legacy", show=False)
    answers(LEGACY + "/health", 60)
    RUNS.clear(), TIMES.clear(), BUILDS.clear()
    print(f"clean: {profiles_in_store()} profiles in the store, the legacy system restarted, fake traffic off")


# ---------- 3. tour of the files ----------
def show_lines(path, start, end):
    """Print lines start to end of a file of the lab, with their numbers."""
    lines = (LAB / path).read_text(encoding="utf-8").splitlines()
    print(f"{path}, lines {start} to {end}:\n")
    for n in range(start, min(end, len(lines)) + 1):
        print(f"{n:4}  {lines[n - 1]}")


def show_ports():
    """For each running box: its port inside the private network, and the door on your laptop (if any)."""
    rows = []
    text = compose("ps --format json", show=False)
    if text.lstrip().startswith("["):   # older Docker: one list instead of one line per box
        boxes = json.loads(text[text.index("["):])
    else:
        boxes = [json.loads(line) for line in text.splitlines() if line.startswith("{")]
    for box in boxes:
        pubs = [p for p in box.get("Publishers") or [] if p.get("TargetPort")]
        inside = sorted({p["TargetPort"] for p in pubs})
        doors = [f"{p['URL']}:{p['PublishedPort']}" for p in pubs if p.get("PublishedPort")]
        rows.append({"box": box["Service"], "inside the network": ", ".join(f"{box['Service']}:{t}" for t in inside),
                     "door on your laptop": ", ".join(sorted(set(doors))) or "none (private only)"})
    display(pd.DataFrame(rows).sort_values("box").set_index("box"))


# ---------- 4. play ----------
def lookup(customer_id, keep=False):
    """Ask churn for one customer's churn risk; print it on one line (keep=True: also return the answer)."""
    r = requests.get(f"{CHURN}/customers/{customer_id}/risk", timeout=30)
    if not r.ok:
        print(f"{customer_id}: HTTP {r.status_code}, churn says: {r.json().get('detail')}")
        return None
    a = r.json()
    t = a["timings_ms"]
    print(f"{customer_id} {a['name']:14} risk {a['churn_risk']:.2f}  {a['segment']:8} -> {a['action']:18}"
          f" profile from {a['profile_source'].upper():6} {t['total']:7.1f} ms"
          f"  (profile {t['profile']} ms, model {t['model']} ms)")
    return a if keep else None


def new_order(customer_id):
    """The customer orders now: the legacy system records it at once."""
    order = requests.post(f"{LEGACY}/admin/new_order/{customer_id}", timeout=10).json()
    print(f"{customer_id} orders: {order['recorded']}")
    orders = requests.get(f"{LEGACY}/customers/{customer_id}/orders", timeout=10).json()
    print("the legacy system now says the last order was:", max(o["placed_at"] for o in orders))


def forget(customer_id):
    """Delete one profile from the store."""
    print("profiles deleted:", redis("DEL", f"profile:{customer_id}"))


def one_call(n=40):
    """Time n single calls to the legacy system (one call, not four)."""
    times, busy = [], 0
    for _ in range(n):
        start = time.perf_counter()
        r = requests.get(f"{LEGACY}/customers/C-0042/orders", timeout=10)
        if r.status_code == 503:
            busy += 1
            continue
        times.append((time.perf_counter() - start) * 1000)
    ONE_CALL.update(median_ms=round(statistics.median(times), 1), calls=n, busy_503=busy)
    print(f"one call to the legacy system: median {ONE_CALL['median_ms']} ms over {len(times)} calls "
          f"({busy} answered '503 busy')")


def traffic(show=True, **knobs):
    """Read (and optionally set: on=, rate_per_min=, surge=) the Control Room's fake traffic."""
    try:
        t = requests.post(HUB + "/traffic", json=knobs, timeout=5) if knobs else requests.get(HUB + "/traffic", timeout=5)
        t = t.json()
    except requests.RequestException as e:
        print("the hub does not answer:", e)
        return None
    if show:
        print(f"fake traffic: {'ON' if t['on'] else 'off'}, {t['rate_per_min']} a minute, surge x{t['surge']:g}"
              f"  |  made {t['made']}, sent {t['sent']}, failed {t['failed']}  |  sent to: {t['target']}")
        if t.get("why_failed"):
            print("why they failed:", t["why_failed"])


# ---------- measure ----------
def percentile(values, pct):
    ordered = sorted(values)
    return ordered[max(0, -(-len(ordered) * pct // 100) - 1)]


def measure(label, profiles_loaded=None, n=100, workers=4, seed=7):
    """About 100 lookups, 4 at a time, always the same customers (90 different, 10 asked twice).
    Prints and keeps: median, p95, max, share from the cache."""
    ids = sorted(c["customer_id"] for c in requests.get(f"{LEGACY}/customers", timeout=30).json())
    rng = random.Random(seed)
    first = rng.sample(ids, n - n // 10)
    todo = first + rng.sample(first[: len(first) // 2], n // 10)

    def one(cid):
        start = time.perf_counter()
        r = requests.get(f"{CHURN}/customers/{cid}/risk", timeout=60)
        return (time.perf_counter() - start) * 1000, r.json() if r.ok else None

    loaded = profiles_in_store() if profiles_loaded is None else profiles_loaded   # before the test
    start = time.perf_counter()
    with ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(one, todo))
    ok = [(ms, a) for ms, a in results if a]
    times = [ms for ms, _ in ok]
    row = {"run": label,
           "profiles_loaded": loaded,
           "lookups": len(results), "errors": len(results) - len(ok),
           "median_ms": round(statistics.median(times), 1), "p95_ms": round(percentile(times, 95), 1),
           "max_ms": round(max(times), 1),
           "from_cache_pct": round(100 * sum(a["profile_source"] == "cache" for _, a in ok) / len(ok)),
           "model_ms": round(statistics.median(a["timings_ms"]["model"] for _, a in ok), 2),
           "seconds": round(time.perf_counter() - start, 1)}
    RUNS[:] = [r for r in RUNS if r["run"] != label] + [row]
    TIMES[label] = times
    print(f"{label}: median {row['median_ms']} ms, p95 {row['p95_ms']} ms, max {row['max_ms']} ms, "
          f"{row['from_cache_pct']}% from the cache, {row['errors']} errors, {row['seconds']} s in total")


def build(limit=None, workers=32):
    """Run build_profiles.py in the churn box (fill the store). Print what it did and the 503 count."""
    args = (f" --limit {limit}" if limit is not None else "") + f" --workers {workers}"
    lines = compose(f"exec -T churn python build_profiles.py{args}", show=False).splitlines()
    retries = sum("legacy 503" in line for line in lines)
    failed = sum("not stored" in line for line in lines)
    done = [line for line in lines if "profiles written" in line]
    m = re.search(r"(\d+) of (\d+) profiles written to Redis in ([\d.]+) s", done[0] if done else "")
    row = {"asked": limit or 2000, "workers": workers, "stored": int(m.group(1)) if m else 0,
           "seconds": float(m.group(3)) if m else None, "legacy_503": retries, "failed_attempts": failed,
           "redis_memory": redis_memory()}
    BUILDS.append(row)
    print(done[0] if done else "\n".join(lines[-5:]))
    print(f"the legacy system said '503 busy' {retries} times (each one retried), failed attempts: {failed}, "
          f"Redis memory now: {row['redis_memory']}")


# ---------- 5. experiments ----------
def wait_for_store(seconds=30):
    """Wait until Redis answers again, and until churn has seen it (churn checks every 2 seconds)."""
    end = time.time() + seconds
    while time.time() < end:
        if redis("PING") == "PONG":
            time.sleep(2.5)   # let churn's own check see the new Redis
            ok, detail = redis_state()
            if ok:
                print("the store is back, churn sees:", detail)
                return
        time.sleep(1)
    print("the store is still down: run  lab.compose('start redis')  in a cell, or  docker compose up -d"
          "  in a terminal, in the lab1 folder")


def timed_lookup(customer_id):
    """A lookup, timed from here (so a slow failure is counted too)."""
    start = time.perf_counter()
    lookup(customer_id)
    print(f"   seen from the notebook: {(time.perf_counter() - start) * 1000:.0f} ms")


# ---------- 6. dashboard ----------
def dashboard():
    """Four charts and a summary table, built from what you measured on this page."""
    if not RUNS:
        print("Nothing measured yet: run the Measure cells first.")
        return
    df = pd.DataFrame(RUNS)
    fig, ax = plt.subplots(2, 2, figsize=(13, 8.5))
    fig.suptitle("Lab 1: what the profile store changes (your numbers)", fontsize=14, fontweight="bold", color=NAVY)

    # 1. before and after
    a = ax[0, 0]
    pair = df[df["run"].isin(["empty store", "full store"])].set_index("run")
    if len(pair):
        x = range(len(pair))
        a.bar([i - 0.2 for i in x], pair["median_ms"], 0.4, color=BLUE, label="median")
        a.bar([i + 0.2 for i in x], pair["p95_ms"], 0.4, color=NAVY, label="p95")
        for i, (m, p) in enumerate(zip(pair["median_ms"], pair["p95_ms"])):
            a.annotate(f"{m:g}", (i - 0.2, m), ha="center", va="bottom", fontsize=9)
            a.annotate(f"{p:g}", (i + 0.2, p), ha="center", va="bottom", fontsize=9)
        a.set_xticks(list(x), pair.index)
        a.set_yscale("log")
        a.set_ylim(top=pair["p95_ms"].max() * 3)
        a.legend()
    a.set_title("1. Before and after the profile store")
    a.set_ylabel("milliseconds (log scale)")

    # 2. every lookup
    a = ax[0, 1]
    bins = [10 ** (i / 10) for i in range(-3, 36)]
    colors = {"empty store": GREY, "full store": BLUE}
    for label, times in TIMES.items():
        a.hist(times, bins=bins, alpha=0.6, label=label, color=colors.get(label, CORAL))
    a.set_xscale("log")
    a.set_title("2. Every lookup, one by one")
    a.set_xlabel("milliseconds (log scale)")
    a.set_ylabel("number of lookups")
    a.legend(fontsize=8)

    # 3. where the time goes
    a = ax[1, 0]
    parts = []
    if "full store" in pair.index:
        parts.append(("a lookup, store full", pair.loc["full store", "median_ms"]))
    parts.append(("the churn model alone", df["model_ms"].median()))
    if ONE_CALL:
        parts.append(("1 call to legacy", ONE_CALL["median_ms"]))
    if "empty store" in pair.index:
        parts.append(("a lookup, store empty\n(4 calls to legacy)", pair.loc["empty store", "median_ms"]))
    a.barh([p[0] for p in parts], [p[1] for p in parts], color=[BLUE, CORAL, GREY, NAVY][: len(parts)])
    for i, (_, v) in enumerate(parts):
        a.annotate(f" {v:g} ms", (v, i), va="center", fontsize=9)
    a.set_xscale("log")
    a.set_xlim(0.3, max(p[1] for p in parts) * 8)
    a.set_title("3. Where the time goes (medians)")
    a.set_xlabel("milliseconds (log scale)")

    # 4. how full must the store be
    a = ax[1, 1]
    pts = df.sort_values("profiles_loaded")
    a.plot(pts["profiles_loaded"], pts["p95_ms"], "o-", color=NAVY, label="p95")
    a.plot(pts["profiles_loaded"], pts["median_ms"], "o--", color=BLUE, label="median")
    a.set_yscale("log")
    a.set_xlim(-50, 2050)
    a.set_title("4. How full must the store be?")
    a.set_xlabel("profiles in the store before the test (of 2,000)")
    a.set_ylabel("milliseconds (log scale)")
    a.legend()
    for a in ax.flat:
        a.grid(alpha=0.25)
    plt.tight_layout()
    plt.show()

    table = df[["run", "profiles_loaded", "median_ms", "p95_ms", "max_ms", "from_cache_pct", "errors"]]
    display(Markdown("**Your numbers** (they feed your group's DECISIONS.md; also saved in my_numbers.csv)\n\n"
                     + to_markdown(table)))
    if BUILDS:
        display(Markdown("**Filling the store**\n\n" + to_markdown(pd.DataFrame(BUILDS))))
    df.to_csv(LAB / "my_numbers.csv", index=False)


def to_markdown(df):
    head = "| " + " | ".join(df.columns) + " |\n|" + " --- |" * len(df.columns) + "\n"
    return head + "\n".join("| " + " | ".join(str(v) for v in row) + " |" for row in df.values)


# ---------- 10. keep it ----------
def _notebook_file():
    name = os.environ.get("LAB_NOTEBOOK") or os.environ.get("JPY_SESSION_NAME") or "s1_lab.ipynb"
    path = Path(name)
    if not path.is_absolute():
        path = LAB / path.name
    return path if path.exists() else LAB / "s1_lab.ipynb"


def _saved_long_ago(path, why="to count your latest answers"):
    age = time.time() - path.stat().st_mtime
    if age > 120:
        print(f"Note: {path.name} was last saved {age / 60:.0f} minutes ago. Press Ctrl+S (Mac: Cmd+S), "
              f"then run this cell again {why}.")


def answered():
    """Count the answer cells you filled, in the saved file. Just for you: nothing is sent, nothing blocks."""
    path = _notebook_file()
    _saved_long_ago(path)
    nb = json.loads(path.read_text(encoding="utf-8"))
    empty, total = [], 0
    for cell in nb["cells"]:
        text = "".join(cell["source"]).strip()
        meta = cell.get("metadata", {})
        if cell["cell_type"] != "markdown" or not text.startswith("**Your answer:**") or meta.get("optional"):
            continue   # the "if you have time" answers are optional: never counted
        total += 1
        if text[len("**Your answer:**"):].strip() in ("", "...", "\u2026"):
            empty.append(meta.get("answer", f"answer {total}"))
    print(f"You answered {total - len(empty)} of {total}.")
    if empty:
        print("Still empty:", ", ".join(empty), "(fill them whenever you like: they are for you and your group)")


def export_copy():
    """Optional: write an HTML copy of the saved notebook next to it (opens in any browser, no Docker)."""
    path = _notebook_file()
    _saved_long_ago(path, "so the copy has your latest answers")
    code, out, err = _run([sys.executable, "-m", "nbconvert", "--to", "html", str(path)], timeout=180)
    html = path.with_suffix(".html")
    if code == 0 and html.exists():
        print(f"saved: {html.name}, next to this page ({html.parent})")
    else:
        print("the HTML copy failed (your notebook itself is fine):", (err or out)[-300:])
