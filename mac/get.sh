#!/usr/bin/env bash
# get.sh: one-line install of the Mac side, from a fixed release.
#   curl -fsSL https://raw.githubusercontent.com/Muhammad-Arslan-Ahmad/mac-linux-worker/main/mac/get.sh | bash
#   ... | bash -s -- --version v1.1.0      install a given release (default: the newest release)
#   ... | bash -s -- --trust               pass --trust on to install.sh (see docs/security.md)
# It clones the release into ~/.local/share/mac-linux-worker/<version>, points
# ~/.local/share/mac-linux-worker/current at it, and runs mac/install.sh from there.
# Nothing else is downloaded or run. Read it first: it is short.
set -euo pipefail
REPO="Muhammad-Arslan-Ahmad/mac-linux-worker"
DEST="$HOME/.local/share/mac-linux-worker"
VERSION=""
PASS=()
die() { echo "get.sh: $*" >&2; exit 1; }

while [ $# -gt 0 ]; do
  case "$1" in
    --version) VERSION="${2:-}"; shift 2 ;;
    --trust) PASS+=(--trust); shift ;;
    *) die "unknown option: $1" ;;
  esac
done

[ "$(uname -s)" = Darwin ] || die "this installs the Mac side; on the worker use worker/worker-setup.sh (see docs/SETUP.md)"
command -v git >/dev/null || die "git is missing: run  xcode-select --install  and try again"
command -v python3 >/dev/null || die "python3 is missing: run  xcode-select --install  and try again"

if [ -z "$VERSION" ]; then
  VERSION=$(curl -fsSL "https://api.github.com/repos/$REPO/releases/latest" | python3 -c 'import json,sys; print(json.load(sys.stdin)["tag_name"])') \
    || die "could not find the newest release; pass --version vX.Y.Z"
fi
[[ "$VERSION" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "not a release version: $VERSION"

mkdir -p "$DEST"
if [ -d "$DEST/$VERSION/.git" ]; then
  echo "release $VERSION is already downloaded"
else
  git -c advice.detachedHead=false clone --quiet --depth 1 --branch "$VERSION" "https://github.com/$REPO.git" "$DEST/$VERSION"
fi
ln -sfn "$DEST/$VERSION" "$DEST/current"
echo "installed $VERSION in $DEST/$VERSION"
bash "$DEST/current/mac/install.sh" ${PASS[@]+"${PASS[@]}"}
echo
echo "Next: docs/SETUP.md, Part 2 (the worker) and Part 3 (connect the Mac)."
echo "  https://github.com/$REPO/blob/main/docs/SETUP.md"
