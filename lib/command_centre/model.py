"""The state model: one object behind a lock, alert rules and the persisted timeline."""
import json
import os
import threading
import time
from collections import deque

from . import VERSION, config, sanitize
from .sources import iso, jobs as jobs_src, machines
from .sources.evidence import match_prs

BLOCKS = ("agents", "jobs", "worktrees", "prs", "tickets", "reviews", "needs_you")
FAMILIES = ("opus", "sonnet", "haiku", "other")
TIMELINE_SHOW_S = 2 * 3600
TIMELINE_KEEP_S = 24 * 3600
VOLATILE = {"runtime_s", "age_s", "last_commit_age_s", "last_activity_at", "stale_since"}
STALE_MAX = 3  # consecutive failed polls a block may be kept (marked stale) before it shows as unavailable


def _strip(x):
    """Copy of x without keys that start with an underscore (internal fields)."""
    if isinstance(x, dict):
        return {k: _strip(v) for k, v in x.items() if not (isinstance(k, str) and k.startswith("_"))}
    if isinstance(x, list):
        return [_strip(v) for v in x]
    return x


def _stable(x):
    if isinstance(x, dict):
        return {k: _stable(v) for k, v in x.items() if k not in VOLATILE and not k.startswith("_")}
    if isinstance(x, list):
        return [_stable(v) for v in x]
    return x


def empty_block(status="unavailable", **extra):
    b = {"status": status, "items": []}
    b.update(extra)
    return b


def _agents_extra():
    return {"model_share_today": {f: 0.0 for f in FAMILIES}, "top_cost": []}


class State(object):
    def __init__(self, projects, host="worker", private=False, state_dir=None, persist=True, workers=None):
        self.projects = projects
        self.host = host
        self.private = private
        self.lock = threading.RLock()
        self.local = deque(maxlen=machines.KEEP)
        self.names = list(workers or [host])
        self.wk = {n: deque(maxlen=machines.KEEP) for n in self.names}
        self.bat = {n: None for n in self.names}
        self.health = {n: None for n in self.names}  # slower facts, about once a minute (machines.poll_health)
        self.jobs_text = ""
        self.jobs_at = None
        self.blocks = {p.id: {} for p in projects}
        self.waves = {p.id: {"status": "unavailable", "waves": [], "updated": None} for p in projects}
        self.changed = {p.id: time.time() for p in projects}
        self.alert_since = {}
        self.alert_text = {}
        self.timeline = []
        self.persist = persist
        self.path = os.path.join(state_dir or config.state_dir(), "timeline.jsonl")
        self._last_trim = 0.0
        self._failures = 0
        self.good = {}      # (project, block) -> last block with status ok
        self.fails = {}     # (project, block) -> consecutive failed polls
        self.stale_at = {}  # (project, block) -> epoch of the first failed poll
        self._load_timeline()

    @property
    def worker(self):
        return self.wk[self.names[0]]

    @property
    def battery(self):
        return self.bat[self.names[0]]

    def label(self, name):
        """The name shown to people: in private mode worker, worker2, worker3 by position."""
        if not self.private:
            return name
        i = self.names.index(name)
        return "worker" if i == 0 else "worker%d" % (i + 1)

    # ---- timeline -------------------------------------------------------------------------------------------
    def _load_timeline(self):
        if not self.persist:
            return
        now = time.time()
        try:
            with open(self.path) as f:
                for ln in f:
                    try:
                        e = json.loads(ln)
                    except ValueError:
                        continue
                    if isinstance(e, dict) and isinstance(e.get("epoch"), (int, float)) and now - e["epoch"] <= TIMELINE_KEEP_S:
                        self.timeline.append(e)
        except OSError:
            pass
        self._trim(now)

    def _trim(self, now):
        self._last_trim = now
        self.timeline = [e for e in self.timeline if now - e["epoch"] <= TIMELINE_KEEP_S]
        if not self.persist:
            return
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w") as f:
                for e in self.timeline:
                    f.write(json.dumps(e) + "\n")
            os.replace(tmp, self.path)
        except OSError:
            self.persist = False

    def event(self, project, text, now=None):
        now = now or time.time()
        e = {"epoch": now, "t": iso(now), "project": project, "text": sanitize.mask(text, 300)}
        self.timeline.append(e)
        if self.persist:
            try:
                os.makedirs(os.path.dirname(self.path), exist_ok=True)
                with open(self.path, "a") as f:
                    f.write(json.dumps(e) + "\n")
            except OSError:
                self.persist = False
        if now - self._last_trim > 3600:
            self._trim(now)

    # ---- inputs from the pollers ------------------------------------------------------------------------------
    def set_machines(self, t_ms, local_d, worker_d, battery):
        self.set_workers(t_ms, local_d, [(self.names[0], worker_d, battery)])

    def set_workers(self, t_ms, local_d, results):
        """One probe round: results = [(worker name, facts or None, battery or None)]."""
        with self.lock:
            if self.private and local_d:
                local_d["host"] = "mac"
            self.local.append({"t": t_ms, "d": local_d})
            for name, d, battery in results:
                if name not in self.wk:
                    self.names.append(name)
                    self.wk[name] = deque(maxlen=machines.KEEP)
                if self.private and d:
                    d["host"] = self.label(name)
                self.wk[name].append({"t": t_ms, "d": d})
                self.bat[name] = battery if d else None
            self._refresh_alerts(t_ms / 1000.0)

    def set_health(self, results, t_ms):
        """results = {worker name: health dict or None}; a worker that could not be asked keeps no health."""
        with self.lock:
            for name, h in results.items():
                if name in self.wk and h:  # a failed check keeps the last good one (its checked_at shows its age)
                    self.health[name] = dict(h, checked_at=t_ms)

    def set_jobs_text(self, text, t_ms):
        with self.lock:
            prefixes = [p.job_prefix for p in self.projects if not p.error and p.job_prefix]
            rows = []
            for j in jobs_src.parse_ls(text or ""):
                if not jobs_src.NAME_OK.match(j["name"]):
                    continue
                if prefixes and not any(j["name"].startswith(x) for x in prefixes):
                    continue
                state = "done exit=%d" % j["exit"] if j["state"] == "done" else j["state"]
                rows.append("%s  %s" % (sanitize.mask(j["name"], 120), state))
            self.jobs_text, self.jobs_at = "\n".join(rows) + ("\n" if rows else ""), t_ms

    def set_block(self, pid, name, new, now=None):
        now = now or time.time()
        with self.lock:
            if pid not in self.blocks:
                return
            prev = self.blocks[pid].get(name)
            if name == "waves":
                prev_w = self.waves[pid]
                self.waves[pid] = new
                if json.dumps(_stable(prev_w), sort_keys=True) != json.dumps(_stable(new), sort_keys=True):
                    self.changed[pid] = now
                return
            key = (pid, name)
            base = prev if prev is not None and prev.get("status") == "ok" else self.good.get(key)
            self.blocks[pid][name] = new
            if json.dumps(_stable(prev), sort_keys=True) != json.dumps(_stable(new), sort_keys=True):
                self.changed[pid] = now
            if new.get("status") == "ok":
                self.good[key] = new
                self.fails.pop(key, None)
                self.stale_at.pop(key, None)
                if base is not None:
                    for text in self._diff(name, base, new, now):
                        self.event(pid, text, now)
            self._refresh_alerts(now)

    def set_failure(self, pid, name, fallback=None, now=None):
        """A poll failed: keep the last good block (marked `stale_since`) for STALE_MAX failures, then show `fallback`."""
        now = now or time.time()
        with self.lock:
            if pid not in self.blocks:
                return
            key = (pid, name)
            n = self.fails[key] = self.fails.get(key, 0) + 1
            good = self.good.get(key)
            if good is not None and n <= STALE_MAX:
                b = dict(good)
                b["stale_since"] = iso(self.stale_at.setdefault(key, now))
                self.blocks[pid][name] = b
                self._refresh_alerts(now)
                return
            self.stale_at.pop(key, None)
        self.set_block(pid, name, fallback if fallback is not None else empty_block(), now)

    def _diff(self, name, prev, new, now):
        out = []
        if name == "jobs":
            old = {i["name"]: i for i in prev["items"]}
            for i in new["items"]:
                o = old.get(i["name"])
                if i["state"] == "running" and o is None:
                    out.append("Job %s started." % i["name"])
                elif o is not None and o["state"] == "running" and i["state"] != "running":
                    out.append("Job %s finished: %s." % (i["name"], i["summary"]))
                elif o is None and i["state"] != "running" and i.get("_finish") and now - i["_finish"] < 300:
                    out.append("Job %s finished: %s." % (i["name"], i["summary"]))
        elif name == "agents":
            old = {i["id"]: i for i in prev["items"]}
            for i in new["items"]:
                o = old.get(i["id"])
                who = '"%s"' % i["description"]
                if o is None:
                    out.append("Agent %s started." % who)
                elif o["state"] != i["state"]:
                    if i["state"] == "finished":
                        out.append("Agent %s finished." % who)
                    elif i["state"] == "idle":
                        out.append("Agent %s went idle." % who)
                    elif i["state"] == "stopped":
                        out.append("Agent %s stopped when Claude Code restarted." % who)
                    # running <-> waiting flips every few minutes while an agent works; only a real
                    # comeback (from finished or idle) is worth a line on the timeline.
                    elif i["state"] == "running" and o["state"] == "finished":
                        out.append("Agent %s resumed." % who)
                    elif i["state"] == "running" and o["state"] == "idle":
                        out.append("Agent %s is working again." % who)
        elif name == "prs":
            old = {i["number"]: i for i in prev["items"]}
            for i in new["items"]:
                o = old.get(i["number"])
                n = "PR #%d" % i["number"]
                if o is None:
                    if i["state"] == "OPEN":
                        out.append("%s opened%s." % (n, " as a draft" if i["draft"] else ""))
                    continue
                if o["state"] == "OPEN" and i["state"] == "MERGED":
                    out.append("%s merged." % n)
                elif o["state"] == "OPEN" and i["state"] == "CLOSED":
                    out.append("%s closed." % n)
                elif o["draft"] and not i["draft"] and i["state"] == "OPEN":
                    out.append("%s is ready for review." % n)
                if i["state"] == "OPEN" and o["mergeable"] != "CONFLICTING" and i["mergeable"] == "CONFLICTING":
                    out.append("%s has merge conflicts." % n)
        elif name == "tickets":
            old = {i["id"]: i for i in prev["items"]}
            for i in new["items"]:
                o = old.get(i["id"])
                if o and o.get("ac_done") is not None and i.get("ac_done") is not None and i["ac_done"] > o["ac_done"]:
                    out.append("Ticket %s: acceptance criterion checked (%d of %d)." % (i["id"], i["ac_done"], i["ac_total"]))
        return out

    # ---- alerts -----------------------------------------------------------------------------------------------
    def _thresholds(self):
        for p in self.projects:
            if not p.error:
                return p.alerts
        return config.DEFAULT_ALERTS

    def _machine_alerts(self):
        th, out = self._thresholds(), []
        for name in self.names:
            lb = self.label(name)
            recent = list(self.wk[name])[-2:]
            if len(recent) == 2 and all(s["d"] is None for s in recent):
                out.append(("%s-unreachable" % lb, "critical", "%s is unreachable: is it awake and on the same Wi-Fi?" % lb))
                continue
            last = next((s["d"] for s in reversed(self.wk[name]) if s["d"]), None)
            pct = machines.to_view(last)["disk_free_pct"] if last else None
            if pct is not None and pct < 15:
                out.append(("%s-disk" % lb, "critical" if pct < 10 else "warning",
                            "%s disk %d%% free: run rrun prune --on %s" % (lb, pct, lb)))
            h = self.health.get(name) or {}
            if h.get("io_errors"):
                out.append(("%s-disk-errors" % lb, "critical",
                            "%s: the kernel logged %d disk I/O errors since its last restart: check its disk." % (lb, h["io_errors"])))
            if h.get("root_ro"):
                out.append(("%s-read-only" % lb, "critical", "%s: its main disk is read-only (disk error): check its disk." % lb))
            b = self.bat[name]
            if not b:
                continue
            if not b.get("on_charger") and b["percent"] < th["worker_battery_pct"] and b["status"].lower() != "charging":
                out.append(("%s-battery" % lb, "warning", "%s on battery at %d%% and discharging: plug it in." % (lb, b["percent"])))
            # many laptops hold the battery at a charge limit and then report "Not charging": only alert well below it,
            # and only once the health check has told us whether the laptop has such a limit
            cut = h["charge_limit"] - 5 if h.get("charge_limit") else 80
            if h and b.get("on_charger") and b["status"].lower().replace(" ", "_") == "not_charging" and b["percent"] < cut:
                out.append(("%s-not-charging" % lb, "warning", "%s is plugged in but not charging: check the charger" % lb))
        last = next((s["d"] for s in reversed(self.local) if s["d"]), None)
        if last:
            m = machines.to_view(last)
            raised = any(a[0] == "mac-swap" for a in getattr(self, "_last_machine_alerts", []))
            limit = th["mac_swap_pct"] - (3 if raised else 0)
            if m["swap_used_pct"] > limit:
                out.append(("mac-swap", "warning", "Mac swap is %d%% full: close something heavy." % round(m["swap_used_pct"])))
        self._last_machine_alerts = out
        return out

    def _project_alerts(self, p, now):
        out = []
        bl = self.blocks.get(p.id, {})
        al = p.alerts
        a = bl.get("agents")
        if a and a["status"] == "ok":
            for i in a["items"]:
                mins = int((now - (i.get("_last") or now)) / 60)
                if i["state"] == "idle":
                    out.append(("agent-idle:%s" % i["id"], "warning", 'Agent "%s" has been idle for %d min: it may be stuck.' % (i["description"], mins)))
                elif i["state"] == "waiting" and mins >= al["waiting_note_minutes"]:
                    out.append(("agent-waiting:%s" % i["id"], "info", 'Agent "%s" has been waiting for background work for %d min.' % (i["description"], mins)))
        j = bl.get("jobs")
        if j and j["status"] == "ok":
            for i in j["items"]:
                if i["result"] == "failed":
                    why = i["summary"][len("FAILED: "):] if i["summary"].startswith("FAILED: ") else i["summary"]
                    out.append(("job-failed:%s" % i["name"], "critical", "Job %s failed: %s." % (i["name"], why.rstrip("."))))
        g = bl.get("prs")
        if g and g["status"] == "ok":
            for i in g["items"]:
                if i["state"] == "OPEN" and i["mergeable"] == "CONFLICTING":
                    out.append(("pr-conflict:%d" % i["number"], "warning", "PR #%d has merge conflicts." % i["number"]))
        return out

    def _refresh_alerts(self, now):
        current = {}
        for aid, lvl, text in self._machine_alerts():
            current[aid] = (None, lvl, text)
        for p in self.projects:
            if p.error:
                continue
            for aid, lvl, text in self._project_alerts(p, now):
                current[aid] = (p.id, lvl, text)
        for aid, (pid, lvl, text) in current.items():
            if aid not in self.alert_since:
                self.alert_since[aid] = now
                self.event(pid, "Alert: %s" % text, now)
            self.alert_text[aid] = (pid, lvl, text)
        for aid in [a for a in self.alert_since if a not in current]:
            pid, lvl, text = self.alert_text.pop(aid, (None, "info", aid))
            del self.alert_since[aid]
            self.event(pid, "Cleared: %s" % text, now)

    # ---- views ------------------------------------------------------------------------------------------------
    def _worker_view(self, name):
        dq = self.wk[name]
        lb = self.label(name)
        wk = dq[-1]["d"] if dq else None
        wk_any = next((s["d"] for s in reversed(dq) if s["d"]), None)
        if wk:
            v = machines.to_view(wk, self.bat[name], with_battery=True)
        else:
            v = {"status": "unreachable", "host": lb if self.private or not wk_any else wk_any.get("host", name),
                 "battery": None}
            seen = next((s["t"] for s in reversed(dq) if s["d"]), None)
            v["last_seen"] = iso(seen / 1000.0) if seen else None
        h = self.health.get(name)
        v["health"] = dict(h, checked_at=iso(h["checked_at"] / 1000.0)) if h and wk else None
        v["name"] = lb
        return v

    def _machines_view(self):
        lat = self.local[-1]["d"] if self.local else None
        local = machines.to_view(lat) if lat else {"status": "unavailable"}

        def series(dq):
            return [{"t": s["t"], "cpu_pct": s["d"]["cpu_pct"], "ram_used_pct": s["d"]["ram_used_pct"]} for s in dq if s["d"]]
        workers = [self._worker_view(n) for n in self.names]
        per = {self.label(n): series(self.wk[n]) for n in self.names}
        hist = {"local": series(self.local), "worker": per[workers[0]["name"]], "workers": per}
        return {"local": local, "worker": workers[0], "workers": workers, "history": hist, "fleet": machines.fleet(workers)}

    def _alert_list(self, pid, now):
        out = []
        for aid, since in self.alert_since.items():
            apid, lvl, text = self.alert_text[aid]
            if apid == pid:
                out.append({"id": aid, "level": lvl, "text": text, "since": iso(since)})
        return sorted(out, key=lambda a: a["since"])

    def _project_view(self, p, now):
        view = {"id": p.id, "name": sanitize.mask(p.name, 80), "github_repo": p.github_repo, "status": "ok", "error": None}
        bl = self.blocks.get(p.id, {})
        if p.error:
            view["status"], view["error"] = "unavailable", sanitize.mask(p.error, 300)
            blocks = {n: empty_block() for n in BLOCKS}
            blocks["agents"].update(_agents_extra())
            blocks["prs"]["building"] = []
            wv = {"waves": [], "updated": None}
        else:
            blocks = {}
            for n in BLOCKS:
                b = bl.get(n) or empty_block("loading")  # not read yet: the first read of big transcript folders can take minutes
                blocks[n] = _strip(b)
                if n == "agents":
                    for k, v in _agents_extra().items():
                        blocks[n].setdefault(k, v)
                if n == "prs":
                    blocks[n].setdefault("building", [])
            wv = self.waves[p.id]
        prs = blocks["prs"]
        reviews = blocks["reviews"]
        if not p.error:
            match_prs(reviews["items"], prs["items"])
            seen = {i["branch"] for i in prs["items"]}
            wt = blocks["worktrees"]
            if prs["status"] == "ok":
                prs["building"] = [{"branch": w["branch"], "worktree": w["name"]} for w in wt["items"]
                                   if w["branch"] not in seen and w["branch"] != "(detached)"
                                   and (w.get("dirty") or (w.get("last_commit_age_s") is not None
                                                           and w["last_commit_age_s"] < 86400))]
            else:
                prs["building"] = []
        ag, jb = blocks["agents"]["items"], blocks["jobs"]["items"]
        view["now"] = {
            "waves": wv["waves"], "waves_updated": wv["updated"],
            "counts": {"agents_running": len([a for a in ag if a["state"] == "running"]),
                       "agents_waiting": len([a for a in ag if a["state"] == "waiting"]),
                       "jobs_running": len([j for j in jb if j["state"] == "running"]),
                       "prs_ready": len([x for x in prs["items"] if x["column"] == "ready"])},
            "last_update": iso(self.changed.get(p.id, now)),
        }
        view["needs_you"] = blocks["needs_you"]
        view["alerts"] = self._alert_list(p.id, now)
        for n in ("agents", "jobs", "worktrees", "prs", "tickets", "reviews"):
            view[n] = blocks[n]
        return view

    def snapshot(self, now=None):
        now = now or time.time()
        with self.lock:
            self._refresh_alerts(now)
            tl = [{"t": e["t"], "project": e["project"], "text": e["text"]}
                  for e in reversed(self.timeline) if now - e["epoch"] <= TIMELINE_SHOW_S][:300]
            return {"version": VERSION, "generated_at": iso(now), "demo": False, "machines": self._machines_view(),
                    "alerts": self._alert_list(None, now),
                    "projects": [self._project_view(p, now) for p in self.projects], "timeline": tl}

    def api_resources(self):
        with self.lock:
            return {"local": list(self.local), "worker": list(self.worker), "jobs": self.jobs_text,
                    "jobs_at": self.jobs_at}

    def joblog(self, pid, job):
        """Filtered log lines of a job that is currently listed for the project, else None."""
        with self.lock:
            j = self.blocks.get(pid, {}).get("jobs")
            if not j or j.get("status") != "ok":
                return None
            for i in j["items"]:
                if i["name"] == job:
                    return list(i.get("_lines", []))
        return None

    def project_ids(self):
        return [p.id for p in self.projects]
