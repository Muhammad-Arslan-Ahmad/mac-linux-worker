# Multi-worker and self-maintenance: shared contract (v1.2.0)

Every part (worker setup, Mac tools, command centre, docs) follows this file. Plain Bash 3.2-compatible on
the Mac, Bash on Ubuntu 22.04+ on workers, Python 3.9 stdlib for the command centre.

## 1. Machines list (Mac)
- File: `~/.config/mac-linux-worker/machines.conf`, shell syntax, one line: `WORKERS="worker worker2 worker3"`.
- Each name is an ssh alias in `~/.ssh/config` with its own `HostKeyAlias <name>`.
- The FIRST name is the default worker. If the file is missing or empty: `WORKERS="worker"`.
- Names must match `^[A-Za-z0-9._-]+$` and not start with `-`; anything else is an error naming the file.
- `RHOST=<name>` in the environment still works everywhere and means "only this machine" (legacy).

## 2. wprobe fields (one line of `key=value`, both macOS and Linux)
Existing fields stay. New fields:
- `disk_total_gb`, `disk_free_gb` (integers, the `/` filesystem), `disk_free_pct` (integer 0-100).
- `battery_pct` (integer or `none`), `battery_status` (`Charging`, `Discharging`, `Full`, `Not_charging`, `Unknown`, or `none`), `on_charger` (`yes`, `no`, `unknown`).
Values contain no spaces (replace with `_`).

## 3. Jobs on a worker
- New layout, namespaced per Mac: `~/jobs/<ns>/<name>/` (log, exit, cmd, meta, run.sh, work/) and bare repos `~/repos/<ns>/<project>.git`.
- `<ns>` = the Mac's name made safe: `scutil --get LocalHostName` (Linux mains: `hostname -s`), lowercased, every char outside `[a-z0-9-]` replaced by `-`, max 40 chars; override with env `RRUN_NS`.
- Legacy layout `~/jobs/<name>/` (a folder that directly contains `cmd` or `log`) is still listed, read, stopped and cleaned; new jobs never use it.
- A job is FINISHED when its folder has an `exit` file; RUNNING when tmux session `rrun-<name>` exists (tmux session names stay `rrun-<name>`, so job names must be unique per worker across Macs: rrun prefixes nothing, it refuses a name already used on that worker).

## 4. Local job registry (Mac)
- File: `~/.local/state/mac-linux-worker/jobs.tsv`, lines `name<TAB>machine<TAB>started_epoch`.
- `rrun run` appends a line. `rrun log|wait|stop|clean|fetch NAME` look up the machine here first, then fall back to asking every configured worker (first match wins; if found on several, error listing them and asking for `--on`).
- `rrun clean` removes the registry line. Lines older than 30 days are dropped when the file is written.

## 5. rrun command line
- `rrun run [-n NAME] [-r] [-m SIZE] [--on NAME|auto] -- COMMAND...`
- `--on auto`: probe every configured worker in parallel (wprobe, 8 s timeout), drop unreachable ones and ones with `disk_free_pct` < 10, pick the lowest `load1 / cores`; ties → more `ram_available_mb`. Print the choice to stderr: `rrun: auto picked worker2 (load 0.3/core, 11 GB free RAM, 50 GB free disk)`.
- `rrun ls [--on NAME]`: all configured workers (unreachable ones print one line `worker3  UNREACHABLE`), columns: machine, name, state, command (first 60 chars).
- `rrun prune [--on NAME|all] [--older HOURS]` (default all workers, 24 h): on each worker remove the `work/` folder of every FINISHED job (both layouts) whose `exit` file is older than HOURS and that is not running; keep log/exit/cmd/meta; then `git worktree prune` in every bare repo. Print per machine: `worker: removed 12 old job copies, free now 97G`. Never touches running jobs, Docker, or anything outside `~/jobs` and `~/repos`.
- Everything else (validation, `%q` quoting, snapshot, `-r`/`fetch`) unchanged.

## 6. Worker self-maintenance (installed by worker-setup.sh)
- Script: `/usr/local/lib/mac-linux-worker/maintain.sh`, run hourly by `mlw-maintain.timer` → `mlw-maintain.service` (User=<worker user>, `Nice=19`, `IOSchedulingClass=idle`).
- Config: `/etc/mac-linux-worker/maintain.conf` (`KEEP_HOURS=24`, `LOW_FREE_PCT=15`, `CRIT_FREE_PCT=10`, `DOCKER_PRUNE=yes`).
- Each run: (1) remove `work/` of finished, non-running jobs older than KEEP_HOURS (both layouts); `git worktree prune`; (2) if free space < LOW_FREE_PCT and DOCKER_PRUNE=yes: `docker builder prune -f`, `docker container prune -f`, `docker image prune -f` (dangling only), never volumes, never `-a`; (3) if still < CRIT_FREE_PCT: same as (1) with KEEP_HOURS=6; (4) log one line to the journal: `mlw-maintain: removed N job copies, docker pruned yes|no, free X%`.
- `maintain.sh --dry-run` prints what it would remove and removes nothing.

## 7. Worker setup changes (worker-setup.sh, re-runnable on existing workers)
- Power: do NOT mask sleep targets any more; unmask them if a previous version masked them. Lid: `HandleLidSwitchExternalPower=ignore`, `HandleLidSwitchDocked=ignore`, `HandleLidSwitch=suspend` (on battery the lid suspends normally). Idle: `IdleAction=ignore`. UPower: `CriticalPowerAction=PowerOff` (clean shutdown on an empty battery) in `/etc/UPower/UPower.conf` if present.
- Wi-Fi: if NetworkManager has an active Wi-Fi connection, make it `connection.autoconnect yes` and `connection.permissions ""` (connects at boot before anyone logs in).
- SSH: add `MaxSessions 64` and `MaxStartups 30:50:100` to `/etc/ssh/sshd_config.d/00-worker.conf`.
- Install `smartmontools` (disk health) and the maintenance timer above.
- Prints the same five lines as before plus `maintenance: hourly (keep 24 h, prune Docker below 15% free)`.

## 8. Tunnels (wtunnel)
- Legacy `PORTS="8081 54321"` still means those ports on the default worker, same port on the Mac.
- New `TUNNELS="worker:8081 worker:54321 worker2:54321=55321"`: `machine:remote[=local]`. If both are set, TUNNELS wins. Duplicate local ports are an error. One ssh process per machine.
- `wtunnel status` lists `localhost:55321 -> worker2:54321  ok|not open|taken by X`.

## 9. worker-ip
- `worker-ip [NAME] [find|set IP|show]`; NAME defaults to the first worker. Reads that machine's fingerprint from known_hosts under `HostKeyAlias NAME` and edits only the `Host NAME` block. (Backwards compatible: `worker-ip find|set|show` = default worker.)

## 10. rstat and the command centre
- `rstat`: one line for `local` plus one per configured worker (`worker2 host=…`), probed in parallel; unreachable → `worker2 UNREACHABLE`. Append ` LOW_DISK` to a line whose `disk_free_pct` < 15.
- Command centre: `state.machines.workers` = list of `{name, status, ...wprobe fields, battery}` for every configured worker; `state.machines.worker` stays = the first one (compatibility); history per worker. Alerts per worker: unreachable, low disk (< 15% warning, < 10% critical), on battery below threshold, `Not_charging` while on charger (warning: check the charger). Resources tab: one card and one chart line per worker.
