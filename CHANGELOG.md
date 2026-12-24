# Changelog

All notable changes are listed here. Versions follow [Semantic Versioning](https://semver.org/).
The worker setup script's SHA-256 for each release is in the release notes and in `SHA256SUMS`.

## [1.2.0] - unreleased

### Added
- **Several workers.** List them in `~/.config/mac-linux-worker/machines.conf` (`WORKERS="worker worker2"`; the first is the default).
  - `rrun run --on NAME|auto`: `auto` picks the reachable worker with the most room (lowest load per core, at least 10% free disk).
  - A local job registry, so `rrun log|wait|stop|clean|fetch NAME` find the right worker without `--on`.
  - `rrun ls` lists jobs on every worker; an unreachable worker prints one `UNREACHABLE` line.
  - `rrun prune [--on NAME|all] [--older HOURS]` removes the project copy of finished jobs.
  - Jobs live in a folder per Mac (`~/jobs/<mac>/<name>`), so several Macs share a worker; the old layout still works.
  - `rstat` prints one line per machine and adds `LOW_DISK` below 15% free; `wprobe` reports disk, battery and charger.
  - `wtunnel` `TUNNELS="worker:8081 worker2:54321=55321"` sets ports per worker (the old `PORTS` still works).
  - `worker-ip NAME` finds one worker again after an IP change.
  - The command centre shows a card and a chart line per worker, and alerts for low disk and "plugged in but not charging".
- **Command centre: fleet view and worker health.**
  - The Resources tab opens with a fleet strip (workers online, free RAM and disk over all workers, jobs and containers running, where the next `--on auto` job goes) and shows one compact card per machine with a health pill and CPU, load, RAM and disk bars.
  - A once-a-minute health check per worker (one ssh call, outside `wprobe`, so `rstat` stays fast): uptime, rrun jobs running, containers up, whether the hourly cleanup timer is installed, kernel disk I/O errors since the restart, and a read-only root disk. New alerts: `<name>-disk-errors`, `<name>-read-only`.
  - "Plugged in but not charging" fires only well below the battery's charge limit (or below 80% when the limit is unknown), so a laptop holding its charge at a limit no longer raises a false alert.
  - The Command centre tab's Resources card shows one row per machine plus a fleet line; the header shows alerts and one "n/n workers up" pill instead of one pill per worker.
  - Chart lines no longer break into dots when a busy worker answers slowly.
- **Worker addresses.** One worker can have several addresses (DHCP, Wi-Fi roaming, a private-network `100.x` address).
  - `worker-ip NAME manage` puts one managed `ProxyCommand worker-connect %n %p` in the entry; `worker-connect` tries the worker's address list in order and moves the one that answers to the front.
  - `worker-ip NAME refresh` merges the worker's current addresses into the list; `rrun` and `rstat` do it in the background after a good connect (every 10 minutes at most). `worker-ip NAME set IP` and `show` work on the list.
  - `rrun` exits 75 with `rrun: worker unreachable: NAME` whenever it cannot reach the worker (`run`, `log`, `wait`, `stop`, `clean`, `status`); `rrun wait` never exits 0 unless the job's exit file says 0 and retries for `RRUN_WAIT_GRACE` seconds (180) first.
  - `rrun status NAME` prints `running`, `done exit=N`, `stopped` or `unknown(unreachable)`.
  - A dead shared ssh connection (stale ControlMaster socket) is removed before each `rrun` and `rstat` command.
  - `rstat --wait [--timeout N] [--on NAME]` blocks until the workers answer (exit 75 on timeout).
  - `RRUN_CONNECT_TIMEOUT` (15 s, was 5) and `MLW_CONNECT_TIMEOUT` (8 s for `rstat`, was 3) set the ssh connect timeouts.
- `rrun run --clean` (or `RRUN_AUTOCLEAN=1`): remove a job's work dir and wip ref after it ends; `rrun gc --older DUR --prefix REGEX [--on NAME|all] [--dry-run]`: remove finished jobs by age and name; `rrun clean`, `prune` and `gc` remove root-owned files through a throwaway root container (`RRUN_ROOT_IMAGE`) when plain `rm` fails.
- **Worker self-maintenance.** An hourly timer (`mlw-maintain.timer`) removes old job copies and, when disk is low, unused Docker cache. Settings: `/etc/mac-linux-worker/maintain.conf`; `maintain.sh --dry-run` shows what it would remove.
- `smartmontools` on the worker, for disk health (`sudo smartctl -H /dev/<disk>`).
- Setup guide: "Add another worker", "Choosing a worker", "Keeping workers healthy", "Upgrade an existing worker", and new troubleshooting rows.

### Changed
- `rrun clean`, `prune` and `gc` prune the shared bare repo with `--expire=2.hours.ago` instead of `now`, so another job's fresh unreferenced objects are not deleted.
- **Safer power.** The worker can sleep again (sleep targets are no longer masked). The closed lid is ignored only on the charger; on battery it suspends. An empty battery now ends in a clean shutdown.
- The command centre shows the version from `VERSION`.
- Re-running the worker setup upgrades an existing worker and is safe to repeat.

### Fixed
- A worker's disk filling up because every job kept a full project copy and Docker caches grew.
- A hard power-off at an empty battery that forced a manual disk check (fsck) at the next boot.
- A worker staying offline after a reboot because Wi-Fi connected only after someone logged in; it now connects at boot.
- A busy worker refusing SSH sessions (`Session open refused by peer`): `MaxSessions` is now 64.
- Sessions that never cleaned up their jobs: the docs and the skill now say to run `rrun clean NAME` after reading a result.

## [1.1.0] - unreleased

### Added
- **Claude Code plugin** with the `worker` skill (`/plugin marketplace add Muhammad-Arslan-Ahmad/mac-linux-worker`,
  then `/plugin install mac-linux-worker@mac-linux-worker`): everything an AI needs to set up and use the worker.
- A short front-page README; the full setup moved to `docs/SETUP.md` and the security model to `docs/security.md`.
- **Command centre** (`command-centre`, also opened by `wdash`): one local page for what is running, stuck,
  done and what needs you, per project, from a JSON config; plus a redesigned Resources tab. See
  `docs/command-centre.md`.
- Continuous integration on every pull request: ShellCheck for all scripts, a Python 3.9 check for
  `wdash`, image checks, a check that the README's setup-script checksum matches the tagged file, and
  automated tests (Bats) on Linux, against a throwaway Ubuntu worker over real SSH, and on macOS.
- Tests for `rrun` (files a job sees, exit codes, results, `ls`/`stop`/`clean`, refusing bad input),
  `rstat`, `wprobe`, `worker-ip`, `wtunnel` and `wdash`.
- `--version` for every tool and a `VERSION` file.
- One-line install of the Mac side: `mac/get.sh`.
- Release workflow: a GitHub Release with notes, the worker setup script and its SHA-256.
- Dependabot updates for the GitHub Actions used by CI.
- `SECURITY.md`, `CONTRIBUTING.md`, a code of conduct, issue and pull request templates.

### Fixed
- `wtunnel run` and `wtunnel status` now stop on a bad port number instead of retrying forever (found by the new tests).

### Changed
- `wtunnel` runs `ssh` from a fixed PATH in its login agent instead of a hard-coded path.
- Clearer `if` forms in `rrun` and `wtunnel` (ShellCheck SC2015).

## [1.0.0] - 2026-12-11

First public release: `rrun`, `rstat`, `wprobe`, `wdash`, `wtunnel`, `worker-ip`, the Claude Code
start-of-session check, `mac/install.sh` and `worker/worker-setup.sh`.
