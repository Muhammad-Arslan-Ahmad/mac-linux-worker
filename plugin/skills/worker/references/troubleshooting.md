# Troubleshooting

Start with `rstat` and `ssh -o BatchMode=yes -o ConnectTimeout=5 worker true; echo $?`. Then follow the branch.

## Decision tree

| What you see | Do |
|---|---|
| `rstat` says `NAME UNREACHABLE` | Ask the person: is that worker on, awake, plugged in, on the same network? If yes, run `worker-ip NAME` (below). |
| `rrun: worker unreachable: NAME` (exit 75) or `worker-connect: NAME unreachable (tried: ...)` | Not a job result. The address list has no live address. Run `worker-ip NAME refresh` (or `worker-ip NAME` to scan), then `rstat --wait --timeout 60 --on NAME`. Never read an empty `rrun log` as a pass; use `rrun status NAME`. |
| `rstat` shows `LOW_DISK`, or a job says "No space left on device" | Disk full. Run `rrun prune --older 0` (finished jobs only; ask first if jobs are running). On the worker: `df -h /`, `docker system df`; `docker builder prune -f` for Docker cache. Never `docker volume prune` (databases live in volumes) and never `docker system prune -a`. Check the hourly timer: `systemctl status mlw-maintain.timer`, `journalctl -t mlw-maintain -n 5`. Then `rrun clean` every job you have read. |
| A worker stays offline after a reboot | Wi-Fi connected only after login. Re-run the worker setup (it fixes this), or the person runs on the worker: `sudo nmcli con modify "<wifi>" connection.autoconnect yes connection.permissions ''` (name from `nmcli con show`). |
| The worker stops at `(initramfs)` with "requires a manual fsck" | Hand to the person, at the worker's keyboard: `fsck -y /dev/<root>` (device named in the message) until clean, then `exit` or `reboot -f`. Afterwards: shut down with `sudo poweroff`, never the power button; check disk health with `sudo smartctl -H /dev/<disk>`. |
| Command centre: "plugged in but not charging" | Ask the person to check the charger and cable. The worker needs power to stay up. |
| `ssh` says `ControlSocket ... already exists` | A dead shared connection. `rrun` and `rstat` remove it themselves; for plain ssh run `ssh -O exit NAME`. |
| `ssh` says `Session open refused by peer` | Too many SSH sessions. Ask the person to re-run the worker setup (it sets `MaxSessions 64`). Meanwhile `rrun ls` shows idle jobs to `rrun clean`. |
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
2. Run `worker-ip` (default worker) or `worker-ip NAME`. It tries the current address, then scans the network (about ten seconds) for the machine whose SSH key matches the saved fingerprint. It updates only the address in `~/.ssh/config` (backup kept next to it) and tests the connection.
3. Not found: ask the person to run `hostname -I` on the worker, then `worker-ip set NEW_IP`.
4. Check: `rstat` shows the worker line.

If the entry uses `ProxyCommand worker-connect %n %p` (set up by `worker-ip NAME manage`), the Mac keeps a list of addresses in
`~/.config/mac-linux-worker/addresses/NAME` and tries them in order; `worker-ip NAME show` prints it and `worker-ip NAME set IP` puts one first.

Other forms: `worker-ip NAME find` prints the address only. `worker-ip NAME show` prints the one in use. If `worker-ip` cannot edit `~/.ssh/config` here, give the person the new `HostName` line.

Prevent it: ask the person to set a DHCP reservation for the worker in the router.

## Uninstall (only when the person asks)

Mac, with the person's OK:

```bash
wtunnel uninstall
rm -f ~/bin/{rstat,rrun,wprobe,wdash,worker-ip,wtunnel,worker-status.sh,command-centre}
ssh-keygen -R worker
```

Then the person (or you, with OK) removes the `Host worker` block (and any `Host worker2` blocks) from `~/.ssh/config`, the `~/bin` line from `~/.zshrc`, and the worker entries from `~/.claude/settings.json` and `~/.claude/CLAUDE.md`.

Worker, run by the person:

```bash
sudo rm /etc/ssh/sshd_config.d/00-worker.conf /etc/systemd/logind.conf.d/lid.conf
sudo systemctl disable --now mlw-maintain.timer
sudo rm -rf /usr/local/lib/mac-linux-worker /etc/mac-linux-worker /etc/systemd/system/mlw-maintain.*
sudo systemctl reload ssh
rm -rf ~/jobs ~/repos
```

Also remove the Mac's key line from `~/.ssh/authorized_keys` on the worker.

## Security facts to quote if asked

- Login is by key only. The setup turns password logins off and warns if another setting keeps them on.
- The worker's fingerprint is checked once by the person and on every connection by SSH. `worker-ip` only finds an address.
- The dashboard and the tunnel bind to `127.0.0.1` only.
- A job runs any command as the worker user. Only the person should use the worker.
- With the lid closed a worker keeps running only on the charger; on battery it suspends, and an empty battery shuts it down cleanly. Keep it plugged in and ventilated.
- An hourly timer deletes only finished job copies older than the limit and unused Docker cache, never volumes or running jobs. If ufw is on, SSH is allowed from local ranges, which include cafe and hotel networks.
- Report security problems privately, as the repository's SECURITY.md explains.
