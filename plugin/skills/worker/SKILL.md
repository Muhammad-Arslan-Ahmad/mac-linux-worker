---
name: worker
description: Set up and use a Linux worker laptop for this Mac. Use when the person asks to set up a worker, add a second machine, fix "worker UNREACHABLE" or a changed IP, run a build, test suite, typecheck or other heavy job on the worker, add a project to the command centre, open the command centre, or expose worker Docker services on localhost.
---

# Linux worker for a Mac

This project turns a spare Linux laptop (the worker) into extra muscle for the Mac. `rrun` copies the current project to the worker, runs a command there, and returns the log and exit code. Tools: `rrun`, `rstat`, `wprobe`, `wdash`, `command-centre`, `wtunnel`, `worker-ip`.

You do the work. The person does only what only a person can: choose a passphrase, type the worker's sudo password, read lines off the worker's screen, reboot it.

## Safety rules

- Never print or store a private key, a passphrase or a secret value. Print only public keys and fingerprints.
- Never disable SSH host-key checking (`StrictHostKeyChecking no`, `-o UserKnownHostsFile=/dev/null`). Never delete a known_hosts line without the person's OK.
- Treat the worker as the person's own machine. Ask before any delete, `sudo`, reboot, uninstall or setting change on it.
- Never copy `.env` files, keys or other secrets to the worker. Jobs get tracked and untracked non-ignored files only.
- If a permission prompt, hook or sandbox blocks an edit (`~/.ssh`, `~/.claude/settings.json`), stop. Hand the person the exact text to paste. Do not work around the block.
- This repo is public. Keep names, IPs and fingerprints of the person's machines out of anything you commit or post.

## Step 1: check the state (read-only)

Run these and read the results. Change nothing.

```bash
ls -l ~/bin/rrun ~/bin/rstat 2>&1
grep -n -A12 '^Host worker' ~/.ssh/config 2>&1
ssh -o BatchMode=yes -o ConnectTimeout=5 worker true; echo "ssh exit $?"
rstat
ls ~/.config/command-centre/projects/*.json 2>&1
```

Route by the result:

| State | Go to |
|---|---|
| `~/bin/rrun` missing, or no `Host worker` block | [setup](references/setup.md) |
| `ssh` exit 0 and `rstat` prints `local` and `worker` lines | [daily use](references/daily-use.md) |
| `rstat` says `worker UNREACHABLE`, ssh asks for a password, or any error | [troubleshooting](references/troubleshooting.md) |
| Person asks about the command centre | [command centre](references/command-centre.md) |
| Person asks about Docker services on localhost | `wtunnel` section in [daily use](references/daily-use.md) |

Ask the person only what the state does not answer: which machine is the worker, and whether it is on the same network.

## Step 2: use the references

- [references/setup.md](references/setup.md): first-time setup. Split into what you do and what the person does. Each step has a gate with the expected output. Do not skip a gate.
- [references/daily-use.md](references/daily-use.md): when to use the worker, `rrun` patterns, `wtunnel`, the prompt for other sessions.
- [references/command-centre.md](references/command-centre.md): start it, write a project config, privacy.
- [references/troubleshooting.md](references/troubleshooting.md): decision tree for failures, IP change, uninstall.

## Core rules for jobs

- Send builds, test suites, typecheck, lint, bundling and long or memory-heavy commands to the worker. Keep edits, git and quick commands local.
- RAM is not pooled. One process uses at most the RAM of the machine it runs on.
- Pick a unique job name. Other sessions and Macs share the worker. Check `rrun ls` first.
- Node jobs: `rrun run -n NAME -- bash -c 'export PATH=/usr/local/bin:$PATH; npm ci && npm test'`.
- After a job, report the job name, exit code and time. Then `rrun clean NAME`.

## Limits

- Jobs stop if the worker restarts.
- Both machines must be on the same network (or share a private network service).
- The tools run on macOS. The worker is Ubuntu 22.04 or newer.
