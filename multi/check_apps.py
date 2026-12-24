"""Read a donor capture for one boot and print per-policy measurements."""
import ast
import csv
import math
import sys
from check_reports import validate


def parse(lines):
    rows = []
    for line in lines:
        line = line.strip()
        if line.startswith(("b'", 'b"')):
            line = ast.literal_eval(line).decode("ascii").strip()
        if line == "IPoIB-ready":
            rows = []
        rows.append(line)
    validate(rows)
    if rows[-1] != "apps-finished":
        raise ValueError("incomplete application batch")
    results = []
    policies = ["101", "50", "75", "25", "off"]
    if any("policy=solo_" in s for s in rows):
        policies = ["solo_mem", "solo_redis"] + policies[::-1]
    for policy in policies:
        apps = {"solo_mem":["memcached"], "solo_redis":["redis"]}.get(policy, ["memcached","redis"])
        batch = [s for s in rows if "policy="+policy in s.split()]
        if len(batch) != 2+len(apps) or [s.split()[0] for s in batch[:2]] != ["before", "after"]:
            raise ValueError("missing or duplicate reports for " + policy)
        before, after, *clients = [
            dict(item.split("=", 1) for item in s.split() if "=" in item) for s in batch]
        reads = int(after["reads"]) - int(before["reads"])
        if reads <= 0 or abs(int(clients[0]["start_ns"])-int(clients[-1]["start_ns"])) > 50000000:
            raise ValueError("inactive RDMA or misaligned clients")
        occupancy = list(map(int, after["used"].split(",")))
        if sum(occupancy) > 128:
            raise ValueError("shared budget exceeded")
        if policy in ("25","50","75"):
            cap = 128 * int(policy) // 100
            if occupancy[0] > cap or occupancy[1] > 128-cap:
                raise ValueError("segment budget exceeded")
        for pos, (app, client) in enumerate(zip(apps, clients)):
            i = int(app=="redis")
            if batch[2+pos].split()[1] != app or int(client["n"]) < 100:
                raise ValueError("inactive client " + app)
            latency = [float(client[k]) for k in ("p50_us", "p99_us")]
            if not 0 < latency[0] <= latency[1] < math.inf or not math.isfinite(float(client["ops_s"])):
                raise ValueError("invalid latency or throughput")
            duration = int(client["elapsed_ns"])/1e9
            if not 5.94 <= duration <= 6.1 or abs(int(client["n"])/duration-float(client["ops_s"])) > .06:
                raise ValueError("invalid timing")
            delta = {k: int(after[k].split(",")[i])-int(before[k].split(",")[i])
                     for k in ("faults", "issued", "consumed", "expired", "used", "denied")}
            if delta["faults"] <= 0 or ((policy=="off" or len(apps)==1) and delta["issued"]):
                raise ValueError("unexpected activity")
            if delta["issued"] != sum(delta[k] for k in ("consumed", "expired", "used")):
                raise ValueError("unbalanced counters")
            results.append(dict(app=app, **client, **delta, system_reads=reads))
    return results


if __name__ == "__main__":
    with open(sys.argv[1]) as source:
        results = parse(source)
    writer = csv.DictWriter(sys.stdout, fieldnames=results[0])
    writer.writeheader()
    writer.writerows(results)
