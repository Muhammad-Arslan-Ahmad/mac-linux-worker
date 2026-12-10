#!/usr/bin/env bash
# worker-setup.sh: one-time setup of an Ubuntu laptop as a remote worker for a Mac on the same Wi-Fi.
# Run on the WORKER, from your normal account (not as root):
#   sudo MAINKEY='ssh-ed25519 AAAA... you@mac' bash worker-setup.sh
# It installs SSH, git, tmux, mDNS and Node 24; adds the Mac's key; switches SSH to key-only;
# keeps the laptop awake with the lid closed; and prints what the Mac needs.
# Safe to run twice.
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
WHOME=$(getent passwd "$WUSER" | cut -d: -f6)

echo "== 1/7 packages"
apt-get update -qq
apt-get install -y openssh-server git tmux avahi-daemon curl xz-utils ca-certificates gpgv

echo "== 2/7 Node $NODE_MAJOR (official build from nodejs.org, signature and checksum verified)"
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

echo "== 3/7 allow the Mac's key"
install -d -m 700 -o "$WUSER" -g "$WUSER" "$WHOME/.ssh"
touch "$WHOME/.ssh/authorized_keys"
grep -qxF "$MAINKEY" "$WHOME/.ssh/authorized_keys" || printf '%s\n' "$MAINKEY" >> "$WHOME/.ssh/authorized_keys"
chown "$WUSER:$WUSER" "$WHOME/.ssh/authorized_keys"
chmod 600 "$WHOME/.ssh/authorized_keys"

echo "== 4/7 SSH: key login only"
install -d "$ETC/ssh/sshd_config.d"
printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\nPubkeyAuthentication yes\n' > "$ETC/ssh/sshd_config.d/00-worker.conf"
if ! sshd -t; then
  rm -f "$ETC/ssh/sshd_config.d/00-worker.conf"
  echo "sshd rejected the config; the change was removed."; exit 1
fi
systemctl enable --now ssh
systemctl reload ssh || systemctl restart ssh
if ! sshd -T 2>/dev/null | grep -qi '^passwordauthentication no'; then
  echo "WARNING: SSH still accepts passwords. Another setting wins over ours: check /etc/ssh/sshd_config"
  echo "         and /etc/ssh/sshd_config.d/ for 'PasswordAuthentication yes', remove it, then: sudo systemctl reload ssh"
fi
systemctl enable --now avahi-daemon

echo "== 5/7 stay awake with the lid closed (applies after a reboot)"
install -d "$ETC/systemd/logind.conf.d"
printf '[Login]\nHandleLidSwitch=ignore\nHandleLidSwitchExternalPower=ignore\nHandleLidSwitchDocked=ignore\n' > "$ETC/systemd/logind.conf.d/lid.conf"
systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target >/dev/null

echo "== 6/7 folders"
install -d -o "$WUSER" -g "$WUSER" "$WHOME/repos" "$WHOME/jobs"

echo "== 7/7 firewall (only if ufw is on): allow SSH from local networks"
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
echo "Reboot this laptop once so the no-sleep settings apply."
echo "Note: this laptop now stays on with the lid closed, also on battery. Keep it plugged in and ventilated."
echo "Undo: sudo rm $ETC/systemd/logind.conf.d/lid.conf && sudo systemctl unmask sleep.target suspend.target hibernate.target hybrid-sleep.target"
