#!/bin/bash
# Assemble only. Never installs a kernel or reboots the host.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
out=$(realpath -m "${1:?output path}")
test ! -e "$out"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
mkdir -p root/{bin,proc,sys,dev,ram,mem}
cp /bin/busybox root/bin/
cp "$here/../infiniswap_bd/infiniswap.ko" root/
sed -n '/^#include <stdio.h>/,/^}$/p' "$here/vm_smoke.sh" > stress.c
gcc -static -O2 stress.c -o root/stress
cat >root/init <<'INIT'
#!/bin/busybox sh
/bin/busybox --install -s /bin
export PATH=/bin
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
grep -qw multi_disposable /proc/cmdline || exec /bin/sh
(sleep 240; reboot -f) &
# No physical disk or control network is mounted or configured.
finish() {
  set +e
  dmesg | tail -60
  cat /report
  sleep 12
  reboot -f
}
trap finish EXIT
set -ex
report() {
  echo "$*" | tee -a /report
  echo "$*" | nc -w 2 172.29.174.2 19400 || :
}
echo 4 >/proc/sys/kernel/printk
ip link set ib0 up
ip addr add 172.29.174.1/30 dev ib0
for i in $(seq 1 30); do
  if ping -c 1 -W 1 172.29.174.2 >/dev/null; then break; fi
  sleep 1
done
ping -c 1 -W 2 172.29.174.2
report IPoIB-ready
mount -t tmpfs -o size=14G tmpfs /ram
truncate -s 12884901888 /ram/fallback
losetup /dev/loop0 /ram/fallback
test ! -e /dev/vdb
ln -s /dev/loop0 /dev/vdb
mount -t configfs none /sys/kernel/config
mount -t cgroup -o memory none /mem
insmod /infiniswap.ko
r=/sys/module/infiniswap/parameters/rdma_reads
p=/sys/module/swap_state/parameters
report module-loaded reads=$(cat "$r")
h=/sys/kernel/config/infiniswap/infiniswaphost0
mkdir "$h"
printf '1,172.29.174.2:9400,' > "$h/portal"
report portal-ready
mkdir "$h/infiniswap0"
printf infiniswap0 > "$h/infiniswap0/device"
sleep 3
test -b /dev/infiniswap0
test -e /sys/block/infiniswap0
report block-ready
# Trigger first-slab placement before activating swap. This is read-only.
dd if=/dev/infiniswap0 of=/dev/null bs=4096 count=8192
sleep 6
mkswap /dev/infiniswap0
swapon /dev/infiniswap0
base=$(cat "$r")
report swap-ready baseline_reads="$base"
echo 128 > "$p/pages_budget"
echo 75 > "$p/mem_pct"
mkdir /mem/test
echo 167772160 >/mem/test/memory.limit_in_bytes
start() {
  (sleep 2; exec /stress) &
  pid=$!
  echo "$pid" > "/mem/test/tasks"
  echo "$pid" > "$p/$1"
}
start mem_pid
a=$pid
start redis_pid
b=$pid
wait "$a"
wait "$b"
report data-verified
for k in faults issued denied consumed expired used; do report "$k=$(cat "$p/$k")"; done
report "$(grep pswp /proc/vmstat | tr '\n' ' ')"
report "rdma_reads=$(cat "$r")"
test "$(cat "$r")" -gt "$base"
report RDMA-read-confirmed
INIT
chmod +x root/init
(cd root && find . | cpio -o -H newc) >"$out"
