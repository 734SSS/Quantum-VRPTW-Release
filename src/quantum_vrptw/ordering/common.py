"""Immutable legacy validator, dataset subsets and fixed-assignment checks."""
import csv
from dataclasses import replace
import json
from pathlib import Path
import sys
sys.dont_write_bytecode=True
from ..core.data_loader import load_data,Data
from ..core.reporting import make_solution,export_routes
from ..core.route_validator import validate


def save(path,value):
    def scalar(obj):
        if hasattr(obj,'item'):return obj.item()
        raise TypeError(type(obj).__name__)
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False,default=scalar),encoding='utf-8')


def table(path,rows,fields=None):
    if not rows and not fields:return
    with path.open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=fields or list(rows[0]));writer.writeheader();writer.writerows(rows)


def prepare(data_dir,assignment_file):
    full=load_data(data_dir)
    with Path(assignment_file).open(newline='',encoding='utf-8') as f:rows=list(csv.DictReader(f))
    assigned={int(r['customer_id']):int(r['vehicle']) for r in rows}
    assert len(assigned)==len(rows) and all(1<=i<48 and 0<=k<7 for i,k in assigned.items())
    ids=[0]+sorted(assigned);lookup={i:j for j,i in enumerate(ids)}
    nodes=[replace(full.nodes[i],id=j) for j,i in enumerate(ids)]
    data=Data(nodes,[[full.distance[i][j] for j in ids] for i in ids],[[full.time[i][j] for j in ids] for i in ids],full.audit)
    fixed={lookup[i]:k for i,k in assigned.items()};K=max(fixed.values())+1
    groups={k:[i for i,v in fixed.items() if v==k] for k in range(K)}
    return data,fixed,groups,ids


def checked_routes(data,sequences,fixed,clean_ids):
    solution=make_solution(data,sequences)
    report=validate(data,solution)  # exact preserved independent route validator
    actual={s['node_id']:r['vehicle_id'] for r in solution['routes'] for s in r['stops'] if s['node_id']!=0}
    report['fixed_assignment_passed']=actual==fixed
    report['valid']=report['valid'] and report['fixed_assignment_passed']
    for r in solution['routes']:
        r['clean_node_sequence']=[clean_ids[i] for i in r['node_sequence']]
        for s in r['stops']:s['clean_node_id']=clean_ids[s['node_id']]
    return solution,report


def check_vehicle(data,k,order,clean_ids):
    ids=[0]+sorted(order);lookup={i:j for j,i in enumerate(ids)}
    subset=Data([replace(data.nodes[i],id=j) for j,i in enumerate(ids)],
                [[data.distance[i][j] for j in ids] for i in ids],[[data.time[i][j] for j in ids] for i in ids],data.audit)
    return checked_routes(subset,[(k,[0]+[lookup[i] for i in order]+[0])],
                          {lookup[i]:k for i in order},[clean_ids[i] for i in ids])
