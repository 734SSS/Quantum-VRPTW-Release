"""Optional transparent constructive warm starts; no OR-Tools or route order."""
import random
from .bqm import x,z,slack_weights


def encode_slack(value,weights):
    bits=[0]*len(weights)
    # Pick bounded last bit if the powers alone cannot represent this value.
    if value>sum(weights[:-1]):
        bits[-1]=1; value-=weights[-1]
    for b in range(len(weights)-2,-1,-1):
        if weights[b]<=value:
            bits[b]=1; value-=weights[b]
    if value:
        raise ValueError('Unrepresentable slack')
    return bits


def construct(data,vehicles,config,pairs,seed):
    rng=random.Random(seed)
    conflicts={frozenset((p['i'],p['j'])) for p in pairs if p['incompatible']}
    cap=config['capacity_lbs']
    for attempt in range(config['constructive_attempts']):
        groups=[[] for _ in range(vehicles)]
        loads=[{'Delivery':0,'Pickup':0} for _ in range(vehicles)]
        # Capacity-first with seeded variability; this is assignment only.
        order=sorted(data['customers'],key=lambda n:n['weight']*(0.6+rng.random()),reverse=True)
        for n in order:
            choices=[k for k in range(vehicles) if loads[k][n['kind']]+n['weight']<=cap and all(frozenset((n['id'],i)) not in conflicts for i in groups[k])]
            if not choices:
                break
            k=rng.choice(choices)
            groups[k].append(n['id']); loads[k][n['kind']]+=n['weight']
        else:
            sample={x(n['id'],k):int(n['id'] in groups[k]) for n in data['customers'] for k in range(vehicles)}
            weights=slack_weights(cap)
            for kind in ('Delivery','Pickup'):
                for k in range(vehicles):
                    for b,bit in enumerate(encode_slack(cap-loads[k][kind],weights)):
                        sample[z(kind,k,b)]=bit
            return sample,attempt+1
    raise RuntimeError('No pair/capacity-feasible constructive warm assignment found; constraints unchanged')
