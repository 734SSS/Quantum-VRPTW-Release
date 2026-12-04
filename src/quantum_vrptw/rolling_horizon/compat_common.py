"""Immutable legacy route validator and exact, independently checked input views."""

import csv

from dataclasses import replace

from decimal import Decimal

import json

from pathlib import Path

import sys

sys.dont_write_bytecode=True

from ..core.data_loader import load_data,Data

from ..core.reporting import make_solution,export_routes as _export_routes

from ..core.route_validator import validate





def save(path,value):

    temporary=path.with_suffix('.tmp')

    temporary.write_text(json.dumps(value,indent=2,ensure_ascii=False,default=lambda x:x.item()),encoding='utf-8')

    temporary.replace(path)





def table(path,rows):

    if not rows:return

    with path.open('w',newline='',encoding='utf-8') as f:

        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)





def export_routes(out,solution):

    if solution['routes']:return _export_routes(out,solution)

    save(out/'routes.json',solution)

    (out/'routes.csv').write_text('vehicle_id,sequence,node_id,clean_node_id\n',encoding='utf-8')

    (out/'vehicle_summary.csv').write_text('vehicle_id,node_sequence,distance_metres\n',encoding='utf-8')





def prepare(directory,selected=None):

    full=load_data(directory);ids=[0]+(list(range(1,48)) if selected is None else sorted(selected))

    data=Data([replace(full.nodes[i],id=j) for j,i in enumerate(ids)],[[full.distance[i][j] for j in ids] for i in ids],

              [[full.time[i][j] for j in ids] for i in ids],full.audit)

    return data,ids





def finish(data,routes,clean_ids,raw_distance_path):

    solution=make_solution(data,[(k,[0]+list(route)+[0]) for k,route in enumerate(routes) if route])

    checked=validate(data,solution)

    for r in solution['routes']:

        r['clean_node_sequence']=[clean_ids[i] for i in r['node_sequence']]

        for s in r['stops']:s['clean_node_id']=clean_ids[s['node_id']]

    with Path(raw_distance_path).open(newline='',encoding='utf-8-sig') as f:raw=[[Decimal(v) for v in row] for row in csv.reader(f)]

    total=sum((raw[a['original_id']][b['original_id']] for r in solution['routes'] for a,b in zip(r['stops'],r['stops'][1:])),Decimal(0))

    checked['raw_matrix_distance_metres']=str(total)

    checked['raw_matrix_distance_passed']=total*100==solution['total_distance_units']

    checked['valid']=checked['valid'] and checked['raw_matrix_distance_passed']

    return solution,checked

