#!/bin/bash
# Run policy tests with stubbed kernel APIs, then audit the two legacy logs.
set -euo pipefail
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/linux"
touch "$tmp/linux/moduleparam.h" "$tmp/linux/sched.h"
for test in test trace_test; do
    "${CC:-cc}" -std=gnu89 -Wall -Werror -I"$tmp" -I. "$test.c" -o "$tmp/$test"
    "$tmp/$test"
done
old=../results/mixed_memc_redis_20251208-171931
if [ -n "${1:-}" ]; then old=$1; fi
if [ -f "$old/memtier_redis.json" ]; then
    python3 -B - "$old" <<'PY'
from pathlib import Path
import sys
from multi_run import check
root=Path(sys.argv[1])
print("Redis", check(root / "memtier_redis.json"))
try:
    check(root / "memtier_memcached.json")
except ValueError as err:
    if 'missing operations' not in str(err):
        raise
    print("PASS: invalid archived Memcached run excluded")
else:
    raise SystemExit('Invalid zero-operation run was accepted')
PY
fi
python3 -B test_reports.py
"${CC:-cc}" -Wall -Wextra -Werror -fsyntax-only getbench.c
bash -n hardware_image.sh
sh -n app_trials.sh
