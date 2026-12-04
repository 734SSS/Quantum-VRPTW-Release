"""Exact fixed-sequence service domains and explicit window boundary semantics."""
from fractions import Fraction
from .bridge46 import SHIFT,active_nodes


def step_ticks(H_seconds,overlap):
    rho=Fraction(str(overlap));assert 0<=rho<1
    step=H_seconds*100*(1-rho)
    if step.denominator!=1:raise ValueError('Step must be exactly representable in centiseconds')
    return int(step)


def fixed_sequence_intervals(data,routes,profiles,horizon=SHIFT):
    """[earliest,latest] exact domains with fixed order, arbitrary waiting, fixed shift.

    Latest is tightened by every suffix service/travel/window and depot return.
    Capacity/backhaul are unaffected by time for an already feasible fixed order.
    """
    earliest={s['i']:s['start'] for p in profiles for s in p['stops']};domains={}
    for route in routes:
        next_start=horizon;next_node=0
        for i in reversed(route):
            n=data.nodes[i]
            latest=min(n.due,next_start-n.service-data.time[i][next_node])
            if earliest[i]>latest:raise ValueError('No feasible fixed-sequence service domain')
            domains[i]=(earliest[i],latest);next_start=latest;next_node=i
    return domains


def intersects(E,L,left,right,horizon=SHIFT):
    return L>=left and (E<right or (right==horizon and E==right))


def membership(data,routes,profiles,left,right,rule):
    if rule=='current':return active_nodes(profiles,left,right),None
    if rule!='interval':raise ValueError(rule)
    domains=fixed_sequence_intervals(data,routes,profiles)
    active={i for i,(E,L) in domains.items() if intersects(E,L,left,right)}
    return active,domains


def footprint(routes,patch):
    """Customer endpoints of changed DIRECTED arcs, separately per vehicle."""
    result=set()
    for k,new in patch.items():
        old=[0]+routes[int(k)]+[0];new=[0]+list(new)+[0]
        changed=set(zip(old,old[1:]))^set(zip(new,new[1:]))
        for a,b in changed:result.update(i for i in (a,b) if i)
    return result
