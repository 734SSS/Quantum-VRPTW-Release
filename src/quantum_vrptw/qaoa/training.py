"""Budgeted, separately counted COBYLA/SPSA parameter optimization."""
import math
import time
import warnings
import numpy as np
from scipy.optimize import minimize
from qiskit_algorithms.optimizers import SPSA
from qiskit_algorithms.utils import algorithm_globals
from .circuits import Simulator
from .model import metrics,count_vector
from ..io import save


class BudgetExceeded(Exception):pass


def train(model,p,optimizer,seed,shots=None,seconds=45,maxeval=80,noise=None):
    start=time.perf_counter();sim=Simulator(model,p,noise);deadline=start+seconds
    rng=np.random.default_rng(seed);initial=np.r_[rng.uniform(0,2*np.pi,p),rng.uniform(0,np.pi,p)]
    history=[];callback_records=[];state=dict(best_value=float('inf'),best_theta=initial.copy());timed_out=False;budget_hit=False
    def objective(theta):
        if time.perf_counter()>deadline:raise BudgetExceeded('wall_time_limit')
        if len(history)>=maxeval:raise BudgetExceeded('objective_call_limit')
        call=len(history);t=time.perf_counter();evaluation_seed=seed*10000+call
        if shots is None:
            prob=sim.probabilities(theta,evaluation_seed);raw=float(prob@model.energy)
        else:
            counts=sim.counts(theta,shots,evaluation_seed);v=count_vector(counts,model.n);raw=float(v@model.energy/shots)
        value=(raw-model.shift)/model.scale
        history.append(dict(call=call,theta=list(map(float,theta)),normalized_objective=value,raw_energy=raw,
            simulator_seed=evaluation_seed,shots=shots,seconds=time.perf_counter()-t))
        if value<state['best_value']:state.update(best_value=value,best_theta=np.asarray(theta).copy())
        return value
    def callback(intermediate_result):
        callback_records.append(dict(nit=int(intermediate_result.nit),nfev=int(intermediate_result.nfev),value=float(intermediate_result.fun)))
    optimizer_result=None;exception=None;warn=[]
    opt_start=time.perf_counter()
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            if optimizer=='COBYLA':
                optimizer_result=minimize(objective,initial,method='COBYLA',callback=callback,
                    options=dict(maxiter=maxeval,rhobeg=0.6,tol=1e-3,disp=0))
            elif optimizer=='SPSA':
                algorithm_globals.random_seed=int(seed)
                iterations=(maxeval-1)//2
                learning=np.array([0.2/(k+1)**0.602 for k in range(iterations)])
                perturbation=np.array([0.1/(k+1)**0.101 for k in range(iterations)])
                optimizer_result=SPSA(maxiter=iterations,learning_rate=learning,perturbation=perturbation,
                    blocking=False,trust_region=True,last_avg=1).minimize(objective,initial)
            else:raise ValueError(optimizer)
            warn=[str(w.message) for w in caught]
    except BudgetExceeded as exc:
        exception=str(exc);timed_out=exception=='wall_time_limit';budget_hit=True
    optimization_seconds=time.perf_counter()-opt_start
    if not history:raise RuntimeError('No completed QAOA evaluation within budget')
    theta=state['best_theta'] if optimizer_result is None else np.asarray(optimizer_result.x)
    post_start=time.perf_counter();prob=sim.probabilities(theta,seed+900000)
    counts=sim.counts(theta,4096,seed+800000);mm=metrics(model,prob,counts)
    best_valid=mm['best_valid_sampled_index']
    raw_validation=None if best_valid is None else model.raw_validate_index(best_valid)
    assert raw_validation is None or raw_validation['valid']
    iterations=None if optimizer_result is None else getattr(optimizer_result,'nit',None)
    result=dict(sample=model.name,n=model.n,L=len(model.q.quadratic),p=p,optimizer=optimizer,seed=seed,
        training_shots=shots,noise=noise,initial_theta=initial.tolist(),theta=theta.tolist(),
        gamma_normalized=theta[:p].tolist(),gamma_raw_per_metre=(theta[:p]/model.scale).tolist(),beta=theta[p:].tolist(),
        Hamiltonian_scale=model.scale,identity_shift=model.shift,parameter_order='gamma[0:p],beta[0:p]',
        normalization='H0/scale; raw QUBO expectation=scale*normalized_objective+identity_shift; no gamma wrapping',
        objective_evaluations=len(history),optimizer_reported_nfev=None if optimizer_result is None else int(optimizer_result.nfev),
        optimizer_nit=None if iterations is None else int(iterations),
        COBYLA_last_callback_nit=max((x['nit'] for x in callback_records),default=None),callback_count=len(callback_records),
        optimizer_success=None if optimizer_result is None or not hasattr(optimizer_result,'success') else bool(optimizer_result.success),
        optimizer_status=None if optimizer_result is None or not hasattr(optimizer_result,'status') else int(optimizer_result.status),
        optimizer_message=exception if optimizer_result is None else str(getattr(optimizer_result,'message','SPSA fixed iteration budget')),
        optimizer_final_normalized=None if optimizer_result is None else float(optimizer_result.fun),
        best_observed_training_normalized=state['best_value'],timeout=timed_out,budget_hit=budget_hit,
        result_selection='optimizer returned point' if optimizer_result is not None else 'best evaluated point after recorded budget interruption',
        circuit_stats_native=sim.native_stats,circuit_stats_basis=sim.basis_stats,
        circuit_setup_seconds=sim.setup_seconds,optimization_seconds=optimization_seconds,
        postprocess_seconds=time.perf_counter()-post_start,total_seconds=time.perf_counter()-start,
        simulator_circuit_executions=sim.circuits_run,simulator_total_shots=sim.shots_run,
        final_sampling_shots=4096,final_sampling_seed=seed+800000,
        metrics=mm,raw_best_valid_validation=raw_validation,warnings=warn,
        scope='CPU Qiskit Aer simulation. Final exact distribution is a diagnostic, not supplied to the classical optimizer when training_shots is finite.')
    return result,history,callback_records,prob,counts


def persist(folder,bundle):
    result,history,callbacks,prob,counts=bundle;folder.mkdir(parents=True)
    save(folder/'result.json',result);save(folder/'evaluations.json',history);save(folder/'callbacks.json',callbacks)
    save(folder/'counts4096.json',counts);np.savez_compressed(folder/'distribution.npz',probabilities=prob)
