"""Integrated pool-to-route next-visit decisions with asynchronous horizons."""
import time
from ..compat_common import save,finish,export_routes
from .state import Vehicle,candidates,apply_batch,snapshot
from .decision import select
from .repair import repair


def plan(data,clean_ids,K,method,variant,seed,config,out,raw_distance_path):
    started=time.perf_counter();states=[Vehicle() for _ in range(K)];pool=set(range(1,len(data.nodes)));tau=0
    max_cycles=2*len(pool)+80;cycles=[];failure=None
    qubo_calls=solver_calls=0;solver_seconds=shadow_seconds=0;peak=terms_peak=0
    for cycle in range(max_cycles):
        if not pool:break
        if time.perf_counter()-started>=config['trial_seconds']:failure='dynamic_trial_time_limit';break
        edges,excluded,cover=candidates(states,pool,data,tau,config,variant)
        active=[e for e in edges if e['in_active_horizon']]
        record={'cycle':cycle,'tau_ticks':tau,'horizon_end_ticks':tau+config['horizon_seconds']*100,
            'node_index_semantics':'compact IDs; see scenario_input_view.json for clean/original ID mapping',
            'remaining_before':sorted(pool),'candidate_edges_all':edges,'excluded_edges':excluded,
            'unreachable_before':[i for i,ks in cover.items() if not ks],'vehicles_before':snapshot(states)}
        if not active:
            if not edges:
                failure=('all_edges_rejected_by_forward_checks' if any(cover.values()) else 'no_individually_feasible_append_edge_for_current_prefixes')
                record['event']='stalled';record['failure_cause']=failure;cycles.append(record);save(out/f'cycle_{cycle:03d}.json',record);break
            tau=min(e['service_start'] for e in edges);record.update(event='advance_visibility_to_next_service_event',next_tau_ticks=tau)
            cycles.append(record);save(out/f'cycle_{cycle:03d}.json',record);continue
        chosen,decision=select(active,K,method,config,seed+cycle*1009)
        qubo_calls+=decision['qubo_calls'];solver_calls+=decision['solver_calls'];solver_seconds+=decision['solver_seconds'];shadow_seconds+=decision['shadow_audit_seconds']
        peak=max(peak,decision['bqm_variables_actual']);terms_peak=max(terms_peak,decision['bqm_quadratic_actual'])
        record.update(event='decision',decision=decision,raw_selected=[{'i':e['i'],'k':e['k']} for e in chosen])
        if not chosen:
            failure='SA_no_nonempty_collision_free_sample';record['committed']=[];cycles.append(record);save(out/f'cycle_{cycle:03d}.json',record);break
        states,pool,committed,dropped=apply_batch(states,pool,chosen,data,variant)
        record.update(committed=committed,safety_filter_dropped=dropped,remaining_after=sorted(pool),vehicles_after=snapshot(states))
        cycles.append(record);save(out/f'cycle_{cycle:03d}.json',record)
        if not committed:failure='lookahead_batch_filter_blocked_all_choices';break
    if pool and failure is None:failure='cycle_limit'
    before_routes=[list(s.route) for s in states]
    solution,checked=finish(data,before_routes,clean_ids,raw_distance_path)
    initial_folder=out/'before_repair';initial_folder.mkdir();export_routes(initial_folder,solution);save(initial_folder/'validation.json',checked)
    before=checked;before_distance=solution['total_distance_metres'];repair_record=None
    final_routes=before_routes
    if pool and variant=='lookahead':
        final_routes,repair_record=repair(before_routes,data,config,seed)
        save(out/'classical_repair.json',repair_record)
        solution,checked=finish(data,final_routes,clean_ids,raw_distance_path)
    export_routes(out,solution);save(out/'validation.json',checked)
    summary={'method':method,'variant':variant,'seed':seed,'customers':len(data.nodes)-1,'vehicles_allowed':K,
        'valid_before_repair':before['valid'],'valid_final':checked['valid'],'unserved_before_repair':sorted(pool),
        'unserved_final':sorted(set(range(1,len(data.nodes)))-{i for r in final_routes for i in r}),
        'valid_distance_metres':solution['total_distance_metres'] if checked['valid'] else None,
        'partial_distance_metres_if_invalid':None if checked['valid'] else solution['total_distance_metres'],
        'used_vehicles':solution['used_vehicles'],'wall_seconds':time.perf_counter()-started,
        'dynamic_failure_cause':failure,'qubo_calls':qubo_calls,'decision_solver_calls':solver_calls,
        'decision_solver_seconds':solver_seconds,'shadow_matching_seconds':shadow_seconds,
        'max_simultaneous_qubo_bits_actual':peak,'max_quadratic_terms':terms_peak,
        'max_candidate_graph_edges':max((len(r.get('decision',{}).get('linear',{})) for r in cycles),default=0),
        'cycle_count':len(cycles),'repair_invocations':0 if repair_record is None else 1,
        'repair_internal_attempts':0 if repair_record is None else repair_record['internal_attempts'],
        'repair_seconds':0 if repair_record is None else repair_record['seconds'],
        'repair_succeeded':False if repair_record is None else repair_record['succeeded'],
        'before_repair_distance_metres_if_valid':before_distance if before['valid'] else None,
        'validation':checked,'full_route_time_feasible':checked['valid'],
        'success_attribution':'unrepaired_dynamic_plan' if before['valid'] else ('classical_repair_of_dynamic_attempt' if checked['valid'] else 'failed_incomplete_plan')}
    save(out/'summary.json',summary)
    return summary
