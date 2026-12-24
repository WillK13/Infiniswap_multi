"""Recheck the archived block design, rejection rules and interval formula."""
from pathlib import Path
from tempfile import TemporaryDirectory
from statistics import stdev,mean
from math import log,exp,sqrt
from repeat_analysis import SCHEDULE,load,interval

for start in range(5):
    expected={"75","50","25","off","101"}
    assert set(SCHEDULE[start::5])==expected
    assert set(SCHEDULE[start*5:start*5+5])==expected

# Independent check using the tabulated two-sided t critical value, df=4.
ratios = [1.01,.96,1.05,1.08,.98]
logs = [log(r) for r in ratios]
actual = interval(logs)
for v,offset in zip(actual,(0,-1,1)):
    reference=100*(exp(mean(logs)+offset*2.7764451052*stdev(logs)/sqrt(5))-1)
    assert abs(v-reference)<1e-7
assert max(abs(interval([0]*5)))==0

source=Path(__file__).with_name('repeat.log')
rows=load(source)
assert len(rows)==50
lines=source.read_text().splitlines()
first=next(i for i,s in enumerate(lines) if s.startswith('before policy='))
with TemporaryDirectory() as tmp:
    log=Path(tmp)/'test.log'
    for change in ('truncated','order','fallback','skew','accounting'):
        bad=lines.copy()
        if change=='truncated':
            bad.pop()
        elif change=='order':
            bad[first:first+8]=bad[first+4:first+8]+bad[first:first+4]
        elif change=='fallback':
            bad[first+1]=bad[first+1].replace(bad[first+1].split()[2],bad[first].split()[2])
        elif change=='skew':
            bad[first+2]=bad[first+2].split('start_ns=')[0]+'start_ns=1 elapsed_ns=6000000000'
        else:
            bad[first+1]=bad[first+1].replace(bad[first+1].split()[4],'issued=0,0')
        log.write_text('\n'.join(bad))
        try:
            load(log)
        except ValueError:
            continue
        raise AssertionError(change)
print("PASS: balanced order, interval formula, 25 pairs and five rejection checks")
