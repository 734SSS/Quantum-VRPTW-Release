"""Read-only independent CSV loader; integer hundredths preserve source precision."""
import csv
from decimal import Decimal
import hashlib
from pathlib import Path


def number(value,scale=1):
    d = Decimal(value)
    if not d.is_finite() or d<0 or d*scale != (d*scale).to_integral_value():
        raise ValueError(f'Invalid exact numeric value: {value}')
    return int(d*scale)


def load(directory,selected=None):
    directory = Path(directory)
    def rows(name):
        with (directory/name).open(newline='',encoding='utf-8-sig') as f:
            return list(csv.reader(f))
    customers = rows('customers_clean.csv')
    assert customers[0]==['id','stop_type','Stop Duration','weight','Arr','Due']
    nodes = []
    for i,r in enumerate(customers[1:]):
        if len(r)!=6 or number(r[0])!=i:
            raise ValueError('Customer order/schema mismatch')
        nodes.append(dict(id=i,kind=r[1],service=number(r[2],100),weight=number(r[3]),ready=number(r[4],100),due=number(r[5],100)))
    assert len(nodes)==48 and nodes[0]['kind']=='Depot'
    assert sum(n['kind']=='Delivery' for n in nodes)==33 and sum(n['kind']=='Pickup' for n in nodes)==14
    mapping = rows('node_id_mapping.csv')
    assert mapping[0]==['original_id','new_id','stop_type'] and len(mapping)==49
    for n,r in zip(nodes,mapping[1:]):
        assert int(r[1])==n['id'] and r[2]==n['kind']
        n['original_id']=number(r[0])
        assert 0<=n['ready']<=n['due']<=2880000
    matrices=[]
    for name in ['distance_clean.csv','time_clean.csv']:
        m=rows(name)
        assert len(m)==48 and all(len(r)==48 for r in m)
        m=[[number(v,100) for v in r] for r in m]
        assert all(m[i][i]==0 for i in range(48))
        matrices.append(m)
    ids=list(range(1,48)) if selected is None else list(selected)
    assert len(ids)==len(set(ids)) and all(1<=i<48 for i in ids)
    return {'customers':[nodes[i] for i in ids],'all_nodes':nodes,'distance':matrices[0],'time':matrices[1],
        'sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.glob('*.csv')}}
