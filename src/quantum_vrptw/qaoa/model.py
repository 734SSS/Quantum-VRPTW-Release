"""Portable real-QUBO model loader; no dependence on historical job folders."""
from pathlib import Path
from fractions import Fraction
import time
import numpy as np
from .ising import Qubo,Ising,qubo_to_ising,exhaustive_arrays,label_from_bits
from ..io import read
from ..paths import ROOT

class Model:
    def __init__(self,folder):
        start=time.perf_counter();self.folder=Path(folder);self.name=self.folder.name
        self.q=Qubo.from_dict(read(self.folder/'qubo.json'));self.h=qubo_to_ising(self.q)
        if self.h!=Ising.from_dict(read(self.folder/'ising.json')):raise ValueError('Recorded Ising coefficients differ')
        self.n=len(self.q.order);self.X,self.E,self.D=exhaustive_arrays(self.q,self.h)
        self.energy=self.E/self.D;self.shift=float(self.h.shift)
        self.scale=max([abs(float(c)) for c in self.h.h]+[abs(float(c)) for c in self.h.J.values()]+[1.0])
        self.normalized=(self.energy-self.shift)/self.scale
        self.moves=read(self.folder/'moves.json');self.feasible=np.ones(len(self.E),dtype=bool)
        for i,j in self.q.quadratic:self.feasible&=~((self.X[:,i]==1)&(self.X[:,j]==1))
        self.optimum_integer=int(self.E.min());self.optimal=self.E==self.optimum_integer;self.optimum=self.optimum_integer/self.D
        exact=read(self.folder/'exact_optimum.json')
        if Fraction(exact['energy_metres'])!=Fraction(self.optimum_integer,self.D):raise ValueError('Recorded exact minimum differs')
        if set(np.flatnonzero(self.optimal))!=set(exact['all_optimal_basis_indices']):raise ValueError('Recorded optimum bit order differs')
        if not self.feasible[self.optimal].all():raise ValueError('An exact optimum conflicts')
        self.setup_seconds=time.perf_counter()-start

    def raw_validate_index(self,index):
        if not self.feasible[index]:return dict(valid=False,reason='Conflicting route masks; not applied')
        from ..rolling_horizon import compat_common as common,candidate_pool as pools
        from ..validation.raw_csv_validator import RawCSVValidator
        data,ids=common.prepare(ROOT/'data/processed')
        old=read(self.folder/'route_state.json')['routes_before'];selected=[self.moves[i]['move'] for i,x in enumerate(self.X[index]) if x]
        new=pools.apply(old,selected);solution=common.make_solution(data,[(k,[0]+r+[0]) for k,r in enumerate(new) if r])
        raw=RawCSVValidator(ROOT).validate(solution)
        return dict(valid=raw['valid'],raw=raw,selected=[i for i,x in enumerate(self.X[index]) if x],route_distance_km=solution['total_distance_units']/100000)

def count_vector(counts,n):
    vector=np.zeros(1<<n,dtype=np.int64)
    for label,count in counts.items():
        if any(c not in '01' for c in label) or len(label)!=n:raise ValueError('Unexpected measurement register/bit order')
        vector[int(label,2)]+=int(count)
    return vector

def metrics(model,probabilities=None,counts=None):
    result={}
    if probabilities is not None:
        prob=np.asarray(probabilities,dtype=float);assert np.isfinite(prob).all() and abs(prob.sum()-1)<1e-8 and prob.min()>-1e-10
        prob=np.maximum(prob,0);prob/=prob.sum()
        result.update(expected_energy=float(prob@model.energy),expected_gap=float(prob@model.energy)-model.optimum,
            optimum_probability=float(prob[model.optimal].sum()),valid_probability=float(prob[model.feasible].sum()))
    if counts is not None:
        vector=count_vector(counts,model.n);shots=int(vector.sum());assert shots>0;sampled=vector>0
        best=int(np.flatnonzero(sampled)[np.argmin(model.E[sampled])]);feasible_sampled=sampled&model.feasible
        best_valid=None if not feasible_sampled.any() else int(np.flatnonzero(feasible_sampled)[np.argmin(model.E[feasible_sampled])])
        result.update(shots=shots,best_sampled_energy=float(model.energy[best]),best_sampled_index=best,
            best_sampled_label=label_from_bits(model.X[best]),mean_sampled_energy=float(vector@model.energy/shots),
            sampled_optimum_probability=float(vector[model.optimal].sum()/shots),sampled_valid_probability=float(vector[model.feasible].sum()/shots),
            sampled_energy_gap=float(model.energy[best]-model.optimum),sampled_optimum_found=bool(vector[model.optimal].sum()),
            best_valid_sampled_index=best_valid,best_valid_sampled_energy=None if best_valid is None else float(model.energy[best_valid]),
            empirical_mean_gap=float(vector@model.energy/shots)-model.optimum)
    result['uniform_optimum_probability']=float(model.optimal.mean());result['uniform_valid_probability']=float(model.feasible.mean())
    return result
