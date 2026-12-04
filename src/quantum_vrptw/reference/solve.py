"""Run several OR-Tools initial heuristics with local search, validate, export."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import platform
import time
import ortools
from ..core.data_loader import load_data, SCALE
from .model import build_model, search_parameters
from .diagnostics import diagnose
from ..core.reporting import make_solution, export_routes, write_json
from ..core.route_validator import validate


def run(args):
    started = time.perf_counter()
    # New run directory prevents stale routes being mistaken for a failed run.
    out = args.results_dir / datetime.now(timezone.utc).strftime('run_%Y%m%dT%H%M%S_%fZ')
    out.mkdir(parents=True)
    data = load_data(args.data_dir)
    write_json(out/'data_audit.json',data.audit)
    diagnostics = diagnose(data)
    write_json(out/'diagnostics.json',diagnostics)
    attempts, best = [], None
    for first in args.strategies:
        manager,routing = build_model(data)
        params = search_parameters(first,args.local_search,args.seconds,args.seed)
        (out/f'parameters_{first}.textproto').write_text(str(params),encoding='utf-8')
        t0 = time.perf_counter()
        assignment = routing.SolveWithParameters(params)
        elapsed = time.perf_counter()-t0
        record = {'first_solution':first,'local_search':args.local_search,'limit_seconds':args.seconds,
            'solve_seconds':elapsed,'routing_status':routing.status(),'found':assignment is not None,
            'limit_overrun_seconds':max(0,elapsed-args.seconds),
            'limit_note':'OR-Tools internal time limit; not an external process deadline. Some initialization/search operations can overrun.'}
        if assignment:
            sequences = []
            for vehicle in range(routing.vehicles()):
                index = routing.Start(vehicle)
                if routing.IsEnd(assignment.Value(routing.NextVar(index))):
                    continue
                ids = [0]
                while not routing.IsEnd(index):
                    index = assignment.Value(routing.NextVar(index))
                    ids.append(manager.IndexToNode(index))
                sequences.append((vehicle,ids))
            candidate = make_solution(data,sequences)
            checked = validate(data,candidate)
            if not checked['valid']:
                write_json(out/'invalid_candidate.json',candidate)
                write_json(out/'validation_failure.json',checked)
                raise RuntimeError(f'Independent validation failed; see {out}')
            if candidate['total_distance_units'] != assignment.ObjectiveValue():
                raise RuntimeError('Solver objective differs from directed matrix sum')
            record.update(distance_metres=candidate['total_distance_metres'],used_vehicles=candidate['used_vehicles'],validation_passed=True)
            if best is None or candidate['total_distance_units'] < best['total_distance_units']:
                best = candidate
        attempts.append(record)
        print(record,flush=True)
        write_json(out/'experiments.json',attempts)
    summary = {'created_utc':datetime.now(timezone.utc).isoformat(),'ortools_version':ortools.__version__,
        'python_version':platform.python_version(),'platform':platform.platform(),
        'status':'feasible_not_proven_optimal' if best else 'no_solution_found_within_budget',
        'total_solve_seconds':sum(a['solve_seconds'] for a in attempts),
        'elapsed_seconds':time.perf_counter()-started,'search_budget_seconds':args.seconds*len(args.strategies),
        'time_limit_note':'Requested internal solver limits and measured times are both recorded. Internal time limits are not strict external wall-clock deadlines.',
        'requested_seed':args.seed,'randomness':'Classic CP Routing GLS has no exposed random seed; SAT seed is recorded but CP-SAT is disabled. No randomized construction. Wall-time stopping may affect repeatability.',
        'constraints':{'max_vehicles':7,'capacity_lbs':37000,'shift':'08:00-16:00','mandatory_customers':47,
            'backhaul':'hard forbidden Pickup->Delivery arcs','window_semantics':'inclusive service-start window',
            'waiting':'allowed; exported earliest feasible service schedule starts at 08:00'},
        'attempts':attempts,'diagnostics':diagnostics}
    if best:
        export_routes(out,best)
        validation = validate(data,best)
        write_json(out/'validation.json',validation)
        summary.update(total_distance_metres=best['total_distance_metres'],total_distance_km=best['total_distance_metres']/1000,
            used_vehicles=best['used_vehicles'],validation=validation)
    else:
        summary['constraint_checks'] = 'No candidate routes: route checks not applicable; see diagnostics.json'
    write_json(out/'summary.json',summary)
    lines = ['OR-Tools classical reference',f'Status: {summary["status"]}',
        f'Solve time: {summary["total_solve_seconds"]:.3f} s',
        f'Requested internal search budget: {summary["search_budget_seconds"]:.3f} s; may overrun during solver operations.',
        'Times: seconds from 08:00; distances: metres; loads: lbs.',
        'Time windows constrain service START; service and return must fit within 16:00.',
        'Distance objective only; optimality is not certified.']
    if best:
        lines += [f'Distance: {best["total_distance_metres"]:.2f} m; used vehicles: {best["used_vehicles"]}',
                  'Independent validator: all checks passed.']
        for r in best['routes']:
            lines.append(f'Vehicle {r["vehicle_id"]}: {r["node_sequence"]}; {r["distance_metres"]:.2f} m; peak {r["peak_load_lbs"]} lbs; return {r["return_time"]}')
    else:
        lines += ['No solution found: not an infeasibility proof.',str(diagnostics)]
    (out/'summary.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    (args.results_dir/'latest_run.txt').write_text(out.name+'\n',encoding='utf-8')
    print(f'RESULTS: {out}',flush=True)
    return 0 if best else 2


