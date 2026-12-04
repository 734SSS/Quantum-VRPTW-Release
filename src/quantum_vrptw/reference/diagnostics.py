"""Necessary feasibility conditions; failure to find is not proof of infeasibility."""
from math import ceil
from ..core.data_loader import HORIZON, CAPACITY, MAX_VEHICLES, SCALE


def diagnose(data):
    # Shortest directed paths provide optimistic lower bounds even when the
    # original matrices violate triangle inequality. No matrix is modified.
    lower = [row[:] for row in data.time]
    for k in range(len(lower)):
        for i in range(len(lower)):
            for j in range(len(lower)):
                lower[i][j] = min(lower[i][j],lower[i][k]+lower[k][j])
    issues = []
    for n in data.nodes[1:]:
        earliest = max(n.ready,lower[0][n.id])
        if n.weight > CAPACITY:
            issues.append(f'Node {n.id}: individual weight exceeds capacity')
        if earliest > n.due or earliest+n.service+lower[n.id][0] > HORIZON:
            issues.append(f'Node {n.id}: optimistic travel/window/return bound fails')
    totals = {kind:sum(n.weight for n in data.nodes if n.kind==kind) for kind in ('Delivery','Pickup')}
    capacity_bound = max(ceil(total/CAPACITY) for total in totals.values())
    service_total = sum(n.service for n in data.nodes)
    service_bound = ceil(service_total/HORIZON)
    if max(capacity_bound,service_bound) > MAX_VEHICLES:
        issues.append('Aggregate capacity/service lower bound exceeds seven vehicles')
    return {'necessary_condition_failures':issues,'total_weights_lbs':totals,
        'capacity_vehicle_lower_bound':capacity_bound,'service_vehicle_lower_bound':service_bound,
        'total_service_seconds':service_total/SCALE,
        'interpretation':'Necessary conditions only. If no solution is found within the search budget, this is not a proof of infeasibility. Tight early windows, long services, travel and delivery-before-pickup route packing can interact. No constraints are relaxed.'}
