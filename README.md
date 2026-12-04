# Quantum-VRPTW

A runnable research prototype for a deterministic **vehicle routing problem with time windows and backhauls**, comparing classical routing, traditional QUBO formulations, rolling-horizon move selection and simulated QAOA.

**Final recorded plan: 682.21918 km, 5 active vehicles, 47 customers, 0 independently detected violations.** The winning plan was produced by **classical global destroy-and-repair**. It incurred **0 rolling-horizon QUBO calls and 0 km of additional rolling-horizon improvement** in the winning run. The best recorded OR-Tools reference is **668.47715 km / 5 vehicles**.

QAOA was run on a **CPU simulator**, not on quantum hardware. It did not outperform the classical selectors. Neither global optimality nor quantum advantage/speedup is claimed.

## Problem

- One depot, 33 delivery customers and 14 pickup customers.
- At most seven available vehicles, each with a 37,000 lbs capacity.
- Vehicles depart from and return to the depot within 08:00–16:00.
- Every customer is visited exactly once.
- Individual inclusive **service-start** windows, service durations and waiting.
- Deliveries must precede pickups on each route; no delivery after a pickup.
- Minimize total distance using the original directed distance matrix. Travel times use a separate directed matrix.

Delivery loads are present at depot departure and decrease at deliveries; pickup loads increase after visits. Battery, charging, energy consumption and travel-time uncertainty are outside this project's model. It is not the full electric/robust problem in the data-source publication.

## Repository layout

```text
src/quantum_vrptw/
  core/                    lossless input loader, route reporting and validation
  assignment/              traditional assignment QUBO, exact slack and local control
  ordering/                position QUBO, optional full-time encoding and fixed routing
  rolling_horizon/         move generation, greedy/exact/SA selection and global repair
    construction/          dynamic next-visit constructor and classical repair
  qaoa/                    exact Ising conversion, circuits and budgeted simulation
  reference/               OR-Tools classical VRPTW reference
  validation/              independent original-CSV validators
  cli.py                   bounded release command adapters
  preprocessing.py         lossless CS removal

data/                      original/clean CSVs, config and 12 real QUBO examples
results/final/             recorded final plan, loads and schedule
results/summary/           compact historical comparison tables, including 626 records
results/checks/            release test and preparation reports
dashboard/                 portable Streamlit UI
scripts/                   execution, data preparation and dashboard launchers
tests/                     data, mathematics, portability and UI checks
```

This is a software release, not a copy of the full research archive. No old Git history, virtual environment, site-packages, paper PDF, ZIP, full shot/QPY corpus, duplicated presentation folder or large experiment tree is included. No Git remote is configured by this preparation.

## Install

Tested on Windows with **Python 3.13.15**. Use a new environment:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m pip check
```

`requirements.txt` pins the direct packages tested in a fresh environment. `requirements-lock.txt` freezes the full resolved environment. Main versions include OR-Tools 9.15.6755, Qiskit 2.6.2, Aer 0.18.4, Qiskit Algorithms 0.4.0 and Streamlit 1.68.0. No dependency binaries are bundled. Other operating systems may require a separately resolved wheel set; only Windows was tested for this release.

On Windows, `KURULUM.bat` performs the isolated installation. Then double-click **`BASLAT.bat`**. It uses the local environment and starts the dashboard on a free loopback port between 8501 and 8510. Installation/download requires internet; the included-data commands and dashboard work offline afterwards.

The commands below use the environment's Python explicitly. After activation, `python` is equivalent.

## Run small examples

### Recorded results — no optimization

```powershell
.\.venv\Scripts\python.exe -B scripts/run.py results
```

### Independent final validation — standard library only

```powershell
python -B scripts/run.py verify
```

This command never imports a route generator or optimizer. It recalculates coverage, original/clean alignment, initial delivery load, every load transition, service, travel, waiting, windows, backhaul, depot return and directed distance from the original CSVs. It also checks the retained input hashes.

Expected audit fields:

```json
{
  "valid": true,
  "original_alignment_verified": true,
  "visited_customers": 47,
  "active_vehicles": 5,
  "total_distance_km": "682.21918",
  "violation_count": 0
}
```

### A real small QUBO — exact and SA on the same coefficients

```powershell
.\.venv\Scripts\python.exe -B scripts/run.py qubo-demo --seed 42
```

The default four-bit recorded model has exact local energy **-3468.18** and Qiskit optimum label **0001**. The command enumerates its states, compares SA and validates the exact selection in its own recorded full-route context. That context is not the final 682 km plan. QUBO energy is a local penalized objective, not whole-fleet kilometres or electricity consumption.

### Small dynamic rolling-horizon construction — 12 customers / 3 vehicles

```powershell
.\.venv\Scripts\python.exe -B scripts/run.py rolling-demo --engine exact_matching --seconds 8 --seed 42
.\.venv\Scripts\python.exe -B scripts/run.py rolling-demo --engine qubo_sa --seconds 8 --seed 42
```

These commands call the existing constructor with the same selected customer subset and original constraints. The exact-matching engine need not instantiate a BQM; the SA engine does. Any classical repair is attributed separately. A small subset is not a new independent dataset or a full-fleet benchmark.

### QAOA simulation — real four-bit QUBO

```powershell
.\.venv\Scripts\python.exe -B scripts/run.py qaoa-demo --p 1 --optimizer COBYLA --maxeval 12 --seconds 12 --seed 42
.\.venv\Scripts\python.exe -B scripts/run.py qaoa-demo --p 2 --optimizer SPSA --maxeval 12 --seconds 12 --seed 43
```

Standard H initialization, diagonal Ising cost and X-mixer are preserved. The optional `--training-shots 1024` enables finite-shot training. Final diagnostic sampling uses 4096 shots. Depth, gate counts, angles, expectation, optimum/valid sampling probabilities, evaluation counts and time/budget outcomes are recorded. The release demo caps model size at eight qubits and wall/evaluation requests at 60 seconds / 80 evaluations; it never silently truncates a larger model.

### Traditional models

```powershell
.\.venv\Scripts\python.exe -B scripts/run.py assignment-demo --seed 42
.\.venv\Scripts\python.exe -B scripts/run.py ordering-demo
```

The assignment demo has 12 customers and three vehicles; it does not establish route-time feasibility. The ordering demo exhaustively evaluates a real three-customer, nine-bit position QUBO. Time windows are checked **outside** that model. Its minimum-distance permutation is time-infeasible; another permutation passes the temporal check. Failed permutations remain visible. Full time/wait/slack encoding is retained in `ordering/qubo.py` and tested separately.

### Optional bounded larger commands

```powershell
.\.venv\Scripts\python.exe -B scripts/run.py rolling-improve --engine exact --horizon 3000 --cap 28 --seconds 10
.\.venv\Scripts\python.exe -B scripts/run.py rolling-improve --engine greedy --horizon 3000 --cap 28 --seconds 10
.\.venv\Scripts\python.exe -B scripts/run.py rolling-improve --engine SA --horizon 3000 --cap 28 --seconds 10
.\.venv\Scripts\python.exe -B scripts/run.py global-repair --donor 4 --seconds 10 --seed 42
.\.venv\Scripts\python.exe -B scripts/run.py ortools --strategy PARALLEL_CHEAPEST_INSERTION --seconds 10
```

These reuse existing algorithms and preserve their attribution. They are not run automatically by the dashboard or installation. Short budgets are smoke studies and are not promised to reproduce historical best results. Original internal time limits can overrun within an operation; measured times and outcomes are retained. The global search starts from the included 683.52060 km rolling-horizon plan, never from an OR-Tools solution.

All new runs go to unique `runs/` folders, excluded from Git. `--output <new-folder>` is available for scripts. Existing output folders are not overwritten. No command needs the old research directories or an absolute personal path.

## Streamlit dashboard

```powershell
.\.venv\Scripts\python.exe -B scripts/launch_dashboard.py
```

For a server without opening a browser:

```powershell
.\.venv\Scripts\python.exe -B scripts/launch_dashboard.py --no-browser --port 8502
```

Nine views cover the project, teaching window, exact small-QUBO energy, recorded QAOA results, real final routes, independent validation, comparisons and source-backed questions. Presentation mode simplifies navigation. The 1500/3000-second window slider is explicitly educational; it does not run an optimizer. The two live buttons execute the small QUBO command and independent final audit. Success appears only after command/result checks pass. No coordinates are invented.

## Mathematical approach

Traditional assignment uses binary x[i,k], one-hot penalties, separate delivery/pickup capacity equations with bounded integer slack, pair incompatibilities and an approximate geographic objective. At full size it uses **329 assignment + 224 slack = 553 bits**. The 16 slack weights cover every integer from 0 to 37,000 lbs exactly; penalties must still be satisfied. Pair compatibility does not imply whole-route time feasibility.

Traditional ordering uses y[i,p], customer/position one-hot terms, directed depot/adjacency costs and delivery-before-pickup penalties. Exact time encoding additionally models service starts, travel, service duration and waiting with auxiliary products and bounded slack. The largest historical individual full-time model had **1471 bits**; the 6503-bit inventory is a sequential sum across models, not simultaneous qubits. Large squared penalties can cause single-bit energy barriers and floating-point cancellation; direct component checks remain necessary.

Rolling-horizon improvement first generates physically checked relocate, swap, 2-opt and segment/tail moves. A bit selects a complete route patch. Its QUBO minimizes actual local distance changes plus conflict penalties. Moves sharing a route are conservatively incompatible; disjoint route patches have additive distance deltas. Selections are applied jointly and the full affected routes are recalculated. Only valid, shorter final plans are accepted.

Greedy, exact set packing and SA share the same fixed move-pool objective; subsequent route states can diverge. QAOA uses the same local Ising model. The global destroy-and-repair component is classical and explores wider customer reassignment, including temporary worse/incomplete states. Its contribution is separate from small-QUBO selection.

## Recorded comparisons

| Scope / method | Distance (km) | Active vehicles | Attribution |
|---|---:|---:|---|
| Best OR-Tools reference, stage 4.9 | 668.47715 | 5 | Classical routing search; optimality unproven |
| Final integrated plan, stage 5.1 | 682.21918 | 5 | Classical global destroy-and-repair; winning RH calls = 0 |
| RH exact, H=3000 / cap=28, stage 4.7 | 684.40775 | 6 | Exact classical selection on small move QUBOs |
| RH greedy, same stage-4.7 condition | 703.73100 | 6 | Classical greedy on the same generator |
| QAOA + classical validity filter, stage 4.8 | 684.40775 | 6 | CPU simulation; tied exact, did not beat it |
| Expanded-pool exact / SA, stage 4.4 | 700.04619 | 6 | Earlier generator/resource condition; not the stage-4.7 budget |

Only the matched stage-4.7 pair above shares its stated condition. Different stages and search budgets are not an equal-compute ranking. Static QAOA's **626 records = 248 training + 342 fixed-angle evaluations + 36 classical controls**, not 626 independent QAOA trainings. Full compact tables retain invalid, incomplete and different-scope records without promoting them as valid route solutions. Assignment geographic energy is never compared to route km.

## Data source, preprocessing and licensing

The included real case is identified with:

Peng, Dongbo; Boriboonsomsin, Kanok; Barth, Matthew (2025). *Routing short-haul trucks under the uncertainties of travel time and service time*. Dryad. [doi:10.5061/dryad.6hdr7srbv](https://doi.org/10.5061/dryad.6hdr7srbv).

Dryad declares **CC0-1.0**. The three original CSVs are byte-identical to the author's [pinned matching mirror](https://github.com/pengdongbo/New-benchmark-EVRPBTW-dataset/tree/0e162c8acdd74876ba16ed83539e800e574de034/realcase_dataset); the old source README matches Dryad's published digest. Direct automated Dryad ZIP download was blocked (403/401), so no downloaded ZIP identity is claimed. The declared license, identity evidence and this limitation are recorded in [data/provenance.json](data/provenance.json) and [data/LICENSE.md](data/LICENSE.md). A different related MIT-licensed nominal dataset has different customer windows and is not substituted.

Original data has 60 nodes, including 12 CS nodes. Cleaning removes those rows and both matrix axes, keeping 48 sequential nodes and the original/new ID map. All remaining values and asymmetry are preserved. This release uses metres, seconds after 08:00 and lbs; Due constrains service start. Regeneration is tested to reproduce all four bundled clean-file hashes exactly:

```powershell
python -B scripts/prepare_data.py --raw data/original --output runs/processed_rebuild
python -B scripts/download_data.py --output runs/source_download
```

The downloader pins revision and SHA values, skips verified existing files and refuses mismatched overwrites. It retrieves only the three CSVs. No ZIP or paper is downloaded into the release.

**Project software is licensed under the MIT License.** See [LICENSE](LICENSE) and [LICENSE_STATUS.md](LICENSE_STATUS.md). The dataset remains separately licensed under CC0-1.0; third-party dependencies retain their own licenses.

## Tests and release audit

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -B scripts/check_release.py
```

The pre-upload audit intentionally rejects a `.git` directory. After making your own fresh clone, use `scripts/check_release.py --allow-git-after-clone`; ignored environments, caches and new runs are not upload candidates.

Checks include original/clean identity, lossless preprocessing, adversarial validator cases, exact slack range, all **88,008** real QUBO–Ising states, optimum route contexts, position/full-time mathematics, same-pool selectors, QAOA distribution, imports, nine UI pages and actual live buttons. Large historical optimization suites are not rerun. The release report records passed/failed/skipped checks and independent-source protection.

[Preparation report (Turkish)](RELEASE_READINESS_TR.md) · [Porting notes](PORTING_NOTES.md) · [Source provenance](SOURCE_MAP.csv) · [Files intended for upload](UPLOAD_FILE_LIST.txt)

## Research limits

This rolling-horizon prototype plans/improves routes offline with all customers known; it does not implement a live request-arrival service. One 47-customer case and its subsets do not establish cross-dataset generalization. Narrow move pools, route-conflict conservatism and a local objective can miss global improvements. Single-bit SA struggles with large traditional penalties; a low energy alone is not a feasibility guarantee. Ideal/finite-shot/noisy QAOA have different cost and success semantics. CPU simulation and classical filtering are not quantum hardware or a quantum speedup. Recorded OR-Tools and short release smoke budgets differ; no global optimum is certified. Full historical logs remain in the separate local research archive, not in this repository.
