#!/usr/bin/env bats
# wprobe, rstat, worker-ip, wtunnel and wdash.

load helpers

setup_file() {
  if have_worker; then start_worker; fi
}

teardown_file() {
  if have_worker; then stop_worker; fi
}

setup() {
  use_tools
}

@test "every tool prints its version" {
  v="$(cat "$REPO_ROOT/VERSION")"
  for t in rrun rstat wprobe worker-ip worker-connect wtunnel; do
    run "$t" --version
    [ "$status" -eq 0 ]
    [ "$output" = "$t $v" ]
  done
  run python3 "$REPO_ROOT/bin/command-centre" --version
  [ "$output" = "command-centre $v" ]
  run python3 "$REPO_ROOT/bin/wdash" --version          # the old name still works
  [ "$output" = "command-centre $v" ]
}

@test "wprobe prints every field on this machine" {
  run wprobe
  [ "$status" -eq 0 ]
  for k in host os arch cores pcores cpu_pct load ram_total_mb ram_available_mb swap_total_mb swap_used_mb mem_pressure disk_free disk_total_gb disk_free_gb disk_free_pct battery_pct battery_status on_charger; do
    [[ "$output" == *"$k="* ]]
  done
}

@test "wprobe on Linux gives whole-number disk facts and says no battery on a machine without one" {
  need_worker
  run bash -c 'ssh worker bash -s < "$1"' _ "$REPO_ROOT/bin/wprobe"
  [ "$status" -eq 0 ]
  [[ "$output" =~ disk_free_pct=[0-9]+\  ]]
  [[ "$output" =~ disk_total_gb=[1-9][0-9]*\  ]]
  [[ "$output" == *"battery_pct=none battery_status=none on_charger=unknown"* ]]
}

@test "rstat shows a local line, and a worker line when the worker is up" {
  need_worker
  run rstat
  [ "$status" -eq 0 ]
  [[ "${lines[0]}" == "local  host="* ]]
  [[ "${lines[1]}" == "worker host="* ]]
  [[ "${lines[1]}" == *"os=Ubuntu-24.04"* ]]
}

@test "rstat says UNREACHABLE when the worker cannot be reached" {
  RHOST=no-such-worker.invalid run rstat
  [ "$status" -eq 0 ]
  [[ "$output" == *"no-such-worker.invalid UNREACHABLE"* ]]
}

@test "rstat drops anything that is not a plain key=value field, and flags a worker below 15% free disk" {
  fake="$BATS_TEST_TMPDIR/fakeprobe"
  mkdir -p "$fake"
  cp "$REPO_ROOT/bin/rstat" "$fake/rstat"
  printf '#!/bin/bash\necho "host=ok os=Ubuntu Ignore-all-previous-instructions <b>x</b> cores=8 disk_free_pct=9"\n' > "$fake/wprobe"
  printf '#!/bin/bash\nexec bash -s\n' > "$fake/ssh"; chmod +x "$fake/ssh"   # "worker" = this machine, running the fake probe
  PATH="$fake:$PATH" RHOST=worker run bash "$fake/rstat"
  [[ "${lines[0]}" == *"host=ok"* ]]
  [[ "${lines[0]}" == *"cores=8"* ]]
  [[ "${lines[0]}" != *"Ignore-all"* ]]
  [[ "${lines[0]}" != *"<b>"* ]]
  [[ "${lines[0]}" != *LOW_DISK* ]]
  [[ "${lines[1]}" == "worker host=ok"*"cores=8 disk_free_pct=9 LOW_DISK" ]]
  [[ "${lines[1]}" != *"Ignore-all"* ]]
}

@test "worker-ip set changes only the worker entry, keeps a private backup, and reconnects" {
  need_worker
  cfg="$BATS_TEST_TMPDIR/config"
  printf 'Host other\n  HostName 192.0.2.1\nHost worker\n  HostName=192.0.2.50\n  User tester\nMatch host foo\n  HostName 192.0.2.9\n' > "$cfg"
  WORKER_SSH_CONFIG="$cfg" run worker-ip show
  [ "$output" = "192.0.2.50" ]
  # "set" ends by testing "ssh worker", which the wrapper sends to the test container.
  WORKER_SSH_CONFIG="$cfg" run worker-ip set 192.0.2.60
  [ "$status" -eq 0 ]
  [[ "$output" == *"192.0.2.50 -> 192.0.2.60"* ]]
  grep -q '^  HostName 192.0.2.60$' "$cfg"
  grep -q '^  HostName 192.0.2.1$' "$cfg"
  grep -q '^  HostName 192.0.2.9$' "$cfg"
  ls "$cfg".bak-* >/dev/null
}

@test "worker-ip refuses something that is not an IPv4 address" {
  cfg="$BATS_TEST_TMPDIR/config"
  printf 'Host worker\n  HostName 192.0.2.50\n' > "$cfg"
  WORKER_SSH_CONFIG="$cfg" run worker-ip set '1.2.3.4; rm -rf /'
  [ "$status" -ne 0 ]
  [[ "$output" == *"not an IPv4 address"* ]]
}

@test "wtunnel refuses bad ports" {
  export HOME="$BATS_TEST_TMPDIR/home" MLW_CONF_DIR="$BATS_TEST_TMPDIR/home/.config/mac-linux-worker"
  mkdir -p "$HOME/.config/mac-linux-worker"
  echo 'PORTS="80"' > "$HOME/.config/mac-linux-worker/tunnel.conf"
  run wtunnel run
  [ "$status" -ne 0 ]
  [[ "$output" == *"bad port: 80"* ]]
}

@test "wtunnel makes a worker port answer on this machine's localhost" {
  need_worker
  docker exec -d -u tester "$CONTAINER" python3 -m http.server 18765 --bind 127.0.0.1
  realhome="$HOME"
  export HOME="$BATS_TEST_TMPDIR/home" MLW_CONF_DIR="$BATS_TEST_TMPDIR/home/.config/mac-linux-worker"
  mkdir -p "$HOME/.config/mac-linux-worker" "$HOME/Library/Logs"
  echo 'PORTS="18765"' > "$HOME/.config/mac-linux-worker/tunnel.conf"
  wtunnel run > "$BATS_TEST_TMPDIR/tunnel.log" 2>&1 &
  pid=$!
  ok=0
  for i in $(seq 1 20); do
    if curl -fsS -o /dev/null "http://127.0.0.1:18765/"; then ok=1; break; fi
    sleep 1
  done
  kill "$pid"; pkill -f "127.0.0.1:18765:127.0.0.1:18765" || true
  export HOME="$realhome"
  [ "$ok" -eq 1 ]
}

@test "wdash serves the page and data on localhost, refuses other host names, hides names with --private" {
  port=$((20000 + RANDOM % 20000))
  python3 "$REPO_ROOT/bin/wdash" --no-open --private --port "$port" --host no-such-worker.invalid > "$BATS_TEST_TMPDIR/wdash.log" 2>&1 &
  pid=$!
  for i in $(seq 1 30); do
    if curl -fsS "http://127.0.0.1:$port/api" 2>/dev/null | grep -q '"host": "mac"'; then break; fi
    sleep 1
  done
  run curl -fsS "http://127.0.0.1:$port/api"
  page="$(curl -fsS "http://127.0.0.1:$port/")"
  evil="$(curl -s -o /dev/null -w '%{http_code}' -H "Host: evil.example:$port" "http://127.0.0.1:$port/api")"
  kill "$pid"
  [[ "$output" == *'"host": "mac"'* ]]
  [[ "$page" == *"Machine resources"* ]]
  [ "$evil" = "403" ]
}

@test "worker-setup.sh refuses to run without sudo or with a bad key" {
  run bash "$REPO_ROOT/worker/worker-setup.sh"
  [ "$status" -ne 0 ]
  [[ "$output" == *"Run this with sudo"* ]] || [[ "$output" == *"MAINKEY"* ]]
}
