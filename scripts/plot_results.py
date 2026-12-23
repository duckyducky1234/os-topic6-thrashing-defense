"""Regenerate ten charts from one campaign. No interpolated or synthetic samples."""
from analyze_results import campaign, read
from pathlib import Path
import math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False,
                     "axes.titleweight":"bold","pdf.fonttype":42})
base = campaign()
dest = Path("results/charts")/base.name
dest.mkdir(exist_ok=True,parents=True)
means = {r["case"]:r for r in read(Path("results/processed")/base.name/"means.csv")}
def axis(title,ylabel,xlabel="Elapsed time (s)"):
    fig,ax = plt.subplots(figsize=(7.4,3.25),layout="constrained")
    ax.set_title(title,loc="left",pad=10)
    ax.set(xlabel=xlabel,ylabel=ylabel)
    ax.grid(axis="y",color=".88",lw=.65)
    ax.set_axisbelow(True)
    return ax


def save(ax,name):
    if ax.get_legend_handles_labels()[0]:
        ax.legend(frameon=False,ncol=2,fontsize=9,loc="best")
    for ext in ("png","pdf"):
        ax.figure.savefig(dest/(name+"."+ext),dpi=180)
    plt.close(ax.figure)


def values(data,key):
    return [float(r[key]) if r[key] else math.nan for r in data]


def curve(ax,data,key,label,style,factor=1):
    ax.plot(values(data,"elapsed_s"),[x*factor for x in values(data,key)],style,
            lw=1.55,ms=3.6,label=label)


def sample(name):
    return read(base/(name+"-1")/"samples.csv")


for name,title,y,key in [
        ("01_cpu","Guest CPU activity","Busy CPU (%)","cpu_pct"),
        ("02_memory","Guest memory use","Used memory (%)","memory_pct"),
        ("03_faults","Major faults in the workload group","Faults per second","cg_pgmajfault_s"),
        ("05_psi","Memory stalls in the workload group","PSI some (%)","cg_some_pct"),
        ("06_throughput","Useful progress in the phased workload","Accesses per second","ops_s")]:
    ax = axis(title+"  /  D, trial 1",y)
    for case,style,label in [("D","k-o","Baseline"),("D_defense","--s","Defense")]:
        curve(ax,sample(case),key,label,style)
    if key=="ops_s":
        ax.set_yscale("log")
    save(ax,name)
ax = axis("Guest swap traffic  /  D, trial 1","MiB per second")
curve(ax,sample("D"),"swap_in_KiB_s","Swap in","k-o",1/1024)
curve(ax,sample("D"),"swap_out_KiB_s","Swap out","--s",1/1024)
save(ax,"04_swap")
ax = axis("Random access with a 64 MiB group budget","Major faults per second","Requested working set (MiB)")
for name in ["B","A","E1","Fit","C"]:
    r = means[name]
    x,y = float(r["requested_MiB"]),float(r["cg_pgmajfault_s"])
    ax.scatter(x,y,s=35,color="black")
    ax.annotate(name,(x,y),xytext=(0,7 if name!="C" else -16),textcoords="offset points",ha="center")
ax.axvline(64,ls="--",color=".5")
ax.margins(.1,.14)
save(ax,"07_working_set")
ax = axis("Each worker requests 20 MiB","Aggregate accesses per second","Workers")
ax.plot([1,2,4],[float(means["E"+str(i)]["ops_s"]) for i in (1,2,4)],"ko-")
ax.set_xticks([1,2,4])
ax.set_yscale("log")
save(ax,"08_workers")
ax = axis("Mean progress across three trials","Accesses per second","")
for i,(suffix,label,color) in enumerate([("","Baseline",".25"),("_defense","Defense",".68")]):
    vals = [float(means[c+suffix]["ops_s"]) for c in "CD"]
    ax.bar([j+i*.34 for j in range(2)],vals,.32,label=label,color=color)
ax.set_xticks([.17,1.17],["C    Random","D    Phased"])
ax.set_yscale("log")
ax.set_ylim(bottom=1000)
save(ax,"09_defense")
states = ["NORMAL","WARNING","THRASHING","RECOVERING"]
ax = axis("Online decisions  /  D with defense, trial 1","")
data = sample("D_defense")
ax.step(values(data,"elapsed_s"),[states.index(r["state"]) for r in data],where="post",color="black")
ax.set_yticks(range(4),[x.title() for x in states])
ax.set_ylim(-.3,3.6)
for r in data:
    if r["action"]:
        x = float(r["elapsed_s"])
        ax.axvline(x,color=".45",ls="--")
        ax.text(x+.18,1.35,r["action"],bbox=dict(facecolor="white",edgecolor="none",pad=1))
save(ax,"10_states")
print(dest)

