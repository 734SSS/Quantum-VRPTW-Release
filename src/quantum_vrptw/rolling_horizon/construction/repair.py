"""Explicit CLASSICAL regret insertion/replanning; never a QUBO success."""
import random
import time


def assess(route,data):
    if len(route)!=len(set(route)):return None
    delivery=sum(data.nodes[i].weight for i in route if data.nodes[i].kind=='Delivery')
    pickup=sum(data.nodes[i].weight for i in route if data.nodes[i].kind=='Pickup')
    if max(delivery,pickup)>37000:return None
    departed=0;last=0;distance=0;phase='Delivery'
    for i in route:
        n=data.nodes[i]
        if phase=='Pickup' and n.kind=='Delivery':return None
        if n.kind=='Pickup':phase='Pickup'
        start=max(departed+data.time[last][i],n.ready)
        if start>n.due:return None
        departed=start+n.service;distance+=data.distance[last][i];last=i
    returned=departed+data.time[last][0];distance+=data.distance[last][0]
    return None if returned>2880000 else {'distance':distance,'returned':returned,'delivery':delivery,'pickup':pickup}


def repair(routes,data,config,seed):
    started=time.perf_counter();rng=random.Random(seed);all_ids=set(range(1,len(data.nodes)))
    denom=max(max(r) for r in data.distance);H=config['horizon_seconds']*100
    attempts=[];best=None
    for restart in range(config['repair_restarts']+1):
        if time.perf_counter()-started>=config['repair_seconds']:break
        plan=[list(r) for r in routes] if restart==0 else [[] for _ in routes]
        missing=all_ids-{i for r in plan for i in r};events=[];cause=None
        while missing:
            if time.perf_counter()-started>=config['repair_seconds']:cause='repair_time_limit';break
            current=[assess(r,data) for r in plan]
            choices=[]
            for i in sorted(missing):
                options=[]
                for k,r in enumerate(plan):
                    for pos in range(len(r)+1):
                        candidate=r[:pos]+[i]+r[pos:];checked=assess(candidate,data)
                        if checked is not None:
                            delta=(checked['distance']-current[k]['distance'])/denom
                            options.append((delta,k,pos))
                if not options:continue
                options.sort();first=options[0];second=options[1][0] if len(options)>1 else first[0]+10
                vehicles=len({o[1] for o in options});n=data.nodes[i]
                priority=(second-first[0])+2/max(1,vehicles)+0.3*H/(H+n.due)+0.2*n.weight/37000+rng.random()*0.02
                choices.append((priority,i,first,len(options)))
            if not choices:cause='no_feasible_insertion';break
            _,i,(_,k,pos),count=max(choices,key=lambda x:(x[0],-x[1]))
            plan[k].insert(pos,i);missing.remove(i);events.append({'customer':i,'vehicle':k,'position':pos,'feasible_options':count})
        covered=len(all_ids)-len(missing)
        completed=not missing;distance=sum(assess(r,data)['distance'] for r in plan)
        attempts.append({'restart':restart,'mode':'insert_into_existing_prefix' if restart==0 else 'global_classical_replan',
            'completed':completed,'covered':covered,'remaining':sorted(missing),'distance_ticks':distance,
            'failure_cause':cause,'insertions':events,'routes':plan})
        if completed and (best is None or distance<best[0]):best=(distance,plan,restart)
    return ([list(r) for r in routes] if best is None else best[1]),{
        'method':'CLASSICAL regret insertion/replanning, NOT QUBO',
        'repair_invocations':1,'internal_attempts':len(attempts),'seconds':time.perf_counter()-started,
        'succeeded':best is not None,'selected_restart':None if best is None else best[2],
        'timed_out':time.perf_counter()-started>=config['repair_seconds'],'attempts':attempts}
