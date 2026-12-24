"""Validate complete hardware_image.sh runs from the donor's line receiver."""
import ast
import json
import re
import sys


def validate(lines):
    trial = {}
    for line in lines:
        line = line.strip()
        if line.startswith(("b'", 'b"')):
            line = ast.literal_eval(line).decode("ascii").strip()
        if line == "IPoIB-ready":
            trial = {"connected": True}
        if line == "kernel-error":
            trial["error"] = True
        if not trial or trial.get("confirmed"):
            continue
        if line == "data-verified":
            trial["verified"] = True
        for key, value in re.findall(
                r"(baseline_reads|rdma_reads|pswpin|pswpout|faults|issued|used|denied|expired|consumed)[= ]([0-9,]+)", line):
            trial[key] = list(map(int, value.split(","))) if "," in value else int(value)
        if line == "RDMA-read-confirmed":
            trial["confirmed"] = True
    if trial.get("error"):
        raise ValueError("kernel error")
    for k in ("verified", "confirmed", "pswpin", "pswpout", "rdma_reads"):
        if not trial.get(k):
            raise ValueError("missing or inactive: " + k)
    if "baseline_reads" not in trial or trial["rdma_reads"] <= trial["baseline_reads"]:
        raise ValueError("no post-activation RDMA reads")
    trial["read_delta"] = trial["rdma_reads"] - trial["baseline_reads"]
    for k in ("faults", "issued", "denied", "consumed", "expired", "used"):
        if not isinstance(trial.get(k), list) or len(trial[k]) != 2:
            raise ValueError("invalid stream counts: " + k)
    for i, cap in enumerate((96, 32)):
        if not trial["faults"][i] or not trial["issued"][i]:
            raise ValueError("inactive stream")
        if trial["used"][i] > cap:
            raise ValueError("final occupancy exceeds quota")
        if trial["issued"][i] != sum(trial[k][i] for k in ("consumed", "expired", "used")):
            raise ValueError("unbalanced prefetch counts")
    return trial


if __name__ == "__main__":
    with open(sys.argv[1]) as source:
        print(json.dumps(validate(source), indent=2))
