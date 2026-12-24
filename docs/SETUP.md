# Setup guide

The full do-it-yourself guide to [mac-linux-worker](../README.md): setup, everyday use, Docker services,
troubleshooting and uninstall. The security model is in [security.md](security.md).

## Contents

- [About](#about)
- [How a job runs](#how-a-job-runs)
- [What you need](#what-you-need)
- [Setup, step by step](#setup-step-by-step) (about 30 minutes, once)
- [Everyday use](#everyday-use)
- [Add another worker](#add-another-worker)
- [Choosing a worker](#choosing-a-worker)
- [Keeping workers healthy](#keeping-workers-healthy)
- [Upgrade an existing worker](#upgrade-an-existing-worker)
- [Run Docker services on the worker and use them from the Mac](#run-docker-services-on-the-worker-and-use-them-from-the-mac)
- [Tell Claude Code about the worker](#tell-claude-code-about-the-worker)
- [Troubleshooting](#troubleshooting)
- [Uninstall](#uninstall)
- [Limits](#limits)
- [How it is tested](#how-it-is-tested)

---

## About

Think of a restaurant with a small kitchen. When it gets busy, the chef sends some dishes to a second
kitchen next door, gets them back finished, and keeps working. The customers (you) never walk next door.

- **Your Mac is the small kitchen.** You type, browse and talk to Claude Code there.
- **The Linux laptop is the kitchen next door** (we call it the **worker**). It has its own processor
  and memory.
- **A job** is anything slow or memory-hungry: `npm run build`, a test suite, a database in Docker.

With one command, `rrun`, a copy of your project (including the changes you have not committed) goes
to the worker, the command runs there, and you get the output, the exit code and, if you want, any files
it produced. Your own files on the Mac are never touched.

**What you get**

- The worker's processor and memory for heavy jobs, so your Mac stays fast.
- Live numbers for both machines (`rstat`) and a live dashboard with graphs (`wdash`).
- Docker services that run on the worker but answer on your Mac's `localhost`, as if they ran locally (`wtunnel`).
- Claude Code that knows the real size of both machines and uses the worker on its own.

**What you don't get**

- **One computer with both machines' memory.** A program can only use the memory of the machine it runs
  on. Joining two laptops into one big computer does not exist for ordinary laptops: network links are
  thousands of times slower than memory. This project does the useful thing instead: it runs each heavy
  job on the machine that has room for it.

---

## How a job runs

**In the dashboard** (`wdash`, recorded while a set of Docker services started on the worker):

<p align="center">
  <img src="img/dashboard.gif" alt="The live dashboard: two cards with CPU, RAM, swap, load, memory pressure and disk for the Mac and the worker, and two line charts of CPU and RAM over the last six minutes." width="900">
</p>

**What happens when you run a job:**

```mermaid
sequenceDiagram
    autonumber
    participant You as You / Claude Code (Mac)
    participant Mac as rrun (Mac)
    participant W as Worker laptop
    You->>Mac: rrun run -n tests -- npm test
    Mac->>Mac: snapshot of the project (your files are not changed)
    Mac->>W: git push of the snapshot (only what changed)
    Mac->>W: start "npm test" in a clean folder, inside tmux
    W-->>W: the job runs (keeps running if the Mac sleeps)
    You->>Mac: rrun wait tests
    Mac->>W: is it done?
    W-->>Mac: exit code 0
    You->>Mac: rrun log tests
    W-->>Mac: the full output
```

---

## What you need

| | Mac (main) | Linux laptop (worker) |
|---|---|---|
| System | macOS 12 or newer, Intel or Apple silicon | Ubuntu 22.04 or newer (tested on 26.04) |
| Network | the same Wi-Fi or wired network as the worker | the same network as the Mac |
| Software | Git, Python 3 (both come with the Xcode Command Line Tools) | nothing: the setup script installs what it needs |
| Access | your normal user account | an account with `sudo`, for one setup step |
| Power | | plugged in (with the lid closed it keeps running only on the charger) |

Optional: Claude Code on the Mac, Docker on the worker (for services), Google Chrome (for the dashboard).

---

## Setup, step by step

The setup has three parts. Do them in order. Each step says what you should see; if you see something
else, stop and look at [Troubleshooting](#troubleshooting).

```mermaid
flowchart LR
    A["Part 1 · Mac<br/>download the project<br/>make a key"] --> B["Part 2 · Worker<br/>run the setup script<br/>(one sudo step)"]
    B --> C["Part 3 · Mac<br/>add the worker<br/>install the tools"]
    C --> D["Check<br/>rstat · rrun · wdash"]
```

### Part 1: on the Mac

**Step 1. Open Terminal** (Applications → Utilities → Terminal) and download this project:

```bash
mkdir -p ~/src && cd ~/src
git clone https://github.com/Muhammad-Arslan-Ahmad/mac-linux-worker.git
cd mac-linux-worker
```

You should see: a new folder `~/src/mac-linux-worker`.

> **Shortcut:** `mac/get.sh` downloads the newest release and installs the Mac tools in one go (it does
> Step 1 and Step 12 for you; you still do the key, the worker and the connection). Read it first, then:
> `curl -fsSL https://raw.githubusercontent.com/Muhammad-Arslan-Ahmad/mac-linux-worker/main/mac/get.sh | bash`

**Step 2. Make a key for the worker.** A key is how the Mac proves who it is, instead of a password.

```bash
ssh-keygen -t ed25519 -f ~/.ssh/worker_ed25519 -C "mac-to-worker"
```

When it asks for a passphrase, **type one** and remember it. Then save it in the macOS Keychain, so you
never have to type it again:

```bash
ssh-add --apple-use-keychain ~/.ssh/worker_ed25519
```

You should see: `Identity added: ...worker_ed25519`.

**Step 3. Show the public half of the key.** You will need it in Part 2. It is safe to share; the
private half never leaves the Mac.

```bash
cat ~/.ssh/worker_ed25519.pub
```

You should see one line starting with `ssh-ed25519`. Keep this window open.

### Part 2: on the worker (Linux laptop)

**Step 4. Connect the worker to the same network as the Mac**, plug it in, and open a terminal
(Ctrl+Alt+T on Ubuntu).

**Step 5. Download the setup script and check it.** The second line checks that the file is exactly the
published version, letter for letter, before you run it with administrator rights.

```bash
curl -fsSLO https://raw.githubusercontent.com/Muhammad-Arslan-Ahmad/mac-linux-worker/v1.2.0/worker/worker-setup.sh
echo "f9b0a5284f93abe0e34828e966312bf2cee4f4020577e646708686179d2cfe6d  worker-setup.sh" | sha256sum -c
```

You should see: `worker-setup.sh: OK`. If it says `FAILED`, do not run the script.

**Step 6. Run it**, pasting the line from Step 3 between the quotes:

```bash
sudo MAINKEY='ssh-ed25519 AAAA...paste the whole line here...' bash worker-setup.sh
```

It asks for your password once and takes about five minutes. It:

1. installs SSH, Git, tmux and Avahi (so the Mac can find the worker by name);
2. installs Node.js 24 from nodejs.org, after checking its signature and checksum;
3. allows the Mac's key, then **turns off password logins** (only the key works from now on);
4. keeps the laptop running with the lid closed while it is on the charger (on battery the lid suspends it; an empty battery shuts it down cleanly);
5. creates two folders, `~/repos` and `~/jobs`, for the jobs;
6. if the Ubuntu firewall (ufw) is on, allows SSH from local networks;
7. makes Wi-Fi connect at boot (before anyone logs in), allows 64 SSH sessions, and installs `smartmontools` (disk health);
8. installs an hourly maintenance timer that deletes old job copies and unused Docker cache (see [Keeping workers healthy](#keeping-workers-healthy)).

At the end it prints five lines, for example:

```text
worker user:   alex
worker name:   worker-laptop.local
worker IPs:    192.0.2.24 ...
ssh host key:  256 SHA256:AbC...xyz root@worker-laptop (ED25519)
system:        Ubuntu 26.04 LTS, 8 cores, 30 GiB RAM, node v24.x
```

Write these down (a photo is fine). The **ssh host key** is the worker's fingerprint: in Part 3 the Mac
checks it, so it can never be tricked into talking to a different machine.

**Step 7. Reboot the worker once**, so the power settings take effect.

### Part 3: back on the Mac

**Step 8. Check the worker's fingerprint.** Replace `ADDRESS` with the worker name from Step 6
(for example `worker-laptop.local`) or, if the name does not work, the first IP address.

```bash
ssh-keyscan -t ed25519 ADDRESS 2>/dev/null | ssh-keygen -lf -
```

You should see the **same** `SHA256:...` text as the worker printed. If it differs, stop: you are not
talking to your worker.

**Step 9. Save that fingerprint under the name `worker`:**

```bash
ssh-keyscan -t ed25519 ADDRESS 2>/dev/null | sed 's/^[^ ]*/worker/' >> ~/.ssh/known_hosts
```

**Step 10. Tell SSH how to reach the worker.** Open the SSH settings file in TextEdit:

```bash
touch ~/.ssh/config && open -e ~/.ssh/config
```

Add this at the end, with your worker's address and user from Step 6, then save:

```text
Host worker
  HostName ADDRESS
  User WORKER_USER
  IdentityFile ~/.ssh/worker_ed25519
  IdentitiesOnly yes
  AddKeysToAgent yes
  UseKeychain yes
  HostKeyAlias worker
  ControlMaster auto
  ControlPath ~/.ssh/cm-%C
  ControlPersist 10m
  ServerAliveInterval 15
```

What the lines mean: `worker` is a short name for the laptop; `HostKeyAlias worker` ties it to the
fingerprint you saved, so a new IP address later needs no new check; the `Control...` lines reuse one
connection, which makes every command fast.

**Step 11. Test it:**

```bash
ssh worker 'hostname; nproc; free -h | head -2'
```

You should see the worker's name, its number of processors and its memory, **without** a password question.

**Step 12. Install the tools:**

```bash
bash mac/install.sh
```

It puts the tools in `~/bin`, adds `~/bin` to your PATH, and, if you use Claude Code, adds a
start-of-session check and a few permission rules (your old settings are backed up first). By default
Claude Code may *look* without asking (`rstat`, `rrun ls`, `rrun log`, `rrun wait`) but asks you before it
*starts* a job. See [Security](security.md) for `--trust`.

Open a **new** Terminal window so the PATH change applies.

**Step 13. Check everything:**

```bash
rstat
```

You should see two lines, `local ...` and `worker ...`, with processors, memory and disk for each (with more workers, one line per worker).

```bash
cd ~/src/mac-linux-worker
rrun run -n first -- bash -c 'hostname; nproc; echo hello from the worker'
rrun wait first && rrun log first
rrun clean first
```

You should see the worker's name in the log and `finished with exit code 0`.

```bash
wdash
```

Your browser opens the live dashboard at http://127.0.0.1:8765. Press Ctrl+C in Terminal to stop it.

**Step 14 (Claude Code users). Tell Claude the facts.** Add this to `~/.claude/CLAUDE.md` (create the
file if it does not exist), with your numbers:

```markdown
## Machines (facts)
- local: this Mac, N cores, N GB RAM, runs Claude Code.
- worker (ssh alias "worker", same network): N cores, N GB RAM, Ubuntu, Node 24 in /usr/local/bin.
- RAM is NOT pooled: one process can use at most the RAM of the machine it runs on.
- `rstat` prints live numbers for both machines; the start-of-session check prints them too.
- Heavy work (builds, test suites, long or memory-hungry jobs) runs on the worker with
  `rrun run -n NAME -- COMMAND`, then `rrun wait NAME` and `rrun log NAME`. A job gets the repo's
  tracked and untracked files but not git-ignored ones (node_modules, .env files), so Node jobs start with
  `npm ci`. Light edits, git and quick commands run locally.
```

Restart Claude Code. Setup is done.

---

## Everyday use

| Command | What it does |
|---|---|
| `rstat` | Live processors, CPU use, load, memory, swap, memory pressure and free disk: one line for the Mac and one per worker (`LOW_DISK` below 15% free). `rstat --wait [--timeout 300] [--on NAME]` blocks until the workers answer (exit 75 on timeout). |
| `rrun run -n NAME -- COMMAND` | Runs `COMMAND` on a worker in a fresh copy of the current project. Prints the job name. `--on NAME` or `--on auto` picks the worker. |
| `rrun run -n NAME -r -- COMMAND` | The same, and saves the files the job creates or changes as a Git branch. |
| `rrun wait NAME` | Waits until the job ends and exits with the job's own exit code. Rides out a short drop of the worker (`RRUN_WAIT_GRACE`, 180 s), then exits 75. |
| `rrun status NAME` | Prints one of `running`, `done exit=N`, `stopped`, `unknown(unreachable)`. Exit 0, or 75 for the last. |
| `rrun log NAME` / `rrun log NAME -f` | Shows the job's output / follows it live (Ctrl+C stops following, not the job). |
| `rrun fetch NAME` | Brings the branch from `-r` back to the Mac: `git diff HEAD...worker-results/NAME`. |
| `rrun ls` | All jobs on every worker: running, done (with exit code) or stopped. |
| `rrun stop NAME` / `rrun clean NAME` | Stops a job / deletes its files on the worker. Root-owned files left by test containers are removed through a throwaway root container (`RRUN_ROOT_IMAGE`, default `alpine:latest`) only when plain `rm` fails; `clean`, `prune` and `gc` do this, only inside `~/jobs`, and no images or volumes are touched. |
| `rrun run --clean ...` (or `RRUN_AUTOCLEAN=1`) | After the job ends and its `-r` branch is saved, deletes the job's work folder and `wip` ref. The log, exit code and command stay. Off by default. |
| `rrun prune` | Deletes the project copy of every finished job older than 24 hours, on all workers. |
| `rrun gc --older 2h --prefix '^vtd-' [--on NAME\|all] [--dry-run]` | Deletes only FINISHED jobs (this Mac's, plus the old layout) older than the age (`30m`, `2h`, `7d`) whose name matches the regex, on all workers or one. Both options are required. An unreachable worker prints `UNREACHABLE` and the command exits 75. |
| `command-centre` (or `wdash`) | Live command centre on http://127.0.0.1:8765: what is running, stuck, done and what needs you, for each project, plus a Resources tab. See the [command centre guide](command-centre.md). |
| `wtunnel status` | Which worker ports are open on the Mac (see the next section). |
| `worker-ip [NAME]` | Finds the worker again after its IP address changed; `manage`, `refresh`, `set IP`, `show` keep its address list (see [Worker addresses](#worker-addresses)). |
| `<tool> --version` | Prints the installed version of any of the tools. |

**A typical Node.js job:**

```bash
rrun run -n test -- bash -c 'export PATH=/usr/local/bin:$PATH; npm ci && npm test'
rrun wait test; rrun log test | tail -30
```

`node_modules` is not copied (it is git-ignored), so the job installs it; npm's cache stays on the worker,
so later installs are quick. The `export PATH=...` line makes sure the Node 24 that the setup installed is
used, even if the worker has another Node somewhere else.

Good to know:

- Jobs keep running if the Mac sleeps or leaves the network; they stop if the worker restarts.
- The first job of a big project sends its whole Git history once (for example 650 MB took about 80
  seconds over Wi-Fi); later jobs send only what changed.
- Several Macs can share one worker. Each Mac keeps its jobs in its own folder, but job names must still be
  unique per worker: `rrun` refuses a name that is already in use.
- Run `rrun clean NAME` once you have read a job's result. A job copy holds the whole project and fills the disk.

---

## Add another worker

A second (or third) Linux laptop works exactly like the first. Names below are examples: `worker2` is the
new one.

1. **On the new laptop:** do [Part 2](#part-2-on-the-worker-linux-laptop) again (Steps 4 to 7) with the same
   public key from Step 3. Write down its address, user and `ssh host key` line.
2. **On the Mac, check the fingerprint** (as in Step 8) and **save it under the new name** (as in Step 9):
   ```bash
   ssh-keyscan -t ed25519 ADDRESS 2>/dev/null | ssh-keygen -lf -
   ssh-keyscan -t ed25519 ADDRESS 2>/dev/null | sed 's/^[^ ]*/worker2/' >> ~/.ssh/known_hosts
   ```
   The first line must show the same `SHA256:...` text the new laptop printed.
3. **Add a block** to `~/.ssh/config` (same key as the first worker, its own `HostKeyAlias`):
   ```text
   Host worker2
     HostName ADDRESS
     User WORKER_USER
     IdentityFile ~/.ssh/worker_ed25519
     IdentitiesOnly yes
     AddKeysToAgent yes
     UseKeychain yes
     HostKeyAlias worker2
     ControlMaster auto
     ControlPath ~/.ssh/cm-%C
     ControlPersist 10m
     ServerAliveInterval 15
   ```
4. **List the workers** in `~/.config/mac-linux-worker/machines.conf`. The first name is the default:
   ```bash
   mkdir -p ~/.config/mac-linux-worker
   echo 'WORKERS="worker worker2"' > ~/.config/mac-linux-worker/machines.conf
   ```
5. **Check:**
   ```bash
   rstat
   rrun run --on worker2 -- hostname
   ```
   `rstat` shows one line for the Mac and one per worker. The job prints the new laptop's name.

`machines.conf` must stay one plain line `WORKERS="a b c"` of ssh aliases: no variables, no `+=`, no `user@host`.
The command centre reads the file as text, not as a shell script.

Without a `machines.conf` the Mac uses one worker called `worker`. Add the new worker to the Claude Code
facts in `~/.claude/CLAUDE.md` too (its cores and RAM).

---

## Choosing a worker

| You type | What happens |
|---|---|
| `rrun run -n NAME -- CMD` | Runs on the first worker in `machines.conf`. |
| `rrun run --on worker2 -n NAME -- CMD` | Runs on that worker. |
| `rrun run --on auto -n NAME -- CMD` | Asks every worker, drops unreachable ones and ones with under 10% free disk, then picks the lowest load per core (more free RAM breaks a tie). It prints the choice. |

`rrun` remembers which worker each job runs on (a small list on the Mac), so `rrun wait`, `log`, `stop`,
`clean` and `fetch` need no `--on`. If the list has no entry, `rrun` asks every worker; a name found on
several workers is an error that asks for `--on`. `rrun ls` lists the jobs of every worker, with the
worker's name in the first column.

---

## Keeping workers healthy

**What the worker does by itself.** Setup installs an hourly timer. Each run:

1. deletes the project copy (`work/`) of finished jobs older than 24 hours (the log and exit code stay) and
   runs `git worktree prune` in the project repos;
2. if free disk is under 15%, also clears unused Docker build cache, stopped containers and dangling images;
3. if free disk is still under 10%, deletes finished job copies older than 6 hours.

It never touches running jobs, Docker volumes or anything outside `~/jobs` and `~/repos`.

**See it work** (on the worker, or `ssh worker ...`):

```bash
systemctl status mlw-maintain.timer
journalctl -t mlw-maintain -n 5
/usr/local/lib/mac-linux-worker/maintain.sh --dry-run
```

The journal line reads `removed N job copies, docker pruned yes|no, free X%`; `--dry-run` lists what the
next run would remove and removes nothing.

**Change the limits** in `/etc/mac-linux-worker/maintain.conf` (needs `sudo`): `KEEP_HOURS=24`,
`LOW_FREE_PCT=15`, `CRIT_FREE_PCT=10`, `DOCKER_PRUNE=yes`.

**Clean on demand** from the Mac: `rrun prune` (all workers, copies older than 24 hours),
`rrun prune --on worker2 --older 2`.

**Alerts.** `rstat` adds `LOW_DISK` to a worker under 15% free. The [command centre](command-centre.md)
warns under 15% and goes critical under 10%, and also warns when a worker is plugged in but not charging
(check the charger) or running on a low battery.

**Disk health:** `sudo smartctl -H /dev/<disk>` on the worker (find the disk with `lsblk`). `PASSED` is good.

**Power habits:**

- Keep workers plugged in and ventilated.
- Shut a worker down with `sudo poweroff`; never hold the power button. A hard power-off can leave the disk
  needing a repair at the next boot (see [Troubleshooting](#troubleshooting)).

---

## Upgrade an existing worker

Re-run Step 5 and Step 6 on the worker (the pinned download and checksum lines, then the `sudo MAINKEY=...`
line, with the same public key). The setup is safe to repeat. It adds the maintenance timer and the newer
power, Wi-Fi and SSH settings, and leaves your jobs alone. Reboot once afterwards. On the Mac, update the
tools with `bash mac/install.sh` from the newest release.

---

## Run Docker services on the worker and use them from the Mac

Databases and other services in Docker are often what fills a Mac's memory. You can run them on the
worker and still reach them at the **same `localhost` addresses** on the Mac, so your browser, scripts and
database tools work unchanged.

```mermaid
flowchart LR
    subgraph Mac
      B["browser · scripts · psql"] -->|localhost:5432| T["wtunnel<br/>(always on)"]
    end
    subgraph Worker
      D[("Docker services<br/>listening on 127.0.0.1")]
    end
    T -- "encrypted SSH" --> D
```

1. **Start the services on the worker**, as you would on the Mac (for example `docker compose up -d` in
   a checkout of your project there). Make sure they listen on `127.0.0.1` on the worker.
2. **List the ports** the Mac should see, in `~/.config/mac-linux-worker/tunnel.conf`:
   ```bash
   mkdir -p ~/.config/mac-linux-worker
   echo 'PORTS="5432 8080"' > ~/.config/mac-linux-worker/tunnel.conf
   ```
   With several workers, name the worker for each port, as `worker:PORT` or `worker:PORT=LOCALPORT`
   (a different port on the Mac, so two workers can both run a database on 54321):
   ```bash
   echo 'TUNNELS="worker:5432 worker2:54321=55321"' > ~/.config/mac-linux-worker/tunnel.conf
   ```
   `TUNNELS` wins if both are set, and two entries may not use the same Mac port.
3. **Start the tunnel**, now and at every login:
   ```bash
   wtunnel install
   ```
   You should see each port with `-> worker:PORT ok` (`localhost:55321 -> worker2:54321` for a mapped one). If a port says `taken by ...`, a program on the Mac
   already uses it: stop that program (for example the same service in Docker on the Mac) and the tunnel
   picks the port up within seconds.
4. **Use the services** at `localhost:PORT` on the Mac, exactly as before.

`wtunnel status` shows the state, `wtunnel stop` / `wtunnel start` pause and resume it, `wtunnel uninstall`
removes it. It reconnects by itself after Wi-Fi changes, sleep, or a worker restart. The ports are opened
on the Mac's `127.0.0.1` only: other devices on the network cannot use them.

If your project's web app reads its backend address from a settings file (for example `.env.local`),
point it at `127.0.0.1` and the same ports, and it uses the worker's services too.

---

## Tell Claude Code about the worker

New Claude Code sessions learn about the workers from `~/.claude/CLAUDE.md` (Step 14) and the
start-of-session check. For a session that was already open, paste this:

```text
This Mac has one or more Linux worker laptops for heavy jobs. Use them.
- Run `rstat` now to see live CPU and RAM for every machine (a worker marked LOW_DISK is nearly full).
  RAM is not pooled across machines.
- Run builds, test suites, typecheck, lint, bundling and any long or memory-heavy command on a
  worker, not locally: `rrun run --on auto -n <unique-job-name> -- bash -c '<commands>'` (`--on <name>` if I
  name a machine), then `rrun wait <name>` (exits with the job's exit code) and `rrun log <name>` (add -f to
  follow). Those follow-ups need no `--on`.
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

---

## Troubleshooting

| What you see | What it means | What to do |
|---|---|---|
| `rstat` says `worker UNREACHABLE` | The worker is off, asleep, on another network, or its IP changed | Check it is on and on the same network, then run `worker-ip NAME` (below). |
| `rrun: worker unreachable: NAME` (exit 75), or `worker-connect: NAME unreachable (tried: ...)` | Worker unreachable after an address change: none of the listed addresses answers | Run `worker-ip NAME` (finds it by its key and puts the address first), or `worker-ip NAME set IP` with the address from `hostname -I` on the worker. If the entry is not managed yet: `worker-ip NAME manage`. See [Worker addresses](#worker-addresses). |
| A worker stays offline after a reboot | Wi-Fi only connected after someone logged in | Re-run the setup (it fixes this), or on the worker: `sudo nmcli con modify "<wifi>" connection.autoconnect yes connection.permissions ''` (find the name with `nmcli con show`). |
| A job fails with "No space left on device", or `rstat` shows `LOW_DISK` | The worker's disk is full | `rrun prune --older 0` from the Mac. On the worker, `df -h /` and `docker system df`. If Docker holds the space, `docker builder prune -f`. Never run `docker volume prune` without checking what is in the volumes: databases live there. |
| The worker stops at `(initramfs)` and says "requires a manual fsck" | It lost power without shutting down | At the worker's keyboard: `fsck -y /dev/<root>` (the device named in the message), repeat until it reports clean, then `exit` (or `reboot -f`). Next time use `sudo poweroff`. |
| The command centre says "plugged in but not charging" | The charger or its cable is faulty, or the battery is worn | Check the charger and cable; the worker needs power to stay up. |
| `ssh` says `Session open refused by peer` or `ControlSocket ... already exists` | The worker allows too few SSH sessions at once, or a dropped connection left a dead shared socket | `rrun` and `rstat` now remove a dead shared socket themselves before they connect. For plain `ssh`: `ssh -O exit NAME`. If it persists, re-run the setup on the worker (it sets `MaxSessions 64`). |
| `ssh worker` asks for a password | The key is not being used | Run `ssh-add --apple-use-keychain ~/.ssh/worker_ed25519`; check the `IdentityFile` line. |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` | The worker was reinstalled, or another machine answers at its address | Do not continue. Compare fingerprints on the worker itself (`ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`). If it really is your reinstalled worker: `ssh-keygen -R worker`, then Steps 8–9. |
| `rrun: command not found` | `~/bin` is not on PATH yet | Open a new Terminal window. |
| A job shows `stopped` with no exit code | The worker restarted during the job | Start the job again. |
| `wtunnel status` says `taken by ...` | A Mac program uses that port | Stop it; the tunnel takes over within seconds. Details: `~/Library/Logs/wtunnel.log`. |
| Locked out of the worker over SSH | Key problem after setup | At the worker's own keyboard: `sudo rm /etc/ssh/sshd_config.d/00-worker.conf && sudo systemctl reload ssh` (passwords work again), fix, re-run the setup. |

### The worker's IP address changed

Home routers sometimes give a laptop a new address after a restart or a few days away. The fix takes one command:

```mermaid
flowchart TD
    A["rstat: worker UNREACHABLE"] --> B{"Worker on, awake,<br/>same network?"}
    B -- no --> C["Turn it on / connect it"] --> A
    B -- yes --> D["Mac: worker-ip"]
    D --> E{"Found?"}
    E -- yes --> F["~/.ssh/config updated<br/>rstat works again"]
    E -- no --> G["Worker: hostname -I<br/>Mac: worker-ip set NEW_IP"] --> F
```

`worker-ip` first tries the current address, then scans your network (about ten seconds) for the machine
whose SSH key matches the saved fingerprint, updates only the worker's address in `~/.ssh/config`
(it keeps a backup next to it) and tests the connection. Other commands: `worker-ip find` (only print the
address), `worker-ip show` (the address in use now). With several workers add the name: `worker-ip worker2`, `worker-ip worker2 find`.

To stop it happening: in your router's settings, reserve the worker's address ("DHCP reservation" or
"static lease").

### Worker addresses

One worker can have several addresses: a LAN address that DHCP or Wi-Fi roaming changes, an address on a
private network (`100.64.0.0/10`, for example a VPN-style service) that only some shells on the Mac can reach, and a
`<hostname>.local` name. Instead of one `HostName`, the Mac keeps a list per worker.

1. `worker-ip NAME manage` edits only the `Host NAME` block in `~/.ssh/config`: it removes any `ProxyCommand` line(s)
   (printing them), adds `ProxyCommand worker-connect %n %p   # managed by worker-ip`, keeps every other line
   (`User`, `HostKeyAlias`, `ControlMaster`, `ControlPersist` ...) and saves a private backup first. If the old
   ProxyCommand or `HostName` contained IPv4 addresses, they seed the list in order, with `100.64.0.0/10` addresses last.
2. `worker-connect NAME PORT` (run by ssh) reads `~/.config/mac-linux-worker/addresses/NAME`. Without that file it uses the
   entry's `HostName`. It checks each address with a short TCP probe (`MLW_PROBE_TIMEOUT`, default 2 seconds), connects to the first that
   answers and moves it to the front of the list. If none answers it prints `worker-connect: NAME unreachable (tried: ...)`
   and ssh fails with 255. The host key is still checked against `HostKeyAlias`.
3. `worker-ip NAME refresh` runs `ssh NAME` once, reads `hostname` and the global addresses (Docker and bridge interfaces left out),
   and merges them: the address that works first, new LAN addresses next, `100.x` and `.local` last, no duplicates, at most 8.
   `rrun` and `rstat` do this in the background after a good connect, at most every 10 minutes per worker.
4. `worker-ip NAME set IP` puts `IP` first (a managed entry keeps its `HostName`; an unmanaged one gets `HostName IP` as before),
   `worker-ip NAME show` prints the list, `worker-ip NAME find` still scans the network by host key and puts the address it finds first.

`rrun` exit codes: 75 means "worker unreachable, no result" (`rrun: worker unreachable: NAME` on stderr); `rrun wait` first retries for
`RRUN_WAIT_GRACE` seconds (default 180) so an address change does not lose the wait. Timeouts: `RRUN_CONNECT_TIMEOUT` (default 15 s) for `rrun`,
`MLW_CONNECT_TIMEOUT` (default 8 s) for `rstat`. A dead shared ssh connection (`ControlMaster` socket) is removed before each `rrun` or `rstat` command.

---

## Uninstall

On the Mac:

```bash
wtunnel uninstall                                  # if you used the tunnel
rm ~/bin/{rstat,rrun,wprobe,wdash,command-centre,worker-ip,worker-connect,wtunnel,worker-status.sh}
```

Then remove the `Host worker` block (and any `Host worker2` blocks) from `~/.ssh/config`, the `worker` line from `~/.ssh/known_hosts`
(`ssh-keygen -R worker`), the `~/bin` line from `~/.zshrc`, and the worker entries from
`~/.claude/settings.json` and `~/.claude/CLAUDE.md`.

On the worker:

```bash
sudo rm /etc/ssh/sshd_config.d/00-worker.conf /etc/systemd/logind.conf.d/lid.conf
sudo systemctl disable --now mlw-maintain.timer
sudo rm -rf /usr/local/lib/mac-linux-worker /etc/mac-linux-worker /etc/systemd/system/mlw-maintain.*
sudo systemctl reload ssh
sudo systemctl unmask sleep.target suspend.target hibernate.target hybrid-sleep.target   # only needed for workers set up before 1.2.0
rm -rf ~/jobs ~/repos        # the job folders and project copies
```

Remove the Mac's line from `~/.ssh/authorized_keys` on the worker as well.

---

## Limits

- Memory is not shared between the machines; each job uses the worker's memory only.
- Both machines must be on the same network. To reach the worker from anywhere, put both on a private
  network service such as Tailscale or NetBird and use that address in `~/.ssh/config`.
- Jobs do not survive a worker restart.
- `rrun run -m SIZE` (a memory cap for one job) relies on systemd user sessions and is not tested on every setup.

## How it is tested

Every pull request runs ShellCheck on all scripts and the test suite in `tests/` (Bats): on Linux against
a throwaway Ubuntu worker container over real SSH, and on macOS for the Mac-side tools. See
[CONTRIBUTING.md](../CONTRIBUTING.md) to run them yourself.

The first release was also tested by hand on a 2017 Intel MacBook Pro (macOS 13, 16 GB) with an Ubuntu 26.04 laptop (8 threads, 30 GiB) on home Wi-Fi:

- the setup script on a real worker (the Node.js signature check and the password-login check added since were tested separately on the same worker); key-only login; fingerprint match;
- jobs end to end: uncommitted and untracked files arrive, exit codes come back (`exit 7` gives `rrun wait` exit 7), `-r` results return with `rrun fetch`, `stop`, `ls` and `clean` work, and the Mac project's own Git state is untouched;
- a 60-second load test on the worker (all 8 threads at 100% and 12 GiB of memory) with the dashboard open;
- the tunnel with four Docker service ports (API gateway, database, mail viewer, web app) answering on the Mac's `localhost`;
- `worker-ip` finding the worker by its fingerprint in about ten seconds.
