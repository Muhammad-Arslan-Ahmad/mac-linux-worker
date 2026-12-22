#!/usr/bin/env bash
# Claude Code SessionStart hook: prints live facts about both machines. Always exits 0.
# macOS has no `timeout`, so perl's alarm caps the run at 12 seconds.
out=$(perl -e 'alarm 12; exec @ARGV' "$HOME/bin/rstat" 2>&1) || true
# shellcheck disable=SC2016  # the backticks are literal text for Claude
printf 'Live resource check at %s:\n%s\nRAM is not pooled: one process can use only the RAM of the host it runs on. Heavy jobs go to the worker with `rrun`; fresh numbers come from `rstat`; live graphs from `wdash`.\n' "$(date '+%F %H:%M')" "$out"
exit 0
