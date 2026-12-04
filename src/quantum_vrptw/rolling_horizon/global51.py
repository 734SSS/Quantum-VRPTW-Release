"""Pure-Python global destroy/repair. No OR-Tools library or route input.



A closed donor stays closed. Any other customer's assignment and position may

change. Incomplete/deteriorated working states never become final plans.

"""

from collections import Counter

import math,random,time

from .bridge51 import *



class BudgetReached(Exception):pass



class Evaluator:

 def __init__(self,data,deadline,limit):

  self.data=data;self.deadline=deadline;self.limit=limit;self.cache={};self.counts=Counter();self.time=data.time;self.dist=data.distance

  self.kind=[n.kind for n in data.nodes];self.weight=[n.weight for n in data.nodes];self.ready=[n.ready for n in data.nodes];self.due=[n.due for n in data.nodes];self.service=[n.service for n in data.nodes]

 def evaluate(self,route):

  key=tuple(route);self.counts['requests']+=1

  if key in self.cache:self.counts['cache_hits']+=1;return self.cache[key]

  self.counts['evaluations']+=1

  if self.counts['evaluations']%256==0 and (self.counts['evaluations']>=self.limit or time.perf_counter()>=self.deadline):raise BudgetReached()

  D=sum(self.weight[i] for i in route if self.kind[i]=='Delivery');P=sum(self.weight[i] for i in route if self.kind[i]=='Pickup')

  error=None;phase=False;t=0;last=0;distance=0

  if D>37000 or P>37000:error='capacity'

  if error is None:

   for i in route:

    if self.kind[i]=='Delivery' and phase:error='backhaul';break

    if self.kind[i]=='Pickup':phase=True

    start=max(t+self.time[last][i],self.ready[i])

    if start>self.due[i]:error='time_window';break

    t=start+self.service[i];distance+=self.dist[last][i];last=i

   if error is None and t+self.time[last][0]>2880000:error='shift_return'

  if error:self.counts['reject_'+error]+=1;value=(False,0,error)

  else:value=(True,distance+self.dist[last][0],None)

  if len(self.cache)>75000:self.cache.clear();self.counts['cache_flushes']+=1

  self.cache[key]=value;return value



 def options(self,routes,i,allowed,rng,noise):

  result=[];isD=self.kind[i]=='Delivery'

  for k in allowed:

   r=routes[k];D=sum(self.weight[j] for j in r if self.kind[j]=='Delivery');P=sum(self.weight[j] for j in r if self.kind[j]=='Pickup')

   if (D if isD else P)+self.weight[i]>37000:self.counts['capacity_route_skip']+=1;continue

   lastD=max((p for p,j in enumerate(r) if self.kind[j]=='Delivery'),default=-1);firstP=next((p for p,j in enumerate(r) if self.kind[j]=='Pickup'),len(r))

   positions=range(firstP+1) if isD else range(lastD+1,len(r)+1)

   self.counts['backhaul_positions_skipped']+=len(r)+1-len(positions)

   old=self.evaluate(r)[1]

   for q in positions:

    new=r[:q]+[i]+r[q:];valid,cost,reason=self.evaluate(new)

    if valid:

     delta=cost-old;score=delta+noise*100000*rng.uniform(-1,1)

     result.append((score,delta,k,q))

  result.sort();return result



def repair(ev,routes,pool,allowed,rng,noise,rule):

 r=[list(x) for x in routes];remaining=set(pool);steps=[]

 while remaining:

  deliveries=[i for i in remaining if ev.kind[i]=='Delivery'];phase=deliveries or list(remaining);choices=[];zero=[]

  for i in sorted(phase):

   options=ev.options(r,i,allowed,rng,noise)

   if not options:zero.append(i);continue

   best=options[0];different=next((o for o in options[1:] if o[2]!=best[2]),options[min(1,len(options)-1)])

   regret=different[0]-best[0];vehicles=len({o[2] for o in options})

   key=(vehicles,-regret,ev.due[i],i) if rule=='regret' else (ev.due[i],vehicles,best[0],i)

   choices.append((key,i,best))

  ev.counts['zero_option_customer_observations']+=len(zero)

  if not choices:return None,dict(reason='no_feasible_insertion',remaining=sorted(remaining),steps=steps,zero=zero)

  _,i,(score,delta,k,q)=min(choices);r[k].insert(q,i);remaining.remove(i);steps.append(dict(customer=i,target=k,position=q,delta_units=delta))

 return r,dict(reason=None,steps=steps)



def destroy(data,routes,allowed,mandatory,rng,size,mode):

 universe=[i for k in allowed for i in routes[k]];remove=set(mandatory);extra=[i for i in universe if i not in remove]

 if mode=='route' and universe:

  k=rng.choice([k for k in allowed if routes[k]]);remove.update(routes[k]);extra=[i for i in extra if i not in remove]

 if mode=='related' and extra:

  anchor=rng.choice(list(remove) or extra)

  ranked=sorted(extra,key=lambda i:(data.distance[anchor][i]+data.distance[i][anchor])+30*abs(data.nodes[anchor].ready-data.nodes[i].ready))

  candidates=ranked[:max(size*2,1)];rng.shuffle(candidates);remove.update(candidates[:size])

 else:remove.update(rng.sample(extra,min(size,len(extra))))

 partial=[list(r) for r in routes]

 for k in allowed:partial[k]=[i for i in partial[k] if i not in remove]

 return partial,remove



def intra_descent(ev,routes,allowed,passes=4):

 result=[list(r) for r in routes];moves=0

 for k in allowed:

  r=result[k];valid,cost,_=ev.evaluate(r);assert valid

  for turn in range(passes):

   best=None

   for p,i in enumerate(r):

    reduced=r[:p]+r[p+1:]

    for q in range(len(reduced)+1):

     if q==p:continue

     new=reduced[:q]+[i]+reduced[q:];ok,c,_=ev.evaluate(new)

     if ok and c<cost and (best is None or (c,tuple(new))<(best[0],tuple(best[1]))):best=(c,new)

   for a in range(len(r)):

    for b in range(a+2,len(r)):

     new=r[:a]+list(reversed(r[a:b+1]))+r[b+1:];ok,c,_=ev.evaluate(new)

     if ok and c<cost and (best is None or (c,tuple(new))<(best[0],tuple(best[1]))):best=(c,new)

   if best is None:break

   cost,r=best;moves+=1

  result[k]=r

 return result,moves



def search(data,ids,initial,donor,seed,cfg,out):

 out.mkdir(parents=True,exist_ok=True);assert not (out/'summary.json').exists();begin=time.perf_counter();deadline=begin+cfg['seconds'];rng=random.Random(seed);ev=Evaluator(data,deadline,cfg['evaluation_limit']);rv=RawCSVValidator(ROOT)

 allowed=[k for k,r in enumerate(initial) if r and k!=donor];base=[r[:] for r in initial];mandatory=set(base[donor]);base[donor]=[]

 best=None;bestcost=None;current=None;curcost=None;stats=Counter();trace=[];failures=[];bestdetails=[];stop='iteration_limit';generation_seconds=validation_seconds=polish_seconds=0.;iterations=0

 for it in range(cfg['iterations']):

  if it>=cfg.get('replay_stop_after',cfg['iterations']):stop='fixed_work_replay_end';break

  if time.perf_counter()>=deadline:stop='wall_limit';break

  iterations+=1;start=time.perf_counter();sizes=cfg['destroy_sizes'];size=sizes[it%len(sizes)];mode=['random','related','route'][it%3]

  if current is None:origin=base;forced=mandatory

  elif it%11==0:origin=base;forced=mandatory

  else:origin=best if best is not None and rng.random()<.3 else current;forced=set()

  partial,pool=destroy(data,origin,allowed,forced,rng,size,mode);noise=cfg['noise_km'][it%len(cfg['noise_km'])];rule='due' if it%7==0 else 'regret'

  try:

   if not all(ev.evaluate(partial[k])[0] for k in allowed):stats['invalid_partial_after_destroy']+=1;continue

   candidate,detail=repair(ev,partial,pool,allowed,rng,noise,rule);generation_seconds+=time.perf_counter()-start

   if candidate is None:

    stats['repair_failed']+=1

    if len(failures)<cfg['failure_examples']:failures.append(dict(iteration=it,destroy_size=len(pool),mode=mode,rule=rule,**detail))

    continue

   stats['complete_repairs']+=1

   t=time.perf_counter();candidate,pm=intra_descent(ev,candidate,allowed,cfg['polish_passes']);polish_seconds+=time.perf_counter()-t;stats['classical_polish_moves']+=pm

   checked=check_plan(data,candidate);assert checked['valid'] and not candidate[donor] and all(not candidate[k] for k in range(7) if k not in allowed)

   cost=checked['distance'];T=cfg['temperature_start_km']*100000*(cfg['temperature_end_km']/cfg['temperature_start_km'])**(it/max(1,cfg['iterations']-1))

   transition=current is None or cost<=curcost or rng.random()<math.exp(min(0,(curcost-cost)/T))

   if transition:current=candidate;curcost=cost;stats['working_state_transitions']+=1

   if best is None or cost<bestcost:

    t=time.perf_counter();s,v=verify(data,candidate,ids,rv);validation_seconds+=time.perf_counter()-t;assert v['valid'] and s['total_distance_units']==cost

    best=[r[:] for r in candidate];bestcost=cost;idx=len(trace);trace.append(dict(index=idx,iteration=it,elapsed_seconds=time.perf_counter()-begin,distance_units=cost,active=s['used_vehicles'],strictly_below_initial=cost<68352060))

    save(out/f'checkpoint_{idx:03d}.json',dict(routes=best,trace=trace[-1],validation=v,allowed=allowed,donor=donor));save(out/'best_checkpoint.json',dict(routes=best,distance_units=cost,trace=trace[-1]));bestdetails.append(dict(index=idx,repair=detail))

  except BudgetReached:

   stop='evaluation_or_wall_limit';break

  if it%10==0:save(out/'progress.json',dict(iterations=iterations,elapsed=time.perf_counter()-begin,best_units=bestcost,stats=dict(stats),evaluations=dict(ev.counts)))

 if best is not None:

  t=time.perf_counter();solution,v=verify(data,best,ids,rv);validation_seconds+=time.perf_counter()-t;folder=out/'search_best';folder.mkdir();common.export_routes(folder,solution);save(folder/'validation.json',v)

 final=best if best is not None and bestcost<68352060 else initial

 t=time.perf_counter();s,v=verify(data,final,ids,rv);validation_seconds+=time.perf_counter()-t;folder=out/'final';folder.mkdir();common.export_routes(folder,s);save(folder/'validation.json',v)

 result=dict(donor=donor,seed=seed,allowed_vehicles=allowed,iterations=iterations,stop=stop,best_working_km=bestcost/100000 if bestcost is not None else None,

    final_km=s['total_distance_units']/100000,final_active=s['used_vehicles'],valid=v['valid'],accepted_main=best is not None and bestcost<68352060,stats=dict(stats),evaluations=dict(ev.counts),

    generation_seconds=generation_seconds,polish_seconds=polish_seconds,validation_seconds=validation_seconds,total_seconds=time.perf_counter()-begin,config=cfg,

    scope='Classical bounded global destroy-repair; temporary complete states may be worse. Final acceptance only strictly shorter full raw-valid plans; no QUBO contribution at this stage.')

 save(out/'failures.json',failures);save(out/'best_repair_details.json',bestdetails);save(out/'trace.json',trace);save(out/'summary.json',result);return result

