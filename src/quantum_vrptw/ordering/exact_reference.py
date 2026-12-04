"""Finite exact feasibility DP and complete backhaul-order enumeration."""
import itertools
import math
import time
from .common import save,table,checked_routes,export_routes


def simulate(ids,data):
    departed=0;prev=0;distance=0;violations=[];starts={}
    for i in ids:
        n=data.nodes[i];arrived=departed+data.time[prev][i];started=max(arrived,n.ready)
        starts[i]=started
        if started>n.due:violations.append({'node':i,'service_start':started,'due':n.due})
        departed=started+n.service;distance+=data.distance[prev][i];prev=i
    departed+=data.time[prev][0];distance+=data.distance[prev][0]
    if departed>2880000:violations.append({'shift_return':departed,'limit':2880000})
    return not violations,distance,departed,violations,starts


def certify(data,fixed,groups,clean_ids,out):
    records=[];combined=[]
    for k,ids in groups.items():
        start=time.perf_counter();n=len(ids);dp={(0,-1):0}
        for mask in range(1<<n):
            for last in range(-1,n):
                if (mask,last) not in dp:continue
                prev=0 if last<0 else ids[last];departed=dp[mask,last]
                for j,i in enumerate(ids):
                    if mask>>j&1:continue
                    if prev and data.nodes[prev].kind=='Pickup' and data.nodes[i].kind=='Delivery':continue
                    n_i=data.nodes[i];started=max(departed+data.time[prev][i],n_i.ready);end=started+n_i.service
                    if started>n_i.due or end>2880000:continue
                    key=(mask|1<<j,j);dp[key]=min(dp.get(key,10**30),end)
        terminals=[depart+data.time[ids[last]][0] for (mask,last),depart in dp.items() if mask==(1<<n)-1 and last>=0 and depart+data.time[ids[last]][0]<=2880000]
        deliveries=[i for i in ids if data.nodes[i].kind=='Delivery'];pickups=[i for i in ids if data.nodes[i].kind=='Pickup']
        capacity_passed=all(sum(data.nodes[i].weight for i in ids if data.nodes[i].kind==t)<=37000 for t in ('Delivery','Pickup'))
        total=math.factorial(len(deliveries))*math.factorial(len(pickups));valid_count=0;best=None;fail_rows=[];min_starts={i:10**30 for i in ids}
        for d in itertools.permutations(deliveries):
            for p in itertools.permutations(pickups):
                order=list(d+p);ok,dist,returned,violations,starts=simulate(order,data)
                for i,s in starts.items():min_starts[i]=min(min_starts[i],s)
                if ok and capacity_passed:
                    valid_count+=1
                    if best is None or dist<best[0]:best=(dist,order,returned)
                elif not terminals:
                    fail_rows.append({'order_clean_ids':[clean_ids[i] for i in order],'violations':violations,'return_ticks':returned})
        assert bool(terminals)==bool(valid_count), 'Independent enumeration disagrees with earliest-time DP'
        if best:combined.append((k,[0]+best[1]+[0]))
        record={'vehicle':k,'customers':n,'clean_ids':[clean_ids[i] for i in ids],
            'delivery_count':len(deliveries),'pickup_count':len(pickups),'dp_labels':len(dp),
            'orders_exhaustively_checked':total,'feasible_orders':valid_count,'capacity_passed':capacity_passed,
            'exact_time_feasible':bool(terminals),'infeasibility_proved':not bool(terminals),
            'minimum_possible_service_starts':{str(clean_ids[i]):s for i,s in min_starts.items()},
            'individual_deadline_lower_bound_certificates':[{'clean_id':clean_ids[i],'minimum_start_over_ALL_backhaul_orders':min_starts[i],'due_ticks':data.nodes[i].due} for i in ids if min_starts[i]>data.nodes[i].due],
            'best_valid_distance_metres':None if best is None else best[0]/100,
            'best_clean_order':None if best is None else [0]+[clean_ids[i] for i in best[1]]+[0],
            'seconds':time.perf_counter()-start,'proof_scope':'Exact for this fixed assignment, directed input matrices and stated service-start windows.'}
        save(out/f'vehicle_{k}.json',record)
        if fail_rows:save(out/f'vehicle_{k}_all_failed_orders.json',fail_rows)
        records.append(record)
    all_feasible=all(r['exact_time_feasible'] and r['capacity_passed'] for r in records)
    if all_feasible:
        solution,checked=checked_routes(data,combined,fixed,clean_ids);assert checked['valid']
        export_routes(out,solution);save(out/'validation.json',checked)
    save(out/'summary.json',{'method':'exact independent DP + full backhaul-order enumeration, NOT QUBO or OR-Tools',
        'all_vehicles_feasible':all_feasible,'vehicles':records,
        'valid_total_distance_metres':sum(r['best_valid_distance_metres'] for r in records) if all_feasible else None})
    return records
