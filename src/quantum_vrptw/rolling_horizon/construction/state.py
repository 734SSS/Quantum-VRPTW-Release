"""Asynchronous append-only planning states; no real-world execution clock."""
from dataclasses import dataclass,replace,asdict


@dataclass(frozen=True)
class Vehicle:
    route: tuple=()
    node: int=0
    time: int=0
    delivery: int=0
    pickup: int=0
    phase: str='Delivery'
    distance: int=0


def evaluate_edge(state,i,data):
    n=data.nodes[i];reasons=[]
    arrival=state.time+data.time[state.node][i];start=max(arrival,n.ready);end=start+n.service
    if state.phase=='Pickup' and n.kind=='Delivery':reasons.append('delivery_after_pickup')
    if (state.delivery if n.kind=='Delivery' else state.pickup)+n.weight>37000:reasons.append('capacity')
    if start>n.due:reasons.append('window')
    if end+data.time[i][0]>2880000:reasons.append('shift_return')
    return {'i':i,'arrival':arrival,'service_start':start,'service_end':end,'waiting':start-arrival,
        'delta_distance':data.distance[state.node][i]+data.distance[i][0]-data.distance[state.node][0],
        'feasible':not reasons,'reasons':reasons}


def append(state,i,data):
    edge=evaluate_edge(state,i,data)
    if not edge['feasible']:raise ValueError(f'Infeasible append {i}: {edge["reasons"]}')
    n=data.nodes[i]
    return Vehicle(state.route+(i,),i,edge['service_end'],state.delivery+(n.weight if n.kind=='Delivery' else 0),
        state.pickup+(n.weight if n.kind=='Pickup' else 0),'Pickup' if n.kind=='Pickup' else state.phase,
        state.distance+data.distance[state.node][i])


def coverage(states,pool,data):
    return {i:[k for k,s in enumerate(states) if evaluate_edge(s,i,data)['feasible']] for i in pool}


def delivery_capacity_ok(states,pool,data):
    needed=sum(data.nodes[i].weight for i in pool if data.nodes[i].kind=='Delivery')
    return sum(37000-s.delivery for s in states if s.phase=='Delivery')>=needed


def candidates(states,pool,data,tau,config,variant):
    H=int(config['horizon_seconds']*100);weights=config['weights'][variant];denom=max(max(r) for r in data.distance) or 1
    cover=coverage(states,pool,data);edges=[];excluded=[];future_count=len(pool)-1
    for k,state in enumerate(states):
        for i in sorted(pool):
            edge=evaluate_edge(state,i,data)
            if not edge['feasible']:
                excluded.append({'i':i,'k':k,'reasons':edge['reasons']});continue
            risk=0
            if variant=='lookahead':
                next_state=append(state,i,data);after=list(states);after[k]=next_state;remaining=pool-{i}
                lost=[j for j in remaining if k in cover[j] and not evaluate_edge(next_state,j,data)['feasible']]
                stranded=[j for j in lost if cover[j]==[k]]
                if stranded or not delivery_capacity_ok(after,remaining,data):
                    excluded.append({'i':i,'k':k,'reasons':['lookahead_stranding' if stranded else 'delivery_capacity_reserve'],'stranded':stranded});continue
                risk=len(lost)/max(1,future_count)
            urgency=H/(H+max(0,data.nodes[i].due-edge['service_start']))
            pickup=int(data.nodes[i].kind=='Pickup' and state.phase=='Delivery' and any(data.nodes[j].kind=='Delivery' for j in pool if j!=i))
            parts={'distance':weights['distance']*edge['delta_distance']/denom,'urgency':-weights['urgency']*urgency,
                'waiting':weights['waiting']*edge['waiting']/H,'future':weights['future']*risk,'pickup':weights['pickup']*pickup}
            edges.append(dict(edge,k=k,cost=sum(parts.values()),cost_components=parts,in_active_horizon=edge['service_start']<=tau+H))
    return edges,excluded,cover


def apply_batch(states,pool,chosen,data,variant):
    states=list(states);pool=set(pool);committed=[];dropped=[]
    for edge in sorted(chosen,key=lambda e:(e['cost'],e['i'],e['k'])):
        i,k=edge['i'],edge['k'];proposal=list(states);proposal[k]=append(states[k],i,data);remaining=pool-{i}
        stranded=[j for j,ks in coverage(proposal,remaining,data).items() if not ks]
        if variant=='lookahead' and (stranded or not delivery_capacity_ok(proposal,remaining,data)):
            dropped.append({'i':i,'k':k,'reason':'joint_batch_stranding_or_delivery_capacity','stranded':stranded});continue
        states=proposal;pool=remaining;committed.append({'i':i,'k':k})
    return states,pool,committed,dropped


def snapshot(states):return [asdict(s) for s in states]
