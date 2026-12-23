"""Create the architecture and decision figures without experimental inputs."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon


def start():
    f,a = plt.subplots(figsize=(8,3.05))
    f.subplots_adjust(0,0,1,1)
    a.set_xlim(0,10)
    a.set_ylim(0,4)
    a.axis("off")
    return f,a


def box(x,y,w,h,label,shade="white"):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle="round,pad=0.02,rounding_size=0.08",
                                linewidth=1,edgecolor=".18",facecolor=shade))
    ax.text(x+w/2,y+h/2,label,ha="center",va="center",fontsize=10)


def arrow(x,y,u,v):
    ax.annotate("",(u,v),(x,y),arrowprops=dict(arrowstyle="-|>",color=".2",lw=1.2))


def save(name):
    for ext in ("png","pdf"):
        fig.savefig("docs/"+name+"."+ext,dpi=190)
    plt.close(fig)


fig,ax=start()
ax.text(.2,3.62,"Outside the service",weight="bold",fontsize=11)
ax.text(5.58,3.62,"Bounded systemd user service",weight="bold",fontsize=11)
box(.2,2.16,2.65,1.05,"Python supervisor\nSamples and policy",".94")
box(3.35,2.16,1.75,1.05,"Private\nrun files")
box(5.6,2.16,1.7,1.05,"C launcher\nfork / exec")
box(7.8,2.16,1.95,1.05,"1–4 workers\nPage updates",".94")
arrow(2.86,2.7,3.34,2.7)
arrow(7.31,2.7,7.79,2.7)
ax.plot([4.2,4.2,8.75,8.75],[2.16,1.65,1.65,2.16],color=".2",lw=1)
ax.text(6.4,1.42,"Progress records and range flag",ha="center",fontsize=9)
box(.2,.1,9.55,.94,"Linux kernel     /     scheduling, page faults, reclaim, swap and cgroup enforcement",".92")
arrow(1.54,1.05,1.54,2.15)
arrow(9.42,2.15,9.42,1.05)
save("architecture")
fig,ax=start()
box(.15,2.57,2.15,1.08,"Read counters\nand live progress")
box(2.7,2.57,2.12,1.08,"Major faults +\nslow progress +\nPSI or refaults",".94")
box(5.25,2.57,2,1.08,"Two consecutive\nconfirmations?")
box(7.67,2.57,2.15,1.08,"Enter thrashing\nRequest 1/8 range",".90")
for x in (2.3,4.82,7.25):
    arrow(x,3.1,x+.4,3.1)
ax.text(7.46,3.35,"Yes",fontsize=8,ha="center")
box(7.67,.35,2.15,1.05,"Two quiet samples\nand hold elapsed?")
box(5.25,.35,2,1.05,"Restore range\nStart cooldown")
box(.15,.35,2.15,1.05,"Log and resample\nuntil exit")
arrow(8.74,2.56,8.74,1.41)
arrow(7.65,.86,7.26,.86)
ax.text(7.45,1.15,"Yes",fontsize=8,ha="center")
arrow(5.24,.86,2.32,.86)
arrow(1.23,1.42,1.23,2.55)
ax.plot([6.26,6.26,1.85],[2.56,2,2],color=".2",lw=1)
arrow(1.85,2,1.85,1.42)
ax.text(4,2.1,"No confirmation",fontsize=9,ha="center")
ax.text(8.7,1.85,"No → keep cap",fontsize=8,ha="center",bbox=dict(fc="white",ec="none"))
save("flow")

