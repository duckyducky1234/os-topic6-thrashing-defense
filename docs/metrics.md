# Measurement dictionary

Each samples.csv row includes a monotonic timestamp t, UTC wall timestamp utc, elapsed_s since supervisor release and actual dt in seconds. Snapshots read several kernel files serially. Use dt rather than assuming exactly one second. Counters that decrease, have no prior reading or are unavailable produce blank rates. Essential read failures stop the run. Optional missing files do not terminate the sampler.

| Field or prefix | Scope and unit | Computation |
|---|---|---|
| ticks_* and *_pct | Guest, ticks and percent | First eight aggregate /proc/stat counters. Each delta divided by their summed delta, multiplied by 100. Guest time is already included. Busy cpu_pct excludes idle, steal and iowait. |
| cg_usage_usec and cg_cpu_pct | Group, microseconds and percent of one CPU | cpu.stat usage delta divided by dt and 10,000. A quota of one CPU can coexist with two guest CPUs. |
| MemTotal, MemAvailable, SwapTotal, SwapFree | Guest, KiB | /proc/meminfo values. Used = total minus available for RAM, total minus free for swap. memory_pct = 100 times used / total. |
| vm_pgfault, vm_pgmajfault, cg_pgfault, cg_pgmajfault | Guest or group, counts | Cumulative faults. Suffix _s denotes delta/dt. Minor rate subtracts major rate from total if nonnegative. Initialization can dominate the first sample. |
| pgscan, pgsteal, workingset_refault_anon | Group, pages or events | Scanned pages, reclaimed pages and anonymous refaults from memory.stat. Compare intervals with _s. These quantities need not be equal. VM scan/steal are split by direct and kswapd. |
| memory.current_B, memory.swap.current_B | Group, bytes | Charged memory and swap occupancy. event_* are cumulative memory.events counts. max counts limit encounters, not necessarily OOM. |
| vm_pswpin, vm_pswpout | Guest, pages | swap_in_KiB_s and swap_out_KiB_s = page delta times page bytes / (1024 × dt). They include unrelated guest traffic. |
| disk_* | Guest device sda | Whole-device sectors times 0.5 / dt gives KiB/s. busy_pct = busy ms delta / (10 × dt). await_ms divides read plus write time deltas by completed requests. No completed requests means blank. |
| cg_rbytes, cg_wbytes | Group, bytes | io.stat totals when delegated. This user service lacks the io controller. Missing group I/O cannot be inferred from guest disk traffic. |
| vm_some_us, vm_full_us, cg_some_us, cg_full_us | Guest or group, microseconds | Cumulative PSI totals. Percent = delta / (10,000 × dt). Some counts intervals with at least one stalled task, full requires all non-idle tasks in scope to be stalled. |
| worker_stat, rss_KiB | Live workers | PID@start_ticks:minflt:majflt from /proc/PID/stat and sum of VmRSS from status. Group membership checked at read time. RSS can count shared pages more than once. |
| ops, ops_s, phase, active_MiB | Application | Aggregate cumulative accesses, delta/dt, observed phases and sum of current configured address ranges. The last report from a finished worker preserves its total. The first rate is blank. |
| last_batch_us, batch_us | Application | Slowest latest batch across workers at sample time, and per-worker sampled latency of 128 operations. Worker logs a completed batch at roughly 100 ms spacing or phase end. Stalls can delay updates. |
| state, reason, action, control_us | Supervisor | Online state and reason, flag command and time spent in the policy call. The events log adds the previous state and a copy of the triggering sample. |

Run summary throughput sums each worker's final accesses divided by its own loop time. For concurrent runs this approximates aggregate rate because start times can differ. worker_major and worker_minor use getrusage after initialization. wall_s includes service launch and cleanup. supervisor_cpu_s includes safety checks. Phase rates use progress endpoints for each PID. The p95 and p99 of sampled batches require at least 20 and 100 values respectively. Missing tails remain blank. They are not individual access quantiles.

Detection delay subtracts the actual worker phase onset from the first confirmed sample. For D use the start of phase 2. alarm_to_normal_s measures the first transition back to normal after an alarm. phase3_to_normal_s is signed relative to the beginning of phase 3. A negative number denotes earlier recovery.

See [PSI](https://docs.kernel.org/accounting/psi.html), [cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html), [disk statistics](https://docs.kernel.org/admin-guide/iostats.html), [proc_stat](https://man7.org/linux/man-pages/man5/proc_stat.5.html) and [getrusage](https://man7.org/linux/man-pages/man2/getrusage.2.html).

