"""Standard H+ / diagonal Ising cost / X-mixer QAOA, Qiskit Aer simulation."""
from collections import Counter
import time
import numpy as np
from qiskit import QuantumCircuit,transpile
from qiskit.circuit import ParameterVector
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel,depolarizing_error,ReadoutError


def circuit(model,p):
    gamma=ParameterVector('gamma',p);beta=ParameterVector('beta',p);qc=QuantumCircuit(model.n);qc.h(range(model.n))
    for layer in range(p):
        for i,h in enumerate(model.h.h):
            if h:qc.rz(2*float(h)/model.scale*gamma[layer],i)
        for (i,j),J in sorted(model.h.J.items()):qc.rzz(2*float(J)/model.scale*gamma[layer],i,j)
        for i in range(model.n):qc.rx(2*beta[layer],i)
    return qc,list(gamma)+list(beta)


def gate_stats(qc):
    sizes=Counter()
    for entry in qc.data:
        if entry.operation.name not in ['barrier','measure'] and not entry.operation.name.startswith('save_'):sizes[len(entry.qubits)]+=1
    return dict(depth=qc.depth(),qubits=qc.num_qubits,one_qubit_gates=sizes[1],two_qubit_gates=sizes[2],
        other_gates=sum(v for k,v in sizes.items() if k not in [1,2]),operations=dict(qc.count_ops()))


class Simulator:
    def __init__(self,model,p,noise=None):
        self.model=model;self.p=p;self.noise=noise;start=time.perf_counter()
        self.qc,self.parameters=circuit(model,p)
        self.native_stats=gate_stats(self.qc)
        self.basis=transpile(self.qc,basis_gates=['rz','sx','x','cx'],optimization_level=0,seed_transpiler=4800)
        self.basis_stats=gate_stats(self.basis)
        noise_model=None
        if noise:
            if model.n>8:raise ValueError('Density-matrix noisy simulation limited to eight qubits')
            noise_model=NoiseModel();noise_model.add_all_qubit_quantum_error(depolarizing_error(noise['one_qubit'],1),['sx','x'])
            noise_model.add_all_qubit_quantum_error(depolarizing_error(noise['two_qubit'],2),['cx'])
            r=noise['readout'];noise_model.add_all_qubit_readout_error(ReadoutError([[1-r,r],[r,1-r]]))
        self.backend=AerSimulator(method='density_matrix' if noise else 'statevector',noise_model=noise_model,
            max_parallel_threads=1,max_parallel_experiments=1,max_parallel_shots=1,max_memory_mb=1024)
        # All noisy circuits use exactly the saved rz/sx/x/cx basis; virtual RZ is noiseless.
        compiled=self.basis if noise else self.qc
        self.prob_circuit=compiled.copy();self.prob_circuit.save_probabilities(label='probabilities')
        self.measure_circuit=compiled.copy();self.measure_circuit.measure_all()
        self.setup_seconds=time.perf_counter()-start;self.circuits_run=0;self.shots_run=0;self.run_seconds=0

    def bind(self,qc,theta):return qc.assign_parameters(dict(zip(self.parameters,map(float,theta))),inplace=False)

    def probabilities(self,theta,seed=42):
        start=time.perf_counter();result=self.backend.run(self.bind(self.prob_circuit,theta),shots=1,seed_simulator=int(seed)).result()
        if not result.success:raise RuntimeError(str(result.status))
        prob=np.asarray(result.data(0)['probabilities'],dtype=float)
        if self.noise:
            # save_probabilities precedes measurement; apply independent symmetric
            # readout channel to its exact density-matrix diagonal explicitly.
            r=self.noise['readout']
            for i in range(self.model.n):
                flip=np.arange(len(prob))^(1<<i);prob=(1-r)*prob+r*prob[flip]
        self.circuits_run+=1;self.run_seconds+=time.perf_counter()-start
        return prob

    def counts(self,theta,shots,seed):
        start=time.perf_counter();result=self.backend.run(self.bind(self.measure_circuit,theta),shots=int(shots),seed_simulator=int(seed)).result()
        if not result.success:raise RuntimeError(str(result.status))
        self.circuits_run+=1;self.shots_run+=shots;self.run_seconds+=time.perf_counter()-start
        return {str(k):int(v) for k,v in result.get_counts(0).items()}
