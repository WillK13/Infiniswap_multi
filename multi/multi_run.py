"""One controlled trial per clean boot. Use only on dedicated benchmark servers."""
import json
import math
import socket
import subprocess
import sys
from pathlib import Path

K = Path('/sys/module/swap_state/parameters')
RDMA = Path('/sys/module/infiniswap/parameters/rdma_reads')
APPS = [('memcached', 11211, 'memcache_text', 32768, 32768, '1:10'),
        ('redis', 6379, 'redis', 1024, 1048576, '1:1')]
POLICY = {'off': (0,101), 'shared': (4096,101), 'equal': (4096,50),
          'mem-heavy': (4096,75), 'redis-heavy': (4096,25)}

def check(path):
    t = json.loads(path.read_text())['ALL STATS']['Totals']
    if not t['Count'] or not t['Ops/sec'] or not math.isfinite(t['Ops/sec']) or t['Ops/sec'] <= 0 or t['Connection Errors']:
        raise ValueError(str(path) + ': missing operations or connection failures')
    pct = [t['Percentile Latencies']['p%d.00' % p] for p in (50,90,99)]
    if not all(math.isfinite(v) and v > 0 for v in pct) or pct != sorted(pct):
        raise ValueError('bad percentiles')
    return dict(ops_s=t['Ops/sec'], p50_p90_p99_ms=pct, count=t['Count'],
                hits_s=t['Hits/sec'], misses_s=t['Misses/sec'])

def snapshot():
    result = {key: list(map(int,(K/key).read_text().split(',')))
              for key in ['faults','issued','used','denied','consumed','expired']}
    result['rdma'] = int(RDMA.read_text())
    result['pswpin'] = int(dict(line.split() for line in Path('/proc/vmstat').read_text().splitlines())['pswpin'])
    return result

def run(mode, mem, redis, directory):
    pages, pct = POLICY[mode]
    ids = [int(mem), int(redis)]
    active = [i for i in range(2) if ids[i]]
    if not active or min(ids) < 0 or ids[0] == ids[1]:
        raise ValueError('supply host TGIDs, zero for inactive app')
    out = Path(directory)
    out.mkdir()
    swaps = Path('/proc/swaps').read_text().splitlines()[1:]
    if len(swaps) != 1 or 'infiniswap' not in swaps[0]:
        raise RuntimeError('require Infiniswap as sole swap')
    if any(snapshot()['faults']) or any(snapshot()['used']):
        raise RuntimeError('use a fresh boot for independent trials')
    cmds = {}
    for i in active:
        name, port, proto, size, keys, ratio = APPS[i]
        if not Path('/proc/%s/comm' % ids[i]).read_text().startswith(name):
            raise ValueError('wrong host PID for ' + name)
        with socket.create_connection(('127.0.0.1', port), timeout=3) as sock:
            sock.sendall(b'version\r\n' if i == 0 else b'PING\r\n')
            if not sock.recv(100).startswith(b'VERSION' if i == 0 else b'+PONG'):
                raise RuntimeError('wrong server on port %s' % port)
        base = ['memtier_benchmark','-s','127.0.0.1','-p',str(port),'-P',proto,
                '--key-prefix=multi151-', '--key-minimum=1','--key-maximum='+str(keys),
                '-d',str(size),'--print-percentiles=50,90,99']
        subprocess.run(base+['-t','1','-c','1','--ratio=1:0','--key-pattern=S:S',
                             '-n',str(keys)], check=True, timeout=1800)
        cmds[name] = base+['-t','2','-c','8','--ratio='+ratio,'--test-time=120',
                           '--json-out-file='+str(out/(name+'.json'))]
    settings = dict(mem_pid=ids[0],redis_pid=ids[1],pages_budget=pages,mem_pct=pct)
    old = {k:(K/k).read_text() for k in settings}
    jobs = {}
    try:
        for k in ['pages_budget','mem_pct','mem_pid','redis_pid']:
            (K/k).write_text(str(settings[k]))
        before = snapshot()
        for name, cmd in cmds.items():
            with (out/(name+'.log')).open('w') as log:
                jobs[name] = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
        for name, job in jobs.items():
            if job.wait(timeout=180):
                raise RuntimeError(name+' benchmark failed')
        after = snapshot()
    finally:
        for job in jobs.values():
            if job.poll() is None:
                job.kill()
                job.wait()
        for k,v in old.items():
            (K/k).write_text(v)
    meta = dict(mode=mode, settings=settings, commands=cmds, before=before, after=after)
    (out/'trial.json').write_text(json.dumps(meta,indent=2))
    data = {n:check(out/(n+'.json')) for n in cmds}
    if any(after[k] <= before[k] for k in ['rdma','pswpin']):
        raise RuntimeError('no confirmed remote paging')
    for i in active:
        if after['faults'][i] <= before['faults'][i]:
            raise RuntimeError('no swap misses for '+APPS[i][0])
        if pages and after['issued'][i] <= before['issued'][i]:
            raise RuntimeError('no speculative reads for '+APPS[i][0])
    (out/'summary.json').write_text(json.dumps(data,indent=2))
    print(json.dumps(data,indent=2))

if __name__ == '__main__':
    if sys.argv[1:2] == ['check']:
        for arg in sys.argv[2:]:
            print(check(Path(arg)))
    elif len(sys.argv) == 5:
        run(*sys.argv[1:])
    else:
        sys.exit('multi_run.py MODE MEM_PID REDIS_PID NEW_OUTPUT_DIR or check FILE ...')
