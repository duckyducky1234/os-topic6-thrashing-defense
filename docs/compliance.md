# Rubric and evidence index

The source of record is OS_Topics.pdf, pp. 4 and 10. No mark is self-assigned. All paths below are relative to the repository. The reference campaign ID is 20261222T113625Z-benchmark-8b0b8. Use that ID below results/raw, results/processed and results/charts.

| Criterion | Weight | Implementation and evidence | Report |
|---|---|---|---|
| System design and OS reasoning | 20% | docs/architecture.md, architecture.png, flow.png, group budget, CPU and fault definitions in docs/metrics.md | 5–13, 20 |
| Implementation correctness | 20% | C controller and worker, tests/suite.py, logs/campaign02.log, logs/reproduction.log with SUITE PASS | 8–13, 18 |
| Fault and adversarial evaluation | 15% | C-1 to C-3, B-1 to B-3, D and E4, failed pilot and regression, child death, stopped worker and interrupted parent | 12, 15–18 |
| Observability and evidence | 15% | samples.csv, worker CSV, events.jsonl, service.log, meta.json, calibration tool logs and ten figures in two formats | 11, 15–17, 24 |
| Performance and overhead | 10% | runs.csv, means.csv, phases.csv, confusion.json, supplemental results/raw/20261222T114538Z-overhead and logs/overhead.log | 16–19 |
| Safety and isolation | 10% | Group verification, go handshake, deadlines, preflight reserves, 46 successful cleanup records and Step 8 log | 8, 18 |
| Reproducibility and oral defense | 10% | README.md, scripts/setup.sh, Makefile, logs/reproduction.log, docs/oral_defense.md with 36 bilingual questions | 14, 15, 22, 24 |

## Technical requirements on page 10

- [x] Tune locality, stride, working set, count and phase changes. See config/experiments.json and per-worker records.
- [x] Collect faults, CPU, memory, swap and I/O, and latency. Device traffic is guest-wide. Group I/O is unavailable without additional delegation.
- [x] Detect online using measured rates. See scripts/detector.py, thresholds.json, C-1/events.jsonl and the archived pilot.
- [x] Mitigate in user space. See scripts/mitigation.py and D_defense-1 worker and event records. Recovery is temporary in persistent overload.
- [x] Demonstrate a positive and a high-memory negative. The 33 eligible trials produced TP 9, TN 24, FP 0, FN 0 for this scenario labeling.
- [ ] Optional stretch exercise on placement or NUMA was outside this campaign.

## Minimum package and live acceptance

- [x] Current source, setup, build, tests and run instructions.
- [x] Bounded failure and negative tests, including attempts to disprove a memory-only alarm.
- [x] Raw traces and scripts, quantitative comparison and stated limitations.
- [x] Technical report in Markdown, DOCX and PDF. Historical evidence is separate and unmodified.
- [x] Fresh-directory clean, build and test on the existing guest. See REBUILD_PASS in logs/reproduction.log.
- [ ] Demonstrate on a genuinely clean VM. The recorded snapshot was available. No snapshot was restored and no new VM was created. A separate directory on the original machine does not fulfill this requirement.
- [ ] Each team member performs the oral defense. The Q&A and live demo guide are preparation materials.

