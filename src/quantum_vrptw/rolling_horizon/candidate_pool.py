"""Window-anchored broad moves; safe whole-route independence is unchanged."""
from collections import Counter
from itertools import combinations
from .bridge import simulate_route,fingerprint,old_moves


def proposals(routes,active,mode,cfg):
    if mode=='legacy':
        yield from old_moves.proposals(routes,active);return
    positions=[(k,p,i) for k,r in enumerate(routes) for p,i in enumerate(r)]
    for k,p,i in positions:
        if i not in active:continue
        for target,r in enumerate(routes):
            dest=list(r)
            if target==k:dest.pop(p)
            for q in range(len(dest)+1):
                patch={k:list(routes[k])};patch[k].pop(p)
                if target!=k:patch[target]=list(r)
                patch[target].insert(q,i)
                yield 'relocate',dict(customer=i,source=k,p=p,target=target,q=q),patch
    for (k,p,i),(l,q,j) in combinations(positions,2):
        if i not in active and j not in active:continue
        patch={k:list(routes[k]),l:list(routes[l])};patch[k][p],patch[l][q]=j,i
        yield 'swap',dict(customers=[i,j],vehicles=[k,l],positions=[p,q]),patch
    for k,r in enumerate(routes):
        for a in range(len(r)):
            for length in range(2,cfg['max_2opt_length']+1):
                b=a+length
                if b>len(r) or not active.intersection(r[a:b]):continue
                new=list(r);new[a:b]=reversed(new[a:b])
                yield '2opt',dict(vehicle=k,a=a,b=b,customers=r[a:b]),{k:new}
    if mode=='basic':return
    # Chains are atomic compound changes; their true joint delta is calculated.
    for k,r in enumerate(routes):
        for a in range(len(r)):
            for length in cfg['block_lengths']:
                b=a+length
                if b>len(r) or not active.intersection(r[a:b]):continue
                block=r[a:b]
                for target,dest in enumerate(routes):
                    reduced=list(dest) if target!=k else r[:a]+r[b:]
                    for q in range(len(reduced)+1):
                        patch={k:r[:a]+r[b:]}
                        patch[target]=reduced[:q]+block+reduced[q:]
                        yield 'block_relocate',dict(source=k,a=a,b=b,target=target,q=q,customers=block),patch
    segments=[]
    for r in routes:
        segments.append([(a,a+length,bool(active.intersection(r[a:a+length])))
            for a in range(len(r)) for length in range(1,cfg['exchange_max_length']+1) if a+length<=len(r)])
    for k,l in combinations(range(len(routes)),2):
        r,s=routes[k],routes[l]
        for a,b,act in segments[k]:
            for c,d,other in segments[l]:
                if not (act or other):continue
                yield 'segment_exchange',dict(vehicles=[k,l],cuts=[a,b,c,d],customers=[r[a:b],s[c:d]]),{
                    k:r[:a]+s[c:d]+r[b:],l:s[:c]+r[a:b]+s[d:]}
        for a in range(len(r)+1):
            if len(r)-a>cfg['tail_max_length']:continue
            for b in range(len(s)+1):
                if len(s)-b>cfg['tail_max_length']:continue
                anchors=r[max(0,a-1):a+1]+s[max(0,b-1):b+1]
                if not active.intersection(anchors):continue
                yield 'tail_exchange',dict(vehicles=[k,l],cuts=[a,b]),{k:r[:a]+s[b:],l:s[:b]+r[a:]}


def regions(move,routes,size):
    """Original route regions touched by changed DIRECTED arc endpoints."""
    index={i:100*k+p//size for k,r in enumerate(routes) for p,i in enumerate(r)}
    affected=set()
    for k,new in move['patch'].items():
        old=[0]+routes[int(k)]+[0];new=[0]+new+[0]
        changed=set(zip(old,old[1:]))^set(zip(new,new[1:]))
        for a,b in changed:affected.update(i for i in (a,b) if i)
    return sorted({index[i] for i in affected})


def choose(best,cap,selector):
    order=lambda m:(m['delta_units'],m['kind'],repr(m['description']))
    if selector=='gain':return sorted(best,key=order)[:cap]
    # First strongest impact, then novel route regions/vehicles, then true gain.
    remaining=sorted(best,key=order);selected=[];covered=set();vehicles=0
    while remaining and len(selected)<cap:
        if not selected:m=remaining[0]
        else:m=min(remaining,key=lambda m:(-len(set(m['regions'])-covered),
                -(m['mask'] & ~vehicles).bit_count(),*order(m)))
        selected.append(m);remaining.remove(m);covered.update(m['regions']);vehicles|=m['mask']
    return selected


def generate(data,routes,profiles,active,cap,selector,mode,cfg):
    counts=Counter();by_type={k:Counter() for k in ['relocate','swap','2opt','block_relocate','segment_exchange','tail_exchange']}
    seen=set();improving=[];invalid_reasons=Counter();invalid_examples=[]
    for kind,description,patch in proposals(routes,active,mode,cfg):
        counts['enumerated']+=1;by_type[kind]['enumerated']+=1
        patch={k:r for k,r in patch.items() if r!=routes[k]}
        if not patch:
            counts['no_change']+=1;by_type[kind]['no_change']+=1;continue
        key=(kind,tuple((k,tuple(r)) for k,r in sorted(patch.items())))
        if key in seen:
            counts['duplicate_same_type']+=1;by_type[kind]['duplicate_same_type']+=1;continue
        seen.add(key)
        # True asymmetric distance screen. Positive deltas are NOT called feasible.
        delta=0
        for k,r in patch.items():
            nodes=[0]+r+[0]
            delta+=sum(data.distance[a][b] for a,b in zip(nodes,nodes[1:]))-profiles[k]['distance']
        if delta>=0:
            counts['nonnegative_distance_not_validated']+=1;by_type[kind]['nonnegative_distance_not_validated']+=1;continue
        counts['negative_distance_candidates']+=1;by_type[kind]['negative_distance_candidates']+=1
        simulations={k:simulate_route(data,r) for k,r in patch.items()}
        errors=sorted({e for p in simulations.values() for e in p['errors']})
        if errors:
            counts['invalid_negative_candidates']+=1;by_type[kind]['invalid_negative_candidates']+=1
            invalid_reasons.update(errors)
            if len(invalid_examples)<20:invalid_examples.append(dict(kind=kind,description=description,reasons=errors))
            continue
        counts['feasible_improving']+=1;by_type[kind]['feasible_improving']+=1
        mask=sum(1<<k for k in patch)
        improving.append(dict(kind=kind,description=description,mask=mask,delta_units=delta,
            patch={str(k):r for k,r in patch.items()}))
    order=lambda m:(m['delta_units'],m['kind'],repr(m['description']))
    best={}
    for m in sorted(improving,key=order):best.setdefault(m['mask'],m)
    full=sorted(best.values(),key=order)
    for m in full:m['regions']=regions(m,routes,cfg['region_size'])
    selected=choose(full,cap,selector)
    counts['dominated_same_mask']=len(improving)-len(full)
    counts['before_cap']=len(full);counts['cap_discarded']=len(full)-len(selected);counts['kept']=len(selected)
    return dict(moves=selected,all_best=full,counts=dict(counts),by_type={k:dict(v) for k,v in by_type.items()},
        invalid_reason_counts=dict(invalid_reasons),invalid_examples=invalid_examples,
        feasible_improving_fingerprint=fingerprint(improving))


def apply(routes,moves):
    output=[list(r) for r in routes];mask=0
    for m in moves:
        if mask&m['mask']:raise ValueError('Conflicting route patches: refusing to add effects')
        mask|=m['mask']
        for k,r in m['patch'].items():output[int(k)]=list(r)
    return output
