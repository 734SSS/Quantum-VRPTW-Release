"""Bounded release commands around the preserved research algorithms.

This file adapts paths, argument parsing and output layout. It does not change
any optimization formulation or claim that a smoke run reproduces old records.
"""
import argparse,csv,itertools,json,sys,time
from datetime import datetime,timezone
from pathlib import Path
from .paths import ROOT,DATA,RESULTS
from .io import read,save

def output(args):
    path=args.output or ROOT/'runs'/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')+'_'+args.command)
    path=Path(path);path.mkdir(parents=True,exist_ok=False);return path

def verify(out):
    from .validation.independent import main
    code=main(['--data',str(DATA/'processed'),'--routes',str(RESULTS/'final/routes.csv'),'--schedule',str(RESULTS/'final/customer_schedule_load_validation.csv'),'--parameters',str(DATA/'config/algorithm_parameters.json'),'--original-root',str(DATA/'original'),'--require-original','--output',str(out)])
    return code,read(out/'audit_summary.json')

def qubo_demo(args,out):
    import numpy as np,dimod
    from dwave.samplers import SimulatedAnnealingSampler
    from .qaoa.model import Model
    model=Model(DATA/'qubo_samples'/args.sample);t=time.perf_counter()
    bqm=dimod.BinaryQuadraticModel(dict(zip(model.q.order,map(float,model.q.linear))),{(model.q.order[i],model.q.order[j]):float(c) for (i,j),c in model.q.quadratic.items()},float(model.q.offset),dimod.BINARY)
    sampler=SimulatedAnnealingSampler().sample(bqm,num_reads=32,num_sweeps=1000,seed=args.seed)
    best=sampler.first;bits=[int(best.sample[v]) for v in model.q.order];index=sum(x<<i for i,x in enumerate(bits));exact=int(np.flatnonzero(model.optimal)[0]);raw=model.raw_validate_index(exact)
    result=dict(sample=model.name,n=model.n,quadratic_terms=len(model.q.quadratic),states=len(model.E),exact_energy=model.optimum,all_optimal_indices=list(map(int,np.flatnonzero(model.optimal))),SA_energy=float(model.q.energy(bits)),SA_selected_index=index,SA_valid=bool(model.feasible[index]),SA_gap=float(model.q.energy(bits))-model.optimum,seed=args.seed,SA_reads=32,SA_sweeps=1000,seconds=time.perf_counter()-t,exact_context_validation=raw,scope='Real frozen local move QUBO; energy is not whole-fleet route km; this is not the final five-vehicle context')
    save(out/'summary.json',result)
    with (out/'states.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.writer(f);writer.writerow(['basis_index','qiskit_label','energy','conflict_free','exact_optimal'])
        for i,e in enumerate(model.energy):writer.writerow([i,format(i,f'0{model.n}b'),e,bool(model.feasible[i]),bool(model.optimal[i])])
    return result

def qaoa_demo(args,out):
    from .qaoa.model import Model
    from .qaoa.training import train,persist
    model=Model(DATA/'qubo_samples'/args.sample)
    if model.n>8:raise ValueError('Release smoke simulation is limited to eight qubits; no silent model reduction')
    bundle=train(model,args.p,args.optimizer,args.seed,shots=args.training_shots,seconds=args.seconds,maxeval=args.maxeval)
    # Only this new small run is persisted; no historical QPY/shot archive is copied.
    persist(out/'simulation',bundle);result=bundle[0];save(out/'summary.json',result);return result

def rolling_demo(args,out):
    from .rolling_horizon.compat_common import prepare
    from .rolling_horizon.construction.planner import plan
    cfg=read(DATA/'config/construction.json');cfg['trial_seconds']=args.seconds;cfg['repair_seconds']=min(cfg['repair_seconds'],args.seconds)
    data,ids=prepare(DATA/'processed',cfg['small_ids'])
    result=plan(data,ids,3,args.engine,'lookahead',args.seed,cfg,out,DATA/'original/real_case_distance_matrix.csv')
    save(out/'smoke_scope.json',dict(customers=12,vehicles=3,full_47_customer_experiment=False,producer_attribution=result['success_attribution']))
    return result

def improve(args,out):
    from .rolling_horizon.bridge51 import common,previous,RawCSVValidator
    from .rolling_horizon.window51 import run_trial
    data,ids=common.prepare(DATA/'processed');initial=previous.extract(read(RESULTS/'starting_routes.json'),7);cfg=read(DATA/'config/algorithm_parameters.json')
    variant=dict(H_seconds=args.horizon,overlap='0.5',membership='current',cross_boundary=True,passes=1,cap=args.cap)
    return run_trial(data,ids,initial,dict(variant=variant,engine=args.engine,seed=args.seed),dict(trial_seconds=args.seconds,frozen_motion_config=cfg['frozen_motion_config']),out/'rolling',RawCSVValidator(ROOT))

def global_repair(args,out):
    from .rolling_horizon.bridge51 import common,previous
    from .rolling_horizon.global51 import search
    data,ids=common.prepare(DATA/'processed');initial=previous.extract(read(RESULTS/'starting_routes.json'),7);cfg=read(DATA/'config/algorithm_parameters.json')['global_search'];cfg['seconds']=args.seconds
    return search(data,ids,initial,args.donor,args.seed,cfg,out/'classical_search')

def assignment_demo(args,out):
    from dwave.samplers import SimulatedAnnealingSampler
    from .assignment.data import load
    from .assignment.compatibility import analyze
    from .assignment.bqm import build,direct_components
    from .assignment.initialization import construct
    from .assignment.validator import validate
    cfg=read(DATA/'config/assignment.json');data=load(DATA/'processed',cfg['small_customer_ids']);pairs=analyze(data);bqm,components,costs=build(data,3,cfg,pairs);warm,attempts=construct(data,3,cfg,pairs,args.seed)
    samples=SimulatedAnnealingSampler().sample(bqm,num_reads=16,num_sweeps=1000,initial_states=warm,initial_states_generator='tile',seed=args.seed,beta_range=cfg['warm_beta_range']);candidates=[]
    for row in samples.data():
        sample={v:int(b) for v,b in row.sample.items()};comp=direct_components(sample,data,3,cfg,pairs,costs);check=validate(data,sample,3,37000,pairs);strict=check['assignment_constraints_passed'] and comp['capacity_equality_nonzero_count']==0;candidates.append(dict(energy_bqm=float(row.energy),energy_direct=sum(comp[k] for k in ['one_hot','capacity','incompatible','objective']),components=comp,strict_valid=strict,validation=check))
    valid=[x for x in candidates if x['strict_valid']];result=dict(customers=12,vehicles=3,variables=len(bqm.variables),quadratic_terms=len(bqm.quadratic),seed=args.seed,constructive_attempts=attempts,valid_samples=len(valid),total_samples=len(candidates),best_valid=min(valid,key=lambda r:r['energy_direct']) if valid else None,full_route_time_feasible=None,scope='Assignment only; approximate geographic objective is not kilometres; no route-time feasibility claim')
    save(out/'summary.json',result);return result

def ordering_demo(args,out):
    import dimod
    from .core.data_loader import load_data
    from .ordering.qubo import build,components,decode,stats
    from .ordering.exact_reference import simulate
    data=load_data(DATA/'processed');ids=[1,2,3];cfg=read(DATA/'config/ordering.json');model,obj,meta=build(data,ids,cfg,full_time=False)
    samples=dimod.ExactSolver().sample(model);checked=[]
    for row in samples.data():
        bits={v:int(b) for v,b in row.sample.items()};comp=components(bits,obj,meta)
        if abs(comp['energy_direct']-row.energy)>1e-5:raise AssertionError('Independent ordering energy differs')
        order=decode(bits,meta)
        if order is not None and comp['qubo_constraints_passed']:
            ok,distance,returned,violations,starts=simulate(order,data);checked.append(dict(order=order,energy=float(row.energy),time_feasible=ok,distance_metres=distance/100,return_seconds=returned/100,violations=violations))
    result=dict(model=stats(model,meta),states=len(samples),permutations=checked,scope='HYBRID position QUBO: time windows checked outside QUBO; three-customer single-vehicle mathematical demo, not a full fleet result')
    save(out/'summary.json',result);return result

def reference(args,out):
    from .reference.solve import run
    ns=argparse.Namespace(data_dir=DATA/'processed',results_dir=out,seconds=args.seconds,seed=args.seed,strategies=[args.strategy],local_search='GUIDED_LOCAL_SEARCH')
    code=run(ns);return dict(exit_code=code,scope='New bounded OR-Tools reference search, not an automatic replay of the recorded best')

def parser():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
    for name in ['verify','qubo-demo','qaoa-demo','rolling-demo','rolling-improve','global-repair','assignment-demo','ordering-demo','results','ortools']:
        q=sub.add_parser(name);q.add_argument('--output',type=Path);q.add_argument('--seed',type=int,default=42)
        if name in ['qubo-demo','qaoa-demo']:q.add_argument('--sample',default='qubo47_3_4_02_M4',choices=sorted(x.name for x in (DATA/'qubo_samples').iterdir() if x.is_dir()))
        if name in ['qaoa-demo','rolling-demo','rolling-improve','global-repair','ortools']:q.add_argument('--seconds',type=float,default=10)
        if name=='qaoa-demo':
            q.add_argument('--p',type=int,choices=[1,2,3],default=1);q.add_argument('--optimizer',choices=['COBYLA','SPSA'],default='COBYLA');q.add_argument('--maxeval',type=int,default=12);q.add_argument('--training-shots',type=int,default=None)
        if name=='rolling-demo':q.add_argument('--engine',choices=['exact_matching','qubo_sa'],default='exact_matching')
        if name=='rolling-improve':q.add_argument('--engine',choices=['greedy','exact','SA'],default='exact');q.add_argument('--horizon',type=int,choices=[1500,3000],default=3000);q.add_argument('--cap',type=int,default=28)
        if name=='global-repair':q.add_argument('--donor',type=int,choices=range(7),default=4)
        if name=='ortools':q.add_argument('--strategy',choices=['PARALLEL_CHEAPEST_INSERTION','PATH_CHEAPEST_ARC','SAVINGS'],default='PARALLEL_CHEAPEST_INSERTION')
    return p

def main(argv=None):
    args=parser().parse_args(argv)
    if hasattr(args,'seconds') and not 0<args.seconds<=900:raise ValueError('Seconds must be within (0,900]')
    if args.command=='qaoa-demo' and (not 5<=args.maxeval<=80 or args.seconds>60):raise ValueError('QAOA demo budget: 5..80 evaluations and <=60 seconds')
    if args.command=='results':
        with (RESULTS/'summary/methods.csv').open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
        print(json.dumps(dict(recorded=True,rows=rows),ensure_ascii=False,indent=2));return 0
    out=output(args);start=time.perf_counter()
    try:
        if args.command=='verify':code,result=verify(out)
        else:
            result={'qubo-demo':qubo_demo,'qaoa-demo':qaoa_demo,'rolling-demo':rolling_demo,'rolling-improve':improve,'global-repair':global_repair,'assignment-demo':assignment_demo,'ordering-demo':ordering_demo,'ortools':reference}[args.command](args,out);code=0
            if args.command=='rolling-demo' and not result['valid_final']:code=2
            if args.command=='assignment-demo' and not result['valid_samples']:code=2
            if args.command=='ortools':code=result['exit_code']
        save(out/'execution.json',dict(command=args.command,parameters={k:str(v) if isinstance(v,Path) else v for k,v in vars(args).items()},seconds=time.perf_counter()-start,exit_code=code,recorded_historical_result=False))
        print(json.dumps(dict(command=args.command,output=str(out.relative_to(ROOT)) if out.is_relative_to(ROOT) else str(out),exit_code=code,summary=result),ensure_ascii=False,default=str));return code
    except Exception as exc:
        save(out/'error.json',dict(command=args.command,error_type=type(exc).__name__,message=str(exc),seconds=time.perf_counter()-start));raise

if __name__=='__main__':sys.exit(main())
