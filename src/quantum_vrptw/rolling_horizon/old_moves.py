"""Pure feasible relocate/swap/2opt proposals, with whole-route resource masks."""
from collections import Counter
from itertools import combinations
from .simulation import simulate_route


def proposals(routes, active):
    positions=[(k,p,i) for k,r in enumerate(routes) for p,i in enumerate(r) if i in active]
    # Relocate: insertion index refers to the destination AFTER removal.
    for k,p,i in positions:
        for target,r in enumerate(routes):
            dest=list(r)
            if target==k: dest.pop(p)
            for q in range(len(dest)+1):
                if dest and not ((q and dest[q-1] in active) or (q<len(dest) and dest[q] in active)):
                    continue
                patch={k:list(routes[k])}
                patch[k].pop(p)
                if target!=k: patch[target]=list(r)
                patch[target].insert(q,i)
                yield 'relocate',dict(customer=i,source=k,source_position=p,target=target,target_position=q),patch
    for (k,p,i),(l,q,j) in combinations(positions,2):
        patch={k:list(routes[k]),l:list(routes[l])}
        patch[k][p],patch[l][q]=j,i
        yield 'swap',dict(customers=[i,j],vehicles=[k,l],positions=[p,q]),patch
    for k,route in enumerate(routes):
        for a in range(len(route)):
            for b in range(a+1,len(route)):
                if all(i in active for i in route[a:b+1]):
                    new=list(route);new[a:b+1]=reversed(new[a:b+1])
                    yield '2opt',dict(vehicle=k,start=a,end=b,customers=route[a:b+1]),{k:new}


def generate(data,routes,profiles,active,cap):
    stats=Counter();by_type={name:Counter() for name in ['relocate','swap','2opt']}
    invalid=[];feasible=[];seen=set()
    for kind,description,patch in proposals(routes,active):
        stats['enumerated']+=1;by_type[kind]['enumerated']+=1
        patch={k:r for k,r in patch.items() if r!=routes[k]}
        if not patch:
            stats['no_change']+=1;by_type[kind]['no_change']+=1;continue
        key=(kind,tuple((k,tuple(r)) for k,r in sorted(patch.items())))
        if key in seen:
            stats['duplicate_same_type']+=1;by_type[kind]['duplicate_same_type']+=1;continue
        seen.add(key)
        simulations={k:simulate_route(data,r) for k,r in patch.items()}
        errors=sorted({e for s in simulations.values() for e in s['errors']})
        if errors:
            stats['invalid']+=1;by_type[kind]['invalid']+=1
            invalid.append(dict(kind=kind,description=description,reasons=errors))
            continue
        stats['feasible']+=1;by_type[kind]['feasible']+=1
        delta=sum(simulations[k]['distance']-profiles[k]['distance'] for k in patch)
        if delta>=0:
            stats['non_improving']+=1;by_type[kind]['non_improving']+=1;continue
        stats['improving']+=1;by_type[kind]['improving']+=1
        mask=sum(1<<k for k in patch)
        feasible.append(dict(kind=kind,description=description,mask=mask,delta_units=delta,
            patch={str(k):r for k,r in patch.items()}))
    # Identical affected-route masks have identical conflict neighbourhoods.
    # Keep their best representative: exact lossless dominance for THIS model.
    def order(m): return (m['delta_units'],m['kind'],repr(m['description']))
    masked={}
    for m in sorted(feasible,key=order): masked.setdefault(m['mask'],m)
    all_masked=sorted(masked.values(),key=order)
    kept=all_masked[:cap]
    for i,m in enumerate(kept): m['id']=i
    stats['dominated_same_mask']=len(feasible)-len(all_masked)
    stats['before_cap']=len(all_masked);stats['cap_discarded']=max(0,len(all_masked)-cap)
    stats['kept']=len(kept)
    return dict(moves=kept,all_mask_best=all_masked,counts=dict(stats),
        by_type={k:dict(v) for k,v in by_type.items()},invalid_moves=invalid,
        all_feasible_improving=feasible)


def apply(routes,moves):
    output=[list(r) for r in routes];used=0
    for move in moves:
        if used & move['mask']: raise ValueError('Conflicting whole-route patches')
        used |= move['mask']
        for k,r in move['patch'].items(): output[int(k)]=list(r)
    return output
