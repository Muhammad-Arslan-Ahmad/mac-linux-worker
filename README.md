# mac-linux-worker

[![CI](https://github.com/Muhammad-Arslan-Ahmad/mac-linux-worker/actions/workflows/ci.yml/badge.svg)](https://github.com/Muhammad-Arslan-Ahmad/mac-linux-worker/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/Muhammad-Arslan-Ahmad/mac-linux-worker?sort=semver)](https://github.com/Muhammad-Arslan-Ahmad/mac-linux-worker/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Use one or more spare Linux laptops as extra muscle for your Mac.** Your Mac stays the place where you work:
editor, browser, Claude Code. Heavy jobs (builds, test suites, Docker services) run on a worker laptop,
and the results come straight back. Claude Code is told about every machine and sends heavy work there
by itself (`--on auto` picks the least busy worker).

<p align="center">
  <img src="docs/img/how-it-works.svg" alt="Animated diagram: the Mac sends code and a command to the worker laptop over SSH; logs, the exit code and results come back." width="900">
</p>

---

## What is this, in plain words?

With one command, `rrun`, a copy of your project (including the changes you have not committed) goes to
the worker, the command runs there, and you get the output, the exit code and, if you want, any files it
produced. Your own files on the Mac are never touched.

- The worker's processor and memory for heavy jobs, so your Mac stays fast.
- Live numbers for every machine (`rstat`) and a live dashboard with graphs (`wdash`).
- Docker services that run on the worker but answer on your Mac's `localhost` (`wtunnel`).
- Claude Code that knows the real size of both machines and uses the worker on its own.

RAM is not pooled: a program can only use the memory of the machine it runs on, so each heavy job runs on
the machine that has room for it.

---

## Get started

**1. Let your AI set it up (Claude Code)**

```text
/plugin marketplace add Muhammad-Arslan-Ahmad/mac-linux-worker
/plugin install mac-linux-worker@mac-linux-worker
```

Then tell Claude: "Set up a Linux worker for this Mac" (or run `/mac-linux-worker:worker`). The AI does
every step it can and stops only for what a person must do: the one `sudo` command on the worker,
choosing the key passphrase, and comparing the worker's fingerprint.

**2. Do it yourself**

Follow the [setup guide](docs/SETUP.md): about 30 minutes, once.

---

## See it working

**In the terminal** (real output, machine names hidden):

<p align="center">
  <img src="docs/img/terminal.svg" alt="Animated terminal: rstat shows both machines; rrun starts a job on the worker; rrun wait returns exit code 0; rrun log shows the job's output from the worker." width="900">
</p>

The [command centre](docs/command-centre.md) (`command-centre`) shows what is running, stuck and done:

<p align="center">
  <a href="docs/command-centre.md"><img src="docs/img/command-centre-demo-light.png" alt="The command centre: jobs per project with their state, and what needs you." width="900"></a>
</p>

---

## Everyday use

| Command | What it does |
|---|---|
| `rstat` | Live CPU, memory and disk for the Mac and every worker (`LOW_DISK` when one is nearly full). |
| `rrun run -n NAME -- COMMAND` | Runs `COMMAND` on a worker in a fresh copy of the project. `--on NAME` picks one, `--on auto` the least busy. |
| `rrun wait NAME` / `rrun log NAME` | Waits for the job (its exit code) / shows its output (`-f` follows). |
| `rrun status NAME` | Prints `running`, `done exit=N`, `stopped` or `unknown(unreachable)`. |
| `rrun ls` / `rrun clean NAME` | Lists jobs on every worker / deletes a job's files. |
| `rrun prune` | Deletes the project copy of finished jobs older than 24 hours. |
| `command-centre` | Live command centre on http://127.0.0.1:8765. |
| `wtunnel status` | Which worker ports are open on the Mac. |
| `worker-ip` | Keeps the worker's addresses (`manage`, `refresh`, `set`, `show`) or finds it again after a change. |
| `<tool> --version` | Prints the installed version of any tool. |

The full table, Node.js tips and Docker services are in the [setup guide](docs/SETUP.md#everyday-use). More laptops: [add another worker](docs/SETUP.md#add-another-worker), [choosing a worker](docs/SETUP.md#choosing-a-worker). Workers clean up after themselves every hour; see [keeping workers healthy](docs/SETUP.md#keeping-workers-healthy).

---

## Worker addresses

A laptop's address changes: the router hands out a new one (DHCP), the laptop roams between Wi-Fi access
points, or it also has an address on a private network (a `100.x` VPN-style address) that only some shells on
the Mac can reach. So a worker is not one IP; it is a short list of candidates.

- The list lives in `~/.config/mac-linux-worker/addresses/NAME`, one address per line, best first.
- `worker-ip NAME manage` changes the `Host NAME` block in `~/.ssh/config` to one line, `ProxyCommand worker-connect %n %p`
  (your old ProxyCommand is shown and backed up; the other lines stay). `worker-connect` tries the list in
  order with a 2-second check and connects to the first address that answers. That address moves to the front.
- `rrun` and `rstat` ask the worker for its current addresses after a good connect (at most every 10 minutes, in the
  background) and add them to the list. A new address therefore gets in before the old one stops working.
- `worker-ip NAME refresh` does it now, `worker-ip NAME set IP` puts an address first, `worker-ip NAME show` prints the list.
- When no address answers: `rrun` prints `rrun: worker unreachable: NAME` and exits 75. It never prints a job name or
  exit 0 for a job it could not start or check. Use `rrun status NAME` (or `rstat --wait`) in scripts.

---

## Security

SSH with your key only; password logins are off on the worker, and its fingerprint is checked once by you
and every time by SSH. The dashboard and the tunnel listen on the Mac's `127.0.0.1` only. Claude Code asks
before it starts a job, unless you choose `--trust`. Details: [docs/security.md](docs/security.md).

## Documentation

- [docs/SETUP.md](docs/SETUP.md): setup, daily use, Docker services, troubleshooting, uninstall
- [docs/command-centre.md](docs/command-centre.md): the command centre guide
- [docs/security.md](docs/security.md): the security model
- [CONTRIBUTING.md](CONTRIBUTING.md): how to contribute and run the tests
- [SECURITY.md](SECURITY.md): reporting a security problem
- [CHANGELOG.md](CHANGELOG.md): what changed

## Contributing

Issues and pull requests are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md) and the
[code of conduct](CODE_OF_CONDUCT.md). Changes are listed in [CHANGELOG.md](CHANGELOG.md). Security
problems: please report them privately, as [SECURITY.md](SECURITY.md) explains.

## License

[MIT](LICENSE)
