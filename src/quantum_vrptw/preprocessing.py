"""Lossless CS removal with explicit original-ID/matrix-index validation."""
import csv,json,hashlib
from collections import Counter
from decimal import Decimal
from pathlib import Path

def prepare(raw,output):
 raw=Path(raw);output=Path(output)
 def read(name):
  with (raw/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.reader(f))
 customers=read('Section3_real_case_data.csv');header=customers[0];rows=customers[1:]
 if header!=['id','stop_type','Stop Duration','weight','Arr','Due']:raise ValueError('Unexpected customer schema')
 if [int(r[0]) for r in rows]!=list(range(len(rows))):raise ValueError('Ambiguous original ID/matrix-index relationship; no mapping inferred')
 if any(len(r)!=6 for r in rows):raise ValueError('Ragged customer CSV')
 if Counter(r[1] for r in rows)!={'Depot':1,'CS':12,'Delivery':33,'Pickup':14}:raise ValueError('Unexpected original node population')
 matrices=[]
 for name in ['real_case_distance_matrix.csv','real_case_time_matrix.csv']:
  matrix=read(name)
  if len(matrix)!=len(rows) or any(len(r)!=len(rows) for r in matrix):raise ValueError('Original matrix size/index relationship is ambiguous')
  if any(not Decimal(v).is_finite() or Decimal(v)<0 for row in matrix for v in row):raise ValueError('Invalid matrix entry')
  matrices.append(matrix)
 keep=[int(r[0]) for r in rows if r[1] in ['Depot','Delivery','Pickup']]
 if len(keep)!=48 or rows[keep[0]][1]!='Depot':raise ValueError('Expected 48 retained nodes with depot first')
 # Create a new folder; never overwrite existing processed data.
 output.mkdir(parents=True,exist_ok=False)
 def write(name,records):
  with (output/name).open('w',encoding='utf-8',newline='') as f:csv.writer(f).writerows(records)
 write('customers_clean.csv',[header]+[[str(new)]+rows[old][1:] for new,old in enumerate(keep)])
 write('node_id_mapping.csv',[['original_id','new_id','stop_type']]+[[str(old),str(new),rows[old][1]] for new,old in enumerate(keep)])
 for name,matrix in zip(['distance_clean.csv','time_clean.csv'],matrices):write(name,[[matrix[i][j] for j in keep] for i in keep])
 return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(output.glob('*.csv'))}

if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--raw',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();print(json.dumps(prepare(a.raw,a.output),indent=2))
