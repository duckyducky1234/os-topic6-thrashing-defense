# Memory-Pressure Adversary and Thrashing Defense

Experimental study on Ubuntu 24.04.5     /     22 December 2026

## 1. Abstract

A single random worker traversing 80 MiB under a 64 MiB group limit completed only 6,677 accesses per second on average. Temporarily restricting its address range to 10 MiB reduced measured worker major faults by 41.6%. In a phased workload the intervention cut time from alarm to normal from 6.03 to 3.02 seconds. Full-run throughput in that phased comparison fell, despite faster progress during the intensive phase. These results distinguish recovery of useful work from the cost of changing what the application does.

## 2. Introduction

A machine can have free memory while a particular workload repeatedly waits for pages. This study isolates the effect inside a Linux control group. The measured guest retained at least 1,477 MiB of available memory at the recorded campaign snapshots.

## 3. Problem Statement

Can an online controller distinguish a large, mostly inactive allocation from repeated page replacement that prevents useful progress? An occupancy alarm would penalize a program that retains many pages but repeatedly visits only a few.

## 4. Project Objectives

Vary demand and locality independently, associate faults with lost progress, confirm a positive case and a high-residency negative case, and quantify the benefits and costs of an automatic response. The course acceptance criteria also require reproducible failure evidence and an individual explanation of the user/kernel boundary [1].

## 5. Operating System Background

A process references virtual pages. A translation maps a resident page to a physical frame. On a first write, Linux can satisfy a minor fault without reading storage. A major fault requires I/O [2]. Reclaim can free a frame by moving anonymous data to swap. Referencing the evicted page again can incur another fault. If this cycle repeatedly displaces useful execution, the workload thrashes.

A working set describes pages used recently. The configured range is an upper bound on possible page choices. A small range can remain resident despite high RSS. More concurrent workers raise aggregate demand and compete for CPU. Waiting for I/O can reduce runnable time even when memory occupancy stays high.

---

## 6. System Architecture

![Figure 1. The supervisor remains outside the limited service. The kernel enforces limits on the launcher and all workers.](architecture.png)

The orchestrator launches a transient systemd user service for each trial. Its entry point announces its cgroup and blocks until the external supervisor validates the limits and takes an initial snapshot. The entry point then executes the controller. The shared monotonic clock aligns per-worker progress with kernel counters.

## 7. Design Decisions

A private append-only file per worker avoids interleaved progress records. A per-run flag lets a worker voluntarily limit its next address choices. Suspending a process could leave its resident pages in place. This policy keeps each worker running and avoids selecting unrelated PIDs. It requires cooperative software and changes coverage.

## 8. Safety Invariants

| Resource | Enforced limit or check |
|---|---|
| Resident charges and swap | 64 MiB memory.max and 128 MiB memory.swap.max |
| Concurrency | 4 workers, 8 tasks and one CPU equivalent |
| Experimental allocation | 96 MiB maximum aggregate request |
| Duration | Requested time plus 9 s, then 2 s stop grace |
| Guest reserve | Above 900 MiB available at start and 640 MiB during a run |
| Other reserves | More than 512 MiB free swap and 1 GiB disk |
| Completion | Empty or removed cgroup before the next trial |

Memory charges include more than the buffer [3]. A working set near the nominal limit may already incur reclaim. The project leaves the kernel OOM policy in force. A child has an address-space ceiling of its allocation plus 32 MiB. Separate alarms and service timeouts bound hangs. The supervisor aborts the campaign if a reserve or cleanup check fails.

---

## 9. Implementation

Before forking, the C controller checks the worker count, total allocation, duration, working set, mode and stride. A child registers a parent-death signal, verifies its parent, sets its virtual address limit and executes the worker. The parent polls waitpid for any exit. An abnormal exit or interruption triggers collection of outstanding children. Failure injection uses only the children of an isolated test launcher.

## 10. Memory Workload Generator

Each worker allocates a page-aligned buffer and writes a byte per page before timing. This separates first-touch faults from measured loop activity. A volatile increment records one access. The generator advances the offset after each strided sweep to cover every residue class. Random addresses use a seed of 42 plus worker index. Hot mode selects the first tenth of pages on 90% of draws and the full range otherwise. Random-number generation contributes to the measured cost.

A phased worker retains one allocation and PID. Six seconds of sequential accesses over 10 MiB precede six seconds of random references over 80 MiB and six seconds of sequential recovery over 10 MiB. The loop checks time every 128 operations. A blocked batch can extend a phase.

## 11. Monitoring System

The supervisor combines /proc/stat, meminfo, vmstat, diskstats, memory pressure and per-PID stat and status with cgroup memory, fault, CPU, event and pressure counters [3–6]. The one-second default is configurable. The user manager did not delegate group I/O. Disk and swap transfer rates therefore describe the guest. Anonymous refaults and major faults remain local to the group.

    Rate = (counter_now - counter_previous) / elapsed_seconds
    PSI (%) = delta_stall_microseconds / (10,000 × elapsed_seconds)
    Busy (%) = 100 × (1 - (idle + iowait + steal) / total_ticks)
    Progress = delta_completed_accesses / elapsed_seconds

CPU terms represent differences over the interval. UTC timestamps support review. A monotonic clock supplies elapsed time. Missing or decreasing counters leave blanks. A disappearing PID may lack a final RSS. Final worker summaries preserve total operations. Startup samples include initialization, whereas worker fault totals exclude it.

Each worker publishes the latest completed 128-access batch around every 100 ms. This favors batches crossing reporting boundaries and includes preemption. Quantiles describe these sampled batches. The raw traces support inspection of this bias.

---

## 12. Thrashing Detection Algorithm

The first pilot missed sustained random pressure. In C-1, most measured intervals showed memory PSI below 10% even with over 1,300 major faults/s and fewer than 8,000 accesses/s. Anonymous refaults remained high. The revised detector accepts that evidence of repeated displacement. Pilot traces were retained separately and excluded from scoring.

A fresh 32 MiB random calibration gave a median of 13,866,818 accesses/s. The progress cutoff was 25% of this value, about 3.47 million/s. The floors of 10 major faults/s and 10% PSI exceeded three times the calibration maxima. The additional 100 refaults/s threshold was selected from the pilot. These parameters remained fixed during evaluation.

    pressure = (PSI_some >= 10%) OR (anonymous_refaults/s >= 100)
    bad = pressure AND major/s >= 10 AND rate <= reference / 4
    quiet = PSI_some < 5% AND refaults/s < 50 AND major/s < 5
    first bad sample -> WARNING
    two consecutive bad samples -> THRASHING
    one quiet sample after alarm -> RECOVERING
    two consecutive quiet samples -> NORMAL

![Figure 2. Decision flow when defense is enabled. Monitoring-only trials record the same states without changing the worker.](flow.png)

## 13. Mitigation Strategy

The controller creates a flag after confirmation. At the next progress update the worker narrows its random range from 80 to 10 MiB. It retains the allocation and never discards contents. A minimum four-second hold, a normal state and a three-second cooldown govern release and re-entry. Actual response includes the wait for the next batch.

The policy keeps workers eligible to run. Its benefit depends on whether the application can defer access to the excluded region. When the original demand persists, restoring the full range can recreate thrashing.

---

## 14. Experimental Environment

| Component | Measured environment |
|---|---|
| Compute | Existing e2-small guest in asia-southeast1-b, 2 shared vCPUs |
| Operating system | Ubuntu 24.04.5 LTS, Linux 7.0.0-1021-gcp, x86_64 |
| Memory | 2,007,024 KiB RAM, 4,096-byte pages |
| Storage | 25 GiB sda, 4 GiB swap file, swappiness 60 |
| Toolchain | GCC 13.3.0, C11 with -O2, Python 3.12.3, Matplotlib 3.10.8 |

Guest CPU time varies with shared scheduling. A one-CPU quota imposes a ceiling without guaranteeing service. A low reported steal fraction cannot rule out scheduling effects. All timings include the application logic and random-number overhead.

## 15. Experimental Methodology

The campaign began at 11:36:25 UTC. A separate calibration and three increasing random demands of 48, 64 and 72 MiB preceded 42 scored or comparative trials. Fourteen configurations ran three times each, reversing order on pass two. Each service used fresh processes. D retained its worker across phases. Extended overhead checks are reported separately.

| Case | Workers | MiB each | Active MiB each | Seconds |
|---|---|---|---|---|
| A, Off | 1 | 16 | 16 random | 6 |
| B | 1 | 54 | 8 random | 6 |
| C, C defense | 1 | 80 | 80 random | 9 |
| D, D defense | 1 | 80 | 10 / 80 / 10 | 18 |
| E1, E2, E4 | 1, 2, 4 | 20 | 20 random | 6 |
| Seq, Stride8, Hot | 1 | 16 | 16 | 5 |
| Fit | 1 | 48 | 48 random | 6 |

For classification, the expected positive cases were C, the intensive episode in D and E4. Other monitored unmitigated configurations were negative. An alarm anywhere in a trial counts as positive. Corroboration required repeated guest disk reads and swap-ins above 256 KiB/s together with occupied group swap. All nine positive trials had at least six such intervals and all 24 negatives had zero. This check relies partly on guest-wide signals and assumes a quiet lab.

In calibration, the first five CPU intervals averaged 51.25% busy versus 51.20% from mpstat after excluding steal. RAM matched free exactly. The sampler, vmstat and iostat agreed on zero swapping and no disk transfers over the corresponding post-boot intervals. This verifies the quiet case only.

---

## 16. Results and Analysis

B consumed about 54.9 MiB in the group, roughly 86% of its budget, while repeatedly visiting 8 MiB. It produced no worker major faults or confirmed alarms. C repeatedly reclaimed and reloaded anonymous pages. A mean 1,476 refaults/s coincided with approximately 5.77 MiB/s of guest swap-in and 44.2% I/O wait. Guest busy CPU fell to 7.9%. This combination explains the loss of progress better than occupancy alone.

| Case | Accesses/s | Major/s | PSI some % | CPU busy % | Swap-in MiB/s |
|---|---|---|---|---|---|
| A | 13,655,636 | 0 | 0.00 | 30.1 | 0.00 |
| B | 16,646,324 | 0 | 0.00 | 30.7 | 0.00 |
| Fit | 2,715,112 | 0 | 0.00 | 20.1 | 0.00 |
| C | 6,677 | 1,310 | 6.32 | 7.9 | 5.77 |
| E1 | 6,041,886 | 0 | 0.00 | 20.0 | 0.00 |
| E2 | 4,534,703 | 0 | 0.00 | 36.1 | 0.00 |
| E4 | 2,109,783 | 1,937 | 19.67 | 22.5 | 9.97 |

Values are means of three trial summaries. Major/s and PSI describe the cgroup. CPU and swap describe the guest. E4 had 80 MiB aggregate demand. Some workers could still make progress while others waited. E2 already showed CPU contention without paging. A process-count rule would miss the single-worker failure in C.

![Figure 3. Trial 1 of D. The intensive phase produced sustained major faults in the baseline. The controller curtailed the episode.](../results/charts/20261222T113625Z-benchmark-8b0b8/03_faults.png)

The detector confirmed 9 true positives and 24 true negatives with no false positives or false negatives in this set. Mean detection delay was 2.53 s from workload or intensive-phase onset. The 33 trials exclude six intervention runs and three runs without sampling. This is a scenario-level result with repeated settings on one machine.

---

## 17. Performance Evaluation

Worker fault totals exclude initialization. Rates below are arithmetic means of three runs. Recovery measures time from the first confirmed alarm to the first return to normal. Baseline C did not recover within its time budget.

| Arm | Accesses/s | Major faults | Swap-in MiB/s | Recovery s |
|---|---|---|---|---|
| C baseline | 6,677 | 12,526 | 5.77 | Unobserved |
| C defense | 7,317,327 | 7,312 | 3.18 | 3.05 |
| D baseline | 29,920,551 | 8,647 | 2.28 | 6.03 |
| D defense | 16,483,379 | 3,764 | 1.28 | 3.02 |

C benefited from fewer distinct pages. Its median trial rate rose from 6,468 to 3,664,413 accesses/s. Restoring the full range generated warnings in all three trials and confirmed relapse in two. The first C defense trial reached 15.10 million accesses/s while the next two were below 3.67 million. A single speedup ratio would hide both variability and lost coverage.

![Figure 4. The log scale exposes the collapse and earlier return of useful progress. Different initial CPU service makes the full-run means difficult to compare.](../results/charts/20261222T113625Z-benchmark-8b0b8/06_throughput.png)

In D, the mean rate in phase 2 rose from 6,634 to 4,824,328 accesses/s. The full-run mean nevertheless fell 44.9%. Baseline D-1 averaged 58.16 million accesses/s, compared with 14.76 and 16.84 million in the other repeats. The phase-2 gain and 56.5% reduction in total major faults are more consistent than a whole-run speed claim.

For the 16 MiB controls, sequential stride 1 averaged 23.75 million accesses/s, stride 8 averaged 19.51 million and hot averaged 4.37 million. The hot path performs additional random draws. These numbers combine locality, CPU service and generator costs.

---

### Latency and overhead

The following values average per-trial estimates in milliseconds. The p99 requires at least 100 recorded batches in a trial. Latency samples can be dominated by preemption. They do not measure all accesses uniformly.

| Arm | Mean | Median | p95 | p99 |
|---|---|---|---|---|
| C baseline | 21.67 | 19.33 | 35.09 | Insufficient |
| C defense | 38.37 | 13.17 | 171.86 | Insufficient |
| D baseline | 52.25 | 13.76 | 178.36 | 214.73 |
| D defense | 98.20 | 67.68 | 263.65 | 268.17 |

The longer sampled tails under defense caution against claiming a latency improvement. A slow batch is more likely to cross the logging boundary. Reducing the range can improve aggregate progress without improving these sampled quantiles.

The main A trials ranged from 6.92 to 27.04 million accesses/s. Off ranged from 6.59 to 7.08 million. Four additional alternating pairs used the same six-second workload. The supervisor averaged 142.0 ms CPU with instrumentation and 108.6 ms without, a difference of 33.4 ms per trial. Paired throughput changes ranged from -0.85% to +202.60%. This variation prevents a reliable estimate of application slowdown. Both arms kept the safety checks.

The mean elapsed cost of issuing an individual reduction or restoration was 79 microseconds in C and 85 microseconds in D. These call costs exclude the time for workers to observe the flag and for the kernel to reclaim or refault pages.

## 18. Negative and Edge-Case Tests

The original Step 8 passed six checks with separately rebuilt binaries. The expanded suite rejects zero memory, out-of-range working sets and strides, unknown modes, zero durations, invalid worker counts and aggregate overcommit. It verifies a valid allocation and the same two workers traversing three phases.

A dedicated service kills one managed child, interrupts a controller and stops one child in separate tests. The launcher must fail, reap both children and leave only the test process in its group. The stopped-child case exercises the independent controller deadline. Counter resets, missing values, high memory, cooldown, recovery and the pilot regression have separate assertions.

All 46 campaign units returned success and passed cleanup. The intentionally interrupted pilot was archived with its cleanup status. The logs distinguish intentional failures from successful recovery checks.

---

## 19. Limitations

Three repeats characterize this guest over a short interval. They do not isolate shared CPU scheduling or establish general error rates. The memory budget is local. B is high relative to its group. It says little about near-exhaustion of a full guest. Sampling can miss short episodes, and the reference throughput is specific to the chosen generator.

The pilot influenced the detector. Validation uses independent runs of familiar scenarios. VM-wide I/O may include other activity. A matched, fixed-work application with an explicit cost for deferred pages would test whether the policy improves external service quality.

## 20. Course-Outline Mapping

| Concept | Measured or implemented connection |
|---|---|
| Paging and fault handling | First writes, worker fault deltas and major faults in C |
| Working set and locality | B versus C, hot choices and strided sweeps |
| Frame allocation and replacement | Group ceiling, pgsteal and anonymous refaults |
| Thrashing and CPU utilization | Lost progress with swap-ins, I/O wait and busy time |
| Multiprogramming | E1, E2 and E4 under a shared quota |
| Process management | fork, exec, exit status, deadlines and reaping |

## 21. Future Improvements

Randomize more matched pairs across independent time blocks. Measure a uniformly sampled latency distribution and evaluate adaptation against fixed work. Gradual range expansion could reduce the relapse observed in C. CPU placement is an optional extension and was not varied here.

## 22. Conclusion

The key failure was repeated displacement of pages the worker needed again. A detector combining local faults, lost progress and evidence of stalls or refaults separated the tested high-memory control from the pressure cases. Reducing the active range restored progress and lowered fault totals. It did so by changing coverage, and the larger demand could cause another episode after release.

The evidence supports a bounded demonstration on the existing lab VM. A fresh-directory rebuild on this guest checks source completeness. A clean-VM demonstration and each member’s oral defense remain separate course requirements.

---

## 23. References

[1] Operating Systems course staff. OS_Topics.pdf. Topic matrix, grading rubric, minimum package and Topic 6, pp. 1, 4 and 10.

[2] Linux man-pages. getrusage(2), process resource usage. https://man7.org/linux/man-pages/man2/getrusage.2.html

[3] Linux kernel documentation. Control Group v2, memory and CPU controllers. https://docs.kernel.org/admin-guide/cgroup-v2.html

[4] Linux kernel documentation. Pressure Stall Information. https://docs.kernel.org/accounting/psi.html

[5] Linux kernel documentation. I/O statistics fields. https://docs.kernel.org/admin-guide/iostats.html

[6] Linux man-pages. proc_stat(5), CPU time accounting. https://man7.org/linux/man-pages/man5/proc_stat.5.html

## 24. Appendix

Reference campaign directory under results/raw, results/processed and results/charts

    20261222T113625Z-benchmark-8b0b8

Use make report to regenerate statistics and figures. Inspect C-1/samples.csv for the sustained failure and B-1/samples.csv for the negative control. Compare the controller decisions with per-worker timestamps. For recovery, inspect D_defense-1/events.jsonl and its matching worker trace. The first worker entry of each phase has no latency reading.

![Figure 5. The controller reduces the range when confirmation arrives. Release occurs after quiet samples and the minimum hold.](../results/charts/20261222T113625Z-benchmark-8b0b8/10_states.png)

The metrics dictionary defines scopes, units and missing data. The protocol, safety guide, compliance checklist, source code, logs and bilingual defense questions accompany this report. The historical measurements are excluded from every reported estimate.

