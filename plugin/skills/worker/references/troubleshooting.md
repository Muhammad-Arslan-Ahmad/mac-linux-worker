# Troubleshooting

Start with `rstat` and `ssh -o BatchMode=yes -o ConnectTimeout=5 worker true; echo $?`. Then follow the branch.

## Decision tree

| What you see | Do |
|---|---|
| `rstat` says `worker UNREACHABLE` | Ask the person: is the worker on, awake, plugged in, on the same network? If yes, run `worker-ip` (below). |
| `ssh worker` asks for a password | The key is not used. Run `ssh-add --apple-use-keychain ~/.ssh/worker_ed25519` (the person types the passphrase if there is one). Check `IdentityFile` in the `Host worker` block. |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` | Stop. Do not edit known_hosts. Ask the person to read the fingerprint on the worker itself: `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`. Compare with `ssh-keyscan -t ed25519 ADDRESS 2>/dev/null \| ssh-keygen -lf -`. Only if they match, or the person says they reinstalled the worker: `ssh-keygen -R worker`, then repeat setup steps 3.1 and 3.2 in [setup.md](setup.md). |
| `rrun: command not found` | `~/bin` is not on PATH. Ask for a new Terminal window, or `export PATH=$HOME/bin:$PATH`. If `~/bin/rrun` is missing, go to [setup.md](setup.md). |
| A job shows `stopped` with no exit code | The worker restarted during the job. Start it again. |
| `wtunnel status` says `taken by ...` | A Mac program uses that port. Tell the person which. Stop it only with their OK. The tunnel takes the port within seconds. Log: `~/Library/Logs/wtunnel.log`. |
| `rrun wait` exits non-zero | The job failed. Read `rrun log NAME \| tail -50`. This is not a tool fault. |
| Job name clash | Run `rrun ls`, pick another name. |
| Locked out of the worker over SSH | Only at the worker's own keyboard: `sudo rm /etc/ssh/sshd_config.d/00-worker.conf && sudo systemctl reload ssh`. Passwords work again. Fix the key, then re-run the worker setup. Hand this to the person; do not run it. |

## The worker's IP changed

Routers sometimes give the laptop a new address.

1. Confirm the worker is on and on the same network.
2. Run `worker-ip`. It tries the current address, then scans the network (about ten seconds) for the machine whose SSH key matches the saved `worker` fingerprint. It updates only the address in `~/.ssh/config` (backup kept next to it) and tests the connection.
3. Not found: ask the person to run `hostname -I` on the worker, then `worker-ip set NEW_IP`.
4. Check: `rstat` shows the worker line.

Other forms: `worker-ip find` prints the address only. `worker-ip show` prints the one in use. If `worker-ip` cannot edit `~/.ssh/config` here, give the person the new `HostName` line.

Prevent it: ask the person to set a DHCP reservation for the worker in the router.

## Uninstall (only when the person asks)

Mac, with the person's OK:

```bash
wtunnel uninstall
rm -f ~/bin/{rstat,rrun,wprobe,wdash,worker-ip,wtunnel,worker-status.sh,command-centre}
ssh-keygen -R worker
```

Then the person (or you, with OK) removes the `Host worker` block from `~/.ssh/config`, the `~/bin` line from `~/.zshrc`, and the worker entries from `~/.claude/settings.json` and `~/.claude/CLAUDE.md`.

Worker, run by the person:

```bash
sudo rm /etc/ssh/sshd_config.d/00-worker.conf /etc/systemd/logind.conf.d/lid.conf
sudo systemctl unmask sleep.target suspend.target hibernate.target hybrid-sleep.target
sudo systemctl reload ssh
rm -rf ~/jobs ~/repos
```

Also remove the Mac's key line from `~/.ssh/authorized_keys` on the worker.

## Security facts to quote if asked

- Login is by key only. The setup turns password logins off and warns if another setting keeps them on.
- The worker's fingerprint is checked once by the person and on every connection by SSH. `worker-ip` only finds an address.
- The dashboard and the tunnel bind to `127.0.0.1` only.
- A job runs any command as the worker user. Only the person should use the worker.
- The worker no longer sleeps with the lid closed. Keep it plugged in and ventilated. If ufw is on, SSH is allowed from local ranges, which include cafe and hotel networks.
- Report security problems privately, as the repository's SECURITY.md explains.
