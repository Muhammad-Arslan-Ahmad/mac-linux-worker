# Command centre: the state model (`/api/state`)

This is the contract between the server (`lib/command_centre/`), the page (`page.py`) and `--demo`
(`demo.py`). Every field is always present; a source that could not be read sets its block's `status`
to `"unavailable"` (or `"not_configured"` when the project's config leaves it out), and a block that has not been read yet since the server started has `"status": "loading"` and `items` to `[]`.
Times are ISO 8601 strings with a time zone; durations are whole seconds.

```jsonc
{
  "version": "1.1.0",
  "generated_at": "2026-12-11T20:15:02+05:00",
  "demo": false,
  "machines": {
    "local":  { "status": "ok", "host": "mac", "os": "macOS-13.7.8", "cores": 8, "pcores": 4,
                "cpu_pct": 37, "load": "2.8/3.1/3.2", "ram_total_mb": 16384, "ram_available_mb": 4886,
                "ram_used_pct": 70.2, "swap_total_mb": 14336, "swap_used_mb": 12689, "swap_used_pct": 88.5,
                "mem_pressure": "normal", "disk_free": "278Gi",
                "disk_total_gb": 233, "disk_free_gb": 116, "disk_free_pct": 50 },   // disk_* are null when the probe does not report them
    "worker": { "...": "the first entry of `workers`, kept for compatibility" },
    "workers": [ { "name": "worker",         // ssh alias from machines.conf, in file order
                   "status": "ok",           // "ok" | "unreachable"
                   "...": "same fields as local",
                   "battery": { "percent": 72, "status": "Charging", "on_charger": true },  // null when the worker has no battery
                   "last_seen": "2026-12-11T20:10:00+05:00",   // only when unreachable: the last good sample, or null
                   "health": { "uptime_s": 29311, "jobs": 3, "containers": 12,   // once a minute; null until the first check or when unreachable
                               "cleanup": "active",            // "active" | "inactive" | "missing" | "unknown" (mlw-maintain.timer)
                               "io_errors": 0, "root_ro": false, "charge_limit": 90,   // any check that could not run is null, never 0
                               "checked_at": "2026-12-11T20:14:50+05:00" } } ],
    "history": { "local":  [ { "t": 1796938311568, "cpu_pct": 37, "ram_used_pct": 70.2 } ],   // last 6 min, one point per 2 s
                 "worker": [ { "t": 1796938311568, "cpu_pct": 95, "ram_used_pct": 37.3 } ],      // = workers[first]
                 "workers": { "worker": [ { "t": 1796938311568, "cpu_pct": 95, "ram_used_pct": 37.3 } ] } },  // one series per worker name
    "fleet": { "total": 3, "online": 3, "threads": 16, "load1": 9.8,          // over the reachable workers
               "ram_free_mb": 44531, "ram_total_mb": 62551, "ram_free_max_mb": 22765, "ram_free_max_on": "worker",   // RAM is not pooled
               "disk_free_gb": 361, "disk_total_gb": 884, "disk_low_pct": 38, "disk_low_on": "worker3",
               "jobs": 10, "containers": 51, "counted": 3,                       // null when no worker could be counted; counted = workers whose jobs were counted
               "next": "worker2" }                                               // the worker `rrun run --on auto` would pick, or null
  },
  "alerts": [   // machine alerts (all projects); ids carry the machine name: <name>-unreachable (critical), <name>-disk (warning under 15% free, critical under 10%), <name>-battery, <name>-not-charging (plugged in, not charging, well below the charge limit), <name>-disk-errors and <name>-read-only (critical), mac-swap
    { "id": "worker2-disk", "level": "critical", "text": "worker2 disk 8% free: run rrun prune --on worker2", "since": "..." }
  ],
  "projects": [
    {
      "id": "webapp",                                   // file name of the config, without .json
      "name": "Web app frontend",
      "github_repo": "owner/name",                     // or null
      "now": {
        "waves": [ { "name": "Wave D1", "packages": [ { "name": "Calendar", "phase": "consolidating", "ticket": "T-1" } ] } ],
        "waves_updated": "2026-12-11T20:00:00+05:00",  // or null
        "counts": { "agents_running": 3, "agents_waiting": 1, "jobs_running": 1, "prs_ready": 2 },
        "last_update": "2026-12-11T20:15:00+05:00"     // newest change seen in any source of this project
      },
      "needs_you": { "status": "ok", "items": [ "Archive the 18 old tickets? (yes/no)" ] },
      "alerts": [ { "id": "job-failed:webapp-cal-170916", "level": "critical", "text": "Job webapp-cal-170916 failed: test (see log).", "since": "..." } ],
      "agents": {
        "status": "ok",
        "items": [ {
          "id": "agent-a1b2c3",                        // "lead:<session id>" for a top-level session
          "kind": "subagent",                          // "lead" | "subagent"
          "session": "0b1c2d3e-…",
          "description": "Phone data layer builder",   // from meta.json; leads: "Lead session"
          "agent_type": "general-purpose",             // or null
          "model": "sonnet",                           // as written in meta.json / the transcript
          "model_family": "sonnet",                    // "opus" | "sonnet" | "haiku" | "other"
          "state": "running",                          // "running" | "waiting" | "idle" | "stopped" | "finished"; "stopped" = killed when Claude Code restarted, will not continue by itself (no idle alert; counts unchanged)
          "started_at": "...", "last_activity_at": "...", "finished_at": null,
          "stopped_at": null,                          // ISO time of the shutdown kill; only when state is "stopped"
          "runtime_s": 812,
          "now_doing": "Edit src/features/phone/api.ts",   // sanitized; null when unknown
          "tokens": { "input": 1200, "cache_write": 40000, "cache_read": 900000, "output": 8000 },
          "relative_cost": 180200.0                    // input*1 + cache_write*1.25 + cache_read*0.1 + output*5
        } ],
        "model_share_today": { "opus": 0.62, "sonnet": 0.35, "haiku": 0.0, "other": 0.03 },   // share of relative cost
        "top_cost": [ { "id": "agent-a1b2c3", "description": "Phone data layer builder", "relative_cost": 180200.0 } ]
      },
      "jobs": {
        "status": "ok",
        "items": [ {
          "name": "webapp-cal-170916",
          "state": "done",                             // "running" | "done" | "stopped"
          "exit": 1,                                   // null while running or when stopped
          "result": "failed",                          // "running" | "passed" | "failed" | "stopped" | "unknown"
          "summary": "FAILED: test (see log)",         // plain words, built from the config's patterns
          "stage": "FIDELITY", "step": "e2e",          // or null
          "started_at": "...", "runtime_s": 2766
        } ]
      },
      "worktrees": {
        "status": "ok",
        "items": [ { "name": "w-cal", "branch": "feat/calendar", "dirty": 3, "ahead": 2, "behind": 0,
                     "last_commit_age_s": 600, "last_commit_subject": "calendar: booking links" } ]
      },
      "prs": {
        "status": "ok",
        "items": [ {
          "number": 112, "title": "D1 shared pieces", "state": "OPEN",   // "OPEN" | "MERGED" | "CLOSED"
          "draft": false, "branch": "feat/d1-shared", "updated_at": "...",
          "mergeable": "MERGEABLE",                    // "MERGEABLE" | "CONFLICTING" | "UNKNOWN"
          "column": "ready",                           // "draft" | "ready" | "merged_today" | "closed" | "merged"
          "url": "https://github.com/owner/name/pull/112",
          "review": { "name": "review-pr112", "link": "vscode://file/…/review-pr112" }   // or null
        } ],
        "building": [ { "branch": "feat/phone", "worktree": "w-d2comms" } ]   // worktree branches with no PR yet
      },
      "tickets": {
        "status": "ok",
        "items": [ { "id": "T-20261211142628", "title": "…", "status": "active", "phase": "build",
                     "verify_result": "none", "next_action": "…", "ac_done": 3, "ac_total": 7 } ]   // ac_* null when unknown
      },
      "reviews": {
        "status": "ok",
        "items": [ { "name": "review-ready", "age_s": 1200, "pictures": 48, "subfolders": [ "ready", "cfix" ],
                     "link": "vscode://file/…/evidence/review-ready", "pr": null } ]   // newest first
      }
    }
  ],
  "timeline": [ { "t": "2026-12-11T20:14:10+05:00", "project": "webapp", "text": "Job webapp-cal-170916 finished: FAILED (test)." } ]   // newest first, last 2 h
}
```

`GET /api/joblog?project=<id>&job=<name>` returns `{ "job": "<name>", "lines": [ "== FULL", "test  FAILED  692.4" ] }`:
only lines that match the project's job patterns or the generic defaults, after ANSI codes are removed and the
privacy filter has run. `GET /api` is unchanged from `wdash` (the resource history).
