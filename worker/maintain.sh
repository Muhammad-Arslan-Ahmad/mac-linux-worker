#!/usr/bin/env bash
# maintain.sh: hourly self-maintenance of a worker. Installed by worker-setup.sh, run by mlw-maintain.timer.
# Removes the work/ copy of finished, non-running jobs older than KEEP_HOURS, prunes stale git worktrees,
# prunes Docker (never volumes, never image prune -a) when disk is low. --dry-run removes nothing.
set -u
DRY=0
[ "${1:-}" = "--dry-run" ] && DRY=1
[ "${MLW_FAKE_UID:-$(id -u)}" != 0 ] || { echo "mlw-maintain: refusing to run as root"; exit 1; }

CONF="${MLW_CONF:-/etc/mac-linux-worker/maintain.conf}"
JOBS="${MLW_JOBS_DIR:-$HOME/jobs}"
REPOS="${MLW_REPOS_DIR:-$HOME/repos}"
KEEP_HOURS=24 LOW_FREE_PCT=15 CRIT_FREE_PCT=10 DOCKER_PRUNE=yes
# shellcheck disable=SC1090
[ -r "$CONF" ] && . "$CONF"

free_pct() {
  if [ -n "${MLW_FREE_PCT:-}" ]; then echo "$MLW_FREE_PCT"; return; fi
  df -P "$JOBS" 2>/dev/null | awk 'NR==2{gsub("%","",$5); print 100-$5}'
}

REMOVED=0
prune_job() { # dir hours
  local d="$1" mins=$(( $2 * 60 )) name
  [ -d "$d/work" ] && [ -f "$d/exit" ] || return 0
  name=$(basename "$d")
  tmux has-session -t "rrun-$name" 2>/dev/null && return 0
  [ -n "$(find "$d/exit" -mmin +"$mins" 2>/dev/null)" ] || return 0
  if [ "$DRY" = 1 ]; then echo "would remove $d/work"; else rm -rf "$d/work"; fi
  REMOVED=$((REMOVED + 1))
}

prune_jobs() { # hours
  local d c
  for d in "$JOBS"/*/; do
    d="${d%/}"
    [ -d "$d" ] || continue
    if [ -e "$d/cmd" ] || [ -e "$d/log" ]; then
      prune_job "$d" "$1"
    else
      for c in "$d"/*/; do
        c="${c%/}"
        { [ -e "$c/cmd" ] || [ -e "$c/log" ]; } && prune_job "$c" "$1"
      done
    fi
  done
  return 0
}

prune_worktrees() {
  local g
  [ "$DRY" = 1 ] && return 0
  for g in "$REPOS"/*.git "$REPOS"/*/*.git; do
    [ -d "$g" ] && git -C "$g" worktree prune 2>/dev/null
  done
  return 0
}

DOCKER=no
prune_docker() {
  command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1 || return 0
  DOCKER=yes
  [ "$DRY" = 1 ] && { echo "would prune Docker (builder cache, stopped containers, dangling images)"; return 0; }
  docker builder prune -f >/dev/null 2>&1
  docker container prune -f >/dev/null 2>&1
  docker image prune -f >/dev/null 2>&1
  return 0
}

prune_jobs "$KEEP_HOURS"
prune_worktrees
if [ "$(free_pct)" -lt "$LOW_FREE_PCT" ] && [ "$DOCKER_PRUNE" = yes ]; then prune_docker; fi
if [ "$(free_pct)" -lt "$CRIT_FREE_PCT" ]; then
  prune_jobs 6
  prune_worktrees
fi

verb=removed; [ "$DRY" = 1 ] && verb="would remove"
line="mlw-maintain: $verb $REMOVED job copies, docker pruned $DOCKER, free $(free_pct)%"
echo "$line"
if [ "$DRY" = 0 ] && command -v logger >/dev/null 2>&1; then logger -t mlw-maintain "$line" || true; fi
exit 0
