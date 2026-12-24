"""Generate Markdown from complete, validated application batches."""
from check_apps import parse
import sys
from statistics import median

NAMES = {"101":"Shared","50":"50/50","75":"75/25","25":"25/75",
         "off":"Demand only","solo_mem":"Memcached alone","solo_redis":"Redis alone"}


def summary(files):
    batches = []
    for path in files:
        with open(path) as source:
            rows = parse(source)
        batches.append({(r["policy"], r["app"]):r for r in rows})
    if not batches:
        raise ValueError("Supply one or more complete report files")
    print("# Multi-Infiniswap measurements\n")
    print("Shares are listed in Memcached/Redis order. The isolated services use demand-only swap. Positive throughput changes and negative p99 changes favor the tested policy. Each change compares the same application with its shared-budget result in the same boot.\n")
    print("Values are medians across available boots. Reads cover the entire measurement window across both services.\n")
    print("| Policy | App | Boots | GET/s | Δ GET/s | p99 µs | Δ p99 | Prefetches | RDMA reads |")
    print("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for policy, label in NAMES.items():
        for app in ("memcached", "redis"):
            pairs = [(b[policy,app], b["101",app]) for b in batches if (policy,app) in b]
            if not pairs:
                continue
            def val(k):
                return median(float(r[k]) for r,base in pairs)
            def delta(k):
                if policy=="101" or policy.startswith("solo"):
                    return "—"
                d=median(100*(float(r[k])/float(base[k])-1) for r,base in pairs)
                return f"{d:+.1f}%"
            print(f"| {label} | {app} | {len(pairs)} | {val('ops_s'):,.1f} | {delta('ops_s')} | {val('p99_us'):.2f} | {delta('p99_us')} | {val('issued'):,.0f} | {val('system_reads'):,.0f} |")
    print("\nEach row represents a six-second sequential GET workload. A single boot cannot establish a repeatable gain. Prefetch counts measure speculative requests, not cache hits.")


if __name__ == "__main__":
    summary(sys.argv[1:])
