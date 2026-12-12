# Command centre

One local page: what is running, stuck, done and what needs the person, per project. It needs the tools from release v1.1.0 or newer (`command-centre --version`). It runs on the Mac at http://127.0.0.1:8765. `wdash` opens the same page.

## Start

```bash
command-centre                  # opens http://127.0.0.1:8765
command-centre --demo           # made-up data
command-centre --private        # hides machine names (for screenshots of real data)
command-centre --port 8800 --no-open
```

It reads every `*.json` in `~/.config/command-centre/projects/`. One file is one project. With no file it shows only the two machines (Resources tab). It is read-only: no button starts or stops anything.

## Add a project

1. Ask the person: the project folder, its GitHub `owner/repo`, and a job-name prefix they use for `rrun` jobs.
2. Find the Claude Code session folder: `ls ~/.claude/projects/` and pick the folder named after the project path (slashes become dashes).
3. Write `~/.config/command-centre/projects/<id>.json`. Only `name` is required. Leave out what the project lacks: that panel hides.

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
| `repo_path` | Project folder. Sessions inside it or its worktrees belong to the project. |
| `github_repo` | Needs `gh` logged in. Feeds the pull request panel. |
| `claude_session_dirs` | `~/.claude/projects/<folder>` folders to read. Add the lead's folder if the lead starts from another repo. |
| `claude_session_allow` | Session ids that always belong here. Their subagents come along. |
| `worker_job_prefix` | Only `rrun` jobs whose name starts with this belong here. |
| `tickets_command` | Command run in `repo_path` that prints a JSON list (`id`, `title`, `status`, `phase`, `verify_result`, `next_action`). |
| `needs_you_file` | Markdown. Each unchecked `- [ ] ...` line shows under Needs you. |
| `waves_file` | `{"updated": "...", "waves": [{"name": "Wave 1", "packages": [{"name": "Checkout", "phase": "building", "ticket": "T-1"}]}]}` |
| `evidence_globs` | Review folders. A folder named `pr<N>` or a PR branch name links to that PR. |
| `job_patterns` | Regexes that turn log lines into progress words. |
| `alerts` | Thresholds for idle agents, Mac swap, worker battery. |

## Derive `job_patterns` from a real log

1. Run the project's check on the worker once: `rrun run -n web-probe -- bash -c '<the check>'`, then `rrun wait web-probe`.
2. Read `rrun log web-probe`. Find the lines that mark a stage, a step, a per-check result, an exit code and the final summary.
3. Write one regex per line shape. Use named groups: `stage`, `step`, `check` + `result` + `secs`, `stage` + `code`, `verdict` / `passed` / `took`. Double the backslashes in JSON.
4. Test each regex against the log with `python3 -c` and `re.search` before saving.
5. Reload the page. Without patterns you still get the exit code, `N passed` and `FAILED` lines.

Check the result: `curl -s 'http://127.0.0.1:8765/api/joblog?project=<id>&job=<name>'` returns the filtered lines. `GET /api/state` returns the whole model.

## Privacy

- From Claude Code transcripts it shows: agent description, type, model, times, token counts, and "now doing" as a tool name plus a short target (a path inside the project, a file name outside it, or only the program name of a shell command).
- From job logs it shows only matching lines, after masking secrets, `KEY=value` pairs and absolute paths.
- It never shows prompt text, tool output, file contents, environment values or tokens.
- It listens on `127.0.0.1` only and rejects requests with another Host header.
- Use `--private` before showing the page to anyone.
