"""Integer exact set packing and the identical penalized BQM for SA."""
import time
import dimod
from dwave.samplers import SimulatedAnnealingSampler


def exact(moves,K):
    assert all(0<m['mask']<1<<K for m in moves)
    dp={0:(0,())}
    for i,m in enumerate(moves):
        for mask,(cost,path) in list(dp.items()):
            if mask&m['mask']:continue
            newmask=mask|m['mask'];new=(cost+m['delta_units'],path+(i,))
            if newmask not in dp or new<dp[newmask]:dp[newmask]=new
    cost,path=min(dp.values());return list(path),cost


def coefficients(moves):
    Au=max((-m['delta_units'] for m in moves),default=0)+1
    pairs=[(a,b) for a in range(len(moves)) for b in range(a+1,len(moves)) if moves[a]['mask']&moves[b]['mask']]
    return {i:m['delta_units']/100 for i,m in enumerate(moves)},{p:Au/100 for p in pairs},Au


def solve_both(moves,K,cfg,seed,actor):
    t=time.perf_counter();linear,quadratic,Au=coefficients(moves)
    bqm=dimod.BinaryQuadraticModel(linear,quadratic,0,dimod.BINARY);build=time.perf_counter()-t
    t=time.perf_counter();chosen,cost=exact(moves,K);ex_seconds=time.perf_counter()-t
    t=time.perf_counter();ss=SimulatedAnnealingSampler().sample(bqm,num_reads=cfg['reads'],num_sweeps=cfg['sweeps'],
        seed=seed,beta_schedule_type='geometric',randomize_order=False);sa_seconds=time.perf_counter()-t
    samples=[]
    for row in ss.data():
        selected=sorted(int(i) for i,b in row.sample.items() if b)
        violations=sum(a in selected and b in selected for a,b in quadratic)
        integer=sum(moves[i]['delta_units'] for i in selected)+Au*violations
        assert abs(integer/100-float(row.energy))<1e-6
        samples.append(dict(selected=selected,energy_units=integer,conflicts=violations))
    best=min(samples,key=lambda s:(s['energy_units'],s['selected']))
    assert best['energy_units']>=cost
    return dict(actor=actor,selected=chosen if actor=='exact' else best['selected'],exact_selected=chosen,SA_selected=best['selected'],
        exact_energy_units=cost,SA_energy_units=best['energy_units'],SA_gap_units=best['energy_units']-cost,
        SA_optimal=best['energy_units']==cost,same_selection=chosen==best['selected'],variables=len(moves),
        quadratic_terms=len(quadratic),linear=linear,quadratic=[[a,b,v] for (a,b),v in quadratic.items()],A_units=Au,
        BQM_build_seconds=build,exact_solver_seconds=ex_seconds,SA_solver_seconds=sa_seconds,
        samples=samples,sampler_info=ss.info,seed=seed)
