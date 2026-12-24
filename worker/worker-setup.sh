#!/usr/bin/env bash
# worker-setup.sh: one-time setup of an Ubuntu laptop as a remote worker for a Mac on the same Wi-Fi.
# Run on the WORKER, from your normal account (not as root):
#   sudo MAINKEY='ssh-ed25519 AAAA... you@mac' bash worker-setup.sh
# It installs SSH, git, tmux, mDNS and Node 24; adds the Mac's key; switches SSH to key-only;
# keeps the laptop awake with the lid closed on a charger (suspends on battery), connects Wi-Fi at boot,
# installs hourly self-maintenance (disk clean-up); and prints what the Mac needs.
# Safe to run twice: re-running it is also how an existing worker is upgraded.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
ETC="${ETC:-/etc}"
NODE_MAJOR="${NODE_MAJOR:-24}"

[ "$(id -u)" = 0 ] || { echo "Run this with sudo."; exit 1; }
MAINKEY="${MAINKEY:?set MAINKEY to the public key of the Mac}"
WUSER="${SUDO_USER:?run this with sudo from your normal account, not as root}"
[ "$WUSER" != root ] || { echo "Run this with sudo from your normal account, not from a root shell."; exit 1; }
[ "$(printf '%s\n' "$MAINKEY" | wc -l)" -eq 1 ] || { echo "MAINKEY must be exactly one line (one public key)."; exit 1; }
case "$MAINKEY" in
  ssh-ed25519\ *|ssh-rsa\ *|ecdsa-sha2-*\ *) ;;
  *) echo "MAINKEY does not look like an SSH public key."; exit 1 ;;
esac
LIBDIR="${LIBDIR:-/usr/local/lib/mac-linux-worker}"
WHOME=$(getent passwd "$WUSER" | cut -d: -f6)

echo "== 1/8 packages"
apt-get update -qq
apt-get install -y openssh-server git tmux avahi-daemon curl xz-utils ca-certificates gpgv smartmontools

echo "== 2/8 Node $NODE_MAJOR (official build from nodejs.org, signature and checksum verified)"
have=$(node -v 2>/dev/null | sed 's/^v\([0-9]*\).*/\1/' || true)
if [ "$have" = "$NODE_MAJOR" ]; then
  echo "node $(node -v) already installed"
else
  case "$(uname -m)" in x86_64) narch=x64 ;; aarch64) narch=arm64 ;; *) echo "unsupported CPU $(uname -m)"; exit 1 ;; esac
  base="https://nodejs.org/dist/latest-v${NODE_MAJOR}.x"
  tmp=$(mktemp -d)
  curl -fsSL "$base/SHASUMS256.txt" -o "$tmp/SHASUMS256.txt"
  curl -fsSL "$base/SHASUMS256.txt.sig" -o "$tmp/SHASUMS256.txt.sig"
  # The checksum list must be signed by a Node.js release key (keyring from the nodejs/release-keys repo).
  curl -fsSL "https://github.com/nodejs/release-keys/raw/HEAD/gpg/pubring.kbx" -o "$tmp/pubring.kbx"
  gpgv --keyring "$tmp/pubring.kbx" "$tmp/SHASUMS256.txt.sig" "$tmp/SHASUMS256.txt" \
    || { echo "the Node.js checksum list is not signed by a Node.js release key; stopping"; exit 1; }
  file=$(grep -o "node-v[0-9.]*-linux-${narch}\.tar\.xz" "$tmp/SHASUMS256.txt" | head -1)
  [ -n "$file" ] || { echo "could not find the Node $NODE_MAJOR build"; exit 1; }
  curl -fsSL "$base/$file" -o "$tmp/$file"
  (cd "$tmp" && grep " $file\$" SHASUMS256.txt | sha256sum -c -)
  tar -xJf "$tmp/$file" -C /usr/local --strip-components=1 --exclude CHANGELOG.md --exclude LICENSE --exclude README.md
  rm -rf "$tmp"
  echo "installed node $(/usr/local/bin/node -v), npm $(/usr/local/bin/npm -v)"
fi

echo "== 3/8 allow the Mac's key"
install -d -m 700 -o "$WUSER" -g "$WUSER" "$WHOME/.ssh"
touch "$WHOME/.ssh/authorized_keys"
grep -qxF "$MAINKEY" "$WHOME/.ssh/authorized_keys" || printf '%s\n' "$MAINKEY" >> "$WHOME/.ssh/authorized_keys"
chown "$WUSER:$WUSER" "$WHOME/.ssh/authorized_keys"
chmod 600 "$WHOME/.ssh/authorized_keys"

echo "== 4/8 SSH: key login only"
install -d "$ETC/ssh/sshd_config.d"
SSHD_CONF="$ETC/ssh/sshd_config.d/00-worker.conf"; SSHD_PREV=""
if [ -f "$SSHD_CONF" ]; then SSHD_PREV=$(mktemp); cp -p "$SSHD_CONF" "$SSHD_PREV"; fi
printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\nPubkeyAuthentication yes\nMaxSessions 64\nMaxStartups 30:50:100\n' > "$ETC/ssh/sshd_config.d/00-worker.conf"
if ! sshd -t; then
  if [ -n "$SSHD_PREV" ]; then cp -p "$SSHD_PREV" "$SSHD_CONF"; rm -f "$SSHD_PREV"; else rm -f "$SSHD_CONF"; fi
  echo "sshd rejected the config; the change was undone."; exit 1
fi
if [ -n "$SSHD_PREV" ]; then rm -f "$SSHD_PREV"; fi
systemctl enable --now ssh
systemctl reload ssh || systemctl restart ssh
if ! sshd -T 2>/dev/null | grep -qi '^passwordauthentication no'; then
  echo "WARNING: SSH still accepts passwords. Another setting wins over ours: check /etc/ssh/sshd_config"
  echo "         and /etc/ssh/sshd_config.d/ for 'PasswordAuthentication yes', remove it, then: sudo systemctl reload ssh"
fi
systemctl enable --now avahi-daemon

echo "== 5/8 power: lid closed on a charger stays awake, suspend on battery, clean shutdown on an empty battery"
install -d "$ETC/systemd/logind.conf.d"
printf '[Login]\nHandleLidSwitch=suspend\nHandleLidSwitchExternalPower=ignore\nHandleLidSwitchDocked=ignore\nIdleAction=ignore\n' > "$ETC/systemd/logind.conf.d/lid.conf"
systemctl unmask sleep.target suspend.target hibernate.target hybrid-sleep.target >/dev/null 2>&1 || true
UPOWER="$ETC/UPower/UPower.conf"
if [ -f "$UPOWER" ]; then
  if grep -q '^CriticalPowerAction=PowerOff$' "$UPOWER"; then
    :
  elif grep -q '^#\?CriticalPowerAction=' "$UPOWER"; then
    sed -i.bak 's/^#\?CriticalPowerAction=.*/CriticalPowerAction=PowerOff/' "$UPOWER"
  else
    cp "$UPOWER" "$UPOWER.bak"
    printf 'CriticalPowerAction=PowerOff\n' >> "$UPOWER"
  fi
fi
if command -v nmcli >/dev/null 2>&1; then
  wifi=$(nmcli -t -f UUID,TYPE connection show --active 2>/dev/null | awk -F: '$2=="802-11-wireless"{print $1; exit}')
  if [ -n "$wifi" ]; then
    nmcli connection modify "$wifi" connection.autoconnect yes connection.permissions "" >/dev/null 2>&1 \
      && echo "Wi-Fi: connects at boot, before anyone logs in" \
      || echo "Wi-Fi: could not change the connection settings (skipped)"
  fi
fi

echo "== 6/8 folders"
install -d -o "$WUSER" -g "$WUSER" "$WHOME/repos" "$WHOME/jobs"

echo "== 7/8 self-maintenance (hourly: remove old job copies, prune Docker when disk is low)"
install -d "$LIBDIR" "$ETC/mac-linux-worker"
cat > "$LIBDIR/maintain.sh" <<'MLW_MAINTAIN_EOF'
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
MLW_MAINTAIN_EOF
chmod 755 "$LIBDIR/maintain.sh"
[ -f "$ETC/mac-linux-worker/maintain.conf" ] || printf 'KEEP_HOURS=24\nLOW_FREE_PCT=15\nCRIT_FREE_PCT=10\nDOCKER_PRUNE=yes\n' > "$ETC/mac-linux-worker/maintain.conf"
install -d "$ETC/systemd/system"
printf '[Unit]\nDescription=Worker self-maintenance (old job copies, Docker caches)\n\n[Service]\nType=oneshot\nUser=%s\nNice=19\nIOSchedulingClass=idle\nExecStart=%s/maintain.sh\n' "$WUSER" "$LIBDIR" > "$ETC/systemd/system/mlw-maintain.service"
printf '[Unit]\nDescription=Hourly worker self-maintenance\n\n[Timer]\nOnBootSec=15min\nOnUnitActiveSec=1h\nPersistent=true\n\n[Install]\nWantedBy=timers.target\n' > "$ETC/systemd/system/mlw-maintain.timer"
systemctl daemon-reload
systemctl enable --now mlw-maintain.timer

echo "== 8/8 firewall (only if ufw is on): allow SSH from local networks"
if command -v ufw >/dev/null && ufw status | grep -q "Status: active"; then
  for net in 192.168.0.0/16 10.0.0.0/8 172.16.0.0/12; do
    ufw allow from "$net" to any port 22 proto tcp >/dev/null
  done
  echo "ufw: SSH allowed from local (private) address ranges. Note: an older 'allow 22' rule, if any, still applies (sudo ufw status numbered)"
else
  echo "ufw is off; nothing to change"
fi

echo
echo "== done. Send these lines to Claude on the Mac:"
echo "worker user:   $WUSER"
echo "worker name:   $(hostname).local"
echo "worker IPs:    $(hostname -I 2>/dev/null | xargs)"
echo "ssh host key:  $(ssh-keygen -lf "$ETC/ssh/ssh_host_ed25519_key.pub" 2>/dev/null || echo unavailable)"
echo "system:        $(. /etc/os-release; echo "$PRETTY_NAME"), $(nproc) cores, $(free -g | awk '/^Mem:/{print $2}') GiB RAM, node $(node -v 2>/dev/null || echo missing)"
echo
echo "maintenance: hourly (keep 24 h, prune Docker below 15% free)"
echo
echo "Reboot this laptop once so the power settings apply."
echo "Note: with the lid closed this laptop stays on while plugged in and suspends on battery. Keep it plugged in and ventilated."
echo "Undo: sudo rm $ETC/systemd/logind.conf.d/lid.conf && sudo systemctl disable --now mlw-maintain.timer"
