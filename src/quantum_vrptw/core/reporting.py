"""Canonical earliest-service schedule and exports (integer ticks are authoritative)."""
import csv
import json
from .data_loader import SCALE


def clock(ticks):
    total = ticks + 8*3600*SCALE
    hours, remainder = divmod(total,3600*SCALE)
    minutes, remainder = divmod(remainder,60*SCALE)
    return f'{hours:02d}:{minutes:02d}:{remainder/SCALE:05.2f}'


def make_solution(data,sequences):
    routes = []
    for vehicle,ids in sequences:
        load = sum(data.nodes[i].weight for i in ids if data.nodes[i].kind=='Delivery')
        peak, previous, departure, distance = load,0,0,0
        stops = []
        for seq,i in enumerate(ids):
            n = data.nodes[i]
            travel = 0 if seq==0 else data.time[previous][i]
            leg = 0 if seq==0 else data.distance[previous][i]
            arrival = departure+travel
            start = max(arrival,n.ready)
            departure = start+n.service
            before = load
            if n.kind=='Delivery':
                load -= n.weight
            elif n.kind=='Pickup':
                load += n.weight
            peak = max(peak,load)
            distance += leg
            stops.append({'vehicle_id':vehicle,'sequence':seq,'node_id':i,'original_id':n.original_id,
                'stop_type':n.kind,'arrival_ticks':arrival,'service_start_ticks':start,
                'waiting_ticks':start-arrival,'service_ticks':n.service,'departure_ticks':departure,
                'travel_ticks':travel,'arrival_time':clock(arrival),'service_start_time':clock(start),
                'departure_time':clock(departure),'waiting_seconds':(start-arrival)/SCALE,
                'service_seconds':n.service/SCALE,'travel_seconds':travel/SCALE,
                'load_before_lbs':before,'load_after_lbs':load,'leg_distance_units':leg,
                'leg_distance_metres':leg/SCALE})
            previous = i
        routes.append({'vehicle_id':vehicle,'node_sequence':ids,'distance_units':distance,
            'distance_metres':distance/SCALE,'initial_load_lbs':stops[0]['load_after_lbs'],
            'return_load_lbs':load,'peak_load_lbs':peak,'return_time':clock(departure),'stops':stops})
    total = sum(r['distance_units'] for r in routes)
    return {'schema_version':1,'time_scale':SCALE,'distance_scale':SCALE,'used_vehicles':len(routes),
            'total_distance_units':total,'total_distance_metres':total/SCALE,'routes':routes}


def write_json(path,value):
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False),encoding='utf-8')


def export_routes(out,solution):
    write_json(out/'routes.json',solution)
    rows = [s for r in solution['routes'] for s in r['stops']]
    with (out/'routes.csv').open('w',newline='',encoding='utf-8') as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    with (out/'vehicle_summary.csv').open('w',newline='',encoding='utf-8') as f:
        fields = ['vehicle_id','node_sequence','distance_metres','initial_load_lbs','return_load_lbs','peak_load_lbs','return_time']
        writer = csv.DictWriter(f,fieldnames=fields)
        writer.writeheader()
        writer.writerows({key:r[key] for key in fields} for r in solution['routes'])
