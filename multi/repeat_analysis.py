"""Validate the balanced run and generate the report tables and figure."""
import csv
from pathlib import Path
import sys
import numpy as np
from scipy.stats import t
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from check_apps import parse
from check_reports import validate

SCHEDULE = "75 101 off 50 25 50 off 25 75 101 25 75 50 101 off 101 25 75 off 50 off 50 101 25 75".split()
NAMES = {"101":"Shared","75":"75/25","50":"50/50","25":"25/75","off":"Demand only"}
APPS = ["memcached","redis"]


def load(path):
    lines = [s.strip() for s in Path(path).read_text().splitlines() if s.strip()]
    if lines.count("IPoIB-ready") != 1 or lines[-1] != "apps-finished":
        raise ValueError("expected exactly one completed boot")
    validate(lines)
    first = lines.index("RDMA-read-confirmed")+1
    trials = [s for s in lines[first:-1] if not s.startswith("loading=")]
    if len(trials) != 100:
        raise ValueError(f"expected 100 measured lines, got {len(trials)}")
    rows = []
    last_end = last_reads = 0
    for block in range(5):
        part = trials[20*block:20*(block+1)]
        checked = parse(lines[:first]+part+["apps-finished"])
        for pos in range(5):
            pol = SCHEDULE[block*5+pos]
            before, after, m, r = part[4*pos:4*pos+4]
            if not before.startswith(f"before policy={pol} ") or not after.startswith(f"after policy={pol} "):
                raise ValueError("out of order")
            if not before.endswith("used=0,0"):
                raise ValueError("outstanding speculative pages from previous trial")
            def reads(line):
                return int(line.split("reads=")[1].split()[0])
            if reads(before) < last_reads:
                raise ValueError("RDMA counters went backwards")
            last_reads = reads(after)
            pair = [row for row in checked if row["policy"] == pol]
            if len(pair)!=2 or min(int(row["start_ns"]) for row in pair) < last_end:
                raise ValueError("missing or overlapping trials")
            last_end = max(int(row["start_ns"])+int(row["elapsed_ns"]) for row in pair)
            for row in pair:
                if pol!="off" and row["issued"]<=0:
                    raise ValueError("predictor inactive")
                rows.append(dict(block=block+1,position=pos+1,**row))
    return rows


def interval(x):
    # Each input is one paired log ratio per block.
    x = np.asarray(x)
    mean = x.mean()
    margin = t.ppf(.975,len(x)-1)*x.std(ddof=1)/np.sqrt(len(x))
    return 100*np.expm1([mean,mean-margin,mean+margin])


def export(path,rows):
    with open(path,"w",newline="") as f:
        out = csv.DictWriter(f,fieldnames=list(rows[0]))
        out.writeheader()
        out.writerows(rows)


def analyze(rows):
    data = {(r['policy'],r['block'],r['app']):r for r in rows}
    def values(policy,metric,app):
        if app=="both":
            return sum(values(policy,metric,a) for a in APPS)
        return np.array([float(data[policy,i,app][metric]) for i in range(1,6)])
    effects=[]
    table=[]
    for policy,label in NAMES.items():
        means=[]
        for metric,app in [('ops_s','both'),('ops_s','memcached'),('ops_s','redis'),
                           ('p99_us','memcached'),('p99_us','redis')]:
            series=values(policy,metric,app)
            means.append(f"{series.mean():,.0f}" if metric=="ops_s" else f"{series.mean():.1f}")
            if policy=="101":
                continue
            log_ratios = np.log(series/values("101",metric,app))
            change,lo,hi=interval(log_ratios)
            leave_one_out = 100*np.expm1((log_ratios.sum()-log_ratios)/4)
            # Bonferroni sensitivity analysis for the 20 reported contrasts.
            half = t.ppf(1-.05/(2*20),4)*log_ratios.std(ddof=1)/np.sqrt(5)
            family = 100*np.expm1(log_ratios.mean()+np.array([-half,half]))
            effects.append(dict(policy=policy,app=app,metric=metric,change_pct=change,
                                lower_pct=lo,upper_pct=hi,
                                omit_one_min_pct=min(leave_one_out),
                                omit_one_max_pct=max(leave_one_out),
                                simultaneous_lower_pct=family[0],
                                simultaneous_upper_pct=family[1]))
        table.append(" & ".join([label]+means)+r" \\")
    Path("means.tex").write_text(r"\def\meanrows{%"+"\n"+"\n".join(table)+"}\n")
    export("effects.csv",effects)
    print("Verified GETs",sum(int(r["n"]) for r in rows))
    print("RDMA reads",sum(r["system_reads"] for r in rows[::2]))
    print("Minimum window reads",min(r["system_reads"] for r in rows))
    print(*table,sep="\n")
    for r in effects:
        print(r['policy'],r['app'],r['metric'],*(f"{r[k]:+.2f}" for k in ("change_pct","lower_pct","upper_pct")))
    return effects


def plot(effects):
    fig,axes=plt.subplots(1,3,figsize=(9.1,3.12))
    fig.subplots_adjust(left=.14,right=.975,top=.78,bottom=.22,wspace=.29)
    for ax,(metric,app,title) in zip(axes,[('ops_s','both','Combined GET/s'),
                                          ('p99_us','memcached','Memcached p99'),
                                          ('p99_us','redis','Redis p99')]):
        subset=[r for r in effects if r['app']==app and r['metric']==metric]
        color='#00766d' if metric=='ops_s' else '#385891'
        ax.axvline(0,color='#8694a1',ls='--',lw=1)
        for i,r in enumerate(subset):
            ax.plot([r['lower_pct'],r['upper_pct']],[i,i],lw=2,color=color,solid_capstyle='round')
            ax.scatter(r['change_pct'],i,s=45,c=color,edgecolors='white',zorder=3)
        ax.set_yticks(range(4),[NAMES[r['policy']] for r in subset] if ax is axes[0] else [])
        ax.set_ylim(3.5,-.5)
        ax.margins(x=.12)
        ax.locator_params(axis='x',nbins=4)
        ax.set_title(title,color='#15344b',fontsize=11.5,weight='bold',pad=13)
        ax.set_xlabel('Higher is better' if metric=='ops_s' else 'Lower is better',fontsize=10,color=color,labelpad=6)
        ax.tick_params(length=0,labelsize=10,colors='#243e50',pad=6)
        ax.grid(axis='y',color='#e4eaee')
        ax.set_axisbelow(True)
        for side in ax.spines.values():
            side.set_visible(False)
    fig.savefig("intervals.pdf")
    plt.close(fig)


def sequence(rows):
    """Show drift and within-round spread without pooling requests."""
    totals = [sum(float(x['ops_s']) for x in rows[j:j+2])/1000
              for j in range(0,len(rows),2)]
    fig,ax = plt.subplots(figsize=(9.1,1.78))
    fig.subplots_adjust(left=.088,right=.988,top=.91,bottom=.26)
    for j in range(0,5,2):
        ax.axvspan(5*j+.5,5*j+5.5,color='#eef4f7')
    x=np.arange(1,26)
    ax.plot(x,totals,lw=1.15,color='#8599a6',zorder=2)
    for pol,color,marker in zip(NAMES,['#15344b','#00766d','#4973bb','#ae5b15','#797d83'],['o','s','D','^','X']):
        mask = np.array(SCHEDULE)==pol
        ax.scatter(x[mask],np.array(totals)[mask],s=45,c=color,marker=marker,
                   zorder=3,label=NAMES[pol],edgecolors='white',lw=.6)
    ax.set_xticks([3,8,13,18,23],[f'Round {i}' for i in range(1,6)])
    ax.set_xlim(.5,25.5)
    ax.set_ylabel('kGET/s',fontsize=10,color='#243e50')
    ax.locator_params(axis='y',nbins=4)
    ax.tick_params(length=0,labelsize=9,colors='#243e50')
    ax.legend(loc='upper center',bbox_to_anchor=(.5,-.15),ncol=5,
              frameon=False,fontsize=9,handletextpad=.25)
    for side in ax.spines.values():
        side.set_visible(False)
    fig.savefig("sequence.pdf")
    plt.close(fig)


if __name__ == "__main__":
    rows=load(sys.argv[1] if len(sys.argv)>1 else "repeat.log")
    export("trials.csv",rows)
    plot(analyze(rows))
    sequence(rows)
