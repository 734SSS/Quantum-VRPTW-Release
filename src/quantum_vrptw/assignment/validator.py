"""Independent assignment audit: no dimod, BQM builder, or solver imports."""
import heapq
import itertools



def independently_excluded(data):
    # Dijkstra per origin, independent of the model's Floyd-Warshall code.
    matrix=data['time']; size=len(matrix); shortest=[]
    for origin in range(size):
        dist=[float('inf')]*size;dist[origin]=0;queue=[(0,origin)]
        while queue:
            d,i=heapq.heappop(queue)
            if d!=dist[i]: continue
            for j,t in enumerate(matrix[i]):
                if d+t<dist[j]:
                    dist[j]=d+t;heapq.heappush(queue,(d+t,j))
        shortest.append(dist)
    excluded=set()
    for a,b in itertools.combinations(data['customers'],2):
        possible=False
        for first,last in ((a,b),(b,a)):
            if first['kind']=='Pickup' and last['kind']=='Delivery':continue
            s1=max(shortest[0][first['id']],first['ready'])
            s2=max(s1+first['service']+shortest[first['id']][last['id']],last['ready'])
            if s1<=first['due'] and s2<=last['due'] and s2+last['service']+shortest[last['id']][0]<=2880000:
                possible=True
        if not possible: excluded.add((a['id'],b['id']))
    return excluded


def validate(data,sample,vehicles,cap,expected_pairs=None):
    assigned={}; invalid=[]
    for n in data['customers']:
        values=[sample.get(f'x:{n["id"]}:{k}') for k in range(vehicles)]
        if any(v not in (0,1) for v in values):invalid.append(n['id'])
        assigned[n['id']]=[k for k,v in enumerate(values) if v==1]
    one=[i for i,ks in assigned.items() if len(ks)!=1]
    loads=[]
    for k in range(vehicles):
        loads.append({'vehicle':k,'delivery_lbs':sum(n['weight'] for n in data['customers'] if n['kind']=='Delivery' and k in assigned[n['id']]),
            'pickup_lbs':sum(n['weight'] for n in data['customers'] if n['kind']=='Pickup' and k in assigned[n['id']])})
    cap_violations=sum(v[field]>cap for v in loads for field in ('delivery_lbs','pickup_lbs'))
    excluded=independently_excluded(data)
    conflicts=[{'i':i,'j':j,'vehicle':k} for i,j in sorted(excluded) for k in set(assigned[i])&set(assigned[j])]
    agreement=expected_pairs is None or excluded=={(p['i'],p['j']) for p in expected_pairs if p['incompatible']}
    return {'assignment_constraints_passed':not (one or invalid or cap_violations or conflicts) and agreement,
        'one_hot_violation_count':len(one),'one_hot_violating_customers':one,'invalid_binary_customers':invalid,
        'capacity_violation_count':cap_violations,'vehicle_loads':loads,'incompatible_pair_violation_count':len(conflicts),
        'incompatible_pair_violations':conflicts,'independent_pair_set_agrees':agreement,
        'assignments':[{'customer_id':n['id'],'original_id':n['original_id'],'stop_type':n['kind'],
            'vehicles':assigned[n['id']],'vehicle':assigned[n['id']][0] if len(assigned[n['id']])==1 else None} for n in data['customers']],
        'full_route_time_feasible':None,
        'time_feasibility_note':'Visit order is not determined. Pair compatibility is necessary, not sufficient, for a whole route. No complete VRPTW feasibility claim.'}


