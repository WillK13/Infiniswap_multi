# Repeating the paired CloudLab experiment

[Two-page report](report.pdf) · [LaTeX](report.tex) · [Raw measurements](repeat.log) · [Trial data](trials.csv) · [Paired changes](effects.csv)

The run uses the same patched kernel, 4 GiB driver and application client as the [earlier pilot](RESULTS.md). Pilot values do not enter these confidence intervals.

## Rebuild the analysis

From this directory with Python 3, NumPy, SciPy, Matplotlib and a full TeX Live installation, run

    python3 test_repeat.py
    python3 repeat_analysis.py repeat.log
    latexmk -pdf -interaction=nonstopmode -halt-on-error report.tex

The script writes trials.csv, effects.csv, means.tex, intervals.pdf and sequence.pdf. The report text describes the archived run. The measurement lines in repeat.log were extracted from the compute console, keeping one copy and stripping trailing spaces. The SHA-256 digest matched the normalized donor stream (669c7980e7d2a6fbc7859bac0b8ce9556a4a6a8d766f01923d9a5b2be6941a28). Review the prose before publishing a report from new data.

The policy value 101 denotes shared capacity. The other numbers give Memcached's share as a percentage. Redis gets the rest. Both clients still use demand paging in the off condition. Each trials.csv row corresponds to one service. The system_reads value belongs to the whole trial and appears on both rows. Count it once. Fault, issued and denied counters are deltas. The effect columns give the relative change from the shared baseline in percent. Negative values indicate lower results, which favor latency but hurt throughput.

For each contrast the script computes a paired Student t interval on the five log ratios, then converts the estimate and both endpoints to percent change. The omit_one columns give the minimum and maximum estimates after excluding one round at a time. These ranges measure sensitivity, not confidence. The simultaneous columns use Bonferroni intervals across the 20 contrasts (four alternatives times five outcomes), with a family error rate of 5% under the same model. The graph shows ordinary pointwise 95% intervals. The table reports arithmetic means, so percentage differences between displayed means can differ from paired ratios.

## Collect a fresh run

Follow [the host setup](MULTI.md) and rerun the VM regression. Use a fresh donor and one log file per boot. Allow at least 1,300 seconds for the receiver and donor, including preparation. The original single-batch receiver defaults to 600 seconds. To extend it for this experiment from the multi directory, run

    sed 's/time.monotonic() + 600/time.monotonic() + 1300/' receive.py | python3 -u - > fresh.log

In another terminal on the donor, run

    timeout 1300 stdbuf -oL ../infiniswap_daemon/infiniswap-daemon 172.29.174.2 9400 > fresh-daemon.log 2>&1

On compute, with the package tree assembled as described in MULTI.md, run

    APPROOT="$HOME/apps" bash repeat_image.sh "$HOME/repeat.cpio"

Use the same temporary boot procedure with the new image and omit multi_reverse. The wrapper substitutes the measured order and raises the disposable kernel watchdog from 300 to 800 seconds. No kernel or module source change is required. The 25 trials start fresh services each time. All trials share a boot. The sequence balances positions within rounds, without balancing every possible transition.

Inspect the daemon for registration failures and the compute console for block errors. Run the analysis on a copy of fresh.log in a separate checkout to preserve the archived outputs. The parser checks for a complete boot, expected order, client overlap, RDMA activity, correct demand-only behavior and balanced counters. A positive count does not prove that all reads used RDMA.
