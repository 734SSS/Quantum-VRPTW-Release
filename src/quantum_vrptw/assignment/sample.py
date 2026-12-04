"""Exact assignment/slack encoding reused from phase 3A.1."""
from .bqm import x,z,slack_weights
from .initialization import encode_slack

def assignment_sample(assignment,data,vehicles,cap=37000):
    result={x(n['id'],k):int(assignment[n['id']]==k) for n in data['customers'] for k in range(vehicles)}
    weights=slack_weights(cap)
    for kind in ('Delivery','Pickup'):
        for k in range(vehicles):
            load=sum(n['weight'] for n in data['customers'] if n['kind']==kind and assignment[n['id']]==k)
            for b,bit in enumerate(encode_slack(cap-load,weights)):result[z(kind,k,b)]=bit
    return result
