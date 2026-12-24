#!/usr/bin/env bats
# rrun end to end against the test worker.

load helpers

setup_file() {
  if have_worker; then start_worker; fi
}

teardown_file() {
  if have_worker; then stop_worker; fi
}

setup() {
  use_tools
  PROJECT="$BATS_TEST_TMPDIR/project-$RANDOM"
  make_project "$PROJECT"
  cd "$PROJECT"
}

@test "rrun --version prints the version" {
  run rrun --version
  [ "$status" -eq 0 ]
  [ "$output" = "rrun $(cat "$REPO_ROOT/VERSION")" ]
}

@test "a job sees committed, uncommitted and untracked files, but not ignored ones" {
  need_worker
  run rrun run -n files-$RANDOM -- bash -c 'cat file.txt untracked.txt; test ! -e secret.env && echo "no secret"'
  [ "$status" -eq 0 ]
  name="${lines[0]}"
  run rrun wait "$name"
  [ "$status" -eq 0 ]
  run rrun log "$name"
  [[ "$output" == *"uncommitted change"* ]]
  [[ "$output" == *"new file"* ]]
  [[ "$output" == *"no secret"* ]]
  rrun clean "$name"
}

@test "rrun wait exits with the job's own exit code" {
  need_worker
  name="fail-$RANDOM"
  rrun run -n "$name" -- bash -c 'exit 7'
  run rrun wait "$name"
  [ "$status" -eq 7 ]
  rrun clean "$name"
}

@test "-r saves the job's files and rrun fetch brings them back" {
  need_worker
  name="results-$RANDOM"
  rrun run -n "$name" -r -- bash -c 'echo built > out.txt'
  rrun wait "$name"
  run rrun fetch "$name"
  [ "$status" -eq 0 ]
  run git show "worker-results/$name:out.txt"
  [ "$output" = "built" ]
  rrun clean "$name"
}

@test "rrun ls, stop and clean manage a running job" {
  need_worker
  name="long-$RANDOM"
  rrun run -n "$name" -- sleep 300
  run rrun ls
  [[ "$output" == *"$name"*"running"* ]]
  run rrun stop "$name"
  [ "$status" -eq 0 ]
  run rrun ls
  [[ "$output" == *"$name"*"stopped"* ]]
  rrun clean "$name"
  run rrun ls
  [[ "$output" != *"$name"* ]]
}

@test "a job never changes the local repo's state" {
  need_worker
  before="$(git status --porcelain; git rev-parse HEAD)"
  name="state-$RANDOM"
  rrun run -n "$name" -- true
  rrun wait "$name"
  rrun clean "$name"
  [ "$before" = "$(git status --porcelain; git rev-parse HEAD)" ]
}

@test "rrun refuses bad job names, sizes and hosts" {
  run rrun run -n '../x' -- true
  [ "$status" -ne 0 ]
  [[ "$output" == *"bad or missing job name"* ]]
  run rrun run -m 12x -- true
  [ "$status" -ne 0 ]
  [[ "$output" == *"bad -m size"* ]]
  RHOST='-oProxyCommand=x' run rrun ls
  [ "$status" -ne 0 ]
  [[ "$output" == *"bad RHOST"* ]]
  run rrun log '..'
  [ "$status" -ne 0 ]
}

@test "rrun outside a git repo explains the problem" {
  cd "$BATS_TEST_TMPDIR"
  run rrun run -n x -- true
  [ "$status" -ne 0 ]
  [[ "$output" == *"inside a git repo"* ]]
}

# Poll the worker until a job's work dir is gone (auto clean runs just after the exit code is written).
work_gone() {
  local i
  for i in $(seq 1 30); do
    ssh -o BatchMode=yes worker "test ! -e ~/jobs/testmac/$1/work" && return 0
    sleep 1
  done
  return 1
}

@test "run --clean removes the work dir after the job but keeps log, exit, cmd and the -r branch" {
  need_worker
  name="ac-$RANDOM"
  rrun run -n "$name" -r --clean -- bash -c 'echo built > out.txt'
  rrun wait "$name"
  work_gone "$name"
  run ssh -o BatchMode=yes worker "cd ~/jobs/testmac/$name && cat exit && test -s log && test -s cmd && echo kept"
  [[ "$output" == *"kept"* ]]
  run rrun fetch "$name"
  [ "$status" -eq 0 ]
  run git show "worker-results/$name:out.txt"
  [ "$output" = "built" ]
  rrun clean "$name"
}

@test "RRUN_AUTOCLEAN=1 does the same as --clean, and a plain job keeps its work dir" {
  need_worker
  name="acenv-$RANDOM"; keep="keep-$RANDOM"
  RRUN_AUTOCLEAN=1 rrun run -n "$name" -- true
  rrun run -n "$keep" -- true
  rrun wait "$name"; rrun wait "$keep"
  work_gone "$name"
  run ssh -o BatchMode=yes worker "test -d ~/jobs/testmac/$keep/work && echo present"
  [[ "$output" == *"present"* ]]
  rrun clean "$name"; rrun clean "$keep"
}

@test "rrun gc removes only finished jobs that match the prefix" {
  need_worker
  tag="$RANDOM"
  rrun run -n "gca-$tag" -- true
  rrun run -n "gcb-$tag" -- true
  rrun run -n "gca-run-$tag" -- sleep 300
  rrun wait "gca-$tag"; rrun wait "gcb-$tag"
  run rrun gc --older 0 --prefix "^gca-$tag\$" --dry-run
  [[ "$output" == *"would remove gca-$tag"* ]]
  [[ "$output" != *"gcb-$tag"* ]]
  run rrun gc --older 0 --prefix "^gca-"
  [ "$status" -eq 0 ]
  [[ "$output" == *"removed gca-$tag"* ]]
  [[ "$output" != *"gca-run-$tag"* ]]
  run rrun ls
  [[ "$output" != *"gca-$tag "* ]]
  [[ "$output" == *"gcb-$tag"* ]]
  [[ "$output" == *"gca-run-$tag"*"running"* ]]
  rrun stop "gca-run-$tag"
  rrun clean "gca-run-$tag"; rrun clean "gcb-$tag"
}

@test "rrun gc needs --older and --prefix, and an old-enough job" {
  run rrun gc --prefix x
  [ "$status" -ne 0 ]
  run rrun gc --older 1h
  [ "$status" -ne 0 ]
  run rrun gc --older soon --prefix x
  [ "$status" -ne 0 ]
  run rrun gc --older 1h --prefix '('
  [ "$status" -ne 0 ]
}

@test "rrun gc exits 75 when the worker cannot be reached" {
  RHOST=worker3 RRUN_CONNECT_TIMEOUT=2 run rrun gc --older 1h --prefix x
  [ "$status" -eq 75 ]
  [[ "$output" == *"worker unreachable: worker3"* ]]
}

@test "rm_tree falls back to a root container when plain rm fails" {
  # Local test of the helper: a directory that rm cannot empty, and a fake docker that "is root".
  export HOME="$BATS_TEST_TMPDIR/home"; mkdir -p "$HOME/jobs/j1/work/sub" "$BATS_TEST_TMPDIR/fakebin"
  touch "$HOME/jobs/j1/work/sub/f"; chmod 555 "$HOME/jobs/j1/work/sub"
  cat > "$BATS_TEST_TMPDIR/fakebin/docker" <<'SH'
#!/bin/bash
# fake "docker run ... -v HOST:/j IMAGE -rf -- /j/NAME": remove the path as the owner would
echo "$@" > "$FAKE_DOCKER_LOG"
for a in "$@"; do case "$a" in /j/*) chmod -R u+w "$HOME/jobs/${a#/j/}"; rm -rf "$HOME/jobs/${a#/j/}" ;; esac; done
SH
  chmod +x "$BATS_TEST_TMPDIR/fakebin/docker"
  export FAKE_DOCKER_LOG="$BATS_TEST_TMPDIR/docker.log"
  eval "$(sed -n '/^rm_tree() {/,/^}/p' "$REPO_ROOT/bin/rrun")"
  if [ "$(id -u)" -eq 0 ]; then skip "root can remove it directly"; fi
  PATH="$BATS_TEST_TMPDIR/fakebin:$PATH" run rm_tree "$HOME/jobs/j1"
  [ "$status" -eq 0 ]
  [ ! -e "$HOME/jobs/j1" ]
  grep -q -- '--user root --entrypoint rm' "$FAKE_DOCKER_LOG"
  grep -q -- '/j/j1' "$FAKE_DOCKER_LOG"
  run rm_tree "/etc/hostname-not-mine"
  [ "$status" -eq 0 ]   # nothing there, nothing to do
}
