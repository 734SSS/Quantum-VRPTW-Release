"""Safe pair exclusion via optimistic directed travel-time lower bounds."""
import itertools


def lower_bounds(matrix):
    lower=[r[:] for r in matrix]
    for k in range(len(lower)):
        for i in range(len(lower)):
            for j in range(len(lower)):
                lower[i][j]=min(lower[i][j],lower[i][k]+lower[k][j])
    return lower


def order_test(a,b,lower):
    first=max(lower[0][a['id']],a['ready'])
    second=max(first+a['service']+lower[a['id']][b['id']],b['ready'])
    returned=second+b['service']+lower[b['id']][0]
    return {'time_possible':first<=a['due'] and second<=b['due'] and returned<=2880000,
        'backhaul_allowed':not(a['kind']=='Pickup' and b['kind']=='Delivery'),
        'first_service_ticks':first,'second_service_ticks':second,'return_ticks':returned}


def analyze(data):
    lower=lower_bounds(data['time'])  # all 48 nodes, even in the small subset
    pairs=[]
    for a,b in itertools.combinations(data['customers'],2):
        ab,ba=order_test(a,b,lower),order_test(b,a,lower)
        incompatible=not any(o['time_possible'] and o['backhaul_allowed'] for o in (ab,ba))
        pairs.append({'i':a['id'],'j':b['id'],'i_then_j':ab,'j_then_i':ba,'incompatible':incompatible,
            'reason':('both_time_orders_impossible' if not ab['time_possible'] and not ba['time_possible'] else 'only_backhaul_permitted_order_time_impossible') if incompatible else 'not_excluded'})
    return pairs
