"""Synthetic receiver fixtures. Never use as measurements."""
from pathlib import Path
from check_apps import parse

base = Path(__file__).with_name("hardware_trial.log").read_text().splitlines()
for pct in ("101","50","75","25","off"):
    base += [f"before policy={pct} reads=20 faults=1,2 issued=2,2 denied=0,0 consumed=2,2 expired=0,0 used=0,0",
             f"after policy={pct} reads=40 faults=3,4 issued=2,2 denied=0,0 consumed=2,2 expired=0,0 used=0,0"]
    for app in ("memcached","redis"):
        base.append(f"policy={pct} {app} n=600 ops_s=100.0 p50_us=9000 p99_us=11000 start_ns=1000000000 elapsed_ns=6000000000")
base.append("apps-finished")
assert len(parse([repr((s+"\n").encode()) for s in base]))==10
for old,new in [("apps-finished",""),("n=600","n=0"),("reads=40","reads=20"),("policy=50 redis","policy=50 memcached"),("start_ns=1000000000","start_ns=3000000000"),("block-ready","kernel-error")]:
    try:
        parse("\n".join(base).replace(old,new,1).splitlines())
    except ValueError:
        continue
    raise AssertionError(old)
print("PASS: receiver, completeness, activity, identities, alignment and kernel errors")
pilot = Path(__file__).with_name("pilot.log")
if pilot.exists():
    try:
        parse(pilot.read_text().splitlines())
    except ValueError as err:
        assert "inactive RDMA" in str(err)
    else:
        raise AssertionError("accepted a failed donor")
    print("PASS: rejected fallback-only pilot")
