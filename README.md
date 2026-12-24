# Multi-Infiniswap

Can fixed per-application prefetch quotas improve throughput or tail latency when two services share remote memory?

This research fork extends [Infiniswap](https://www.usenix.org/system/files/conference/nsdi17/nsdi17-gu.pdf) with a [Leap](https://www.usenix.org/system/files/atc20-maruf.pdf)-inspired prefetcher. It tracks swap misses separately for Memcached and Redis and limits how many speculative pages each can have outstanding.

**[Read the two-page report](multi/report.pdf)** · [View the implementation](multi/) · [Reproduce the analysis](multi/REPEAT.md) · [Download the trial data](multi/trials.csv)

## What we found

**Shared prefetching had the highest mean combined throughput.** Across 25 CloudLab trials and 5,649,865 verified GETs, none of the fixed splits showed a clear improvement in combined throughput or either service's p99 latency.

| Memcached / Redis budget | Combined GET/s | Change vs. shared (95% CI) | Memcached p99 | Redis p99 |
|:---|---:|---:|---:|---:|
| Shared | 37,938 | Baseline | 359.1 µs | 153.2 µs |
| 75 / 25 | 37,665 | −0.72% [−1.69%, +0.26%] | 358.9 µs | 155.4 µs |
| 50 / 50 | 37,828 | −0.29% [−0.80%, +0.22%] | 357.6 µs | 156.5 µs |
| 25 / 75 | 37,640 | −0.79% [−2.04%, +0.48%] | 355.5 µs | 154.7 µs |
| Demand only | 37,258 | −1.79% [−2.87%, −0.71%] | 352.7 µs | 154.8 µs |

![Paired percentage changes from shared prefetching. All three fixed splits have combined throughput intervals that cross zero.](prefetch-intervals.png)

Each point shows the percentage change from sharing in the same round. Bars show pointwise 95% confidence intervals across five rounds. The [full estimates](multi/effects.csv) include adjustments for multiple comparisons and a sensitivity check that omits each round in turn.

Each six-second trial used fresh services and sequential GETs. The five rounds shared one kernel boot on one pair of CloudLab APT hosts. These results describe that setup. The [earlier pilot](multi/RESULTS.md) is separate.

## How it works

1. **Track each service.** The patched Linux 4.4.125 kernel identifies two registered processes by their thread group IDs. Each gets its own history of swap misses.
2. **Predict upcoming reads.** A majority-stride predictor looks for recurring offsets and proposes up to four pages per miss.
3. **Apply the budget.** The services can share 128 slots or use fixed quotas. Demand reads always bypass the quotas. A swap-cache lookup or removal releases a slot.
4. **Measure remote activity.** The Infiniswap block driver counts completed RDMA reads. The benchmark checks every returned value and records throughput and latency for each service.

The quotas cover outstanding speculative pages only. Linux still manages cache eviction. Adaptive shares and broader memory isolation remain future work.

## Run the checks

From the repository root, run the local tests with Python 3, NumPy, SciPy, Matplotlib and a C compiler. These checks require no RDMA hardware.

```bash
bash multi/check.sh
python3 multi/test_repeat.py
```

For hardware tests, follow the [kernel and two-node setup](multi/MULTI.md) and [repeated-trial procedure](multi/REPEAT.md). The experiment uses a temporary kernel and disposable backing storage. The changes are distributed as patches and scripts under `multi/`.

## Original Infiniswap

The [original README](INFINISWAP.md) contains the upstream design, installation instructions, benchmarks and credits. Its performance figures concern the original system.
