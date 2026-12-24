"""Made-up state for `--demo`: same shape as docs/command-centre-state.md, always time-relative to now."""
import math
import random
import time
from datetime import datetime

from . import VERSION
from .sources.machines import fleet


def _iso(ts):
    return datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


def _history(now, base_cpu, amp, base_ram, seed):
    rnd = random.Random(seed)
    out = []
    for i in range(180):
        t = now - (179 - i) * 2
        cpu = base_cpu + amp * math.sin(i / 9.0 + seed) + rnd.uniform(-4, 4)
        ram = base_ram + 3 * math.sin(i / 30.0 + seed) + rnd.uniform(-0.6, 0.6)
        out.append({"t": int(t * 1000), "cpu_pct": round(max(1, min(99, cpu))),
                    "ram_used_pct": round(max(5, min(97, ram)), 1)})
    return out


def _machine(host, os_name, cores, pcores, cpu, load, total, avail, swap_total, swap_used, pressure, disk):
    return {"status": "ok", "host": host, "os": os_name, "cores": cores, "pcores": pcores, "cpu_pct": cpu,
            "load": load, "ram_total_mb": total, "ram_available_mb": avail,
            "ram_used_pct": round(100.0 * (total - avail) / total, 1), "swap_total_mb": swap_total,
            "swap_used_mb": swap_used, "swap_used_pct": round(100.0 * swap_used / swap_total, 1) if swap_total else 0.0,
            "mem_pressure": pressure, "disk_free": disk}


def _health(now, up_s, jobs, containers, cleanup, io_errors):
    return {"uptime_s": up_s, "jobs": jobs, "containers": containers, "io_errors": io_errors, "charge_limit": None,
            "cleanup": cleanup, "root_ro": False, "checked_at": _iso(now - 20)}


def _agent(now, aid, kind, desc, model, state, started_ago, last_ago, doing, tok, finished_ago=None, atype="general-purpose"):
    inp, cw, cr, out = tok
    return {
        "id": aid, "kind": kind, "session": "demo-session-0001", "description": desc,
        "agent_type": None if kind == "lead" else atype, "model": model, "model_family": model,
        "state": state, "started_at": _iso(now - started_ago), "last_activity_at": _iso(now - last_ago),
        "finished_at": _iso(now - finished_ago) if finished_ago is not None else None,
        "stopped_at": _iso(now - last_ago) if state == "stopped" else None,
        "runtime_s": int(started_ago - (finished_ago if finished_ago is not None else 0)),
        "now_doing": doing,
        "tokens": {"input": inp, "cache_write": cw, "cache_read": cr, "output": out},
        "relative_cost": round(inp + cw * 1.25 + cr * 0.1 + out * 5, 1),
    }


def _pr(now, number, title, branch, column, draft=False, mergeable="MERGEABLE", state="OPEN", review=None, repo="example/app", age=600):
    return {"number": number, "title": title, "state": state, "draft": draft, "branch": branch,
            "updated_at": _iso(now - age), "mergeable": mergeable, "column": column,
            "url": "https://github.com/%s/pull/%d" % (repo, number), "review": review}


def _web(now):
    agents = [
        _agent(now, "lead:demo-0001", "lead", "Lead session", "opus", "running", 9200, 12, "Read docs/plan.md", (3000, 90000, 4200000, 52000)),
        _agent(now, "agent-a1b2c3", "subagent", "Checkout form builder", "sonnet", "running", 1480, 8, "Edit src/checkout/Form.tsx", (1200, 40000, 900000, 8000)),
        _agent(now, "agent-d4e5f6", "subagent", "Cart API client (resumed)", "sonnet", "running", 5400, 40, "npm test", (900, 30000, 700000, 6500)),
        _agent(now, "agent-0a9b8c", "subagent", "Visual check runner", "sonnet", "waiting", 2100, 300, "Waiting on background job web-e2e-1", (500, 12000, 300000, 2100)),
        _agent(now, "agent-77aa11", "subagent", "Settings page builder", "sonnet", "idle", 3900, 22 * 60, "Edit src/settings/Page.tsx", (700, 20000, 500000, 3000)),
        _agent(now, "agent-88bb44", "subagent", "Profile page builder", "sonnet", "stopped", 4800, 2400, "Bash npm run build", (600, 15000, 400000, 2500)),
        _agent(now, "agent-55cc22", "subagent", "Icon set importer", "haiku", "finished", 3000, 1500, None, (300, 5000, 90000, 900), finished_ago=1500),
        _agent(now, "agent-66dd33", "subagent", "Login page builder", "sonnet", "finished", 7000, 3600, None, (800, 25000, 600000, 4200), finished_ago=3600),
    ]
    cost = {"opus": 0.0, "sonnet": 0.0, "haiku": 0.0, "other": 0.0}
    for a in agents:
        cost[a["model_family"]] += a["relative_cost"]
    total = sum(cost.values())
    share = {k: round(v / total, 2) for k, v in cost.items()}
    top = sorted(agents, key=lambda a: -a["relative_cost"])[:3]
    return {
        "id": "web-app", "name": "Web app", "github_repo": "example/app",
        "now": {
            "waves": [
                {"name": "Wave 1: shop basics", "packages": [
                    {"name": "Checkout", "phase": "building", "ticket": "T-101"},
                    {"name": "Cart API", "phase": "testing", "ticket": "T-102"},
                    {"name": "Login", "phase": "merged", "ticket": "T-099"}]},
                {"name": "Wave 2: account", "packages": [
                    {"name": "Settings", "phase": "stuck, needs a look", "ticket": "T-103"},
                    {"name": "Icons", "phase": "review ready", "ticket": "T-104"}]},
            ],
            "waves_updated": _iso(now - 1800),
            "counts": {"agents_running": 3, "agents_waiting": 1, "jobs_running": 1, "prs_ready": 2},
            "last_update": _iso(now - 8),
        },
        "needs_you": {"status": "ok", "items": [
            "Archive the 18 old tickets? (yes/no)",
            "Pick the checkout button colour: blue or green?"]},
        "alerts": [
            {"id": "job-failed:web-e2e-0", "level": "critical", "text": "Job web-e2e-0 failed: e2e (see log).", "since": _iso(now - 2700)},
            {"id": "agent-idle:agent-77aa11", "level": "warning", "text": "Agent \"Settings page builder\" idle for 22 min.", "since": _iso(now - 1320)},
            {"id": "pr-conflict:118", "level": "warning", "text": "PR #118 has merge conflicts.", "since": _iso(now - 900)},
        ],
        "agents": {"status": "ok", "items": agents, "model_share_today": share,
                   "top_cost": [{"id": a["id"], "description": a["description"], "relative_cost": a["relative_cost"]} for a in top]},
        "jobs": {"status": "ok", "items": [
            {"name": "web-e2e-1", "state": "running", "exit": None, "result": "running", "summary": "Running: e2e step 4 of 9",
             "stage": "FIDELITY", "step": "e2e", "started_at": _iso(now - 640), "runtime_s": 640},
            {"name": "web-e2e-0", "state": "done", "exit": 1, "result": "failed", "summary": "FAILED: e2e (see log)",
             "stage": "FIDELITY", "step": "e2e", "started_at": _iso(now - 5400), "runtime_s": 2700},
            {"name": "web-unit-3", "state": "done", "exit": 0, "result": "passed", "summary": "412 passed",
             "stage": "TEST", "step": "unit", "started_at": _iso(now - 7000), "runtime_s": 310},
        ]},
        "worktrees": {"status": "ok", "items": [
            {"name": "w-checkout", "branch": "feat/checkout", "dirty": 3, "ahead": 2, "behind": 0, "last_commit_age_s": 600, "last_commit_subject": "checkout: form validation"},
            {"name": "w-search", "branch": "feat/search", "dirty": 0, "ahead": 0, "behind": 0, "last_commit_age_s": 4000, "last_commit_subject": "search: debounce input"},
        ]},
        "prs": {"status": "ok", "items": [
            _pr(now, 121, "Search filters", "feat/search-filters", "draft", draft=True, age=300),
            _pr(now, 118, "Settings page", "feat/settings", "ready", mergeable="CONFLICTING", age=900),
            _pr(now, 117, "Cart API client", "feat/cart-api", "ready",
                review={"name": "review-pr117", "link": "vscode://file/Users/you/src/app/evidence/review-pr117"}, age=1500),
            _pr(now, 115, "Login page", "feat/login", "merged_today", state="MERGED", age=5000),
            _pr(now, 114, "Icon set", "feat/icons", "merged_today", state="MERGED", age=9000),
        ], "building": [{"branch": "feat/checkout", "worktree": "w-checkout"}]},
        "tickets": {"status": "ok", "items": [
            {"id": "T-101", "title": "Checkout form", "status": "active", "phase": "build", "verify_result": "none", "next_action": "finish validation", "ac_done": 3, "ac_total": 7},
            {"id": "T-102", "title": "Cart API client", "status": "active", "phase": "verify", "verify_result": "pass", "next_action": "open PR", "ac_done": 5, "ac_total": 5},
            {"id": "T-103", "title": "Settings page", "status": "active", "phase": "review", "verify_result": "fail", "next_action": "fix conflicts", "ac_done": 4, "ac_total": 6},
            {"id": "T-099", "title": "Login page", "status": "done", "phase": "done", "verify_result": "pass", "next_action": "", "ac_done": None, "ac_total": None},
        ]},
        "reviews": {"status": "ok", "items": [
            {"name": "review-pr117", "age_s": 1200, "pictures": 48, "subfolders": ["before", "after"],
             "link": "vscode://file/Users/you/src/app/evidence/review-pr117", "pr": 117},
            {"name": "review-settings", "age_s": 7200, "pictures": 24, "subfolders": [],
             "link": "vscode://file/Users/you/src/app/evidence/review-settings", "pr": None},
        ]},
    }


def _api(now):
    agents = [
        _agent(now, "lead:demo-0002", "lead", "Lead session", "opus", "running", 4000, 20, "Read src/routes.py", (1500, 40000, 1800000, 20000)),
        _agent(now, "agent-b1b1b1", "subagent", "Migration writer", "sonnet", "finished", 2500, 900, None, (400, 9000, 200000, 1500), finished_ago=900),
    ]
    cost = {"opus": 0.0, "sonnet": 0.0, "haiku": 0.0, "other": 0.0}
    for a in agents:
        cost[a["model_family"]] += a["relative_cost"]
    total = sum(cost.values())
    return {
        "id": "api-service", "name": "API service", "github_repo": "example/api",
        "now": {"waves": [{"name": "Wave A: orders", "packages": [
                    {"name": "Orders endpoint", "phase": "building", "ticket": "T-201"},
                    {"name": "Migrations", "phase": "done", "ticket": "T-200"}]}],
                "waves_updated": _iso(now - 3000),
                "counts": {"agents_running": 1, "agents_waiting": 0, "jobs_running": 0, "prs_ready": 1},
                "last_update": _iso(now - 20)},
        "needs_you": {"status": "ok", "items": []},
        "alerts": [],
        "agents": {"status": "ok", "items": agents, "model_share_today": {k: round(v / total, 2) for k, v in cost.items()},
                   "top_cost": [{"id": a["id"], "description": a["description"], "relative_cost": a["relative_cost"]}
                                for a in sorted(agents, key=lambda a: -a["relative_cost"])]},
        "jobs": {"status": "ok", "items": [
            {"name": "api-test-7", "state": "done", "exit": 0, "result": "passed", "summary": "230 passed",
             "stage": "TEST", "step": "unit", "started_at": _iso(now - 2000), "runtime_s": 240}]},
        "worktrees": {"status": "ok", "items": [
            {"name": "w-orders", "branch": "feat/orders", "dirty": 1, "ahead": 1, "behind": 0, "last_commit_age_s": 900, "last_commit_subject": "orders: list endpoint"}]},
        "prs": {"status": "ok", "items": [
            _pr(now, 42, "Orders list endpoint", "feat/orders-list", "ready", repo="example/api", age=700),
            _pr(now, 41, "Add orders table", "feat/orders-table", "merged_today", state="MERGED", repo="example/api", age=6000)],
            "building": [{"branch": "feat/orders", "worktree": "w-orders"}]},
        "tickets": {"status": "ok", "items": [
            {"id": "T-201", "title": "Orders endpoint", "status": "active", "phase": "build", "verify_result": "none", "next_action": "write tests", "ac_done": 1, "ac_total": 4}]},
        "reviews": {"status": "ok", "items": []},
    }


def build_state(now_epoch_seconds):
    now = float(now_epoch_seconds)
    local = _machine("mac", "macOS-13.7", 8, 4, 41, "2.8/3.1/3.2", 16384, 4886, 14336, 12689, "normal", "278Gi")
    worker = _machine("worker", "Ubuntu-26.04", 8, 8, 78, "5.9/5.2/4.1", 30720, 18000, 8192, 120, "normal", "410Gi")
    worker.update(name="worker", disk_total_gb=468, disk_free_gb=39, disk_free_pct=8,
                  battery={"percent": 96, "status": "Charging", "on_charger": True})
    worker.update(health=_health(now, 3 * 86400, 3, 12, "active", 0))
    worker2 = _machine("worker2", "Ubuntu-26.04", 8, 8, 22, "1.2/1.5/1.4", 30720, 25200, 8192, 0, "normal", "380Gi")
    worker2.update(name="worker2", disk_total_gb=468, disk_free_gb=380, disk_free_pct=81,
                   battery={"percent": 41, "status": "Not charging", "on_charger": True},
                   health=_health(now, 420, 0, None, "missing", 0))
    worker3 = _machine("worker3", "Ubuntu-22.04", 4, 2, 9, "0.4/0.5/0.6", 15360, 12100, 4096, 0, "normal", "120Gi")
    worker3.update(name="worker3", disk_total_gb=220, disk_free_gb=120, disk_free_pct=55, battery=None,
                   health=_health(now, 9 * 3600, 1, 2, "active", 3))
    worker4 = {"status": "unreachable", "host": "worker4", "battery": None, "name": "worker4", "health": None,
               "last_seen": _iso(now - 540)}
    workers = [worker, worker2, worker3, worker4]
    local.update(disk_total_gb=233, disk_free_gb=116, disk_free_pct=50)
    web, api = _web(now), _api(now)
    tl = [
        (20, "web-app", "Agent \"Cart API client\" resumed."),
        (150, "web-app", "Job web-e2e-1 started (e2e)."),
        (400, "api-service", "PR #42 is ready for review."),
        (900, "web-app", "PR #118 now has merge conflicts."),
        (1200, "web-app", "Review folder review-pr117 ready (48 pictures)."),
        (1320, "web-app", "Agent \"Settings page builder\" went idle."),
        (1500, "web-app", "Agent \"Icon set importer\" finished."),
        (2700, "web-app", "Job web-e2e-0 finished: FAILED (e2e)."),
        (3600, "web-app", "Agent \"Login page builder\" finished."),
        (5000, "web-app", "PR #115 merged."),
        (6000, "api-service", "PR #41 merged."),
    ]
    return {
        "version": VERSION, "generated_at": _iso(now), "demo": True,
        "machines": {"local": local, "worker": worker, "workers": workers, "fleet": fleet(workers),
                     "history": {"local": _history(now, 40, 12, 70, 1), "worker": _history(now, 75, 15, 41, 2),
                                 "workers": {"worker": _history(now, 75, 15, 41, 2), "worker2": _history(now, 24, 8, 18, 3),
                                             "worker3": _history(now, 9, 4, 21, 4), "worker4": []}}},
        "alerts": [{"id": "worker-disk", "level": "critical",
                    "text": "worker disk 8% free: run rrun prune --on worker", "since": _iso(now - 900)},
                   {"id": "worker2-not-charging", "level": "warning",
                    "text": "worker2 is plugged in but not charging: check the charger", "since": _iso(now - 600)},
                   {"id": "worker3-disk-errors", "level": "critical",
                    "text": "worker3: the kernel logged 3 disk I/O errors since its last restart: check its disk.",
                    "since": _iso(now - 1800)},
                   {"id": "worker4-unreachable", "level": "critical",
                    "text": "worker4 is unreachable: is it awake and on the same Wi-Fi?", "since": _iso(now - 540)}],
        "projects": [web, api],
        "timeline": [{"t": _iso(now - s), "project": p, "text": x} for s, p, x in tl],
    }


def job_log(project_id, job_name):
    if job_name.endswith("-0"):
        return ["== FIDELITY", "e2e  step 1 of 9  ok", "e2e  step 2 of 9  ok", "e2e  step 3 of 9  ok",
                "e2e  step 4 of 9  FAILED  checkout total shows 0", "FAILED: e2e (exit 1)"]
    if job_name.startswith("web-e2e"):
        return ["== FIDELITY", "e2e  step 1 of 9  ok", "e2e  step 2 of 9  ok", "e2e  step 3 of 9  ok", "e2e  step 4 of 9  running"]
    return ["== TEST", "unit  412 passed", "exit 0"]
