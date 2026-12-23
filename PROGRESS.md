# Topic 6 | Acceptance ledger
Authoritative specification: OS_Topics.pdf (24 pages), pages 4 and 10.

## Audit and implementation plan
- [x] Confirm existing os-topic6-vm, Ubuntu 24.04.5, 2 logical CPUs, 1959 MiB RAM, 4095 MiB swap, 4096 B pages, swappiness 60, 25 GiB disk. Cloud console reported os-topic6-clean available. No restore performed.
- [x] Inspect Git (no commits), archive sources, binaries and historical evidence under backups/pre-audit-aeoxsxS3. Historical results 01, 02, 04, 05 and 06 exist. No file 03 or multiprocess shell script was found. The earlier rates are excluded.
- [x] Rebuild both current targets using -Wall -Wextra -Wpedantic -O2. Binaries match. Repeat original Step 8 with these targets. All 6 passed with empty groups. See logs/audit-step8-aeoxsxS3.log.
- [x] Harden stride checks, parent death, reaping and deadlines. Add per-worker live progress and measure CPU, memory, faults, PSI, disk and swap independently.
- [x] Validate isolation and measurements, then calibrate on a small random set. Ramp only inside a verified group. Include high residency with a small active set.
- [x] Confirm sustained pressure online. Reduce the active range cooperatively and restore it with hysteresis. Compare identical inputs.
- [x] Repeat scenarios, summarize tails and overhead, test failure paths, rebuild separately and document limitations.
- [ ] Demonstrate a freshly provisioned VM and individual oral defense. These are separate course requirements.


## VM validation
- Phase 3 passed make probe with zero compiler warnings. RAM matched free at 2007024 KiB. Seven intervals captured. See logs/probe02.log and results/raw/*probe*.
- All functional and safety tests passed including the stopped-child watchdog.

- Pilot 20261222T113432Z-benchmark-c9ce7 stopped deliberately. The PSI-only pressure gate missed sustained anonymous refaults. All units checked for cleanup. Detector now also accepts >=100 anonymous refaults/s alongside major faults and loss of progress. Keep pilot separate.

## Final phase records

| Phase | Files and work | Validation and limitations |
|---|---|---|
| 1–2 | src/controller.c, src/workload.c, original scripts/step8.py | Added early stride validation, death handling, child collection on interruption or error and timed batch progress. Strict C11 build and repeated Step 8 checks passed. |
| 3 | scripts/metrics.py, scripts/monitor.py | Guest and group counters, worker traces and validation against free, mpstat, iostat and vmstat. No delegated io.stat. Missing counters remain blank. |
| 4 | config/experiments.json and scripts/run_experiments.py | Successful calibration, three ramp steps, then 14 conditions × 3 repeats on the designated guest. No changes to the historical result files. |
| 5 | scripts/detector.py, config/default.json | Added anonymous refaults after a missed pilot case. Nine positives, 24 negatives and no errors on a separate set of repeated scenarios. Mean delay 2.53 s. |
| 6 | scripts/mitigation.py and C range control | Six intervention trials recorded reduction and restoration. D mean time to normal fell from 6.03 to 3.02 s. Two C relapses after release. |
| 7 | scripts/analyze_results.py, plot_results.py, diagrams.py, paired_overhead.py | Ten charts in both formats and two diagrams. Fixed missing working-set columns during analysis. Four supplemental pairs showed substantial throughput noise. |
| 8 | tests/suite.py, tests/verify_evidence.py, Makefile, scripts/setup.sh | Rebuild in a fresh directory on the existing VM passed. Demo ran through A, B, C and D defense. See logs/reproduction.log and logs/demo-verified.log. |
| Submission | README.md, docs/ and logs/source.sha256 | 24 sections, 36 bilingual questions and a rubric checklist. A fresh OS demonstration and individual oral defense remain open. |

The trial ID 20261222T113625Z-benchmark-8b0b8 is the sole source of primary findings. The interrupted pilot was excluded. The 20261222T114538Z-overhead trials are supplementary. The 20261222T114746Z-demo-40f8b session demonstrates the installed environment. Chart generation was checked with Matplotlib 3.10.8 on Ubuntu. The technical report records both negative and positive results.
