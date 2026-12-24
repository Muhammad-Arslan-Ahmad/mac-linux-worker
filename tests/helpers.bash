# Shared test setup. The tests talk to a throwaway Ubuntu "worker" container over real SSH,
# through an ssh wrapper that adds a private config, so nothing in ~/.ssh is read or changed.
#
# Environment:
#   WORKER_TESTS=0   skip the tests that need the container (for example on a machine without Docker)

REPO_ROOT="$(cd "$(dirname "${BATS_TEST_FILENAME}")/.." && pwd)"
STATE="${BATS_RUN_TMPDIR:-${TMPDIR:-/tmp}}/mlw-tests"
PORT="${MLW_TEST_SSH_PORT:-22222}"
PORT2=$((PORT + 1))
CONTAINER="${MLW_TEST_PREFIX:-mlw-test}-worker"
CONTAINER2="${MLW_TEST_PREFIX:-mlw-test}-worker2"

have_worker() {
  [ "${WORKER_TESTS:-1}" != 0 ] && command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1
}

need_worker() {
  have_worker || skip "needs Docker for the test worker (set WORKER_TESTS=0 to skip on purpose)"
}

# Build and start two test workers once per run (worker on PORT, worker2 on PORT2, each with its own host key);
# write an ssh config (plus "worker3", an alias nothing listens on) and an ssh wrapper.
start_worker() {
  mkdir -p "$STATE/bin" "$STATE/home"
  if [ ! -f "$STATE/key" ]; then
    ssh-keygen -q -t ed25519 -N "" -C mlw-test -f "$STATE/key" </dev/null
  fi
  cp "$STATE/key.pub" "$REPO_ROOT/tests/worker/key.pub"
  docker build -q -t mlw-test-worker "$REPO_ROOT/tests/worker" >/dev/null
  rm -f "$REPO_ROOT/tests/worker/key.pub"
  stop_worker
  rm -f "$STATE/known_hosts"
  docker run -d --name "$CONTAINER" -p "127.0.0.1:$PORT:22" mlw-test-worker \
    sh -c 'rm -f /etc/ssh/ssh_host_*; ssh-keygen -A >/dev/null; exec /usr/sbin/sshd -D -e' >/dev/null
  docker run -d --name "$CONTAINER2" -p "127.0.0.1:$PORT2:22" mlw-test-worker \
    sh -c 'rm -f /etc/ssh/ssh_host_*; ssh-keygen -A >/dev/null; exec /usr/sbin/sshd -D -e' >/dev/null
  local h
  : > "$STATE/ssh_config"
  for h in "worker $PORT" "worker2 $PORT2" "worker3 $((PORT + 7))"; do
    # shellcheck disable=SC2086
    set -- $h
    cat >> "$STATE/ssh_config" <<EOF
Host $1
  HostName 127.0.0.1
  Port $2
  User tester
  HostKeyAlias $1
  IdentityFile $STATE/key
  IdentitiesOnly yes
  StrictHostKeyChecking accept-new
  UserKnownHostsFile $STATE/known_hosts
  LogLevel ERROR
EOF
  done
  printf '#!/bin/bash\nexec /usr/bin/ssh -F %q "$@"\n' "$STATE/ssh_config" > "$STATE/bin/ssh"
  chmod +x "$STATE/bin/ssh"
  local _try
  for h in worker worker2; do
    for _try in $(seq 1 30); do
      PATH="$STATE/bin:$PATH" ssh -o BatchMode=yes -o ConnectTimeout=2 "$h" true 2>/dev/null && continue 2
      sleep 1
    done
    echo "test $h did not come up" >&2
    return 1
  done
}

stop_worker() {
  docker rm -f "$CONTAINER" "$CONTAINER2" >/dev/null 2>&1 || true
}

# Put the repo's tools and the ssh wrapper first on PATH for one test. RHOST=worker keeps a test on the
# first worker only; the job registry goes to a per-test folder, never to the real ~/.local/state.
use_tools() {
  export PATH="$STATE/bin:$REPO_ROOT/bin:$PATH"
  export RHOST=worker RRUN_NS=testmac MLW_STATE_DIR="$BATS_TEST_TMPDIR/state" MLW_CONF_DIR="$BATS_TEST_TMPDIR/conf"
}

# Several workers: no RHOST, a per-test machines.conf listing worker and worker2 (pass more names to add some).
use_multi() {
  use_tools
  unset RHOST
  export MLW_CONF_DIR="$BATS_TEST_TMPDIR/conf"
  mkdir -p "$MLW_CONF_DIR"
  printf 'WORKERS="%s"\n' "${*:-worker worker2}" > "$MLW_CONF_DIR/machines.conf"
}

# A small git repo with one commit, one uncommitted change, one untracked and one ignored file.
make_project() {
  local dir="$1"
  mkdir -p "$dir"
  git -C "$dir" init -q
  printf 'committed\n' > "$dir/file.txt"
  printf 'secret.env\n' > "$dir/.gitignore"
  git -C "$dir" add . >/dev/null
  git -C "$dir" -c user.name=t -c user.email=t@example.com commit -qm init
  printf 'uncommitted change\n' > "$dir/file.txt"
  printf 'new file\n' > "$dir/untracked.txt"
  printf 'TOKEN=do-not-copy\n' > "$dir/secret.env"
}
