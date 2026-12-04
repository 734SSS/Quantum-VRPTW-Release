"""Exact QUBO-to-Ising algebra; Qiskit is an optional export dependency.

Canonical QUBO: c + sum a_i*x_i + sum_{i<j} b_ij*x_i*x_j.
Each unordered quadratic term occurs once (not a symmetric-matrix sum).
Variable order maps directly to qubit indices. Qiskit labels put qubit 0
on the RIGHT. The identity energy shift is separate by default.
"""
from dataclasses import dataclass
from fractions import Fraction
from functools import reduce
from math import lcm
from typing import Sequence


def rational(value):
    return value if isinstance(value,Fraction) else Fraction(str(value))


def bits_from_label(label):
    if not label or any(b not in '01' for b in label):raise ValueError('Expected an unspaced Qiskit computational-basis bit string')
    return [int(b) for b in reversed(label)]


def label_from_bits(bits):
    _bits(bits,len(bits));return ''.join(str(int(b)) for b in reversed(bits))


def _bits(bits,n):
    if len(bits)!=n or any(b not in (0,1) for b in bits):raise ValueError('One binary value per variable is required')


@dataclass
class Qubo:
    order:tuple
    linear:tuple
    quadratic:dict
    offset:Fraction

    @classmethod
    def from_terms(cls,order,linear,quadratic,offset=0):
        order=tuple(order)
        if not order or len(set(order))!=len(order):raise ValueError('Nonempty unique variable order required')
        index={v:i for i,v in enumerate(order)};a=[Fraction(0) for _ in order];b={}
        for v,c in linear.items():
            if v not in index:raise ValueError('Unknown linear variable')
            a[index[v]]+=rational(c)
        for u,v,c in quadratic:
            if u not in index or v not in index:raise ValueError('Unknown quadratic variable')
            i,j=sorted((index[u],index[v]));c=rational(c)
            if i==j:a[i]+=c  # x_i^2=x_i in the binary domain.
            else:b[i,j]=b.get((i,j),Fraction(0))+c
        return cls(order,tuple(a),{p:c for p,c in b.items() if c},rational(offset))

    @classmethod
    def from_dict(cls,d):
        return cls.from_terms(d['variable_order'],d['linear'],[(r['u'],r['v'],r['coefficient']) for r in d['quadratic']],d['offset'])

    def to_dict(self):
        return dict(variable_order=list(self.order),linear={v:str(c) for v,c in zip(self.order,self.linear)},
            quadratic=[dict(u=self.order[i],v=self.order[j],coefficient=str(c)) for (i,j),c in sorted(self.quadratic.items())],
            offset=str(self.offset),convention='Upper-triangular unordered pairs counted ONCE',units='metres of local distance-change energy including conflict penalty')

    def energy(self,bits):
        _bits(bits,len(self.order))
        return self.offset+sum(c*x for c,x in zip(self.linear,bits))+sum(c*bits[i]*bits[j] for (i,j),c in self.quadratic.items())


@dataclass
class Ising:
    order:tuple
    h:tuple
    J:dict
    shift:Fraction

    @classmethod
    def from_dict(cls,d):
        order=tuple(d['variable_order']);n=len(order)
        if not n or len(set(order))!=n or len(d['h'])!=n:raise ValueError('Invalid Ising variable order or field count')
        J={}
        for term in d['J']:
            i,j=term['i'],term['j']
            if not 0<=i<j<n:raise ValueError('Canonical Ising pair expected')
            J[i,j]=J.get((i,j),Fraction(0))+rational(term['coefficient'])
        return cls(order,tuple(map(rational,d['h'])),{p:c for p,c in J.items() if c},rational(d['identity_shift']))

    def energy(self,bits,include_shift=True):
        _bits(bits,len(self.order));z=[1-2*int(x) for x in bits]
        return (self.shift if include_shift else 0)+sum(c*s for c,s in zip(self.h,z))+sum(c*z[i]*z[j] for (i,j),c in self.J.items())

    def pauli_terms(self,include_shift=False):
        n=len(self.order);terms=[]
        for i,c in enumerate(self.h):
            if c:
                label=['I']*n;label[n-1-i]='Z';terms.append((''.join(label),c))
        for (i,j),c in sorted(self.J.items()):
            label=['I']*n;label[n-1-i]=label[n-1-j]='Z';terms.append((''.join(label),c))
        if include_shift and self.shift:terms.append(('I'*n,self.shift))
        return terms or [('I'*n,Fraction(0))]

    def to_qiskit(self,include_shift=False):
        from qiskit.quantum_info import SparsePauliOp
        return SparsePauliOp.from_list([(label,float(c)) for label,c in self.pauli_terms(include_shift)])

    def to_dict(self):
        return dict(variable_order=list(self.order),h=[str(c) for c in self.h],
            J=[dict(i=i,j=j,coefficient=str(c)) for (i,j),c in sorted(self.J.items())],
            identity_shift=str(self.shift),identity_in_operator_default=False,
            energy_identity='E_QUBO(x) = identity_shift + <x|H_without_identity|x>',
            mapping='x_i=(1-Z_i)/2; qubit i = variable_order[i]; Qiskit string x[n-1]...x[0]',
            pauli_terms_without_identity=[dict(pauli=p,coefficient=str(c)) for p,c in self.pauli_terms()])


def qubo_to_ising(qubo):
    h=[-a/2 for a in qubo.linear];J={};shift=qubo.offset+sum(qubo.linear,Fraction(0))/2
    for (i,j),b in qubo.quadratic.items():
        J[i,j]=b/4;h[i]-=b/4;h[j]-=b/4;shift+=b/4
    return Ising(qubo.order,tuple(h),J,shift)


def exhaustive_arrays(qubo,ising):
    """Exact scaled-integer comparison of every basis state, up to 20 bits.

    Arrays are independently evaluated in binary x and spin z variables.
    Scaling and overflow are checked; no numerical tolerance is used here.
    """
    import numpy as np
    n=len(qubo.order)
    if n>20:raise ValueError('Exhaustive validation is capped at 20 bits')
    coefficients=[qubo.offset,*qubo.linear,*qubo.quadratic.values(),ising.shift,*ising.h,*ising.J.values()]
    D=reduce(lcm,(c.denominator for c in coefficients),1)
    bound=sum(abs(int(c*D)) for c in coefficients)
    if bound>=2**62:raise OverflowError('Scaled-int64 energy bound exceeded')
    X=((np.arange(1<<n,dtype=np.int64)[:,None]>>np.arange(n))&1);Z=1-2*X
    eq=np.full(1<<n,int(qubo.offset*D),dtype=np.int64)
    for i,c in enumerate(qubo.linear):eq+=int(c*D)*X[:,i]
    for (i,j),c in qubo.quadratic.items():eq+=int(c*D)*X[:,i]*X[:,j]
    eh=np.full(1<<n,int(ising.shift*D),dtype=np.int64)
    for i,c in enumerate(ising.h):eh+=int(c*D)*Z[:,i]
    for (i,j),c in ising.J.items():eh+=int(c*D)*Z[:,i]*Z[:,j]
    if not np.array_equal(eq,eh):raise AssertionError('QUBO/Ising basis energy mismatch')
    return X,eq,D
