"""Identical frozen small BQM; three same-state selectors and exact checks."""
import itertools,time,math,random
import dimod
from dwave.samplers import SimulatedAnnealingSampler
from .bridge51 import selection44,fingerprint
CHECKED=set()

def choose(moves,engine,seed):
 t=time.perf_counter();linear,quadratic,Au=selection44.coefficients(moves);bqm=dimod.BinaryQuadraticModel(linear,quadratic,0,dimod.BINARY);build=time.perf_counter()-t
 t=time.perf_counter();exact,energy=selection44.exact(moves,7);ex_seconds=time.perf_counter()-t
 t=time.perf_counter();i=min(range(len(moves)),key=lambda i:(moves[i]['delta_units'],i));greedy=[i] if moves[i]['delta_units']<0 else [];gr_seconds=time.perf_counter()-t
 t=time.perf_counter();ss=SimulatedAnnealingSampler().sample(bqm,num_reads=64,num_sweeps=2000,seed=seed,beta_schedule_type='geometric',randomize_order=False);sa_seconds=time.perf_counter()-t
 samples=[]
 for row in ss.data():
  selected=sorted(i for i,b in row.sample.items() if b);conflicts=sum(bool(moves[a]['mask']&moves[b]['mask']) for n,a in enumerate(selected) for b in selected[n+1:]);value=sum(moves[i]['delta_units'] for i in selected)+Au*conflicts
  assert math.isclose(bqm.energy({i:int(i in selected) for i in linear}),value/100,abs_tol=1e-6,rel_tol=1e-13)
  samples.append(dict(selected=selected,energy_units=value,conflicts=conflicts,occurrences=int(row.num_occurrences),sampler_reported_energy=float(row.energy)))
 sa=min(samples,key=lambda r:(r['energy_units'],r['selected']));assert sa['energy_units']>=energy
 selected=exact if engine=='exact' else greedy if engine=='greedy' else sa['selected'];valid=not any(moves[a]['mask']&moves[b]['mask'] for n,a in enumerate(selected) for b in selected[n+1:])
 key=fingerprint(dict(linear=linear,quadratic=[[a,b,v] for (a,b),v in quadratic.items()]));test=None
 if key not in CHECKED:
  CHECKED.add(key);n=len(moves);minimum=None;states=0
  if n<=12:iterator=itertools.product([0,1],repeat=n);scope='all_bitstrings'
  else:
   rng=random.Random(42);iterator=[tuple(rng.randrange(2) for i in moves) for _ in range(256)];scope='seeded_energy_identity_only'
  for bits in iterator:
   penalty=sum(bits[a]*bits[b] for a,b in quadratic);value=sum(moves[i]['delta_units']*b for i,b in enumerate(bits))+Au*penalty
   assert math.isclose(bqm.energy(dict(enumerate(bits))),value/100,abs_tol=1e-6,rel_tol=1e-13);minimum=value if minimum is None else min(minimum,value);states+=1
  if scope=='all_bitstrings':assert minimum==energy
  test=dict(passed=True,states=states,scope=scope,variables=n)
 return dict(engine=engine,selected=selected,valid_selection=valid,energy_units=sum(moves[i]['delta_units'] for i in selected),
  M=len(moves),L=len(quadratic),A_units=Au,linear=linear,quadratic=[[a,b,v] for (a,b),v in quadratic.items()],offset=0,
  exact_selected=exact,exact_energy_units=energy,greedy_selected=greedy,greedy_energy_units=sum(moves[i]['delta_units'] for i in greedy),SA_selected=sa['selected'],SA_energy_units=sa['energy_units'],SA_conflicts=sa['conflicts'],SA_optimum=sa['energy_units']==energy,SA_samples=samples,sampler_info=ss.info,seed=seed,
  build_seconds=build,solver_seconds={'exact':ex_seconds,'greedy':gr_seconds,'SA':sa_seconds}[engine],same_state_exact_seconds=ex_seconds,same_state_greedy_seconds=gr_seconds,same_state_SA_seconds=sa_seconds,
  shadow_solver_seconds=sum([ex_seconds,gr_seconds,sa_seconds])-{'exact':ex_seconds,'greedy':gr_seconds,'SA':sa_seconds}[engine],exhaustive_test=test)

