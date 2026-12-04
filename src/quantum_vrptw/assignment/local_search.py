"""Separate feasible relocate/swap descent; NOT simulated annealing."""
import itertools
import time
from .sample import assignment_sample,x


def descent(initial,data,vehicles,pairs,costs,seconds):
    started=time.perf_counter()
    assignment={n['id']:next(k for k in range(vehicles) if initial[x(n['id'],k)]) for n in data['customers']}
    nodes={n['id']:n for n in data['customers']}
    conflicts={frozenset((p['i'],p['j'])) for p in pairs if p['incompatible']}
    def c(i,j):return costs[tuple(sorted((i,j)))]
    def objective(a):return sum(value for (i,j),value in costs.items() if a[i]==a[j])
    initial_objective=objective(assignment)
    current_sample=dict(initial)
    moves=[];evaluated=0;converged=False
    while time.perf_counter()-started<seconds:
        groups=[{i for i,k in assignment.items() if k==v} for v in range(vehicles)]
        loads=[{t:sum(nodes[i]['weight'] for i in g if nodes[i]['kind']==t) for t in ('Delivery','Pickup')} for g in groups]
        def allowed(i,k,remove=None):
            n=nodes[i];old=nodes.get(remove)
            extra=loads[k][n['kind']]-(old['weight'] if old and old['kind']==n['kind'] else 0)+n['weight']
            return extra<=37000 and all(frozenset((i,j)) not in conflicts for j in groups[k] if j!=remove)
        best_delta=-1e-10;best=None
        for i,source in assignment.items():
            for target in range(vehicles):
                if source==target or not allowed(i,target):continue
                delta=sum(c(i,j) for j in groups[target])-sum(c(i,j) for j in groups[source] if j!=i)
                evaluated+=1
                if delta<best_delta:best_delta,best=delta,('relocate',i,target)
        for i,j in itertools.combinations(assignment,2):
            a,b=assignment[i],assignment[j]
            if a==b or not allowed(i,b,j) or not allowed(j,a,i):continue
            delta=(sum(c(i,h) for h in groups[b] if h!=j)+sum(c(j,h) for h in groups[a] if h!=i)
                   -sum(c(i,h) for h in groups[a] if h!=i)-sum(c(j,h) for h in groups[b] if h!=j))
            evaluated+=1
            if delta<best_delta:best_delta,best=delta,('swap',i,j)
        if time.perf_counter()-started>=seconds:break
        if best is None:converged=True;break
        before=objective(assignment)
        if best[0]=='relocate':assignment[best[1]]=best[2]
        else:
            i,j=best[1:];assignment[i],assignment[j]=assignment[j],assignment[i]
        after=objective(assignment)
        if abs(after-before-best_delta)>1e-8 or after>=before:raise AssertionError('Incorrect local-search delta')
        next_sample=assignment_sample(assignment,data,vehicles)
        moves.append({'move':best,'objective_before':before,'objective_after':after,'delta':best_delta,
            'hamming_bits_changed':sum(next_sample[v]!=current_sample[v] for v in next_sample),
            'sample_after':next_sample})
        current_sample=next_sample
    return current_sample,{'method':'feasible_relocate_swap_descent_not_SA',
        'initial_objective':initial_objective,'final_objective':objective(assignment),'accepted_moves':moves,
        'evaluated_moves':evaluated,'converged_in_relocate_swap_neighborhood':converged,
        'timed_out':not converged,'seconds':time.perf_counter()-started}
