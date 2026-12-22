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
