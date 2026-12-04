"""Exact arithmetic for existing 3/4-bit move QUBOs; no routing optimizer."""
from dataclasses import dataclass
from fractions import Fraction as F
from pathlib import Path
from project_data import read_json,DataContractError

SAMPLES=['qubo47_3_4_01_M3','qubo47_3_4_02_M4']
@dataclass
class SmallQubo:
 name:str
 order:list
 linear:list
 quadratic:dict
 offset:F
 moves:list
 optimum:dict
 folder:Path
 @classmethod
 def load(cls,paths,name):
  if name not in SAMPLES:raise DataContractError('Yalnız kayıtlı3ve4bit örnekleri kullanılabilir.')
  folder=paths.root/'data/qubo_samples'/name;q=read_json(folder/'qubo.json');order=q['variable_order'];quad={tuple(sorted((order.index(t['u']),order.index(t['v'])))):F(t['coefficient']) for t in q['quadratic']}
  model=cls(name,order,[F(q['linear'].get(v,0)) for v in order],quad,F(q['offset']),read_json(folder/'moves.json'),read_json(folder/'exact_optimum.json'),folder)
  if len(order) not in [3,4]:raise DataContractError('Küçük demo boyut sınırı aşıldı.')
  if min(r['energy_fraction'] for r in model.states())!=F(model.optimum['energy_metres']):raise DataContractError('Mevcut QUBO ile kayıtlı optimum enerjisi eşleşmiyor.')
  return model
 def energy(self,bits):
  if len(bits)!=len(self.order) or any(b not in [0,1] for b in bits):raise ValueError('Geçersiz bit dizisi')
  linear=sum((v*bits[i] for i,v in enumerate(self.linear)),F(0));penalty=sum((v*bits[i]*bits[j] for (i,j),v in self.quadratic.items()),F(0))
  return dict(linear=linear,quadratic=penalty,offset=self.offset,total=self.offset+linear+penalty)
 def conflicts(self,bits):return sum(bool(bits[i] and bits[j]) for i,j in self.quadratic)
 def states(self):
  result=[];n=len(self.order)
  for basis in range(1<<n):
   bits=[(basis>>i)&1 for i in range(n)];e=self.energy(bits)['total'];result.append(dict(bits=bits,qiskit=''.join(map(str,reversed(bits))),variable_bits=''.join(map(str,bits)),energy=float(e),energy_fraction=e,conflicts=self.conflicts(bits),valid=self.conflicts(bits)==0))
  return result
 def formula(self):
  parts=[f'({float(a):.2f})z_{{{i}}}' for i,a in enumerate(self.linear)]
  parts += [f'({float(a):.2f})z_{{{i}}}z_{{{j}}}' for (i,j),a in self.quadratic.items()]
  if self.offset:parts.append(str(self.offset))
  return 'E(z)='+'+'.join(parts)
