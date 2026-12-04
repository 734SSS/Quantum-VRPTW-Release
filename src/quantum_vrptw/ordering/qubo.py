"""Position QUBO, and an exact finite-resolution time-window extension."""
import itertools
import dimod


def y(i,p):return f'y:{i}:{p}'
def edge(i,j,p):return f'z:{i}:{j}:{p}'


def weights(cap):
    if cap==0:return []
    m=(cap+1).bit_length()-1;result=[1<<b for b in range(m)];rest=cap-sum(result)
    return result+([rest] if rest else [])


def square(coeff,target):
    result=dimod.BinaryQuadraticModel({}, {},target*target,dimod.BINARY)
    for v,a in coeff.items():result.add_linear(v,a*a-2*target*a)
    for (u,a),(v,b) in itertools.combinations(coeff.items(),2):result.add_quadratic(u,v,2*a*b)
    return result


def add(coeff,var,value):coeff[var]=coeff.get(var,0)+value


def build(data,ids,config,full_time=False,horizon=2880000):
    n=len(ids);rows=[];columns=[];time_constraints=[];products=[]
    model=dimod.BinaryQuadraticModel.empty(dimod.BINARY)
    for i in ids:
        coeff={y(i,p):1 for p in range(n)};rows.append(coeff);model.update(config['position_penalty']*square(coeff,1))
    for p in range(n):
        coeff={y(i,p):1 for i in ids};columns.append(coeff);model.update(config['position_penalty']*square(coeff,1))
    objective=dimod.BinaryQuadraticModel.empty(dimod.BINARY);scale=config['distance_scale_ticks']
    for i in ids:
        objective.add_linear(y(i,0),data.distance[0][i]/scale);objective.add_linear(y(i,n-1),data.distance[i][0]/scale)
    for p in range(n-1):
        for i in ids:
            for j in ids:
                if i!=j:objective.add_quadratic(y(i,p),y(j,p+1),data.distance[i][j]/scale)
    model.update(objective)
    backhaul=[]
    for i in ids:
        if data.nodes[i].kind!='Delivery':continue
        for j in ids:
            if data.nodes[j].kind!='Pickup':continue
            for p in range(n):
                for q in range(p):
                    backhaul.append((y(i,p),y(j,q)));model.add_quadratic(y(i,p),y(j,q),config['backhaul_penalty'])
    encoded={};w=weights(horizon)
    if full_time:
        for p in range(n):
            for kind in ['T','W','L','U']:encoded[f'{kind}:{p}']={f'{kind}:{p}:{b}':a for b,a in enumerate(w)}
        encoded['R']={f'R:{b}':a for b,a in enumerate(w)}
        for p in range(n-1):
            for i in ids:
                for j in ids:
                    if i==j:continue
                    a,b,z=y(i,p),y(j,p+1),edge(i,j,p);products.append((a,b,z))
                    lam=config['and_penalty']
                    model.add_quadratic(a,b,lam);model.add_quadratic(a,z,-2*lam);model.add_quadratic(b,z,-2*lam);model.add_linear(z,3*lam)
        for p in range(n):
            coeff=dict(encoded[f'T:{p}'])
            if p==0:
                for i in ids:add(coeff,y(i,0),-data.time[0][i])
            else:
                for v,a in encoded[f'T:{p-1}'].items():add(coeff,v,-a)
                for i in ids:add(coeff,y(i,p-1),-data.nodes[i].service)
                for i in ids:
                    for j in ids:
                        if i!=j:add(coeff,edge(i,j,p-1),-data.time[i][j])
            for v,a in encoded[f'W:{p}'].items():add(coeff,v,-a)
            time_constraints.append({'label':f'travel_service_wait_{p}','coeff':coeff,'target':0})
            coeff=dict(encoded[f'T:{p}'])
            for i in ids:add(coeff,y(i,p),-data.nodes[i].ready)
            for v,a in encoded[f'L:{p}'].items():add(coeff,v,-a)
            time_constraints.append({'label':f'window_lower_{p}','coeff':coeff,'target':0})
            coeff={v:-a for v,a in encoded[f'T:{p}'].items()}
            for i in ids:add(coeff,y(i,p),data.nodes[i].due)
            for v,a in encoded[f'U:{p}'].items():add(coeff,v,-a)
            time_constraints.append({'label':f'window_upper_{p}','coeff':coeff,'target':0})
        coeff=dict(encoded[f'T:{n-1}'])
        for i in ids:add(coeff,y(i,n-1),data.nodes[i].service+data.time[i][0])
        coeff.update(encoded['R']);time_constraints.append({'label':'shift_return','coeff':coeff,'target':horizon})
        for c in time_constraints:model.update(config['time_penalty']*square(c['coeff'],c['target']))
    metadata={'ids':ids,'horizon':horizon,'rows':rows,'columns':columns,'products':products,'encoded':encoded,
        'time_constraints':time_constraints,'backhaul':backhaul,'config':config,'full_time':full_time}
    return model,objective,metadata


def components(sample,objective,meta):
    # dimod samples may contain numpy.int8; promote BEFORE any arithmetic.
    sample={v:int(b) for v,b in sample.items()}
    cfg=meta['config']
    row=sum((sum(sample[v] for v in c)-1)**2 for c in meta['rows'])
    col=sum((sum(sample[v] for v in c)-1)**2 for c in meta['columns'])
    back=sum(sample[a]*sample[b] for a,b in meta['backhaul'])
    ands=sum(sample[a]*sample[b]-2*(sample[a]+sample[b])*sample[z]+3*sample[z] for a,b,z in meta['products'])
    residuals=[sum(a*sample[v] for v,a in c['coeff'].items())-c['target'] for c in meta['time_constraints']]
    # objective has no large penalty offset: stable distance evaluation.
    cost=float(objective.energy(sample))
    return {'row_violations':row,'column_violations':col,'backhaul_violations':back,'product_violations':ands,
        'time_equality_violation_count':sum(r!=0 for r in residuals),'objective_scaled':cost,
        'energy_direct':cfg['position_penalty']*(row+col)+cfg['backhaul_penalty']*back+cfg['and_penalty']*ands+cfg['time_penalty']*sum(r*r for r in residuals)+cost,
        'qubo_constraints_passed':row==col==back==ands==0 and not any(residuals)}


def decode(sample,meta):
    if any(sum(sample[v] for v in c)!=1 for c in meta['rows']+meta['columns']):return None
    return [next(i for i in meta['ids'] if sample[y(i,p)]) for p in range(len(meta['ids']))]


def permutation_sample(order,model):
    return {str(v):int(v.startswith('y:') and order[int(v.split(':')[2])]==int(v.split(':')[1])) for v in model.variables}


def encode_integer(value,coeff):
    if value<0 or value>sum(coeff.values()):raise ValueError('Time/slack value outside exact range')
    result={v:0 for v in coeff};items=list(coeff.items())
    if not items:return result
    if value>sum(a for _,a in items[:-1]):result[items[-1][0]]=1;value-=items[-1][1]
    for v,a in reversed(items[:-1]):
        if value>=a:result[v]=1;value-=a
    assert value==0
    return result


def encode_route(order,model,meta,data):
    result=permutation_sample(order,model);depart=0;prev=0
    for p,i in enumerate(order):
        n=data.nodes[i];arrival=depart+data.time[prev][i];start=max(arrival,n.ready)
        for label,value in [(f'T:{p}',start),(f'W:{p}',start-arrival),(f'L:{p}',start-n.ready),(f'U:{p}',n.due-start)]:
            result.update(encode_integer(value,meta['encoded'][label]))
        depart=start+n.service;prev=i
    result.update(encode_integer(meta['horizon']-depart-data.time[prev][0],meta['encoded']['R']))
    for a,b,z in meta['products']:result[z]=result[a]*result[b]
    return result


def stats(model,meta):
    n=len(meta['ids']);L=len(weights(meta['horizon']))
    return {'customers':n,'position_bits':n*n,'product_auxiliary_bits':n*(n-1)**2 if meta['full_time'] else 0,
        'time_bits':n*L if meta['full_time'] else 0,'waiting_bits':n*L if meta['full_time'] else 0,
        'window_slack_bits':2*n*L if meta['full_time'] else 0,'return_slack_bits':L if meta['full_time'] else 0,
        'total_binary_variables':len(model.variables),'linear_terms':sum(a!=0 for a in model.linear.values()),
        'quadratic_terms':sum(a!=0 for a in model.quadratic.values()),'stored_quadratic_terms':len(model.quadratic),
        'time_resolution_seconds':0.01 if meta['horizon']==2880000 else 1,
        'model_label':'exact_time_window_QUBO' if meta['full_time'] else 'HYBRID: time windows validated OUTSIDE QUBO'}
