"""Summarize complete campaigns only. Never substitute a partial run for a failed one."""
import csv
import json
import statistics as st
import re
import sys
from pathlib import Path


def load(path):
    return json.loads(path.read_text())


def campaign():
    if len(sys.argv)>1:
        base = Path(sys.argv[1])
    else:
        base = sorted(p.parent for p in Path("results/raw").glob("*-benchmark-*/COMPLETE"))[-1]
    if not (base/"COMPLETE").exists():
        raise ValueError("Choose a completed benchmark directory")
    return base


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def write(path,rows):
    with path.open("w",newline="") as f:
        w = csv.DictWriter(f,fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)


def series(rows,key):
    return [float(r[key]) for r in rows if r[key]!=""]


def mean(values):
    return st.mean(values) if values else None


def quantile(values,q):
    if len(values)<round(1/(1-q)):
        return None
    return st.quantiles(values,n=100,method="inclusive")[round(100*q)-1]


def summarize(path, phase_rows):
    name,rep = path.name.rsplit("-",1)
    m = load(path/"meta.json")
    if m["rc"] or not m["cleanup"]:
        raise ValueError("Failed unit "+path.name)
    rows = read(path/"samples.csv")
    log = (path/"service.log").read_text()
    n,mb,seconds,mode,stride,ws = m["args"]
    rates = re.findall(r"Accesses per second: ([\d.]+)",log)
    if len(rates)!=int(n) or (not rows and not m["disabled"]):
        raise ValueError("Missing progress "+path.name)
    traces = [read(f) for f in sorted(path.glob("worker-*.csv"))]
    if not m["disabled"] and len(traces)!=int(n):
        raise ValueError("Missing worker traces")
    lat = [float(r["batch_us"]) for trace in traces for r in trace if r["batch_us"]]
    detected = next((r for r in rows if r["state"]=="THRASHING"),None)
    clear = next((r for r in rows if detected and float(r["t"])>float(detected["t"]) and
                  r["state"]=="NORMAL"),None)
    phase_start = {}
    for i in range(1,4 if mode=="phased" else 2):
        parts = [[r for r in trace if int(r["phase"])==i] for trace in traces]
        if not parts:
            continue
        phase_start[i] = min(float(t[0]["mono_s"]) for t in parts)
        rates_i = [(int(t[-1]["ops"])-int(t[0]["ops"]))/
                   (float(t[-1]["mono_s"])-float(t[0]["mono_s"])) for t in parts]
        sr = [r for r in rows if r["phase"]==str(i)]
        phase_rows.append(dict(run=path.name,phase=i,ops_s=sum(rates_i),
                               major_s=mean(series(sr,"cg_pgmajfault_s")),
                               psi_pct=mean(series(sr,"cg_some_pct")),
                               active_MiB=mean(series(sr,"active_MiB"))))
    start = phase_start.get(2,phase_start.get(1))
    action_costs = [float(r["control_us"]) for r in rows if r["action"]]
    # Prespecified workload labels, corroborated with separate swap and disk observations.
    pressure_windows = sum(float(r["swap_in_KiB_s"] or 0)>256 and
                           float(r["disk_read_KiB_s"] or 0)>256 and
                           float(r["memory.swap.current_B"] or 0)>0 for r in rows)
    expected = name in ("C","D","E4")
    label = ("T" if bool(detected)==expected else "F")+("P" if detected else "N")
    if name.endswith("_defense") or name=="Off":
        label = ""
    result = dict(run=path.name,case=name,repeat=int(rep),workers=int(n),allocation_MiB=int(mb)*int(n),
                  requested_MiB=int(ws)*int(n),mode=mode,stride=int(stride),seconds=int(seconds),
                  ops_s=sum(map(float,rates)),worker_major=sum(map(int,re.findall(r"Workload major faults: (\d+)",log))),
                  worker_minor=sum(map(int,re.findall(r"Workload minor faults: (\d+)",log))),
                  wall_s=m["wall_s"],supervisor_cpu_s=m["supervisor_cpu_s"],
                  batch_n=len(lat),batch_mean_us=mean(lat),batch_median_us=st.median(lat) if lat else None,
                  batch_p95_us=quantile(lat,.95),batch_p99_us=quantile(lat,.99),
                  pressure_windows=pressure_windows,classification=label,
                  detection_s=float(detected["t"])-start if detected else None,
                  alarm_to_normal_s=float(clear["t"])-float(detected["t"]) if clear else None,
                  phase3_to_normal_s=(float(clear["t"])-phase_start[3] if clear and 3 in phase_start else None),
                  actions=len(action_costs),action_mean_us=mean(action_costs),
                  control_total_us=sum(series(rows,"control_us")) if m["mitigation"] else None)
    for key in ("cpu_pct","cg_cpu_pct","iowait_pct","steal_pct","cg_pgmajfault_s","cg_minor_s",
                "cg_some_pct","cg_full_pct","cg_pgsteal_s","cg_workingset_refault_anon_s","memory.current_B",
                "disk_read_KiB_s","disk_write_KiB_s","swap_in_KiB_s","swap_out_KiB_s","rss_KiB","active_MiB"):
        result[key] = mean(series(rows,key))
    return result


def main():
    base = campaign()
    out = Path("results/processed")/base.name
    out.mkdir(exist_ok=True,parents=True)
    phases = []
    runs = [summarize(p,phases) for p in sorted(base.iterdir()) if p.is_dir() and
            p.name.rsplit("-",1)[0] in load(base/"plan.json")]
    write(out/"runs.csv",runs)
    write(out/"phases.csv",phases)
    groups = []
    for name in load(base/"plan.json"):
        group = [r for r in runs if r["case"]==name]
        if "benchmark" in base.name and len(group)!=3:
            raise ValueError("Expected three runs for "+name)
        if not group:
            continue
        row = dict(case=name,n=len(group))
        for k in list(runs[0])[3:]:
            nums = [r[k] for r in group if isinstance(r[k],(int,float))]
            row[k] = mean(nums)
        row["ops_sd"] = st.stdev(r["ops_s"] for r in group) if len(group)>1 else None
        groups.append(row)
    write(out/"means.csv",groups)
    matrix = {key:sum(r["classification"]==key for r in runs) for key in ("TP","TN","FP","FN")}
    (out/"confusion.json").write_text(json.dumps(matrix,indent=2))
    print(out,matrix)


if __name__=="__main__":
    main()

