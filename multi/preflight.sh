#!/bin/bash
# Inspect the host without modifying its network, swap, or filesystems.
set -eu
if [ "$(uname -s)" != Linux ]; then echo "Run on the CloudLab Linux host" >&2; exit 2; fi
hostname
uname -rmo
cat /etc/os-release
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINT
cat /proc/swaps
df -h / /local 2>/dev/null || df -h /
cat /proc/cmdline
grep -E '^memory[[:space:]]' /proc/cgroups || true
ip -brief addr || ip addr
for cmd in gcc make bc git ibv_devinfo ibstat ib_write_bw memtier_benchmark; do
    command -v "$cmd" || echo "Missing $cmd"
done
active=0
for p in /sys/class/infiniband/*/ports/*; do
    [ -f "$p/state" ] || continue
    printf '%s ' "$p"
    cat "$p"/{state,link_layer,rate}
    if grep -q '4: ACTIVE' "$p/state" && grep -q InfiniBand "$p/link_layer"; then active=1; fi
done
if [ "$active" = 0 ]; then echo "No active InfiniBand port. Check fabric or passthrough before proceeding." >&2; exit 1; fi
echo "Active InfiniBand port detected. Verify two-way RDMA separately."
