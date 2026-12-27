# From Service Intent to Network Actions: A Latency Management Framework for Programmable Networks

**Reproducibility materials for contract-driven latency management in programmable networks.**

This repository supports independent **reanalysis** of simulation records. It supplies the decision rules in pseudocode, experimental configurations, seed definitions, machine-readable observations and executable analysis scripts. The scripts rebuild Figure 3, resource comparisons and statistical estimates from run-level counts and measurements. Repeating the simulations from scratch requires an independent implementation of the model. The simulator source is outside this release.

The resource analysis computes utilization as the equal-run mean of the ratio of served bytes to allocated bytes over the arrival horizon. The admission analysis checks source and bottleneck byte conservation using the released per-run counters and the tolerances specified in the configuration.

The admission records were reconstructed using the original experimental settings and random seeds and checked against the archived aggregate results.

## Reproduce the results

Run the commands below from the repository root. The reference environment for the three analysis commands is Windows x64, CPython 3.8.8, NumPy 1.24.4 and Matplotlib 3.3.4. The original simulation and analysis environment also included SciPy 1.10.1 and pandas 1.2.4. Neither is needed here. The pinned packages target the reference Python version. Use a separate environment.

~~~sh
python -m venv .venv
# Activate on Windows using .venv\Scripts\activate.bat in cmd.exe
# On Linux or macOS use source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/plot_fig3.py
python scripts/resource_summary.py
python scripts/statistical_analysis.py
~~~

| Command | Default output in `results/` |
|---|---|
| `plot_fig3.py` | [Figure 3](results/Fig3.pdf), [bar estimates](results/fig3_summary.csv), [paired differences](results/fig3_paired.csv) |
| `resource_summary.py` | [Resource estimates and paired differences](results/resource_summary.csv) |
| `statistical_analysis.py` | [Endpoint estimates and contrasts](results/statistical_summary.csv), [admission checks](results/admission_summary.csv) |

The three commands run independently. Add `--out rebuilt` to each command to keep the reference outputs intact. All inputs are local. Plotting uses a noninteractive backend and prefers Arial. The reference PDF uses Arial and the Windows Conda build of Matplotlib 3.3.4 (`matplotlib-base` build `py38h49ac443_0`) with FreeType 2.14.3. The PyPI wheel for the same Matplotlib version can place labels slightly differently. Compare the numerical CSV files before comparing PDF bytes. The [SHA-256 manifest](checksums.sha256) covers the distributed files except itself. To check a new checkout with LF line endings, run `sha256sum -c checksums.sha256` where available, before regenerating outputs.

## Read the experiments

The three workloads run separately. Periodic control uses short, regular critical packets. The XR-inspired workload clusters packets with distinct phases and measures packet deadlines. Sensing adds a burst when an event occurs after registration. Each workload shares one bottleneck with elastic traffic.

| Evidence | Input under `data/` | Records | What the comparison measures |
|---|---|---:|---|
| Section III-B, profile selection | `calibration/admission.csv` | 6,288 | Screening, independent validation and fallback, including per-run byte balances. |
| Figure 2 and Figure 3 | `fig3/runs.csv`, `fig3/episodes.csv` | 4,800 runs | Panel (a) compares startup delivery in 12 s at fixed 60 ms. Panel (b) compares generation-time blocking in 4.2 s at variable delays. Both observe local confirmation immediately. |
| Section IV-B, preparation | `fig3/reactive_ack.csv` | 1,200 runs | Same allocation as reactive control, with release gated by confirmation. The episode table also covers these runs. |
| Section IV-B, command timing | `timing/runs.csv` | 5,800 runs | Notice, issue lead, delay law and registration-to-event gap. |
| Timer calibration | `calibration/timer.csv` | 1,200 draws | Independent empirical 95th and 99th percentiles. |
| Section IV-B, observation | `acknowledgment/runs.csv` | 9,000 runs | Timers, delayed and lost reports, retries and a longer delay tail. |
| Sections IV-B and V-A, reservation | `resources/runs.csv` | 1,600 runs | Preregistration, permanent reservation, reactive confirmation and two-phase control. |
| Section V-B, state confirmation | `acknowledgment/scaling.csv`, `cases.json` | 1,200 runs and 10 cases | Multiple-node reports, signaling counts and stale state. Separate from packet delivery. |
| Section IV-B, closed-loop adjustment | `feedback/runs.csv`, `feedback/events.csv` | 800 runs | Delivery monitoring with a fixed plan or a feedback-triggered increase in share. |
| Section IV-B, channel and resolution | `sensitivity/runs.csv` | 1,200 runs | Persistence of the low state and service subdivisions within each millisecond. |

Each row in a run table represents one policy realization. Matched alternatives share inputs. Episode, message and monitoring rows do not increase the number of independent runs. All seeds of the included conditions are retained. The registration, episode and attempt tables allow finer checks of timing and denominators. Per-run resource integrals were recorded or recovered by replaying the same inputs. Transmission service and allocated capacity stop at the arrival horizon, while deadline outcomes include draining.

## Check the interpretation

* **Figure 3.** Within a panel and workload, pair by seed. Do not pair panels. At fixed delay the three mean startup violation rates are 0.365%, 0.00625% and 0.242%. With variable delays the ACK-gated startup rates reach 11.46%, 8.10% and 14.71%. Panel (b) plots blocking, a different outcome. The 1% target is a mean delivery criterion.
* **Timing.** On separate matched 12 s traces, changing the lead from 60 to 90 ms reduces mean startup violations from 10.92% to 0.48% for periodic control and from 9.04% to 0.0125% for XR. A rule that avoids release before effectiveness can still miss deadlines.
* **Resource cost.** Matched sensing reservations give identical startup outcomes with mean shares of 92% and 95%. A share is a time average. Allocated bytes weight every slot by its realized capacity. Actual service can include work on packets that later expire.
* **Feedback.** At reduced capacity the full-run mean critical failure rate falls from 6.602% to 2.396% as mean share rises from 47.08% to 56.42%. The estimated reduction is 4.206 percentage points (paired 95% interval 4.109–4.307). The full-run contrast includes decisions before the capacity change.

## Methods and file guide

- [Five algorithms and worked examples](docs/PSEUDOCODE.md) specify admission, preparation, release, feedback and the slotted simulator.
- [Random inputs and inference](docs/SEEDS.md) gives the seed partitions, deterministic stream keys, matching rules and bootstrap designs.
- [Data dictionary](docs/DATA_DICTIONARY.md) defines every input and output schema, units, missing values and join keys.
- [Configurations](configs/) separate the common network model from the intervention settings. [Analysis scripts](scripts/) use a shared table reader and validate the pairing structure.
