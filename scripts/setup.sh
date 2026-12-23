#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "$(uname -s)" == Linux && "$(hostname -s)" == os-topic6-vm && $EUID != 0 ]] || { echo "Use the designated lab VM as an ordinary user."; exit 1; }
missing=()
for pkg in build-essential python3 python3-venv sysstat procps util-linux git; do
    if ! dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null | grep -q 'install ok installed'; then
        missing+=("$pkg")
    fi
done
if (( ${#missing[@]} )); then
    sudo apt-get update
    sudo apt-get install -y "${missing[@]}"
fi
test -r /sys/fs/cgroup/cgroup.controllers
systemctl --user show-environment >/dev/null
awk '/^SwapFree:/ {exit !($2 > 524288)}' /proc/meminfo || { echo "Insufficient configured swap. Stop here."; exit 1; }
python3 -m venv .venv
.venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt
make build

