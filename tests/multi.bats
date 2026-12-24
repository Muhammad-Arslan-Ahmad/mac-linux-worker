#!/usr/bin/env bats
# Several workers: placement, the job registry, ls, prune, rstat, tunnels, worker-ip NAME, install.

load helpers

setup_file() {
  if have_worker; then start_worker; fi
}

teardown_file() {
  if have_worker; then stop_worker; fi
}

setup() {
  use_multi
  PROJECT="$BATS_TEST_TMPDIR/project-$RANDOM"
  make_project "$PROJECT"
  cd "$PROJECT"
}

teardown() {
  if [ -n "${TPID:-}" ]; then kill "$TPID" 2>/dev/null || true; fi
}

@test "--on worker2 runs the job there; log, wait and clean find it with no --on; its name is taken" {
  need_worker
  name="m2-$RANDOM"
  run rrun run -n "$name" --on worker2 -- echo from-worker2
  [ "$status" -eq 0 ]
  grep -q "^$name"$'\t'"worker2"$'\t' "$MLW_STATE_DIR/jobs.tsv"
  run ssh worker2 "test -d ~/jobs/testmac/$name"
  [ "$status" -eq 0 ]
  run ssh worker "test -e ~/jobs/testmac/$name"
  [ "$status" -ne 0 ]
  run rrun ls --on worker
  [[ "$output" != *"$name"* ]]
  run rrun wait "$name"
  [ "$status" -eq 0 ]
  run rrun log "$name"
  [[ "$output" == *"from-worker2"* ]]
  cp "$MLW_STATE_DIR/jobs.tsv" "$BATS_TEST_TMPDIR/jobs.bak"; rm "$MLW_STATE_DIR/jobs.tsv"
  run rrun log "$name"                       # no registry line: it asks every worker
  [[ "$output" == *"from-worker2"* ]]
  cp "$BATS_TEST_TMPDIR/jobs.bak" "$MLW_STATE_DIR/jobs.tsv"
  run rrun run -n "$name" --on worker2 -- true
  [ "$status" -ne 0 ]
  [[ "$output" == *"already exists"* ]]
  rrun clean "$name"
  run grep -c "^$name"$'\t' "$MLW_STATE_DIR/jobs.tsv"
  [ "$output" = "0" ]
  run ssh worker2 "test -e ~/jobs/testmac/$name"
  [ "$status" -ne 0 ]
}

@test "--on auto probes the real workers and runs the job on the one it picks" {
  need_worker
  name="auto-$RANDOM"
  run rrun run -n "$name" --on auto -- true
  [ "$status" -eq 0 ]
  [[ "$output" == *"rrun: auto picked worker"*" free disk)"* ]]
  rrun wait "$name"
  rrun clean "$name"
}

@test "--on auto skips a worker with under 10% free disk or no answer, and prefers the less loaded one" {
  need_worker
  probe="$BATS_TEST_TMPDIR/probe"
  export RRUN_AUTO_TEST_PROBE="$probe"
  # worker is first and idle but nearly full; worker3 has no line (unreachable)
  use_multi worker worker2 worker3
  printf 'worker cores=8 load=0.0/0/0 ram_available_mb=20000 disk_free_pct=5 disk_free_gb=3\nworker2 cores=8 load=2.0/0/0 ram_available_mb=20000 disk_free_pct=50 disk_free_gb=50\n' > "$probe"
  name="a1-$RANDOM"
  run rrun run -n "$name" --on auto -- true
  [[ "$output" == *"auto picked worker2 ("* ]]
  rrun wait "$name"
  rrun clean "$name"
  # now worker2 is first in the list but busy, worker is idle and has room
  use_multi worker2 worker worker3
  printf 'worker cores=8 load=0.5/0/0 ram_available_mb=20000 disk_free_pct=50 disk_free_gb=50\nworker2 cores=8 load=6.0/0/0 ram_available_mb=20000 disk_free_pct=50 disk_free_gb=50\n' > "$probe"
  name="a2-$RANDOM"
  run rrun run -n "$name" --on auto -- true
  [[ "$output" == *"auto picked worker ("* ]]
  rrun wait "$name"
  rrun clean "$name"
}

@test "rrun ls shows the jobs of every machine and UNREACHABLE for a configured worker that is down" {
  need_worker
  use_multi worker worker2 worker3
  a="lsa-$RANDOM"; b="lsb-$RANDOM"
  rrun run -n "$a" --on worker -- true
  rrun run -n "$b" --on worker2 -- true
  rrun wait "$a"; rrun wait "$b"
  run rrun ls
  [ "$status" -eq 0 ]
  echo "$output" | grep -Eq "^worker +$a +done exit=0"
  echo "$output" | grep -Eq "^worker2 +$b +done exit=0"
  echo "$output" | grep -Eq "^worker3 +UNREACHABLE"
  rrun clean "$a"; rrun clean "$b"
}

@test "a job in the old ~/jobs/NAME layout is still listed, read, protected from reuse and cleaned" {
  need_worker
  old="leg-$RANDOM"
  rrun run -n "new-$RANDOM" --on worker -- true     # makes the namespace folder exist
  ssh worker "mkdir -p ~/jobs/$old/work && echo 'echo old' > ~/jobs/$old/cmd && echo 'old log line' > ~/jobs/$old/log && echo 0 > ~/jobs/$old/exit"
  run rrun ls --on worker
  echo "$output" | grep -Eq "^worker +$old +done exit=0"
  run bash -c 'echo "$1" | grep -Eq "^worker +(testmac|work) "' _ "$output"   # neither the namespace folder nor a job's work/ is a job
  [ "$status" -ne 0 ]
  run rrun log "$old"
  [[ "$output" == *"old log line"* ]]
  run rrun run -n "$old" --on worker -- true
  [ "$status" -ne 0 ]
  [[ "$output" == *"already exists"* ]]
  rrun clean "$old"
  run ssh worker "test -e ~/jobs/$old"
  [ "$status" -ne 0 ]
}

@test "prune --older removes only the work/ copy of a finished job old enough, never a running job's" {
  need_worker
  fin="prf-$RANDOM"; live="prl-$RANDOM"
  rrun run -n "$fin" --on worker -- true
  rrun wait "$fin"
  rrun run -n "$live" --on worker -- sleep 300
  run rrun prune --on worker --older 24
  [ "$status" -eq 0 ]
  run ssh worker "test -d ~/jobs/testmac/$fin/work"
  [ "$status" -eq 0 ]
  run rrun prune --on worker --older 0
  [[ "$output" == "worker: removed "*" old job copies, free now "* ]]
  run ssh worker "test -d ~/jobs/testmac/$fin/work"
  [ "$status" -ne 0 ]
  run ssh worker "test -f ~/jobs/testmac/$fin/log && test -f ~/jobs/testmac/$fin/exit && test -d ~/jobs/testmac/$live/work"
  [ "$status" -eq 0 ]
  rrun stop "$live"
  rrun clean "$live"; rrun clean "$fin"
}

@test "rstat prints the local line and one line per configured worker" {
  need_worker
  run rstat
  [ "$status" -eq 0 ]
  [ "${#lines[@]}" -eq 3 ]
  [[ "${lines[0]}" == "local  host="* ]]
  [[ "${lines[1]}" == "worker host="* ]]
  [[ "${lines[2]}" == "worker2 host="* ]]
}

@test "wtunnel TUNNELS sends worker2's port to a different local port, and TERM takes every ssh down" {
  need_worker
  for c in "$CONTAINER:one" "$CONTAINER2:two"; do
    docker exec -d -u tester "${c%%:*}" sh -c "mkdir -p /tmp/w && cd /tmp/w && echo ${c##*:} > id && exec python3 -m http.server 18771 --bind 127.0.0.1"
  done
  export HOME="$BATS_TEST_TMPDIR/home"
  mkdir -p "$HOME/Library/Logs"
  printf 'TUNNELS="worker:18771 worker2:18771=18772"\n' > "$MLW_CONF_DIR/tunnel.conf"
  wtunnel run > "$BATS_TEST_TMPDIR/tunnel.log" 2>&1 &
  TPID=$!
  one=""; two=""
  for i in $(seq 1 30); do
    one=$(curl -fsS "http://127.0.0.1:18771/id" 2>/dev/null || true); two=$(curl -fsS "http://127.0.0.1:18772/id" 2>/dev/null || true)
    if [ "$one" = one ] && [ "$two" = two ]; then break; fi
    sleep 1
  done
  [ "$one" = one ]
  [ "$two" = two ]
  run wtunnel status
  [[ "$output" == *"localhost:18772 -> worker2:18771  ok"* ]]
  kill "$TPID"; wait "$TPID" 2>/dev/null || true; TPID=""
  for i in $(seq 1 10); do pgrep -f "127.0.0.1:1877[12]:127.0.0.1:18771" >/dev/null || break; sleep 1; done
  run pgrep -f "127.0.0.1:1877[12]:127.0.0.1:18771"
  [ "$status" -ne 0 ]
}

@test "wtunnel refuses two tunnels that want the same local port" {
  printf 'TUNNELS="worker:18771 worker2:18772=18771"\n' > "$MLW_CONF_DIR/tunnel.conf"
  run wtunnel run
  [ "$status" -ne 0 ]
  [[ "$output" == *"duplicate local port: 18771"* ]]
}

@test "worker-ip NAME reads and edits only that worker's block; without NAME it means the first worker" {
  need_worker
  cfg="$BATS_TEST_TMPDIR/config"
  printf 'Host worker\n  HostName 192.0.2.1\nHost worker2\n  HostName 192.0.2.2\n  User tester\n' > "$cfg"
  export WORKER_SSH_CONFIG="$cfg"
  run worker-ip worker2 show
  [ "$output" = "192.0.2.2" ]
  run worker-ip show
  [ "$output" = "192.0.2.1" ]
  # "set" ends by testing "ssh worker2", which the wrapper sends to the second test container.
  run worker-ip worker2 set 192.0.2.60
  [ "$status" -eq 0 ]
  [[ "$output" == *"worker2: 192.0.2.2 -> 192.0.2.60"* ]]
  grep -q '^  HostName 192.0.2.60$' "$cfg"
  grep -q '^  HostName 192.0.2.1$' "$cfg"
}

@test "install.sh creates machines.conf with the default worker once and keeps an edited one" {
  export HOME="$BATS_TEST_TMPDIR/inst"
  unset MLW_CONF_DIR
  mkdir -p "$HOME"
  run bash "$REPO_ROOT/mac/install.sh"
  [ "$status" -eq 0 ]
  [[ "$output" == *"machines.conf"* ]]
  grep -qx 'WORKERS="worker"' "$HOME/.config/mac-linux-worker/machines.conf"
  echo 'WORKERS="a b"' > "$HOME/.config/mac-linux-worker/machines.conf"
  run bash "$REPO_ROOT/mac/install.sh"
  grep -qx 'WORKERS="a b"' "$HOME/.config/mac-linux-worker/machines.conf"
}

@test "prune refuses an over-long --older value and removes nothing" {
  need_worker
  fin="prx-$RANDOM"
  rrun run -n "$fin" --on worker -- true
  rrun wait "$fin"
  run rrun prune --on worker --older 1234567
  [ "$status" -ne 0 ]
  [[ "$output" == *"bad --older value"* ]]
  run ssh worker "test -d ~/jobs/testmac/$fin/work"
  [ "$status" -eq 0 ]
  rrun clean "$fin"
}

@test "--on rejects glob characters, and all is refused outside ls, prune and gc" {
  run rrun clean nothing --on '*'
  [ "$status" -ne 0 ]
  [[ "$output" == *"bad --on value"* ]]
  run rrun clean nothing --on all
  [ "$status" -ne 0 ]
  [[ "$output" == *"--on all works only with ls, prune and gc"* ]]
  run rrun ls --on auto
  [ "$status" -ne 0 ]
  [[ "$output" == *"--on auto works only with run"* ]]
}

@test "wtunnel refuses a tunnel with an empty remote or local port" {
  for spec in "worker:8081=" "worker:=9000"; do
    printf 'TUNNELS="%s"\n' "$spec" > "$MLW_CONF_DIR/tunnel.conf"
    run wtunnel run
    [ "$status" -ne 0 ]
    [[ "$output" == *"must not be empty"* ]]
  done
}

@test "stop never kills a job that exists only under another Mac's namespace" {
  need_worker
  n="stp-$RANDOM"
  ssh worker "mkdir -p ~/jobs/othermac/$n && echo 'sleep 300' > ~/jobs/othermac/$n/cmd && tmux new-session -d -s rrun-$n 'sleep 300'"
  run rrun stop "$n" --on worker
  [ "$status" -ne 0 ]
  run ssh worker "tmux has-session -t rrun-$n"
  [ "$status" -eq 0 ]
  ssh worker "tmux kill-session -t rrun-$n; rm -rf ~/jobs/othermac/$n"
}

@test "rrun ls drops control characters from another Mac's job command" {
  need_worker
  n="esc-$RANDOM"
  ssh worker "mkdir -p ~/jobs/othermac/$n && printf 'echo \\033]0;pwned\\007hi\\n' > ~/jobs/othermac/$n/cmd"
  run rrun ls --on worker
  ssh worker "rm -rf ~/jobs/othermac/$n"
  [[ "$output" == *"$n"* ]]
  [[ "$output" != *$'\033'* ]]
  [[ "$output" != *$'\007'* ]]
}
