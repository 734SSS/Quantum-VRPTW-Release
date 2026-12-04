"""Release-relative, read-only dashboard data; no historical folder dependency."""
from pathlib import Path
from dataclasses import dataclass
from decimal import Decimal
import ast,csv,json,hashlib,os
import pandas as pd

class DataContractError(ValueError):pass

def read_json(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def sha256(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def truth(x):return str(x).lower()=='true'
def clock(seconds,detail=True):
 seconds=float(seconds)+28800;h=int(seconds//3600);m=int(seconds%3600//60);s=seconds%60
 return f'{h:02d}:{m:02d}:{s:05.2f}' if detail else f'{h:02d}:{m:02d}'
def clock_seconds(s):
 h,m,v=str(s).split(':');return int(h)*3600+int(m)*60+float(v)-28800

@dataclass(frozen=True)
class Paths:
 root:Path
 @classmethod
 def discover(cls):return cls(Path(__file__).resolve().parents[1])
 @property
 def app(self):return self.root/'dashboard'
 @property
 def runs(self):return Path(os.environ.get('QVRPTW_RUNS_DIR',str(self.root/'runs')))
 def source_files(self):
  return {k:self.root/v for k,v in dict(routes='results/final/routes.csv',vehicles='results/final/vehicle_summary.csv',schedule='results/final/customer_schedule_load_validation.csv',customers='data/processed/customers_clean.csv',audit='results/final/audit_summary.json',parameters='data/config/algorithm_parameters.json',qaoa='results/summary/qaoa_records.csv',reference='results/summary/ortools_experiments.csv',comparisons='results/summary/methods.csv',resources='results/summary/model_resources.csv',factorial='results/summary/rolling_2x2.csv',qaoa_routes='results/summary/qaoa_routes.csv').items()}

def load_bundle(paths):
 files=paths.source_files();keys=[k for k,p in files.items() if p.suffix=='.csv'];raw={k:pd.read_csv(files[k],dtype=str,keep_default_na=False) for k in keys};routes=raw['routes'].copy();vehicles=raw['vehicles'].copy();schedule=raw['schedule'].copy()
 for frame,columns in [(routes,['vehicle_id','sequence','node_id','original_id','arrival_ticks','service_start_ticks','waiting_ticks','service_ticks','departure_ticks','travel_ticks','load_before_lbs','load_after_lbs','leg_distance_units','leg_distance_metres']),(vehicles,['vehicle_id','distance_metres','initial_load_lbs','return_load_lbs','peak_load_lbs']),(schedule,['vehicle','position','clean_node','original_node','travel_seconds','service_seconds','wait_seconds','load_before_lbs','load_after_lbs'])]:
  for c in columns:frame[c]=pd.to_numeric(frame[c],errors='raise')
 clients=routes[routes['stop_type']!='Depot'];ids=clients['node_id'].astype(int).tolist();expected=set(raw['customers'].loc[raw['customers']['stop_type']!='Depot','id'].astype(int))
 if len(set(ids))!=len(ids) or set(ids)!=expected:raise DataContractError('Final visit coverage is inconsistent')
 with files['routes'].open(encoding='utf-8-sig',newline='') as f:km=sum((Decimal(r['leg_distance_units']) for r in csv.DictReader(f)),Decimal(0))/100000
 audit=read_json(files['audit']);cfg=read_json(files['parameters']);ref=raw['reference'];valid=ref[ref['validation_passed'].map(truth)];best=min(valid.to_dict('records'),key=lambda r:Decimal(r['distance_km']));reference=Decimal(best['distance_km'])
 if km!=Decimal(audit['total_distance_km']) or len(raw['qaoa'])!=626:raise DataContractError('Recorded source summary/count differs')
 return dict(paths=paths,files=files,raw=raw,routes=routes,vehicles=vehicles,schedule=schedule,audit=audit,parameters=cfg,summary=dict(km=km,reference_km=reference,gap=km-reference,vehicles=clients['vehicle_id'].nunique(),reference_vehicles=int(best['vehicles']),customers=len(ids),violations=audit['violation_count'],winning_qubo_calls=cfg['provenance']['winning_RH_calls'],winning_rh_gain=cfg['provenance']['winning_QUBO_gain_km']))

def qaoa_frame(bundle):
 df=bundle['raw']['qaoa'].copy()
 for c in ['n','p','seed','true_optimum_probability','true_valid_probability','sampled_optimum_probability','sampled_valid_probability','total_seconds','basis_depth','basis_2q','native_depth','objective_evaluations']:
  df[c]=pd.to_numeric(df[c],errors='coerce')
 return df

def source_functions(text):
 return [dict(function=n.name,line=n.lineno,description=(ast.get_docstring(n) or '').split('\n')[0]) for n in ast.walk(ast.parse(text)) if isinstance(n,(ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef))]
