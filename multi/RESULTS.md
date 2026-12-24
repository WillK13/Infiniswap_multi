# Multi-Infiniswap measurements

On December 24, 2026, the 4 GiB CloudLab run verified 1,076,484 GETs. Shared prefetching had the lowest paired p99 for both services. Giving Memcached 75% of the budget increased its throughput by 0.4% but raised its p99 by 7.4% and lowered Redis throughput by 2.4%. This pilot provides no evidence for a consistent advantage from fixed shares.

The allocation mechanism did change behavior. With 128 speculative pages shared freely, the final occupancy was 19 Memcached and 109 Redis pages. At 75/25 it was 96 and 32, and at 50/50 it was 64 and 64. Occupancy is a snapshot. One page can be retired and its slot reused many times.

[Measured revision](https://github.com/WillK13/Infiniswap_multi/commit/ff28348) · [Timing and counter log](cloudlab.log) · [Validated rows](cloudlab.csv) · [Reproduction](MULTI.md)

Shares are listed in Memcached/Redis order. The isolated services use demand-only swap. Positive throughput changes and negative p99 changes favor the tested policy. Each change compares the same application with its shared-budget result in the same boot.

Values are medians across available boots. Reads cover the entire measurement window across both services.

| Policy | App | Boots | GET/s | Δ GET/s | p99 µs | Δ p99 | Prefetches | RDMA reads |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Shared | memcached | 1 | 15,305.0 | — | 430.44 | — | 3,079 | 247,284 |
| Shared | redis | 1 | 14,540.7 | — | 194.44 | — | 13,720 | 247,284 |
| 50/50 | memcached | 1 | 15,185.3 | -0.8% | 446.83 | +3.8% | 8,188 | 244,140 |
| 50/50 | redis | 1 | 14,297.7 | -1.7% | 201.21 | +3.5% | 8,266 | 244,140 |
| 75/25 | memcached | 1 | 15,371.6 | +0.4% | 462.48 | +7.4% | 10,777 | 245,689 |
| 75/25 | redis | 1 | 14,188.9 | -2.4% | 199.40 | +2.6% | 3,240 | 245,689 |
| 25/75 | memcached | 1 | 15,313.7 | +0.1% | 443.70 | +3.1% | 4,941 | 247,624 |
| 25/75 | redis | 1 | 14,565.2 | +0.2% | 201.19 | +3.5% | 12,558 | 247,624 |
| Demand only | memcached | 1 | 15,161.8 | -0.9% | 449.13 | +4.3% | 0 | 242,008 |
| Demand only | redis | 1 | 14,256.9 | -2.0% | 195.68 | +0.6% | 0 | 242,008 |
| Memcached alone | memcached | 1 | 15,851.0 | — | 456.85 | — | 0 | 129,312 |
| Redis alone | redis | 1 | 15,373.2 | — | 168.11 | — | 0 | 115,644 |

Each row represents a six-second sequential GET workload. A single boot cannot establish a repeatable gain. Prefetch counts measure speculative requests, not cache hits.

## Scope and verification

The experiment used two APT c6220 hosts, the Leap Linux 4.4.125 tree, an Infiniswap block device, and a simplified majority-stride predictor. The 90 MiB per-service limits put each 128 MiB dataset under pressure. Each service had a single local client. The control ran each service alone with prefetching disabled. Paired tests ran in the order demand only, 25/75, 75/25, 50/50 and shared. Services restarted between tests, but the kernel and predictor state persisted. Order, warm state and sampling variation can all affect these results.

The donor registered four slabs and reported no errors. Each timed window showed new RDMA completions. The normalized measurement lines from the compute console and donor receiver matched by SHA-256 after removing loading notices, the local comment and trailing whitespace. The earlier 12 GiB pilot failed validation and is excluded.

The policy partitions outstanding prefetch requests. It does not isolate all local cache pages or assign remote slabs by application. Repeat with randomized order and independent boots before picking a policy. A Memcached and VoltDB experiment remains separate from these Redis results.
