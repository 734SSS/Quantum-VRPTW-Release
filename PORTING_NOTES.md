# Release porting notes

Only the new release was adapted. Both old project trees remain unchanged; their before/after SHA check is recorded separately.

- The final working solver modules were retained under `quantum_vrptw.rolling_horizon`. Imports are relative package imports; file-layout adapters derive paths from this release.
- Traditional assignment, ordering, the original dynamic constructor and OR-Tools reference kernels come from their research source modules. Historical batch collectors, report builders and archive paths were omitted. CLI/output adapters are new; optimization expressions are preserved.
- `assignment/sample.py` extracts the existing phase-3A.1 assignment/slack encoder without the obsolete legacy-directory importer.
- `qaoa/ising.py`, `circuits.py` and `training.py` preserve the verified algebra, standard circuit and optimization/sampling logic. The model loader reads the compact recorded route state instead of a full archived window log; removed source-log checks are replaced by the release source manifest and exhaustive QUBO/Ising/optimum checks. No QPY/shot archive is necessary.
- `validation/independent.py` retains its standard-library-only arithmetic and has no optimizer imports. It still uses original CSVs and tests published schedules/hashes.
- The dashboard was reconnected to `data/`, `results/` and `src/`; old numbered presentation/index folders, source-package links, external fonts and AI services are not needed. Existing plotting functions and small-energy arithmetic were retained. Recorded analysis, live commands and the teaching slider remain explicit.
- Bounded command entry points record parameters, seeds, outcomes and fresh output directories. They do not automatically replay large historical experiments. The original internal budgets are not strict preemption inside every native operation.
- All copied original/clean CSV and final route values are unchanged. Clean-data regeneration must match the frozen SHA values. Source mapping records both original and adapted hashes; transformed-source hashes are not falsely claimed byte-identical.
- Window-pool wrappers that temporarily replace a process-local generator remain serial, as in the existing algorithm. Do not run those wrappers concurrently in threads.

No Git history or remote was copied or created in this release. The repository audit uses a temporary Git index outside the release merely to enumerate upload candidates. No push or remote deletion is performed.
