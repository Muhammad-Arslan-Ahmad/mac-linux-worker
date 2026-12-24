# Security

How the pieces are protected, and what you are trusting. Back to the [README](../README.md); the setup steps are in the [setup guide](SETUP.md).

| Part | Protection |
|---|---|
| Mac → worker | SSH with your key only; password logins are turned off on the worker, and the setup warns if another setting keeps them on. |
| The worker's identity | Its fingerprint is checked once by you ([Step 8](SETUP.md#part-3-back-on-the-mac)) and every time by SSH afterwards. `worker-ip` only finds an address; the login still checks the fingerprint, so a look-alike machine just fails to connect. Keep SSH's host-key checking on (the default). |
| Your key | Protected by a passphrase kept in the macOS Keychain. Turn on FileVault (System Settings → Privacy & Security) so the disk is encrypted too. |
| Setup script | Published at a fixed version with its SHA-256 in [the setup guide](SETUP.md); Node.js is installed only if its checksum list carries a valid Node.js release signature. |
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
- **Power:** with the lid closed the worker keeps running only while it is on the charger; on battery the
  lid suspends it, and an empty battery ends in a clean shutdown. Keep it plugged in and ventilated.
- **Maintenance timer:** an hourly job on the worker (`mlw-maintain.timer`, your worker user, lowest priority)
  deletes only: the `work/` copy of finished jobs older than the limit (24 hours by default), unused Docker
  build cache, stopped containers and dangling images. It never touches Docker volumes, running jobs or
  anything outside `~/jobs` and `~/repos`. Settings: `/etc/mac-linux-worker/maintain.conf`;
  `maintain.sh --dry-run` shows what it would remove.
- **Several workers:** each has its own SSH key check (`HostKeyAlias`), so one worker's fingerprint can never
  vouch for another.
- **Firewall:** if ufw is on, the setup allows SSH from local address ranges. Those ranges also include
  café and hotel networks, so only take the worker onto networks you trust.

Found a security problem? Please open a private security advisory on this repository instead of a public issue.
