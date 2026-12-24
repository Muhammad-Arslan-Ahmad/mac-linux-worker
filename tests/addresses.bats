#!/usr/bin/env bats
# Worker addresses: candidate lists, worker-connect, loud "unreachable" failures, stale ssh sockets, rstat --wait.
# 192.0.2.x (TEST-NET-1) never answers; 127.0.0.1 is the throwaway test worker's published port.

load helpers

setup_file() {
  if have_worker; then start_worker; fi
}

teardown_file() {
  if have_worker; then stop_worker; fi
}

setup() {
  use_tools
  need_worker
  export MLW_PROBE_TIMEOUT=1 RRUN_CONNECT_TIMEOUT=3
  ADDR="$MLW_CONF_DIR/addresses"; mkdir -p "$ADDR"
  SOCKDIR=$(mktemp -d /tmp/mlwcm.XXXXXX)            # short path: unix socket names are limited to ~104 chars
  CFG="$BATS_TEST_TMPDIR/ssh_config"
  cat > "$CFG" <<EOT
Include $BATS_TEST_TMPDIR/extra.conf
Host worker
  HostName 127.0.0.1
  Port $PORT
  User tester
  HostKeyAlias worker
  IdentityFile $STATE/key
  IdentitiesOnly yes
  StrictHostKeyChecking accept-new
  UserKnownHostsFile $STATE/known_hosts
  LogLevel ERROR
  ProxyCommand worker-connect %n %p
EOT
  mkdir -p "$BATS_TEST_TMPDIR/bin"
  printf '#!/bin/bash\nexec /usr/bin/ssh -F %q "$@"\n' "$CFG" > "$BATS_TEST_TMPDIR/bin/ssh"
  chmod +x "$BATS_TEST_TMPDIR/bin/ssh"
  export PATH="$BATS_TEST_TMPDIR/bin:$PATH"
  PROJECT="$BATS_TEST_TMPDIR/project"; make_project "$PROJECT"; cd "$PROJECT"
}

teardown() {
  if [ -d "${SOCKDIR:-}" ]; then ssh -O exit worker 2>/dev/null || true; rm -rf "$SOCKDIR"; fi
  if [ -n "${JOB:-}" ]; then printf '127.0.0.1\n' > "$ADDR/worker"; rrun stop "$JOB" 2>/dev/null || true; rrun clean "$JOB" 2>/dev/null || true; fi
}

@test "worker-connect skips a dead address, connects on the live one and moves it to the front" {
  printf '192.0.2.1\n127.0.0.1\n' > "$ADDR/worker"
  run ssh worker 'echo hello-from-worker'
  [ "$status" -eq 0 ]
  [ "$output" = "hello-from-worker" ]
  [ "$(head -1 "$ADDR/worker")" = "127.0.0.1" ]
  [ "$(stat -c %a "$ADDR/worker" 2>/dev/null || stat -f %Lp "$ADDR/worker")" = "600" ]
}

@test "worker-connect with no list uses the HostName of the ssh entry" {
  run ssh worker true
  [ "$status" -eq 0 ]
}

@test "worker-connect with every address dead says which it tried, exits 255 and keeps stdout clean" {
  printf '192.0.2.1\n192.0.2.2\n' > "$ADDR/worker"
  run ssh worker true
  [ "$status" -eq 255 ]
  out=$(worker-connect worker "$PORT" 2>"$BATS_TEST_TMPDIR/err" </dev/null) && rc=0 || rc=$?
  [ "$rc" -eq 255 ]
  [ -z "$out" ]
  [ "$(cat "$BATS_TEST_TMPDIR/err")" = "worker-connect: worker unreachable (tried: 192.0.2.1, 192.0.2.2)" ]
}

@test "rrun run, wait, log and status against an unreachable worker exit 75 and say so" {
  printf '192.0.2.1\n' > "$ADDR/worker"
  export RRUN_WAIT_GRACE=1
  for c in "run -n dead-$RANDOM -- true" "wait nojob" "log nojob" "status nojob"; do
    # shellcheck disable=SC2086
    run rrun $c
    [ "$status" -eq 75 ]
    [[ "$output" == *"rrun: worker unreachable: worker"* ]]
  done
  [[ "$output" == *"unknown(unreachable)"* ]]
  [ ! -s "$MLW_STATE_DIR/jobs.tsv" ]
}

@test "rrun log says no such job (exit 1) when the worker answers but the job is missing" {
  run rrun log nojob-$RANDOM
  [ "$status" -eq 1 ]
  [[ "$output" == *"no such job"* ]]
}

@test "rrun status prints running, stopped and done exit=N" {
  JOB="st-$RANDOM"
  rrun run -n "$JOB" -- sleep 60 2>/dev/null
  run rrun status "$JOB"
  [ "$status" -eq 0 ]; [ "$output" = "running" ]
  rrun stop "$JOB" 2>/dev/null
  run rrun status "$JOB"
  [ "$status" -eq 0 ]; [ "$output" = "stopped" ]
  rrun clean "$JOB" 2>/dev/null
  JOB="st3-$RANDOM"
  rrun run -n "$JOB" -- bash -c 'exit 3' 2>/dev/null
  run rrun wait "$JOB"
  [ "$status" -eq 3 ]
  run rrun status "$JOB"
  [ "$status" -eq 0 ]; [ "$output" = "done exit=3" ]
}

@test "rrun wait never exits 0 when the worker becomes unreachable mid-wait" {
  JOB="w-$RANDOM"
  rrun run -n "$JOB" -- sleep 60 2>/dev/null
  printf '192.0.2.1\n' > "$ADDR/worker"
  RRUN_WAIT_GRACE=3 RRUN_CONNECT_TIMEOUT=2 run rrun wait "$JOB"
  [ "$status" -eq 75 ]
  [[ "$output" == *"worker unreachable"* ]]
}

@test "a stale ssh control socket is cleared before rrun connects" {
  JOB="cm-$RANDOM"
  rrun run -n "$JOB" -- sleep 60 2>/dev/null
  printf 'ControlMaster no\nControlPath %s/%%n\n' "$SOCKDIR" > "$BATS_TEST_TMPDIR/extra.conf"
  ssh -fNM worker >/dev/null 2>&1
  pid=$(ssh -O check worker 2>&1 | sed -n 's/.*pid=\([0-9]*\).*/\1/p')
  [ -n "$pid" ]
  kill -9 "$pid"
  [ -S "$SOCKDIR/worker" ]
  run rrun status "$JOB"                       # without the clean-up ssh complains "Control socket connect(...): Connection refused"
  [ "$status" -eq 0 ]
  [ "$output" = "running" ]
  [ ! -e "$SOCKDIR/worker" ]
}

@test "rstat --wait --timeout 3 against a dead worker exits 75 within a few seconds" {
  printf '192.0.2.1\n' > "$ADDR/worker"
  start=$SECONDS
  run rstat --wait --timeout 3 --on worker
  [ "$status" -eq 75 ]
  [ $((SECONDS - start)) -le 8 ]
  [[ "$output" == *"worker unreachable"* ]]
}

@test "rstat --wait returns 0 as soon as the worker answers" {
  run rstat --wait --timeout 20 --on worker
  [ "$status" -eq 0 ]
}

@test "worker-ip manage swaps a hand-made ProxyCommand for one managed line and seeds the list LAN first" {
  conf="$BATS_TEST_TMPDIR/home_config"
  cat > "$conf" <<'EOT'
Host other
  HostName 192.0.2.99
Host worker
  HostName 198.51.100.7
  User tester
  HostKeyAlias worker
  ControlMaster auto
  ControlPersist 4h
  ProxyCommand sh -c 'for a in 100.64.0.5 198.51.100.7 198.51.100.8; do nc -G 3 -z $a %p && exec nc $a %p; done'
  ServerAliveInterval 15
EOT
  WORKER_SSH_CONFIG="$conf" run worker-ip worker manage
  [ "$status" -eq 0 ]
  [[ "$output" == *"nc -G 3 -z"* ]]                        # prints the line it replaced
  [ "$(grep -c '^  ProxyCommand ' "$conf")" -eq 1 ]
  grep -Eq "^  ProxyCommand /.*/worker-connect %n %p   # managed by worker-ip$" "$conf"
  grep -q '^  ControlPersist 4h$' "$conf"
  grep -q '^  HostName 198.51.100.7$' "$conf"
  grep -q '^  ServerAliveInterval 15$' "$conf"
  grep -q '^  HostName 192.0.2.99$' "$conf"
  ls "$conf".bak-* >/dev/null
  [ "$(cat "$ADDR/worker")" = "$(printf '198.51.100.7\n198.51.100.8\n100.64.0.5')" ]
}

@test "worker-ip set puts the address first in the list and leaves a managed HostName alone; show prints the list" {
  conf="$BATS_TEST_TMPDIR/home_config"
  printf 'Host worker\n  HostName 198.51.100.7\n  ProxyCommand worker-connect %%n %%p   # managed by worker-ip\n' > "$conf"
  printf '127.0.0.1\n100.64.0.5\n' > "$ADDR/worker"
  export WORKER_SSH_CONFIG="$conf"
  run worker-ip worker set 198.51.100.9
  [ "$status" -eq 0 ]
  [[ "$output" == *"198.51.100.9 is now first"* ]]
  grep -q '^  HostName 198.51.100.7$' "$conf"
  run worker-ip worker show                       # the test ssh then went through worker-connect, which moved the live address up
  [ "$output" = "$(printf '127.0.0.1\n198.51.100.9\n100.64.0.5')" ]
}

@test "worker-ip refresh merges the worker's own addresses behind the one that works, and rrun triggers it itself" {
  printf '127.0.0.1\n' > "$ADDR/worker"
  run worker-ip worker refresh
  [ "$status" -eq 0 ]
  [ "$(head -1 "$ADDR/worker")" = "127.0.0.1" ]
  rm -f "$ADDR"/.refreshed-worker
  rrun ls >/dev/null
  for _ in $(seq 1 50); do [ -f "$ADDR/.refreshed-worker" ] && break; sleep 0.2; done
  [ -f "$ADDR/.refreshed-worker" ]
}
