"""Independent forward simulation; does not import the solver or OR-Tools.

All arithmetic is exact integer hundredths. Claimed report fields are checked
against a newly calculated schedule and physical load, not trusted as evidence.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
from .data_loader import load_data, SCALE, HORIZON, CAPACITY, MAX_VEHICLES


def validate(data, solution):
    checks = {name: [] for name in ['customer_coverage','depot_start_end','time_windows',
        'service_and_travel','physical_capacity','backhaul_order','vehicle_limit',
        'working_hours','reported_values','distance_objective']}
    routes = solution.get('routes', [])
    seen, vehicles = [], []
    computed_total = 0
    def fail(name, message):
        checks[name].append(message)
    if not routes or len(routes) > MAX_VEHICLES:
        fail('vehicle_limit',f'Used route count {len(routes)}')
    for route in routes:
        vehicle = route.get('vehicle_id')
        if type(vehicle) is not int or not 0 <= vehicle < MAX_VEHICLES or vehicle in vehicles:
            fail('vehicle_limit',f'Invalid/duplicate vehicle {vehicle}')
        vehicles.append(vehicle)
        stops = route.get('stops',[])
        ids = [s.get('node_id') for s in stops]
        if len(ids) < 3 or ids[0] != 0 or ids[-1] != 0 or 0 in ids[1:-1]:
            fail('depot_start_end',f'Vehicle {vehicle}: {ids}')
        if any(type(i) is not int or not 0 <= i < len(data.nodes) for i in ids):
            fail('customer_coverage',f'Invalid node in vehicle {vehicle}')
            continue
        seen.extend(ids[1:-1])
        load = sum(data.nodes[i].weight for i in ids[1:-1] if data.nodes[i].kind=='Delivery')
        initial = load
        peak, distance, pickup_phase = load, 0, False
        # Departure at 08:00. Waiting is assigned to the receiving customer.
        previous_departure, previous = 0, 0
        for pos, (i, stop) in enumerate(zip(ids,stops)):
            n = data.nodes[i]
            travel = 0 if pos==0 else data.time[previous][i]
            leg_distance = 0 if pos==0 else data.distance[previous][i]
            arrival = previous_departure + travel
            start = max(arrival,n.ready)
            waiting = start-arrival
            departure = start+n.service
            before = load
            if pos not in (0,len(ids)-1):
                if n.kind=='Delivery':
                    if pickup_phase:
                        fail('backhaul_order',f'Vehicle {vehicle}, node {i}: delivery after pickup')
                    load -= n.weight
                elif n.kind=='Pickup':
                    pickup_phase = True
                    load += n.weight
            if not 0 <= before <= CAPACITY or not 0 <= load <= CAPACITY:
                fail('physical_capacity',f'Vehicle {vehicle}, node {i}: {before}->{load}')
            peak = max(peak,before,load)
            if not n.ready <= start <= n.due:
                fail('time_windows',f'Vehicle {vehicle}, node {i}: service starts {start/SCALE}s')
            if arrival < 0 or departure > HORIZON:
                fail('working_hours',f'Vehicle {vehicle}, node {i}: departure {departure/SCALE}s')
            expected = {'sequence':pos,'original_id':n.original_id,'stop_type':n.kind,
                'arrival_ticks':arrival,'service_start_ticks':start,'waiting_ticks':waiting,
                'service_ticks':n.service,'departure_ticks':departure,'travel_ticks':travel,
                'load_before_lbs':before,'load_after_lbs':load,'leg_distance_units':leg_distance}
            for key,value in expected.items():
                if stop.get(key) != value:
                    category = 'service_and_travel' if key in ('travel_ticks','service_ticks','arrival_ticks','departure_ticks') else 'reported_values'
                    fail(category,f'Vehicle {vehicle}, node {i}: {key} expected {value}, got {stop.get(key)}')
            distance += leg_distance
            previous, previous_departure = i, departure
        computed_total += distance
        if (route.get('distance_units') != distance or route.get('peak_load_lbs') != peak
                or route.get('initial_load_lbs') != initial or route.get('return_load_lbs') != load
                or route.get('node_sequence') != ids):
            fail('reported_values',f'Vehicle {vehicle}: distance/peak mismatch')
    counts = Counter(seen)
    if counts != Counter(range(1,len(data.nodes))):
        fail('customer_coverage',f'Missing: {sorted(set(range(1,len(data.nodes)))-set(seen))}; duplicates: {[i for i,c in counts.items() if c!=1]}')
    if solution.get('total_distance_units') != computed_total:
        fail('distance_objective','Total distance mismatch')
    if solution.get('used_vehicles') != len(routes):
        fail('vehicle_limit','Reported vehicle count mismatch')
    return {'valid':not any(checks.values()), 'checks':{k:{'passed':not v,'errors':v} for k,v in checks.items()},
            'recomputed_distance_metres':computed_total/SCALE,'visited_customers':len(seen),'used_vehicles':len(routes)}


