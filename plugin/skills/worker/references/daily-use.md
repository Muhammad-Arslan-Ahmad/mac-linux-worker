# Daily use

## Worker or local?

| Worker | Local |
|---|---|
| builds, bundling, test suites, typecheck, lint | editing files |
| long jobs, memory-heavy jobs | git, quick commands |
| Docker services (databases) | anything that needs git-ignored files or secrets |

Run `rstat` first when unsure. It shows live CPU, load, memory, swap, memory pressure and disk for the Mac and every worker; `LOW_DISK` marks a worker under 15% free. RAM is not pooled.

## Commands

| Command | Effect |
|---|---|
| `rstat` | Live numbers for every machine. |
| `rrun run --on auto -n NAME -- COMMAND` | Run `COMMAND` on the least busy worker in a fresh copy of the current project. `--on NAME` picks one; without `--on` it is the first worker in `machines.conf`. |
| `rrun run -n NAME -r -- COMMAND` | Same, and save created or changed files as a Git branch. |
| `rrun wait NAME` | Wait for the job. Exits with the job's exit code; 75 means the worker could not be reached (no result). |
| `rrun status NAME` | One word: `running`, `done exit=N`, `stopped` or `unknown(unreachable)` (exit 75). Use it to check a job without reading logs. |
| `rrun log NAME` / `rrun log NAME -f` | Show output / follow it (Ctrl+C stops following, not the job). |
| `rrun fetch NAME` | Bring the `-r` branch back. Review with `git diff HEAD...worker-results/NAME`. |
| `rrun ls` | All jobs on every worker: running, done with exit code, or stopped. |
| `rrun stop NAME` / `rrun clean NAME` | Stop a job / delete its files on the worker. |
| `rrun prune [--on NAME\|all] [--older HOURS]` | Delete the project copy of finished jobs older than 24 hours (default). |
| `command-centre` (or `wdash`) | Live page on http://127.0.0.1:8765. See [command-centre.md](command-centre.md). |
| `wtunnel status` | Worker ports open on the Mac. |
| `worker-ip [NAME]` | Find a worker after an IP change; `manage`, `refresh`, `set IP`, `show` keep its address list. |
| `<tool> --version` | Installed version of a tool. |

## Patterns

Node job (the `export` line selects the worker's Node 24; `node_modules` is not copied, so install it):

```bash
rrun run --on auto -n web-test-1 -- bash -c 'export PATH=/usr/local/bin:$PATH; npm ci && npm test'
rrun wait web-test-1; rrun log web-test-1 | tail -30
rrun clean web-test-1
```

Job that produces files:

```bash
rrun run --on auto -n web-build-1 -r -- bash -c 'export PATH=/usr/local/bin:$PATH; npm ci && npm run build'
rrun wait web-build-1 && rrun fetch web-build-1
git diff HEAD...worker-results/web-build-1
```

Rules:

- Use a unique name per job (project prefix plus purpose plus number). Run `rrun ls` first: other sessions and Macs share the worker.
- A job sees tracked and untracked files that are not git-ignored. It does not see `node_modules` or `.env` files. Never copy secrets over. If a job needs a secret, stop and ask the person.
- Run long jobs without waiting in the foreground: start with `rrun run`, then `rrun wait` or `rrun log -f`.
- Jobs keep running if the Mac sleeps. They stop if the worker restarts.
- The first job of a big project sends its full Git history once. Later jobs send only changes.
- Report: job name, exit code, time. ALWAYS run `rrun clean NAME` after reading the result; never leave job copies on a worker.
- The registry on the Mac remembers each job's worker, so `wait`, `log`, `stop`, `clean` and `fetch` need no `--on`. A name found on several workers is an error: add `--on NAME`.
- A worker with under 10% free disk is skipped by `--on auto`. If `rstat` shows `LOW_DISK`, run `rrun prune` and tell the person.
- A job can run any command as the worker user. Do not start destructive commands without the person's OK.
- `-m SIZE` (memory cap per job) is not tested on every setup.

## Docker services on the worker (wtunnel)

Services run on the worker. The Mac reaches them at the same `localhost:PORT`.

1. Start the services on the worker, listening on `127.0.0.1`. Example: `ssh worker 'cd ~/repos/PROJECT && docker compose up -d'`. Docker must be installed on the worker; install it only with the person's OK.
2. List the ports:
   ```bash
   mkdir -p ~/.config/mac-linux-worker
   echo 'PORTS="5432 8080"' > ~/.config/mac-linux-worker/tunnel.conf
   ```
   With several workers use `TUNNELS` instead: `machine:remote[=local]`, for example `TUNNELS="worker:5432 worker2:54321=55321"`. `TUNNELS` wins over `PORTS`; two entries may not share a Mac port.
3. Start the tunnel now and at every login: `wtunnel install`.
   Gate: each port prints `-> worker:PORT ok`. `taken by ...` means a Mac program uses the port: tell the person, stop that program with their OK, and the tunnel takes it within seconds.
4. Use `localhost:PORT` on the Mac. If a web app reads its backend address from `.env.local`, point it at `127.0.0.1` and the same ports.

Other commands: `wtunnel status`, `wtunnel stop`, `wtunnel start`, `wtunnel uninstall`. It reconnects after Wi-Fi changes, sleep and worker restarts. Ports bind to the Mac's `127.0.0.1` only. Log: `~/Library/Logs/wtunnel.log`.

## Prompt for other sessions

A Claude Code session that was open before setup does not know the worker. Paste this into it:

```text
This Mac has one or more Linux worker laptops for heavy jobs. Use them.
- Run `rstat` now to see live CPU and RAM for every machine (a worker marked LOW_DISK is nearly full). RAM is not pooled across machines.
- Run builds, test suites, typecheck, lint, bundling and any long or memory-heavy command on the
  worker, not locally: `rrun run --on auto -n <unique-job-name> -- bash -c '<commands>'` (`--on <name>` if I
  name a machine), then `rrun wait <name>` (exits with the job's exit code) and `rrun log <name>` (add -f to
  follow). Those follow-ups need no `--on`.
- Exit code 75 from `rrun` or `rstat --wait` means "worker unreachable": it is not a result. Never treat empty `rrun log`
  output as a pass; check `rrun status <name>` (`done exit=0`) first, and retry or tell me when it says `unknown(unreachable)`.
- After you have read a job's result, run `rrun clean <name>`. Never leave job copies on a worker; run
  `rrun prune` if `rstat` shows LOW_DISK.
- A job runs in a fresh copy of the current repo, including uncommitted and untracked files, but not
  git-ignored ones (node_modules, .env files). For Node repos start the job with:
  `export PATH=/usr/local/bin:$PATH; npm ci && ...`
- `-r` saves files the job creates or changes to a branch; `rrun fetch <name>` brings it back for review.
- `rrun ls` lists all jobs on every worker (other sessions use it too, so pick unique names).
- Never run `docker volume prune` or `docker system prune -a` on a worker, and never stop another session's running job.
- Keep editing, git and quick commands local. Report the job name, exit code and timing when you use the worker.
```
