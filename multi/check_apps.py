"""Read a donor capture for one boot and print per-policy measurements."""
import ast
import csv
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
    for policy in ("101", "50", "75", "25", "off"):
        batch = [s for s in rows if "policy="+policy in s.split()]
        if len(batch) != 4 or [s.split()[0] for s in batch[:2]] != ["before", "after"]:
            raise ValueError("missing or duplicate reports for " + policy)
        before, after, mem, redis = [
            dict(item.split("=", 1) for item in s.split() if "=" in item) for s in batch]
        reads = int(after["reads"]) - int(before["reads"])
        if reads <= 0 or abs(int(mem["start_ns"])-int(redis["start_ns"])) > 50000000:
            raise ValueError("inactive RDMA or misaligned clients")
        for i, (app, client) in enumerate(zip(("memcached", "redis"), (mem, redis))):
            if batch[2+i].split()[1] != app or int(client["n"]) < 100:
                raise ValueError("inactive client " + app)
            duration = int(client["elapsed_ns"])/1e9
            if not 5.94 <= duration <= 6.1 or abs(int(client["n"])/duration-float(client["ops_s"])) > .06:
                raise ValueError("invalid timing")
            delta = {k: int(after[k].split(",")[i])-int(before[k].split(",")[i])
                     for k in ("faults", "issued", "consumed", "expired", "used", "denied")}
            if delta["faults"] <= 0 or (policy=="off" and delta["issued"]):
                raise ValueError("unexpected activity")
            if delta["issued"] != sum(delta[k] for k in ("consumed", "expired", "used")):
                raise ValueError("unbalanced counters")
            results.append(dict(app=app, **client, **delta, pair_reads=reads))
    return results


if __name__ == "__main__":
    with open(sys.argv[1]) as source:
        results = parse(source)
    writer = csv.DictWriter(sys.stdout, fieldnames=results[0])
    writer.writeheader()
    writer.writerows(results)
