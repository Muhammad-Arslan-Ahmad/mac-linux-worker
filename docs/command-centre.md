# Command centre

One local page that answers at a glance: **what is running, what is stuck, what is done, and what needs
you**, for one or more projects. It runs on your Mac at http://127.0.0.1:8765 and replaces `wdash`
(`wdash` still works and now opens the command centre).

<p align="center">
  <img src="img/command-centre-demo-light.png" alt="Command centre with demo data: a summary line, Needs you, a waves board, agents, worker jobs, pull requests, tickets, cost and timeline." width="900">
</p>

<p align="center">
  <img src="img/command-centre-demo-resources.png" alt="Resources tab with demo data: a fleet strip, one card per machine with a health pill, CPU, load, RAM and disk bars and a health line, and CPU and RAM charts." width="900">
</p>

*(Screenshots use `--demo`: made-up data.)*

## What it shows

| Part | Where the data comes from |
|---|---|
| Summary line, **Needs you** | Your project's needs-you file (unchecked `- [ ]` items) plus the alerts below |
| Alerts | A worker unreachable, a worker low on disk (under 15% free warning, under 10% critical), disk I/O errors or a read-only disk on a worker, a worker on battery below a threshold, a worker plugged in but not charging well below its charge limit (a laptop that holds its battery at a limit is not an alert), Mac swap nearly full, a job failed, an agent idle too long, a PR with conflicts |
| Waves board | A small JSON file your lead maintains: waves → packages → phase |
| Agents | Claude Code transcripts on this Mac: lead sessions and their subagents, state (running, waiting, idle, finished), what each is doing now, tokens and a relative cost |
| Worker jobs | `rrun ls` and the job logs on the worker, turned into plain words ("FULL check · step test · 4 min", "FAILED: test (see log)") |
| Pull requests | `gh pr list` for the project's GitHub repo: ready, conflicts, draft, merged today, and branches still being built |
| Reviews | The newest review/evidence folders, each with an "Open in VS Code" link |
| Tickets | The output of a command you name (for example a ticket tool's `list --json`) |
| Timeline | What changed in the last two hours, kept across restarts |
| Resources tab | A fleet strip first: workers online, threads and load per thread, free RAM and free disk over all workers (with the most free RAM on one machine, since RAM is not pooled), jobs and containers running, and where the next `rrun run --on auto` job would go. Then one card per machine (the Mac and every worker in `~/.config/mac-linux-worker/machines.conf`): a health pill (Healthy, Busy, Overloaded, Low disk, Disk errors, Unreachable…), CPU, load, RAM with swap, disk, battery, and for workers a once-a-minute health line: uptime ("restarted 5 min ago" after a reboot), rrun jobs running, containers up, whether the hourly cleanup timer is installed, and kernel disk errors since the last restart. A check that could not run shows `?`, never a healthy value. Six-minute charts draw one line per machine. `--host NAME` watches just that one worker |

## Start it

```bash
command-centre                 # opens http://127.0.0.1:8765
command-centre --demo          # made-up data, to look around or take screenshots
command-centre --private       # hides the machine names (for screenshots of real data)
command-centre --port 8800 --no-open
```

It reads every `*.json` file in `~/.config/command-centre/projects/`; each file is one project. With no
project file it shows only the machines.

## Add a project

Create `~/.config/command-centre/projects/<id>.json`. Only `name` is required; leave out anything you
don't have and that panel is hidden.

```json
{
  "name": "Web app",
  "repo_path": "~/src/web-app",
  "github_repo": "your-org/web-app",

  "claude_session_dirs": ["~/.claude/projects/-Users-you-src-web-app"],
  "claude_session_allow": [],
  "session_since_hours": 12,

  "worker_job_prefix": "web-",
  "worktrees_glob": "~/src/web-app/.claude/worktrees/*",
  "tickets_command": ["ticket-tool", "list", "--json"],
  "needs_you_file": "~/src/web-app/notes/needs-you.md",
  "waves_file": "~/src/web-app/notes/waves.json",
  "evidence_globs": ["~/src/web-app/evidence/review-*"],

  "job_patterns": {
    "stage":   ["^== (?P<stage>\\w+)$"],
    "step":    ["^==> (?P<step>[\\w:-]+):"],
    "result":  ["^(?P<check>[\\w:-]+)\\s+(?P<result>PASSED|FAILED|NOT AVAILABLE)\\s+(?P<secs>[\\d.]+)"],
    "exit":    ["^(?P<stage>[A-Z]+)_EXIT=(?P<code>\\d+)"],
    "summary": ["^VERIFY (?P<verdict>PASSED|FAILED|INCOMPLETE)", "(?P<passed>\\d+) passed \\((?P<took>[^)]+)\\)"]
  },

  "alerts": { "agent_idle_minutes": 15, "mac_swap_pct": 90, "worker_battery_pct": 40, "waiting_note_minutes": 60 }
}
```

| Field | Meaning |
|---|---|
| `repo_path` | The project folder. Sessions that worked inside it (or its worktrees) count as this project's. |
| `claude_session_dirs` | The `~/.claude/projects/<folder>` folders to read. List another folder too if your lead session starts from a different repo. |
| `claude_session_allow` | Session ids that always belong to this project (a lead started elsewhere). Their subagents always come along. |
| `worker_job_prefix` | Only `rrun` jobs whose name starts with this belong to the project. |
| `tickets_command` | A command run in `repo_path` that prints a JSON list of tickets (`id`, `title`, `status`, `phase`, `verify_result`, `next_action`). |
| `needs_you_file` | Markdown; every unchecked `- [ ] ...` line is shown under **Needs you**. |
| `waves_file` | `{"updated": "...", "waves": [{"name": "Wave 1", "packages": [{"name": "Checkout", "phase": "building", "ticket": "T-1"}]}]}` |
| `evidence_globs` | Folders with review screenshots. A folder named with `pr<N>`, or with a PR's branch name, is linked to that PR. |
| `job_patterns` | Regular expressions that turn your check script's log lines into progress words. Without them you still get the exit code, `N passed` and `FAILED` lines. |

The page refreshes every five seconds. Sources are read at their own pace (machines every 2 s, jobs and
agents every 10 s, git every 30 s, GitHub and tickets every minute), and a source that fails or is slow
shows "unavailable" instead of stopping the page.

## Privacy

The command centre only ever **shows** this, and a test in `tests/` checks it:

- From Claude Code transcripts: the agent's description, type and model, times, token counts, and "now
  doing" as a tool name plus a short target: a path inside the project, a file name outside it, or only the
  program name of a shell command (never its arguments, never `VAR=value` parts).
- From job logs: only the lines that match `job_patterns` or the defaults, after secrets, `KEY=value`
  pairs and absolute paths are masked.
- Never: prompt text, tool output, file contents, environment values or tokens.
- Absolute paths appear only inside "Open in VS Code" links.

It listens on `127.0.0.1` only, answers only requests addressed to `127.0.0.1` or `localhost`, and only
reads: no button on the page starts or stops anything.

## For tools

- `GET /api/state`: the whole model as JSON; the shape is described in [command-centre-state.md](command-centre-state.md).
- `GET /api/joblog?project=<id>&job=<name>`: the filtered lines of one job's log.
- `GET /api`: the older machine-history JSON that `wdash` served.
