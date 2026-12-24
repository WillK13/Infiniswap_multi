# Multi_Infiniswap • segmented prefetch experiment

Does weighting a fixed speculative swap budget help both applications under pressure? Compare per-app p99 and ops/s with the same predictor, data and memory limits. Treat a throughput gain with worse Redis p99 as a tradeoff.

## What changed

[Infiniswap §8, Application Differentiation](https://www.usenix.org/system/files/conference/nsdi17/nsdi17-gu.pdf) identifies a lack of page attribution. [Leap Fig. 11](https://www.usenix.org/system/files/atc20-maruf.pdf) already evaluates concurrent apps. This experiment keeps the fork's block path and uses Leap's Linux 4.4.125 tree. Leave Leap direct I/O, original custom prefetch and original buffer disabled. Enabling direct I/O bypasses the Infiniswap block device.

For registered host TGIDs, demand reads bypass quotas. Each stream tracks the last 32 swap-miss strides, looks for a verified majority over 8, 16 and 32 samples, and tries up to four pages. This simplified Leap variant replaces the stock predictor for those threads. Linux retains eviction control. The budget counts speculative pages until first swap-cache lookup or removal. Direct-map collisions reject speculation. The requestor is charged even if the predicted slot belongs to another process. No claim of page ownership, remote slab partitioning, exact cache hits or process isolation. A lookup can precede I/O completion. Unregistered tasks use normal readahead. Avoid PID reuse, migrations between processes and live changes to quotas. The global lock, imperfect lookup accounting and contention require measurement.

## Reproduce

Run in this directory. No RDMA needed for the first command.

    cc -std=gnu89 -Wall -Wextra -Werror test.c -o /tmp/multi-test && /tmp/multi-test
    git clone --depth 1 --branch dev https://github.com/SymbioticLab/Leap.git ../Leap-src
    bash prepare.sh ../Leap-src

Use fresh checkouts. The script checks the Leap pin and patches both trees once. Fork base f9a67a2. For a compile check on x86-64 Linux with a 4.4-compatible toolchain, run inside the Leap tree:

    make x86_64_defconfig
    make -j4 mm/swap_state.o

For boot, start from a known-good test-node config, with swap, memory cgroups, swap accounting, sysfs and the right InfiniBand drivers enabled. Run make olddefconfig and build the entire kernel and modules. Retain a known-good boot entry and console recovery. Use isolated disposable machines only. The Ubuntu 22.04 build and isolated guest test below cover local swap. Hardware remote swap remains unverified.

### CloudLab build and VM regression

From the fork root, use clean sibling checkouts. Skip the separate prepare step above because build_cloudlab.sh runs it. Dependencies include build-essential, bc, libssl-dev, libelf-dev, bison, flex, cpio, busybox-static and qemu-system-x86. Use the pinned Leap revision from prepare.sh.

    git clone --depth 1 -b dev https://github.com/SymbioticLab/Leap.git ../Leap
    bash multi/check.sh
    JOBS=20 bash multi/build_cloudlab.sh ../Leap
    bash multi/vm_smoke.sh ../Leap 75
    bash multi/vm_smoke.sh ../Leap 0
    bash multi/vm_smoke.sh ../Leap 100

The build keeps COMMON symbols in the x86 BSS region and allocates module globals at link time. Omitting this with GCC 11 and -fcommon caused guest crashes. The networkless VM loads the driver but swaps to a temporary virtio disk. Two 128 MiB workers each verify one word per page twice in a 192 MiB guest. The two extreme splits test whether a zero quota prevents speculation while demand reads still work.

On Dec 23, 2026 the first successful diagnostic guest run at 75/25 and 128 slots recorded 119278 page-ins and 68767 page-outs. In worker order, faults were 27542/27673, issued 32302/31602, denied 5327/2423, consumed 31400/31390, expired 902/212, outstanding 0/0. The split caps simultaneous outstanding pages, not cumulative issues. Both workers verified. This single run used the diagnostic version of the harness. It establishes no application speedup or RDMA swap result.

## Two-node test

Use two RDMA-connected CloudLab hosts, e.g. Apt c6220 with ConnectX-3. Verify active InfiniBand and ib_write_bw between them before installing the legacy stack. A VM needs RDMA passthrough. Never assume the fork's default backup partition is unused. Verify a dedicated empty backing device and its capacity before configuring the driver. Follow the fork README to build the daemon on the donor and rebuild the block module against the running patched kernel on compute. Check generated config.h and local Module.symvers paths. Use only the Infiniswap device for swap. Verify /sys/module/infiniswap/parameters/rdma_reads and /sys/module/swap_state/parameters/mem_pid exist.

Run dedicated, empty Memcached and Redis on loopback at 11211 and 6379. Disable persistence and eviction, allow 2 GiB per service internally, and put each in its own cgroup v1 with 768 MiB RAM and at least 3 GiB memory+swap. Keep clients outside these groups. Use Python 3.6+ and memtier_benchmark with JSON and percentile support. The runner writes about 1 GiB per service under multi151- keys. Provide host service PIDs, zero for an absent app.

    sudo python3 multi_run.py shared "$(pgrep -x memcached)" "$(pgrep -x redis-server)" trial01

Use one fresh boot and fresh services per trial. First run each service alone and together with off (demand-only for selected apps). Then compare shared, equal, mem-heavy (75/25) and redis-heavy (25/75), each at 4096 pages. Use at least five repeats in random order. These are hypotheses. Compare CPU, major faults per thousand ops, service hit rates and sensitivity to RAM limits before choosing a weight. Random workloads may show no stride. Keep such runs as negative evidence, then test a sequential workload to distinguish poor prediction from a broken hook.

Inspect trial.json before/after counters in Memcached, Redis order. Check issued, denied, consumed, expired and used. Compare consumed deltas to issued as a proxy only. RDMA completions are system-wide, so also check isolated trials. Positive RDMA counts alone cannot establish the fraction served remotely. Check client logs for retries, GET misses and aligned run duration. Reject inactive or non-overlapping workloads. Report per-run percentiles and median across repeats.

The archived mixed_memc_redis_20251208-171931 trial has connection refusals and zero Memcached requests. Exclude it. To audit saved JSON, run python3 multi_run.py check PATH ... .
