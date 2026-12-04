"""Candidate screening, independent of the legacy acceptance validator."""
from collections import Counter

CAPACITY=37000
SHIFT=2880000


def route_distance(data, route):
    ids=[0]+list(route)+[0]
    return sum(data.distance[a][b] for a,b in zip(ids,ids[1:]))


def simulate_route(data, route):
    """Exact integer centiseconds/cm; a later depot departure cannot help feasibility.

    Waiting is allowed at each customer. Starting at 08:00 and greedily waiting
    gives earliest service times; with ordinary windows, later starts cannot
    rescue a missed upper bound. All loads start with this route's deliveries.
    """
    initial=sum(data.nodes[i].weight for i in route if data.nodes[i].kind=='Delivery')
    pickups=sum(data.nodes[i].weight for i in route if data.nodes[i].kind=='Pickup')
    errors=[]
    if initial>CAPACITY or pickups>CAPACITY: errors.append('total_capacity')
    load=initial;peak=load;time=0;previous=0;pickup_phase=False;stops=[]
    for i in route:
        n=data.nodes[i]
        arrival=time+data.time[previous][i]
        start=max(arrival,n.ready);waiting=start-arrival;time=start+n.service
        before=load
        if n.kind=='Delivery':
            if pickup_phase: errors.append('delivery_after_pickup')
            load-=n.weight
        else:
            pickup_phase=True;load+=n.weight
        if not 0<=before<=CAPACITY or not 0<=load<=CAPACITY: errors.append('physical_capacity')
        if not n.ready<=start<=n.due: errors.append('time_window')
        if time>SHIFT: errors.append('working_hours')
        peak=max(peak,before,load)
        stops.append(dict(i=i,arrival=arrival,start=start,end=time,waiting=waiting,load_before=before,load_after=load))
        previous=i
    returned=time+data.time[previous][0]
    if returned>SHIFT: errors.append('depot_return')
    return dict(valid=not errors,errors=sorted(set(errors)),distance=route_distance(data,route),
                stops=stops,initial=initial,pickups=pickups,peak=peak,return_time=returned)


def check_plan(data,routes):
    profiles=[simulate_route(data,r) for r in routes]
    coverage=Counter(i for r in routes for i in r)==Counter(range(1,len(data.nodes)))
    return dict(valid=coverage and all(p['valid'] for p in profiles),coverage=coverage,profiles=profiles,
                distance=sum(p['distance'] for p in profiles))


def active_nodes(profiles, left, right):
    """Half open, except the final endpoint 16:00 is included."""
    return {s['i'] for p in profiles for s in p['stops']
            if left<=s['start']<right or (right==SHIFT and s['start']==right)}
