# Shared test setup. The tests talk to a throwaway Ubuntu "worker" container over real SSH,
# through an ssh wrapper that adds a private config, so nothing in ~/.ssh is read or changed.
#
# Environment:
#   WORKER_TESTS=0   skip the tests that need the container (for example on a machine without Docker)

REPO_ROOT="$(cd "$(dirname "${BATS_TEST_FILENAME}")/.." && pwd)"
STATE="${BATS_RUN_TMPDIR:-${TMPDIR:-/tmp}}/mlw-tests"
PORT="${MLW_TEST_SSH_PORT:-22222}"
CONTAINER="mlw-test-worker"

have_worker() {
  [ "${WORKER_TESTS:-1}" != 0 ] && command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1
}

need_worker() {
  have_worker || skip "needs Docker for the test worker (set WORKER_TESTS=0 to skip on purpose)"
}

# Build and start the test worker once per run; write an ssh config and an ssh wrapper.
start_worker() {
  mkdir -p "$STATE/bin" "$STATE/home"
  if [ ! -f "$STATE/key" ]; then
    ssh-keygen -q -t ed25519 -N "" -C mlw-test -f "$STATE/key" </dev/null
  fi
  cp "$STATE/key.pub" "$REPO_ROOT/tests/worker/key.pub"
  docker build -q -t mlw-test-worker "$REPO_ROOT/tests/worker" >/dev/null
  rm -f "$REPO_ROOT/tests/worker/key.pub"
  docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
  docker run -d --name "$CONTAINER" -p "127.0.0.1:$PORT:22" mlw-test-worker >/dev/null
  cat > "$STATE/ssh_config" <<EOF
Host worker
  HostName 127.0.0.1
  Port $PORT
  User tester
  IdentityFile $STATE/key
  IdentitiesOnly yes
  StrictHostKeyChecking accept-new
  UserKnownHostsFile $STATE/known_hosts
  LogLevel ERROR
EOF
  printf '#!/bin/bash\nexec /usr/bin/ssh -F %q "$@"\n' "$STATE/ssh_config" > "$STATE/bin/ssh"
  chmod +x "$STATE/bin/ssh"
  local _try
  for _try in $(seq 1 30); do
    PATH="$STATE/bin:$PATH" ssh -o BatchMode=yes -o ConnectTimeout=2 worker true 2>/dev/null && return 0
    sleep 1
  done
  echo "test worker did not come up" >&2
  return 1
}

stop_worker() {
  docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
}

# Put the repo's tools and the ssh wrapper first on PATH for one test.
use_tools() {
  export PATH="$STATE/bin:$REPO_ROOT/bin:$PATH"
  export RHOST=worker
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
