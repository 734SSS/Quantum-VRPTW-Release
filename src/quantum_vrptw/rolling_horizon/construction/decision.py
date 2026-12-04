"""Next-visit matching QUBO, classical exact control and same-state audit."""
import itertools
import time
import dimod
import numpy as np
from scipy.optimize import linear_sum_assignment
from dwave.samplers import SimulatedAnnealingSampler


def coefficients(edges,K):
    reward=2*K*(1+max(abs(e['cost']) for e in edges))+1
    linear={f'x:{e["i"]}:{e["k"]}':e['cost']-reward for e in edges}
    penalty=2*max(abs(v) for v in linear.values())+1
    conflicts=[(f'x:{a["i"]}:{a["k"]}',f'x:{b["i"]}:{b["k"]}') for a,b in itertools.combinations(edges,2) if a['i']==b['i'] or a['k']==b['k']]
    return linear,penalty,conflicts,reward


def matching(edges,K,linear):
    ids=sorted({e['i'] for e in edges});lookup={i:j for j,i in enumerate(ids)}
    cost=np.zeros((K,len(ids)+K));cost[:,:len(ids)]=1e12
    by_pair={(e['i'],e['k']):e for e in edges}
    for e in edges:cost[e['k'],lookup[e['i']]]=linear[f'x:{e["i"]}:{e["k"]}']
    rows,cols=linear_sum_assignment(cost)
    chosen=[by_pair[ids[j],int(k)] for k,j in zip(rows,cols) if j<len(ids) and cost[k,j]<1e11]
    energy=sum(linear[f'x:{e["i"]}:{e["k"]}'] for e in chosen)
    return chosen,float(energy)


def select(edges,K,method,config,seed):
    linear,penalty,conflicts,reward=coefficients(edges,K)
    t=time.perf_counter();exact,exact_energy=matching(edges,K,linear);shadow_seconds=time.perf_counter()-t
    base={'candidate_bits':len(edges),'conflict_terms':len(conflicts),'reward':reward,'conflict_penalty':penalty,
        'linear':linear,'quadratic':[[a,b,penalty] for a,b in conflicts],
        'shadow_optimum_energy':exact_energy,'shadow_seconds':shadow_seconds,'shadow_selected':[(e['i'],e['k']) for e in exact]}
    if method=='exact_matching':
        return exact,dict(base,bqm_variables_actual=0,bqm_quadratic_actual=0,qubo_calls=0,solver_calls=1,
            solver_seconds=shadow_seconds,shadow_audit_seconds=0,selected_energy=exact_energy,energy_gap=0,valid_sample_rate=None,attempts=[])
    model=dimod.BinaryQuadraticModel(linear,{(a,b):penalty for a,b in conflicts},0,dimod.BINARY)
    sampler=SimulatedAnnealingSampler();best=None;attempts=[];elapsed=0;valid_count=0;sample_count=0
    by_label={f'x:{e["i"]}:{e["k"]}':e for e in edges}
    for retry in range(config['sa_retries']):
        t=time.perf_counter();ss=sampler.sample(model,num_reads=config['sa_reads'],num_sweeps=config['sa_sweeps'],seed=seed+retry*104729,
            beta_schedule_type='geometric',randomize_order=False);dt=time.perf_counter()-t;elapsed+=dt
        samples=[]
        for row in ss.data():
            sample={v:int(b) for v,b in row.sample.items()};chosen=[by_label[v] for v,b in sample.items() if b]
            collision=sum(sample[a]*sample[b] for a,b in conflicts);energy=sum(linear[v]*b for v,b in sample.items())+penalty*collision
            assert abs(energy-float(row.energy))<1e-6
            valid=not collision and bool(chosen);valid_count+=int(valid);sample_count+=1
            samples.append({'bits':''.join(str(sample[v]) for v in linear),'energy':energy,'collision_count':collision,'nonempty':bool(chosen),'valid':valid})
            if valid and (best is None or energy<best[0]):best=(energy,chosen)
        attempts.append({'seed':seed+retry*104729,'seconds':dt,'sampler_info':ss.info,'samples':samples})
        if best is not None:break
    return ([] if best is None else best[1]),dict(base,bqm_variables_actual=len(model.variables),bqm_quadratic_actual=len(model.quadratic),
        qubo_calls=len(attempts),solver_calls=len(attempts),solver_seconds=elapsed,shadow_audit_seconds=shadow_seconds,
        selected_energy=None if best is None else best[0],energy_gap=None if best is None else best[0]-exact_energy,
        valid_sample_rate=valid_count/max(1,sample_count),attempts=attempts)
