"""Portable file-layout adapter; routing computations are frozen copies."""
from pathlib import Path
import sys,os,json,hashlib,csv
sys.dont_write_bytecode=True
from ..paths import ROOT
SRC=Path(__file__).resolve().parent;BASE=ROOT/'runs';RAW=ROOT/'data/original/real_case_distance_matrix.csv'
from . import compat_common as common
from . import compat_previous as previous
from . import candidate_pool as pools
from . import selection44
from .simulation import check_plan,simulate_route,route_distance
from ..validation.raw_csv_validator import RawCSVValidator

def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def save(p,v):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,indent=2,ensure_ascii=False),encoding='utf-8')
def table(p,rs):
 if not rs:return
 with Path(p).open('w',newline='',encoding='utf-8-sig') as f:
  w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def fingerprint(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def verify(data,routes,ids,rv=None):
 solution,legacy=common.finish(data,routes,ids,RAW);raw=(rv or RawCSVValidator(ROOT)).validate(solution)
 return solution,dict(valid=legacy['valid'] and raw['valid'],legacy=legacy,raw=raw)
def access_guard():
 state=dict(active=False,blocked=[],opens=0)
 def hook(event,args):
  if not state['active']:return
  bad=False
  if event=='open' and isinstance(args[0],(str,bytes)):
   state['opens']+=1;p=str(args[0]).replace('\\','/').lower();bad='/results/ortools/' in p or '/src/quantum_vrptw/reference/' in p or '/results/rolling_horizon/' in p
  if event=='import':bad=str(args[0]).startswith('ortools')
  if bad:state['blocked'].append(str(args[0]));raise RuntimeError('Archived route/OR-Tools access forbidden')
 sys.addaudithook(hook);return state

