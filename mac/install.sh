#!/usr/bin/env bash
# install.sh: set up the Mac side. Safe to run twice.
#   - links rstat, rrun, wprobe, wdash, command-centre, worker-ip, worker-connect, wtunnel and worker-status.sh into ~/bin (they stay in this repo, so a git pull updates them)
#   - creates ~/.config/mac-linux-worker/machines.conf (WORKERS="worker") if it is missing; add more ssh aliases there
#   - puts ~/bin on PATH in ~/.zshrc
#   - adds the start-of-session check and permission rules to ~/.claude/settings.json (backup first)
# Usage: bash mac/install.sh            read-only commands (rstat, rrun ls/log/wait, wtunnel status) run without
#                                       a prompt; Claude still asks before it starts a job or runs ssh on the worker
#        bash mac/install.sh --trust    also let Claude start rrun jobs (any command, on the worker) without asking
# It does not touch ~/.ssh: docs/SETUP.md, Mac step 10 adds the "worker" entry to ~/.ssh/config.
set -euo pipefail
TRUST=0
[ "${1:-}" = "--trust" ] && TRUST=1
REPO=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p "$HOME/bin" "$HOME/.claude"

for t in rstat rrun wprobe wdash command-centre worker-ip worker-connect wtunnel worker-status.sh; do
  chmod +x "$REPO/bin/$t"
  if [ -e "$HOME/bin/$t" ] && [ ! -L "$HOME/bin/$t" ]; then
    mv "$HOME/bin/$t" "$HOME/bin/$t.before-mac-linux-worker"; echo "kept your old ~/bin/$t as ~/bin/$t.before-mac-linux-worker"
  fi
  ln -sfn "$REPO/bin/$t" "$HOME/bin/$t"
done
echo "linked tools into ~/bin"

CONF_DIR="${MLW_CONF_DIR:-$HOME/.config/mac-linux-worker}"
if [ ! -f "$CONF_DIR/machines.conf" ]; then
  mkdir -p "$CONF_DIR"
  printf '# ssh aliases of your workers (each needs a Host block in ~/.ssh/config); the first is the default\nWORKERS="worker"\n' > "$CONF_DIR/machines.conf"
  echo "created $CONF_DIR/machines.conf (add more workers there, for example WORKERS=\"worker worker2\")"
fi

if ! grep -qs 'HOME/bin' "$HOME/.zshrc"; then
  # shellcheck disable=SC2016  # $HOME and $PATH must stay literal in ~/.zshrc
  printf '\n# worker tools (mac-linux-worker)\nexport PATH="$HOME/bin:$PATH"\n' >> "$HOME/.zshrc"
  echo "added ~/bin to PATH in ~/.zshrc (new terminals pick it up)"
fi

TRUST=$TRUST python3 - <<'EOF_PY'
import json, os, shutil, time
path = os.path.expanduser("~/.claude/settings.json")
data = {}
if os.path.exists(path):
    shutil.copy2(path, path + ".bak-" + time.strftime("%Y%m%d%H%M%S"))
    with open(path) as f:
        data = json.load(f)
allow = data.setdefault("permissions", {}).setdefault("allow", [])
rules = ["Bash(rstat)", "Bash(rrun ls)", "Bash(rrun log *)", "Bash(rrun wait *)", "Bash(rrun status *)", "Bash(wtunnel status)"]
if os.environ.get("TRUST") == "1":
    rules += ["Bash(rrun *)", "Bash(wdash *)"]
for rule in rules:
    if rule not in allow:
        allow.append(rule)
hook_cmd = "~/bin/worker-status.sh"
entries = data.setdefault("hooks", {}).setdefault("SessionStart", [])
if not any(h.get("command") == hook_cmd for e in entries for h in e.get("hooks", [])):
    entries.append({"matcher": "startup|resume",
                    "hooks": [{"type": "command", "command": hook_cmd, "timeout": 30}]})
tmp = path + ".tmp"
with open(tmp, "w") as f:
    json.dump(data, f, indent=2)
    f.write("\n")
os.replace(tmp, path)
print("updated", path)
EOF_PY
echo "done"
