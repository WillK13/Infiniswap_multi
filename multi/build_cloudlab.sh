#!/bin/bash
# Ubuntu 22.04, fresh checkouts. No host kernel installation or boot changes.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
kernel=$(cd "$1" && pwd)
bd=$(cd "$here/../infiniswap_bd" && pwd)
git -C "$bd/.." apply --check "$here/bio44.patch"
bash "$here/prepare.sh" "$kernel"
git -C "$bd/.." apply "$here/bio44.patch"
git -C "$bd/.." apply "$here/write44.patch"
sed -i '/^#define LOOKUP_BDEV(x)/c\#ifdef HAVE_LOOKUP_BDEV_PATCH\n#define LOOKUP_BDEV(x) lookup_bdev((x), 0)\n#else\n#define LOOKUP_BDEV(x) lookup_bdev((x))\n#endif' "$bd/is_mq.c"
cd "$kernel"
# 4.4 x86 omits COMMON from the region cleared at boot. With -fcommon
# that can leave critical globals beyond __bss_stop.
lds=arch/x86/kernel/vmlinux.lds.S
grep -Fq '*(COMMON)' "$lds" || sed -i '/^[[:space:]]*[*]([.]bss)$/a *(COMMON)' "$lds"
grep -Fq '*(COMMON)' "$lds"
make x86_64_defconfig
for opt in IOMMU_SUPPORT INTEL_IOMMU IRQ_REMAP X86_X2APIC CONFIGFS_FS INFINIBAND INFINIBAND_USER_ACCESS INFINIBAND_ADDR_TRANS INFINIBAND_IPOIB MLX4_CORE MLX4_EN MLX4_INFINIBAND MEMCG MEMCG_SWAP MEMCG_SWAP_ENABLED VIRTIO_PCI VIRTIO_BLK VIRTIO_NET BLK_DEV_INITRD DEVTMPFS DEVTMPFS_MOUNT BLK_DEV_LOOP SCSI_VIRTIO NET_9P NET_9P_VIRTIO 9P_FS IGB IXGBE BNX2 BNX2X SCSI_MPT2SAS MEGARAID_SAS BLK_DEV_SD SATA_AHCI EFI EFI_STUB; do
    scripts/config -e "$opt"
done
make olddefconfig
grep -q "^CONFIG_X86_X2APIC=y" .config
flags=(-j"${JOBS:-12}" KCFLAGS="-fno-pie -fcommon" HOSTCFLAGS="-O2 -fcommon")
make "${flags[@]}" bzImage modules
make "${flags[@]}" M="$bd" KBUILD_EXTRA_SYMBOLS= LDFLAGS_MODULE=-d modules
nm -u "$bd/infiniswap.ko" | awk '{print $NF}' | sort -u > multi.required
awk '{print $2}' Module.symvers | sort -u > multi.exported
comm -23 multi.required multi.exported > multi.unresolved
if test -s multi.unresolved; then cat multi.unresolved; exit 1; fi
