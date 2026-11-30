/* Phone panel (sessions 3 and 4): one customer's phone. It follows a customer whose order is on the
   way and slides in the push notifications YOUR notify service holds for them
   (GET /notifications?customer_id=...&since=...). In preview, the simulation sends them.
   Before session 3 the phone is locked: no notifications yet. */
"use strict";
(function () {
  const S = {since: 0, cid: null, doneAt: null};
  const STEPS = [["preparing", "packing"], ["waiting", "ready"], ["on_the_way", "on the way"], ["delivered", "delivered"]];

  function build(live, sec) {
    S.sec = sec;
    const phone = el("div", "phone");
    phone.appendChild(el("div", "notch"));
    const screen = el("div", "screen");
    const bar = el("div", "statusbar");
    S.time = el("span", "", "--:--");
    bar.appendChild(S.time);
    bar.appendChild(el("span", "", "5G \u2022\u2022\u2022"));
    screen.appendChild(bar);
    S.banners = el("div", "banners");
    screen.appendChild(S.banners);
    S.lock = el("div", "lock");
    S.lockClock = el("b", "", "--:--");
    S.lock.appendChild(S.lockClock);
    S.lockDay = el("span", "", "");
    S.lock.appendChild(S.lockDay);
    S.lockCard = el("div", "lock-card");
    S.lock.appendChild(S.lockCard);
    screen.appendChild(S.lock);
    S.app = el("div", "app");
    screen.appendChild(S.app);
    phone.appendChild(screen);
    live.appendChild(phone);
    const next = el("button", "phone-next", "follow another customer");
    next.addEventListener("click", () => follow(null, true));
    live.appendChild(next);
  }

  function follow(snap, force) {
    snap = snap || Room.sim;
    if (!snap) return;
    const mine = S.cid && snap.orders.find(o => o.customer_id === S.cid);
    if (!force && mine && !(mine.state === "delivered" && Date.now() - (S.doneAt || Date.now()) > 9000)) {
      if (mine.state === "delivered" && !S.doneAt) S.doneAt = Date.now();
      return;
    }
    const riding = snap.orders.filter(o => o.state === "on_the_way" && o.customer_id !== S.cid && o.eta_min > 4);
    const pick = riding.sort((a, b) => b.eta_min - a.eta_min)[0] || snap.orders.find(o => o.customer_id !== S.cid);
    if (!pick) return;
    S.cid = pick.customer_id;
    Room.followed = S.cid;
    S.doneAt = null;
    S.since = 0;
    S.banners.textContent = "";
    Room.emit("followed", S.cid);
  }

  function renderApp(snap) {
    const on = ["live", "preview"].includes(Room.mode("phone"));
    S.lock.style.display = on ? "none" : "";
    S.app.style.display = on ? "" : "none";
    S.banners.style.display = on ? "" : "none";
    S.time.textContent = snap.clock;
    S.lockClock.textContent = snap.clock;
    S.lockDay.textContent = snap.day;
    if (!on) {
      const state = S.sec.dataset.state;
      S.lockCard.textContent = "";
      S.lockCard.appendChild(el("b", "", "Popote notifications"));
      S.lockCard.appendChild(el("span", "", state === "down" ? "notify is not answering"
        : state === "starting" ? "waiting for notify\u2026" : "not built yet"));
      S.lockCard.appendChild(el("span", "chip chip-session", sessionLabel(3)));
      return;
    }
    const o = snap.orders.find(x => x.customer_id === S.cid);
    const c = Room.customer(S.cid) || {name: "", district: ""};
    S.app.textContent = "";
    const top = el("div", "app-top");
    top.appendChild(el("span", "app-brand", "popote"));
    top.appendChild(el("span", "avatar", initials(c.name)));
    S.app.appendChild(top);
    S.app.appendChild(el("h4", "", `Hi ${c.name.split(" ")[0]}`));
    S.app.appendChild(el("small", "app-sub", `${c.district} \u00b7 ${S.cid}`));
    if (!o) { S.app.appendChild(el("div", "app-empty", "No order on its way.")); return; }
    const card = el("div", "order-card");
    const eta = el("div", "eta-big");
    eta.appendChild(el("b", "", o.state === "delivered" ? "\u2713" : Math.ceil(o.eta_min)));
    eta.appendChild(el("span", "", o.state === "delivered" ? "delivered" : "min"));
    card.appendChild(eta);
    card.appendChild(el("small", "", `order ${o.id} \u00b7 placed ${o.placed}`));
    const steps = el("div", "steps");
    const at = STEPS.findIndex(s => s[0] === o.state);
    STEPS.forEach(([, label], i) => steps.appendChild(el("span", i <= at ? "on" : "", label)));
    card.appendChild(steps);
    S.app.appendChild(card);
  }

  async function poll() {
    const m = Room.mode("phone");
    if (S.cid && (m === "live" || m === "preview")) {
      const base = m === "live" ? "/api/svc/notify/notifications" : "/api/sim/notifications";
      try {
        const r = await getJSON(`${base}?customer_id=${encodeURIComponent(S.cid)}&since=${S.since}`);
        const list = r.notifications || [];
        const first = S.since === 0;
        for (const n of list.slice(first ? -3 : -6)) banner(n, !first);
        if (list.length) S.since = Math.max(S.since, ...list.map(n => n.id));
      } catch (e) { /* the System panel shows it */ }
    }
    setTimeout(poll, 1000);
  }

  function banner(n, animate) {
    const b = el("div", "banner" + (animate ? " slide" : ""));
    const h = el("div", "b-head");
    h.appendChild(el("i", "b-icon"));
    h.appendChild(el("span", "", "POPOTE"));
    h.appendChild(el("small", "", n.at || "now"));
    b.appendChild(h);
    b.appendChild(el("b", "", n.title));
    b.appendChild(el("p", "", n.body));
    S.banners.prepend(b);
    while (S.banners.children.length > 3) S.banners.lastChild.remove();
  }

  Room.panel("phone", {
    init(live, sec) {
      build(live, sec);
      Room.on("sim", snap => { follow(snap); renderApp(snap); });
      poll();
    },
    mode() { S.since = 0; if (S.banners) S.banners.textContent = ""; },
  });
})();
