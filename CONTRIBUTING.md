# Contributing

Thank you for helping. Small, focused pull requests are the easiest to review.

## Before you start

- For anything bigger than a small fix, open an issue first so we can agree on the approach.
- Security problems: see [SECURITY.md](SECURITY.md); do not open a public issue.

## Development

You need Bash, Git, Python 3.9 or newer, [ShellCheck](https://www.shellcheck.net/) and
[Bats](https://github.com/bats-core/bats-core). Docker is needed for the tests that use a test worker;
without it they are skipped.

```bash
shellcheck -x bin/rrun bin/rstat bin/wprobe bin/worker-ip bin/wtunnel bin/worker-status.sh \
  worker/worker-setup.sh mac/install.sh mac/get.sh tests/helpers.bash
bats tests/                      # starts a throwaway Ubuntu "worker" container on 127.0.0.1:22222
WORKER_TESTS=0 bats tests/       # only the tests that need no container
```

## Rules for changes

- Scripts stay plain Bash that works on macOS's Bash 3.2 and on Linux; `wdash` stays Python standard library only.
- Validate every value that reaches a remote shell, a file path, `awk`/`sed`, or a launchd plist.
- Bind anything that listens to `127.0.0.1`.
- Add or update a test for each change in behaviour, and a line in `CHANGELOG.md`.
- A change to `worker/worker-setup.sh` needs a new release: docs/SETUP.md pins its checksum at a tag.
- No personal data in commits, screenshots or examples: use `mac`, `worker`, `example.com` and the
  documentation address range `192.0.2.0/24`.

All changes reach `main` through a pull request with green checks.
