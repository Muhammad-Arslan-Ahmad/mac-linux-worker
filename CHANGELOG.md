# Changelog

All notable changes are listed here. Versions follow [Semantic Versioning](https://semver.org/).
The worker setup script's SHA-256 for each release is in the release notes and in `SHA256SUMS`.

## [1.1.0] - unreleased

### Added
- **Claude Code plugin** with the `worker` skill (`/plugin marketplace add Muhammad-Arslan-Ahmad/mac-linux-worker`,
  then `/plugin install mac-linux-worker@mac-linux-worker`): everything an AI needs to set up and use the worker.
- A short front-page README; the full setup moved to `docs/SETUP.md` and the security model to `docs/security.md`.
- `rrun run --clean` (or `RRUN_AUTOCLEAN=1`): remove a job's work dir and wip ref after it ends; `rrun gc --older DUR --prefix REGEX`: remove finished jobs by age and name; `rrun clean` removes root-owned files through a throwaway root container when plain `rm` fails.
- **Command centre** (`command-centre`, also opened by `wdash`): one local page for what is running, stuck,
  done and what needs you, per project, from a JSON config; plus a redesigned Resources tab. See
  `docs/command-centre.md`.
- Continuous integration on every pull request: ShellCheck for all scripts, a Python 3.9 check for
  `wdash`, image checks, a check that the README's setup-script checksum matches the tagged file, and
  automated tests (Bats) on Linux, against a throwaway Ubuntu worker over real SSH, and on macOS.
- Tests for `rrun` (files a job sees, exit codes, results, `ls`/`stop`/`clean`, refusing bad input),
  `rstat`, `wprobe`, `worker-ip`, `wtunnel` and `wdash`.
- `--version` for every tool and a `VERSION` file.
- One-line install of the Mac side: `mac/get.sh`.
- Release workflow: a GitHub Release with notes, the worker setup script and its SHA-256.
- Dependabot updates for the GitHub Actions used by CI.
- `SECURITY.md`, `CONTRIBUTING.md`, a code of conduct, issue and pull request templates.

### Fixed
- `wtunnel run` and `wtunnel status` now stop on a bad port number instead of retrying forever (found by the new tests).

### Changed
- `rrun clean` prunes the shared bare repo with `--expire=2.hours.ago` instead of `now`, so another job's fresh unreferenced objects are not deleted.
- `wtunnel` runs `ssh` from a fixed PATH in its login agent instead of a hard-coded path.
- Clearer `if` forms in `rrun` and `wtunnel` (ShellCheck SC2015).

## [1.0.0] - 2026-12-11

First public release: `rrun`, `rstat`, `wprobe`, `wdash`, `wtunnel`, `worker-ip`, the Claude Code
start-of-session check, `mac/install.sh` and `worker/worker-setup.sh`.
