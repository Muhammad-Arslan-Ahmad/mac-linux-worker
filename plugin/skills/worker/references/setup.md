# Setup (once, about 30 minutes)

Needs: a Mac (macOS 12+, Git and Python 3 from the Xcode Command Line Tools) and an Ubuntu 22.04+ laptop on the same network, plugged in, with a user that has `sudo`.

Legend: AI = you do it. PERSON = ask the person, wait, then check the gate.

## Part 1: the tools and the key (Mac)

### 1.1 AI: get the tools at the newest release

Do not point at files outside this plugin. Clone the repo at the newest release tag:

```bash
TAG=$(curl -fsSL https://api.github.com/repos/Muhammad-Arslan-Ahmad/mac-linux-worker/releases/latest | python3 -c 'import json,sys; print(json.load(sys.stdin)["tag_name"])')
echo "$TAG"
mkdir -p ~/src && git -c advice.detachedHead=false clone --depth 1 --branch "$TAG" https://github.com/Muhammad-Arslan-Ahmad/mac-linux-worker.git ~/src/mac-linux-worker
```

Gate: `~/src/mac-linux-worker/mac/install.sh` exists. Tag format is `vX.Y.Z`.

Alternative that does 1.1 and 1.4 in one go: read `mac/get.sh` first, then run it (`bash ~/src/mac-linux-worker/mac/get.sh`). It installs into `~/.local/share/mac-linux-worker/<version>`.

### 1.2 Create the key. The PASSPHRASE is the person's choice.

Ask the person to choose:

- (a) They run this themselves in Terminal and type a passphrase at the prompt: `ssh-keygen -t ed25519 -f ~/.ssh/worker_ed25519 -C "mac-to-worker"`, then `ssh-add --apple-use-keychain ~/.ssh/worker_ed25519`. Recommended.
- (b) They explicitly agree to no passphrase, and confirm FileVault is on (`fdesetup status` prints `FileVault is On.`). Then you run: `ssh-keygen -t ed25519 -N "" -f ~/.ssh/worker_ed25519 -C "mac-to-worker"`.

Never choose for them. Never read or print `~/.ssh/worker_ed25519` (the private file).

Gate: `cat ~/.ssh/worker_ed25519.pub` prints one line starting with `ssh-ed25519`.

### 1.3 AI: prepare the worker command

Read the public key and build this one line. Hand it to the person in a code block:

```bash
curl -fsSLO https://raw.githubusercontent.com/Muhammad-Arslan-Ahmad/mac-linux-worker/v1.2.0/worker/worker-setup.sh
echo "f9b0a5284f93abe0e34828e966312bf2cee4f4020577e646708686179d2cfe6d  worker-setup.sh" | sha256sum -c
sudo MAINKEY='ssh-ed25519 AAAA...whole public key line...' bash worker-setup.sh
```

The first two lines download the script from the fixed tag `v1.2.0` and check its SHA-256. The script must print `worker-setup.sh: OK`. On `FAILED` the person must not run it.

### 1.4 AI: install the Mac tools

```bash
bash ~/src/mac-linux-worker/mac/install.sh
```

It copies tools to `~/bin`, adds `~/bin` to PATH in `~/.zshrc`, and edits `~/.claude/settings.json` (a session-start check and permission rules; old settings are backed up). Claude Code may refuse to let you edit its own permission settings. If it does, give the person the command and ask them to run it in Terminal.

Default: Claude may look without asking (`rstat`, `rrun ls`, `rrun log`, `rrun wait`) and asks before starting a job. `--trust` lets Claude start jobs without asking. Never pass `--trust` unless the person asks for it by name.

Gate: `ls ~/bin/rrun ~/bin/rstat` lists both. Tell the person to open a new Terminal window.

## Part 2: the worker (PERSON)

Ask the person to do these on the worker laptop. Keep them short.

1. Connect it to the same network as the Mac, plug it in, open a terminal (Ctrl+Alt+T).
2. Paste and run the command from 1.3. It asks for the sudo password once and takes about five minutes. It installs SSH, Git, tmux, Avahi and Node.js 24 (signature and checksum checked), allows the Mac's key, turns off password logins, keeps the laptop running with the lid closed while on the charger (on battery the lid suspends it; an empty battery shuts it down cleanly), makes Wi-Fi connect at boot, allows 64 SSH sessions, installs `smartmontools` and an hourly maintenance timer (deletes old job copies and unused Docker cache), creates `~/repos` and `~/jobs`, and allows SSH through ufw if ufw is on.
3. It prints five lines. Ask the person to read them out or send a photo:

```text
worker user:   <user>
worker name:   <name>.local
worker IPs:    <ip> ...
ssh host key:  256 SHA256:<fingerprint> root@<name> (ED25519)
system:        Ubuntu <version>, <N> cores, <N> GiB RAM, node v24.x
```

4. Ask them to reboot the worker once (`sudo reboot`). Wait until it is back.

Gate: you hold user, name, IP and the `SHA256:` fingerprint.

## Part 3: connect (Mac)

### 3.1 AI: compare the fingerprint

Use the worker name (`<name>.local`), or the first IP if the name does not resolve:

```bash
ssh-keyscan -t ed25519 ADDRESS 2>/dev/null | ssh-keygen -lf -
```

Gate: the `SHA256:...` text equals what the person read from the worker. If it differs, stop. Tell the person they may not be talking to their worker.

### 3.2 AI: save the fingerprint under the name `worker`

```bash
ssh-keyscan -t ed25519 ADDRESS 2>/dev/null | sed 's/^[^ ]*/worker/' >> ~/.ssh/known_hosts
```

### 3.3 AI: add the Host block

Append to `~/.ssh/config` (create it if missing). Check first that no `Host worker` block exists.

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

Some setups block agents from editing `~/.ssh`. If that happens, give the person this block, filled in, and ask them to paste it at the end of `~/.ssh/config` (`touch ~/.ssh/config && open -e ~/.ssh/config`).

### 3.4 Verify

```bash
ssh -o BatchMode=yes worker 'hostname; nproc; free -h | head -2'
```

Gate: prints the worker's name, core count and memory with no password prompt. A prompt means the key is not used: see [troubleshooting](troubleshooting.md).

```bash
rstat
```

Gate: `local ...` and `worker ...` lines (one per worker in `machines.conf`), each with cores, memory and disk.

```bash
cd ~/src/mac-linux-worker
rrun run -n first -- bash -c 'hostname; nproc; echo hello from the worker'
rrun wait first && rrun log first
rrun clean first
```

Gate: `rrun wait` exits 0, the log shows the worker's name and `finished with exit code 0`.

```bash
command-centre --no-open
```

Gate: prints that it listens on http://127.0.0.1:8765. Stop it with Ctrl+C or by killing the process you started. Then open it with `command-centre` if the person wants to see it. (Older releases without `command-centre`: use `wdash`.)

## Part 4: tell Claude the facts

With the person's OK, append to `~/.claude/CLAUDE.md` (create if missing), using the real numbers from `rstat`:

```markdown
## Machines (facts)
- local: this Mac, N cores, N GB RAM, runs Claude Code.
- worker (ssh alias "worker", same network): N cores, N GB RAM, Ubuntu, Node 24 in /usr/local/bin.
- RAM is NOT pooled: one process can use at most the RAM of the machine it runs on.
- `rstat` prints live numbers for both machines.
- Heavy work (builds, test suites, long or memory-hungry jobs) runs on the worker with
  `rrun run -n NAME -- COMMAND`, then `rrun wait NAME` and `rrun log NAME`. A job gets the repo's
  tracked and untracked files but not git-ignored ones (node_modules, .env files), so Node jobs start with
  `npm ci`. Light edits, git and quick commands run locally.
```

Setup is done. Tell the person to restart Claude Code. Suggest a DHCP reservation for the worker in the router, so its IP stays fixed.

## Add another worker

Same setup for each extra laptop. `worker2` is the example name; use `worker3` and so on for more.

| Who | Step |
|---|---|
| PERSON | On the new laptop, connect it to the network, plug it in, and run the command from 1.3 (same public key). Read out the five lines it prints. |
| AI | Compare the fingerprint, as in 3.1: `ssh-keyscan -t ed25519 ADDRESS 2>/dev/null \| ssh-keygen -lf -`. Gate: it equals the `SHA256:` the person read. |
| AI | Save it under the new name: `ssh-keyscan -t ed25519 ADDRESS 2>/dev/null \| sed 's/^[^ ]*/worker2/' >> ~/.ssh/known_hosts` |
| AI | Append a `Host worker2` block to `~/.ssh/config`: the block from 3.3 with `Host worker2`, `HostKeyAlias worker2`, the new address and user, the same `IdentityFile`. Check first that no `Host worker2` exists. |
| AI | List it: `mkdir -p ~/.config/mac-linux-worker && echo 'WORKERS="worker worker2"' > ~/.config/mac-linux-worker/machines.conf` (the first name is the default; keep the existing names). |
| AI | Verify: `rstat` and `rrun run --on worker2 -n second -- hostname`, then `rrun wait second && rrun log second && rrun clean second`. |
| PERSON | Reboot the new laptop once. |

Gate: `rstat` prints one line per machine, and the job log shows the new laptop's name. Update the facts in `~/.claude/CLAUDE.md` with the new worker (with the person's OK).

## Upgrade an existing worker

Ask the person to re-run the two pinned lines and the `sudo MAINKEY=...` line from 1.3 on the worker. The setup is safe to repeat: it adds the maintenance timer and the newer power, Wi-Fi and SSH settings. Gate: it prints `maintenance: hourly`.

## Optional: use from anywhere

Both machines must share a network. For remote use, put both on a private network service (Tailscale, NetBird) and use that address as `HostName`.
