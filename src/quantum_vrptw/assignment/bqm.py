"""Four separately built QUBO components; BINARY squares expanded exactly."""
import itertools
import dimod


def x(i,k):
    return f'x:{i}:{k}'


def slack_weights(capacity):
    # Powers sum to 2^m-1 <= C; bounded last bit covers remainder without
    # exceeding C. Last weight <= previous reachable max+1 => no integer gaps.
    m=(capacity+1).bit_length()-1
    weights=[1<<b for b in range(m)]
    remainder=capacity-sum(weights)
    if remainder:
        weights.append(remainder)
    return weights


def z(kind,k,b):
    return f's:{kind}:{k}:{b}'


def square(coefficients,target,penalty):
    model=dimod.BinaryQuadraticModel({}, {},penalty*target*target,dimod.BINARY)
    for v,a in coefficients.items():
        model.add_linear(v,penalty*(a*a-2*target*a))
    for (u,a),(v,b) in itertools.combinations(coefficients.items(),2):
        model.add_quadratic(u,v,2*penalty*a*b)
    return model


def one_hot(customers,vehicles,penalty):
    model=dimod.BinaryQuadraticModel.empty(dimod.BINARY)
    for n in customers:
        model.update(square({x(n['id'],k):1 for k in range(vehicles)},1,penalty))
    return model


def capacity(customers,vehicles,cap,penalty):
    model=dimod.BinaryQuadraticModel.empty(dimod.BINARY)
    weights=slack_weights(cap)
    for kind in ('Delivery','Pickup'):
        for k in range(vehicles):
            coeff={x(n['id'],k):n['weight'] for n in customers if n['kind']==kind}
            coeff.update({z(kind,k,b):w for b,w in enumerate(weights)})
            model.update(square(coeff,cap,penalty))
    return model


def incompatibility(pairs,vehicles,penalty):
    model=dimod.BinaryQuadraticModel.empty(dimod.BINARY)
    for p in pairs:
        if p['incompatible']:
            for k in range(vehicles):
                model.add_quadratic(x(p['i'],k),x(p['j'],k),penalty)
    return model


def geographic(data,vehicles,weight):
    # Mean of two directed distances is used ONLY for this approximate
    # clustering score. Original distance/time matrices are never modified.
    pairs=list(itertools.combinations(data['customers'],2))
    scale=max((data['distance'][a['id']][b['id']]+data['distance'][b['id']][a['id']] for a,b in pairs),default=1) or 1
    costs={(a['id'],b['id']):(data['distance'][a['id']][b['id']]+data['distance'][b['id']][a['id']])/scale for a,b in pairs}
    model=dimod.BinaryQuadraticModel.empty(dimod.BINARY)
    for (i,j),c in costs.items():
        for k in range(vehicles):
            model.add_quadratic(x(i,k),x(j,k),weight*c)
    return model,costs


def build(data,vehicles,config,pairs):
    p=config['penalties']
    components={'one_hot':one_hot(data['customers'],vehicles,p['one_hot']),
        'capacity':capacity(data['customers'],vehicles,config['capacity_lbs'],p['capacity']),
        'incompatible':incompatibility(pairs,vehicles,p['incompatible'])}
    components['objective'],costs=geographic(data,vehicles,config['objective_weight'])
    total=dimod.BinaryQuadraticModel.empty(dimod.BINARY)
    for model in components.values():
        total.update(model)
    return total,components,costs


def direct_components(sample,data,vehicles,config,pairs,costs):
    p=config['penalties']; cap=config['capacity_lbs']; weights=slack_weights(cap)
    one=sum((sum(sample[x(n['id'],k)] for k in range(vehicles))-1)**2 for n in data['customers'])
    capacity_residuals=[]
    for kind in ('Delivery','Pickup'):
        for k in range(vehicles):
            load=sum(n['weight']*sample[x(n['id'],k)] for n in data['customers'] if n['kind']==kind)
            slack=sum(w*sample[z(kind,k,b)] for b,w in enumerate(weights))
            capacity_residuals.append(load+slack-cap)
    conflict=sum(sample[x(q['i'],k)]*sample[x(q['j'],k)] for q in pairs if q['incompatible'] for k in range(vehicles))
    objective=config['objective_weight']*sum(c*sample[x(i,k)]*sample[x(j,k)] for (i,j),c in costs.items() for k in range(vehicles))
    return {'one_hot':p['one_hot']*one,'capacity':p['capacity']*sum(r*r for r in capacity_residuals),
        'incompatible':p['incompatible']*conflict,'objective':objective,
        'capacity_equality_nonzero_count':sum(r!=0 for r in capacity_residuals)}
