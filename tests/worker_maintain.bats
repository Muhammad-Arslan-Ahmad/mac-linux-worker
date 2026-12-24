#!/usr/bin/env bats
# worker/maintain.sh (self-maintenance) and its copy embedded in worker/worker-setup.sh.

setup() {
  ROOT="$(cd "$BATS_TEST_DIRNAME/.." && pwd)"
  # maintain.sh runs only on Linux workers (GNU date/find/df, systemd); macOS CI checks the Mac tools.
  if [ "$(uname -s)" != Linux ] && [ "$BATS_TEST_DESCRIPTION" != "both scripts are valid bash" ] \
     && [ "$BATS_TEST_DESCRIPTION" != "the copy embedded in worker-setup.sh is byte-identical to maintain.sh" ]; then
    skip "maintain.sh runs on Linux workers only"
  fi
  T="$BATS_TEST_TMPDIR/with space"
  export MLW_JOBS_DIR="$T/jobs" MLW_REPOS_DIR="$T/repos" MLW_CONF="$T/none.conf"
  mkdir -p "$MLW_JOBS_DIR" "$MLW_REPOS_DIR" "$T/bin"
  # stub tmux: only session "rrun-$FAKE_RUNNING" exists
  printf '#!/bin/bash\n[ "$1 $2 $3" = "has-session -t rrun-${FAKE_RUNNING:-}" ]\n' > "$T/bin/tmux"
  chmod +x "$T/bin/tmux"
  export PATH="$T/bin:$PATH"
}

# job DIR HOURS_OLD|none : a job folder with work/, log, and an exit file of that age
job() {
  mkdir -p "$1/work"; echo x > "$1/work/f"; echo c > "$1/cmd"; echo l > "$1/log"
  if [ "$2" != none ]; then echo 0 > "$1/exit"; touch -t "$(date -d "$2 hours ago" +%Y%m%d%H%M 2>/dev/null || date -v-"$2"H +%Y%m%d%H%M)" "$1/exit"; fi
}

@test "removes only old finished work folders, in both layouts, and keeps logs" {
  J="$MLW_JOBS_DIR"
  job "$J/ns1/old" 30; job "$J/legacyold" 30; job "$J/ns1/fresh" 1
  job "$J/ns1/running" 30; job "$J/ns1/noexit" none
  FAKE_RUNNING=running run bash "$ROOT/worker/maintain.sh"
  [ "$status" -eq 0 ]
  [ ! -e "$J/ns1/old/work" ] && [ ! -e "$J/legacyold/work" ]
  [ -d "$J/ns1/fresh/work" ] && [ -d "$J/ns1/running/work" ] && [ -d "$J/ns1/noexit/work" ]
  [ -f "$J/ns1/old/log" ] && [ -f "$J/legacyold/exit" ]
  [ "${#lines[@]}" -eq 1 ]
  [[ "$output" == "mlw-maintain: removed 2 job copies, docker pruned no, free "*"%" ]]
}

@test "--dry-run lists what it would remove and removes nothing" {
  job "$MLW_JOBS_DIR/ns1/old" 30
  run bash "$ROOT/worker/maintain.sh" --dry-run
  [ "$status" -eq 0 ]
  [[ "$output" == *"would remove $MLW_JOBS_DIR/ns1/old/work"* ]]
  [ -d "$MLW_JOBS_DIR/ns1/old/work" ]
}

@test "KEEP_HOURS comes from the config file" {
  job "$MLW_JOBS_DIR/ns1/j" 3
  printf 'KEEP_HOURS=2\n' > "$MLW_CONF"
  run bash "$ROOT/worker/maintain.sh"
  [ ! -e "$MLW_JOBS_DIR/ns1/j/work" ]
}

@test "below CRIT_FREE_PCT it also removes jobs older than 6 hours" {
  job "$MLW_JOBS_DIR/ns1/j" 8
  MLW_FREE_PCT=5 run bash "$ROOT/worker/maintain.sh"
  [ ! -e "$MLW_JOBS_DIR/ns1/j/work" ]
  job "$MLW_JOBS_DIR/ns1/k" 8
  MLW_FREE_PCT=50 run bash "$ROOT/worker/maintain.sh"
  [ -d "$MLW_JOBS_DIR/ns1/k/work" ]
}

@test "prunes stale worktrees in both repo layouts" {
  for r in "$MLW_REPOS_DIR/a.git" "$MLW_REPOS_DIR/ns1/b.git"; do
    git init -q --bare "$r"
    mkdir -p "$r/worktrees/gone"
    echo /nonexistent/.git > "$r/worktrees/gone/gitdir"
  done
  run bash "$ROOT/worker/maintain.sh"
  [ ! -e "$MLW_REPOS_DIR/a.git/worktrees/gone" ] && [ ! -e "$MLW_REPOS_DIR/ns1/b.git/worktrees/gone" ]
}

@test "refuses to run as root" {
  MLW_FAKE_UID=0 run bash "$ROOT/worker/maintain.sh"
  [ "$status" -ne 0 ]
  [[ "$output" == *root* ]]
}

@test "the copy embedded in worker-setup.sh is byte-identical to maintain.sh" {
  sed -n "/^cat > \"\$LIBDIR\/maintain.sh\" <<'MLW_MAINTAIN_EOF'\$/,/^MLW_MAINTAIN_EOF\$/p" "$ROOT/worker/worker-setup.sh" | sed '1d;$d' > "$BATS_TEST_TMPDIR/embedded.sh"
  [ -s "$BATS_TEST_TMPDIR/embedded.sh" ]
  cmp "$BATS_TEST_TMPDIR/embedded.sh" "$ROOT/worker/maintain.sh"
}

@test "both scripts are valid bash" {
  bash -n "$ROOT/worker/maintain.sh"
  bash -n "$ROOT/worker/worker-setup.sh"
}
