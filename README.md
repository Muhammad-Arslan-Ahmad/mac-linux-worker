# mac-linux-worker

[![CI](https://github.com/Muhammad-Arslan-Ahmad/mac-linux-worker/actions/workflows/ci.yml/badge.svg)](https://github.com/Muhammad-Arslan-Ahmad/mac-linux-worker/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/Muhammad-Arslan-Ahmad/mac-linux-worker?sort=semver)](https://github.com/Muhammad-Arslan-Ahmad/mac-linux-worker/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Use a spare Linux laptop as extra muscle for your Mac.** Your Mac stays the place where you work:
editor, browser, Claude Code. Heavy jobs (builds, test suites, Docker services) run on the other laptop,
and the results come straight back. Claude Code is told about both machines and sends heavy work there
by itself.

<p align="center">
  <img src="docs/img/how-it-works.svg" alt="Animated diagram: the Mac sends code and a command to the worker laptop over SSH; logs, the exit code and results come back." width="900">
</p>

---

## Contents

- [What is this, in plain words?](#what-is-this-in-plain-words)
- [See it working](#see-it-working)
- [What you need](#what-you-need)
- [Setup, step by step](#setup-step-by-step) (about 30 minutes, once)
- [Everyday use](#everyday-use)
- [Command centre](docs/command-centre.md) (separate guide)
- [Run Docker services on the worker and use them from the Mac](#run-docker-services-on-the-worker-and-use-them-from-the-mac)
- [Tell Claude Code about the worker](#tell-claude-code-about-the-worker)
- [When something goes wrong](#when-something-goes-wrong)
- [Security](#security)
- [Uninstall](#uninstall)
- [Limits](#limits)
- [Contributing](#contributing)

---

## What is this, in plain words?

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

## See it working

**In the terminal** (real output, machine names hidden):

<p align="center">
  <img src="docs/img/terminal.svg" alt="Animated terminal: rstat shows both machines; rrun starts a job on the worker; rrun wait returns exit code 0; rrun log shows the job's output from the worker." width="900">
</p>

**In the dashboard** (`wdash`, recorded while a set of Docker services started on the worker):

<p align="center">
  <img src="docs/img/dashboard.gif" alt="The live dashboard: two cards with CPU, RAM, swap, load, memory pressure and disk for the Mac and the worker, and two line charts of CPU and RAM over the last six minutes." width="900">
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
| Power | | plugged in (it stays awake with the lid closed) |

Optional: Claude Code on the Mac, Docker on the worker (for services), Google Chrome (for the dashboard).

---

## Setup, step by step

The setup has three parts. Do them in order. Each step says what you should see; if you see something
else, stop and look at [When something goes wrong](#when-something-goes-wrong).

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
curl -fsSLO https://raw.githubusercontent.com/Muhammad-Arslan-Ahmad/mac-linux-worker/v1.0.0/worker/worker-setup.sh
echo "9ee27e12bc7c62bada49a1b2af9bf48a795c3ae0ccc4a4b828a5e288df523f56  worker-setup.sh" | sha256sum -c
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
4. keeps the laptop running with the lid closed (it tells you how to undo this);
5. creates two folders, `~/repos` and `~/jobs`, for the jobs;
6. if the Ubuntu firewall (ufw) is on, allows SSH from local networks.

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

**Step 7. Reboot the worker once**, so the "stay awake" setting takes effect.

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
*starts* a job. See [Security](#security) for `--trust`.

Open a **new** Terminal window so the PATH change applies.

**Step 13. Check everything:**

```bash
rstat
```

You should see two lines, `local ...` and `worker ...`, with processors, memory and disk for each.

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
| `rstat` | Live processors, CPU use, load, memory, swap, memory pressure and free disk for both machines. |
| `rrun run -n NAME -- COMMAND` | Runs `COMMAND` on the worker in a fresh copy of the current project. Prints the job name. |
| `rrun run -n NAME -r -- COMMAND` | The same, and saves the files the job creates or changes as a Git branch. |
| `rrun wait NAME` | Waits until the job ends and exits with the job's own exit code. |
| `rrun log NAME` / `rrun log NAME -f` | Shows the job's output / follows it live (Ctrl+C stops following, not the job). |
| `rrun fetch NAME` | Brings the branch from `-r` back to the Mac: `git diff HEAD...worker-results/NAME`. |
| `rrun ls` | All jobs on the worker: running, done (with exit code) or stopped. |
| `rrun stop NAME` / `rrun clean NAME` | Stops a job / deletes its files on the worker. |
| `command-centre` (or `wdash`) | Live command centre on http://127.0.0.1:8765: what is running, stuck, done and what needs you, for each project, plus a Resources tab. See the [command centre guide](docs/command-centre.md). |
| `wtunnel status` | Which worker ports are open on the Mac (see the next section). |
| `worker-ip` | Finds the worker again after its IP address changed (see [When something goes wrong](#when-something-goes-wrong)). |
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
- Several Macs can share one worker. Use job names that will not clash.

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
3. **Start the tunnel**, now and at every login:
   ```bash
   wtunnel install
   ```
   You should see each port with `-> worker:PORT ok`. If a port says `taken by ...`, a program on the Mac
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

New Claude Code sessions learn about the worker from `~/.claude/CLAUDE.md` (Step 14) and the
start-of-session check. For a session that was already open, paste this:

```text
This Mac has a Linux worker laptop for heavy jobs. Use it.
- Run `rstat` now to see live CPU and RAM for both machines. RAM is not pooled across machines.
- Run builds, test suites, typecheck, lint, bundling and any long or memory-heavy command on the
  worker, not locally: `rrun run -n <unique-job-name> -- bash -c '<commands>'`, then `rrun wait <name>`
  (exits with the job's exit code) and `rrun log <name>` (add -f to follow). Clean up with `rrun clean <name>`.
- A job runs in a fresh copy of the current repo, including uncommitted and untracked files, but not
  git-ignored ones (node_modules, .env files). For Node repos start the job with:
  `export PATH=/usr/local/bin:$PATH; npm ci && ...`
- `-r` saves files the job creates or changes to a branch; `rrun fetch <name>` brings it back for review.
- `rrun ls` lists all jobs on the worker (other sessions use it too, so pick unique names).
- Keep editing, git and quick commands local. Report the job name, exit code and timing when you use the worker.
```

---

## When something goes wrong

| What you see | What it means | What to do |
|---|---|---|
| `rstat` says `worker UNREACHABLE` | The worker is off, asleep, on another network, or its IP changed | Check it is on and on the same network, then run `worker-ip` (below). |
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
whose SSH key matches the saved `worker` fingerprint, updates only the worker's address in `~/.ssh/config`
(it keeps a backup next to it) and tests the connection. Other commands: `worker-ip find` (only print the
address), `worker-ip show` (the address in use now).

To stop it happening: in your router's settings, reserve the worker's address ("DHCP reservation" or
"static lease").

---

## Security

How the pieces are protected, and what you are trusting:

| Part | Protection |
|---|---|
| Mac → worker | SSH with your key only; password logins are turned off on the worker, and the setup warns if another setting keeps them on. |
| The worker's identity | Its fingerprint is checked once by you (Step 8) and every time by SSH afterwards. `worker-ip` only finds an address; the login still checks the fingerprint, so a look-alike machine just fails to connect. Keep SSH's host-key checking on (the default). |
| Your key | Protected by a passphrase kept in the macOS Keychain. Turn on FileVault (System Settings → Privacy & Security) so the disk is encrypted too. |
| Setup script | Published at a fixed version with its SHA-256 in this README; Node.js is installed only if its checksum list carries a valid Node.js release signature. |
| Dashboard | Listens on `127.0.0.1` only and answers only requests addressed to `127.0.0.1`/`localhost`, which blocks web pages that try to reach it through DNS tricks. It only shows numbers and job names. |
| Tunnel | Opens ports on the Mac's `127.0.0.1` only (never on the network), over SSH. |
| Claude Code | By default it may read numbers and logs without asking, but asks before it starts a job. |

**Things to know before you start:**

- **A job can run any command on the worker** as your worker user, so treat the worker like your Mac:
  only you should use it.
- **`bash mac/install.sh --trust`** lets Claude Code start jobs without asking. That is convenient, and it
  also means a mistaken or misled AI session can run commands on the worker without you seeing a prompt
  first. Use it only if you are comfortable with that.
- **What a job copies:** your project's tracked files and any untracked files that are **not** in
  `.gitignore`. Make sure secrets (`.env`, keys) are in `.gitignore`; otherwise a copy reaches the worker.
  `rrun clean` removes the job's files.
- **Stay awake:** the worker no longer sleeps with the lid closed, also on battery. Keep it plugged in and
  ventilated; the setup prints the command to undo this.
- **Firewall:** if ufw is on, the setup allows SSH from local address ranges. Those ranges also include
  café and hotel networks, so only take the worker onto networks you trust.

Found a security problem? Please open a private security advisory on this repository instead of a public issue.

---

## Uninstall

On the Mac:

```bash
wtunnel uninstall                                  # if you used the tunnel
rm ~/bin/{rstat,rrun,wprobe,wdash,worker-ip,wtunnel,worker-status.sh}
```

Then remove the `Host worker` block from `~/.ssh/config`, the `worker` line from `~/.ssh/known_hosts`
(`ssh-keygen -R worker`), the `~/bin` line from `~/.zshrc`, and the worker entries from
`~/.claude/settings.json` and `~/.claude/CLAUDE.md`.

On the worker:

```bash
sudo rm /etc/ssh/sshd_config.d/00-worker.conf /etc/systemd/logind.conf.d/lid.conf
sudo systemctl unmask sleep.target suspend.target hibernate.target hybrid-sleep.target
sudo systemctl reload ssh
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
[CONTRIBUTING.md](CONTRIBUTING.md) to run them yourself.

The first release was also tested by hand on a 2017 Intel MacBook Pro (macOS 13, 16 GB) with an Ubuntu 26.04 laptop (8 threads, 30 GiB) on home Wi-Fi:

- the setup script on a real worker (the Node.js signature check and the password-login check added since were tested separately on the same worker); key-only login; fingerprint match;
- jobs end to end: uncommitted and untracked files arrive, exit codes come back (`exit 7` gives `rrun wait` exit 7), `-r` results return with `rrun fetch`, `stop`, `ls` and `clean` work, and the Mac project's own Git state is untouched;
- a 60-second load test on the worker (all 8 threads at 100% and 12 GiB of memory) with the dashboard open;
- the tunnel with four Docker service ports (API gateway, database, mail viewer, web app) answering on the Mac's `localhost`;
- `worker-ip` finding the worker by its fingerprint in about ten seconds.

## Contributing

Issues and pull requests are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md) and the
[code of conduct](CODE_OF_CONDUCT.md). Changes are listed in [CHANGELOG.md](CHANGELOG.md). Security
problems: please report them privately, as [SECURITY.md](SECURITY.md) explains.

## License

[MIT](LICENSE)
