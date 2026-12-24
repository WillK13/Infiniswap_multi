#!/bin/bash
# QEMU only. No access to host disks, network or host swap.
set -euo pipefail
pct=${2:-75}
case "$pct" in 0|25|50|75|100|101) ;; *) echo "Expected 0,25,50,75,100,101"; exit 2;; esac
kernel=$(realpath "$1/arch/x86/boot/bzImage")
driver=$(realpath "$(dirname "$0")/../infiniswap_bd/infiniswap.ko")
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
mkdir -p root/{bin,proc,sys,dev}
cp /bin/busybox root/bin/
cp "$driver" root/
cat > stress.c <<'C'
#include <stdio.h>
#include <unistd.h>
#include <stdlib.h>
int main(int argc, char **argv) {
    size_t n = 32768, i;
    volatile unsigned *a = calloc(n,4096);
    if (!a) return 2;
    for (i=0;i<n;i++) a[i*1024]=i^getpid();
    sleep(1);
    for (int pass=0;pass<2;pass++)
        for (i=0;i<n;i++)
            if(a[i*1024]!=(i^getpid())) return 1;
    printf("verified pid=%d\n",getpid());
    return 0;
}
C
gcc -static -O2 stress.c -o root/stress
cat > root/init <<'INIT'
#!/bin/busybox sh
/bin/busybox --install -s /bin
export PATH=/bin
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
trap 'poweroff -f' EXIT
set -e
uname -r
p=/sys/module/swap_state/parameters
ls "$p"
insmod /infiniswap.ko
cat /sys/module/infiniswap/parameters/rdma_reads
mkswap /dev/vda
swapon /dev/vda
echo 128 > "$p/pages_budget"
echo 75 > "$p/mem_pct"
(sleep 1; exec /stress) &
a=$!
echo "$a" > "$p/mem_pid"
(sleep 1; exec /stress) &
b=$!
echo "$b" > "$p/redis_pid"
wait "$a"
wait "$b"
grep pswp /proc/vmstat
for k in faults issued denied consumed expired used; do echo "$k=$(cat "$p/$k")"; done
echo SMOKE_DONE
INIT
sed -i "s/^echo 75 /echo $pct /" root/init
chmod +x root/init
(cd root && find . | cpio -o -H newc) >ramfs
truncate -s 512M scratch
timeout 120 qemu-system-x86_64 -machine accel=kvm:tcg -m 192M -smp 2 -nic none -display none -serial file:serial -monitor none -no-reboot -kernel "$kernel" -initrd ramfs -append 'console=ttyS0 quiet panic=1' -drive file=scratch,format=raw,if=virtio || { cat serial; exit 1; }
cat serial
grep -q SMOKE_DONE serial
grep -Eq '^faults=[1-9][0-9]*,[1-9]' serial
grep -Eq '^pswpin +[1-9]' serial

python3 - "$pct" <<'PYTHON'
import re, sys
text = open("serial").read()
pct = int(sys.argv[1])
if len(set(re.findall(r"^verified pid=(\d+)", text, re.M))) != 2:
    sys.exit("Both workers must verify their data")
if re.search(r"BUG:|Oops:|Kernel panic|WARNING: CPU:", text):
    sys.exit("Guest kernel error")
stats = {k:(int(a),int(b)) for k,a,b in re.findall(
    r"^(issued|used|expired|consumed|denied)=(\d+),(\d+)", text, re.M)}
for i in range(2):
    issued = stats["issued"][i]
    excluded = pct == (0 if i == 0 else 100)
    if excluded != (issued == 0) or (excluded and not stats["denied"][i]):
        sys.exit("Unexpected prefetch activity for stream %d" % i)
    if issued != sum(stats[k][i] for k in ("consumed","expired","used")):
        sys.exit("Unbalanced speculative page accounting")
print("PASS: guest data, prefetch activity and accounting at mem_pct=%d" % pct)
PYTHON
