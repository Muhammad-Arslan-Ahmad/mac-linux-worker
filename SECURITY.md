# Security policy

## Reporting a vulnerability

Please **do not** open a public issue for a security problem.

Report it privately through GitHub: open this repository's **Security** tab and choose
**Report a vulnerability**. Include what you found, how to reproduce it, and what an attacker could do
with it. You will get an answer within seven days; fixes are released as a new version and credited in
the release notes unless you prefer otherwise.

## Supported versions

Only the newest release gets security fixes.

## What this project trusts

- The Mac and the worker belong to the same person, and only that person uses the worker.
- SSH host-key checking stays on (the default). `worker-ip` finds the worker by its key, but the login
  itself is what proves the worker's identity.
- `rrun` runs any command it is given on the worker, as the worker user. That is its purpose, so a report
  that "rrun can run commands on the worker" is expected behaviour; a way for **someone else** to make it
  run commands, read files or open ports is a vulnerability.

In scope: the scripts in `bin/`, `mac/`, `worker/`, and the workflows in `.github/`.
