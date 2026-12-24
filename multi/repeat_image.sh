#!/bin/bash
# Run with APPROOT set, in a checkout with the built 4 GiB driver.
# Copy only the harness. Keep the original single-batch mode unchanged.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
test -d "${APPROOT:?set APPROOT to the absolute package directory}/usr/bin"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp/multi"
cp "$here"/{getbench.c,vm_smoke.sh,app_trials.sh,hardware_image.sh} "$tmp/multi/"
ln -s "$here/../infiniswap_bd" "$tmp/infiniswap_bd"
sed -i '/^for pct in /i order="75 101 off 50 25 50 off 25 75 101 25 75 50 101 off 101 25 75 off 50 off 50 101 25 75"' "$tmp/multi/app_trials.sh"
sed -i 's/sleep 300;/sleep 800;/' "$tmp/multi/hardware_image.sh"
bash "$tmp/multi/hardware_image.sh" "${1:?output cpio path}"
