"""Standalone final route audit. Python standard library only.

Never imports a route generator, optimizer, project data loader or validator.
With --original-root, all arithmetic uses original CSV values after checking
clean/original ID alignment. Without originals, scope is explicitly clean-only.
"""
import argparse
from collections import Counter,defaultdict
import csv
from decimal import Decimal
import hashlib,json,platform,sys,time
from pathlib import Path
D=Decimal
CAPACITY=D('37000');SHIFT=D('28800');MAX_VEHICLES=7
ORIGINAL_NAMES=['Section3_real_case_data.csv','real_case_distance_matrix.csv','real_case_time_matrix.csv']

def rows(path):
 with Path(path).open(newline='',encoding='utf-8-sig') as stream:
  reader=csv.DictReader(stream);result=list(reader)
 if any(None in r or any(v is None for v in r.values()) for r in result):raise ValueError(f'Ragged CSV: {path}')
 return result

def sha(path):
 with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def matrix(path,size):
 with Path(path).open(newline='',encoding='utf-8-sig') as stream:values=[[D(v) for v in row] for row in csv.reader(stream)]
 if len(values)!=size or any(len(row)!=size for row in values):raise ValueError(f'Wrong matrix shape: {path}')
 if any(not v.is_finite() or v<0 for row in values for v in row):raise ValueError(f'Invalid matrix value: {path}')
 return values

def node(row):
 result=dict(kind=row['stop_type'],service=D(row['Stop Duration']),weight=D(row['weight']),ready=D(row['Arr']),due=D(row['Due']))
 if any(not result[k].is_finite() or result[k]<0 for k in ['service','weight','ready','due']):raise ValueError('Invalid node numeric value')
 if result['ready']>result['due']:raise ValueError('Arr exceeds Due')
 return result

def clock(value):
 absolute=value+D(28800);hour=int(absolute//3600);minute=int((absolute%3600)//60);second=absolute%60
 return f'{hour:02d}:{minute:02d}:{second:05.2f}'

def clock_value(value):
 h,m,s=str(value).split(':');return D(h)*3600+D(m)*60+D(s)

def original_directory(root):
 root=Path(root)
 for folder in [root,root/'data/original',root/'Section_3_3_Real_case_dataset_and_results/Section_3_3_Real_case_dataset_and_results/realcase_dataset']:
  if all((folder/name).is_file() for name in ORIGINAL_NAMES):return folder
 raise ValueError('Original CSVs not found at the supplied root or known data directory')

def load_dataset(data_dir,original_root=None):
 data_dir=Path(data_dir);clean_rows=rows(data_dir/'customers_clean.csv');mapping_rows=rows(data_dir/'node_id_mapping.csv')
 if [int(r['id']) for r in clean_rows]!=list(range(48)):raise ValueError('Clean node IDs/order must be0..47')
 if [int(r['new_id']) for r in mapping_rows]!=list(range(48)):raise ValueError('Mapping row order must be0..47')
 mapping={int(r['new_id']):int(r['original_id']) for r in mapping_rows};nodes={int(r['id']):node(r) for r in clean_rows}
 if Counter(n['kind'] for n in nodes.values())!={'Depot':1,'Delivery':33,'Pickup':14} or nodes[0]['kind']!='Depot':raise ValueError('Expected1depot/33delivery/14pickup')
 if len(set(mapping.values()))!=48:raise ValueError('Duplicate original IDs in mapping')
 errors=[]
 for r in mapping_rows:
  if r['stop_type']!=nodes[int(r['new_id'])]['kind']:errors.append('Mapping kind mismatch')
 distance=matrix(data_dir/'distance_clean.csv',48);travel=matrix(data_dir/'time_clean.csv',48);original=None
 if original_root is not None:
  original=original_directory(original_root);rawrows=rows(original/ORIGINAL_NAMES[0]);rawnodes={int(r['id']):node(r) for r in rawrows}
  if [int(r['id']) for r in rawrows]!=list(range(len(rawrows))):raise ValueError('Original ID/matrix index relation is ambiguous')
  rawdist=matrix(original/ORIGINAL_NAMES[1],len(rawrows));rawtime=matrix(original/ORIGINAL_NAMES[2],len(rawrows))
  retained=[i for i,n in rawnodes.items() if n['kind'] in ['Depot','Delivery','Pickup']]
  if list(mapping.values())!=retained:errors.append('Original retained-node order differs from mapping')
  for i,j in mapping.items():
   if j not in rawnodes:raise ValueError('Mapping references unknown original ID')
   if nodes[i]!=rawnodes[j]:errors.append(f'Customer values differ at clean{i}/original{j}')
  for i in range(48):
   for j in range(48):
    if distance[i][j]!=rawdist[mapping[i]][mapping[j]]:errors.append(f'Clean distance differs at{i},{j}')
    if travel[i][j]!=rawtime[mapping[i]][mapping[j]]:errors.append(f'Clean travel differs at{i},{j}')
  # Arithmetic below uses ORIGINAL values, even when clean alignment fails.
  nodes={i:rawnodes[j] for i,j in mapping.items()};distance=[[rawdist[mapping[i]][mapping[j]] for j in range(48)] for i in range(48)];travel=[[rawtime[mapping[i]][mapping[j]] for j in range(48)] for i in range(48)]
 return dict(nodes=nodes,mapping=mapping,distance=distance,travel=travel,alignment_errors=errors,original_dir=original,data_dir=data_dir)

def audit(dataset,route_rows,schedule_rows=None,parameters=None):
 nodes=dataset['nodes'];dist=dataset['distance'];travel=dataset['travel'];mapping=dataset['mapping'];parameters=parameters or {};errors={k:[] for k in ['input_alignment','coverage','vehicles','depot','capacity','backhaul','time_windows','shift','published_values','published_schedule','distance']}
 def fail(category,message):errors[category].append(message)
 errors['input_alignment'].extend(dataset['alignment_errors']);by_vehicle=defaultdict(list);seen=[];vehicle_records=[];stop_records=[];customer_records=[];total=D(0)
 for row in route_rows:by_vehicle[int(row['vehicle_id'])].append(row)
 active=0
 for vehicle,records in sorted(by_vehicle.items()):
  records=sorted(records,key=lambda r:int(r['sequence']));sequence=[int(r['node_id']) for r in records]
  if vehicle<0 or vehicle>=MAX_VEHICLES:fail('vehicles',f'Invalid vehicle ID{vehicle}')
  if [int(r['sequence']) for r in records]!=list(range(len(records))):fail('coverage',f'Nonconsecutive visit index vehicle{vehicle}')
  if len(sequence)<2 or sequence[0]!=0 or sequence[-1]!=0 or 0 in sequence[1:-1]:fail('depot',f'Invalid depot sequence vehicle{vehicle}')
  if any(i not in nodes for i in sequence):fail('coverage',f'Unknown node in vehicle{vehicle}');continue
  clients=sequence[1:-1];seen.extend(clients);active+=int(bool(clients));initial=sum((nodes[i]['weight'] for i in clients if nodes[i]['kind']=='Delivery'),D(0));load=initial;peak=initial;pickup=False;departure=D(0);previous=0;distance=D(0);Dcount=Pcount=0;route_ok=True
  for position,(i,row) in enumerate(zip(sequence,records)):
   n=nodes[i];leg=D(0) if position==0 else dist[previous][i];tt=D(0) if position==0 else travel[previous][i];arrival=departure+tt;start=max(arrival,n['ready']);waiting=start-arrival;end=start+n['service'];before=load
   customer=position not in (0,len(records)-1)
   backhaul_ok=True
   if customer:
    if n['kind']=='Delivery':
     Dcount+=1
     if pickup:backhaul_ok=False;fail('backhaul',f'vehicle{vehicle} node{i}: delivery after pickup')
     load-=n['weight']
    elif n['kind']=='Pickup':Pcount+=1;pickup=True;load+=n['weight']
    else:fail('coverage',f'Noncustomer kind at node{i}')
   capacity_ok=0<=before<=CAPACITY and 0<=load<=CAPACITY
   window_ok=n['ready']<=start<=n['due'];shift_ok=arrival>=0 and end<=SHIFT
   if not capacity_ok:fail('capacity',f'vehicle{vehicle} node{i}: {before}->{load}lbs')
   if not window_ok:fail('time_windows',f'vehicle{vehicle} node{i}: start{start},window[{n["ready"]},{n["due"]}]')
   if not shift_ok:fail('shift',f'vehicle{vehicle} node{i}: end{end}s')
   if int(row['original_id'])!=mapping[i] or row['stop_type']!=n['kind']:fail('input_alignment',f'Route originalID/type mismatch at vehicle{vehicle} node{i}')
   expected=dict(arrival_ticks=arrival*100,service_start_ticks=start*100,waiting_ticks=waiting*100,service_ticks=n['service']*100,departure_ticks=end*100,travel_ticks=tt*100,load_before_lbs=before,load_after_lbs=load,leg_distance_units=leg*100,leg_distance_metres=leg,waiting_seconds=waiting,service_seconds=n['service'],travel_seconds=tt)
   for field,value in expected.items():
    if field not in row or D(row[field])!=value:fail('published_values',f'vehicle{vehicle} sequence{position}: {field} expected{value},got{row.get(field)}')
   for field,value in [('arrival_time',arrival),('service_start_time',start),('departure_time',end)]:
    if field not in row or clock_value(row[field])!=value+28800:fail('published_values',f'vehicle{vehicle} sequence{position}: {field}')
   if 'clean_node_id' in row and int(row['clean_node_id'])!=i:fail('input_alignment','clean_node_id differs')
   peak=max(peak,before,load);distance+=leg;departure=end;previous=i;route_ok &=capacity_ok and window_ok and shift_ok and backhaul_ok
   stop_records.append(dict(vehicle=vehicle,position=position,clean_node=i,original_node=mapping[i],kind=n['kind'],arrival=clock(arrival),service_start=clock(start),service_end=clock(end),arrival_seconds=arrival,service_start_seconds=start,wait_seconds=waiting,service_seconds=n['service'],travel_seconds=tt,load_before_lbs=before,load_after_lbs=load,leg_metres=leg,window_pass=window_ok,capacity_pass=capacity_ok,backhaul_pass=backhaul_ok))
   if customer:customer_records.append(dict(vehicle=vehicle,position=position,clean_node=i,original_node=mapping[i],kind=n['kind'],earliest=clock(n['ready']),latest=clock(n['due']),arrival=clock(arrival),service_start=clock(start),service_end=clock(end),travel_seconds=tt,service_seconds=n['service'],wait_seconds=waiting,load_before_lbs=before,load_after_lbs=load,window_pass=window_ok,capacity_pass=capacity_ok,backhaul_pass=backhaul_ok))
  total+=distance
  vehicle_records.append(dict(vehicle=vehicle,customers=len(clients),delivery=Dcount,pickup=Pcount,initial_delivery_lbs=initial,return_pickup_lbs=load,peak_lbs=peak,return_seconds=departure,return_time=clock(departure),distance_metres=distance,distance_km=distance/1000,valid=route_ok and sequence[0]==sequence[-1]==0))
 expected=Counter(range(1,48));actual=Counter(seen)
 if actual!=expected:fail('coverage',f'missing{sorted((expected-actual).elements())},extra_or_duplicate{sorted((actual-expected).elements())}')
 if not 1<=active<=MAX_VEHICLES:fail('vehicles',f'Active count{active}')
 declared=parameters.get('final_result',{})
 if 'active_vehicles' in declared and active!=declared['active_vehicles']:fail('vehicles','Published active fleet count differs')
 if 'distance_km' in declared and total/1000!=D(str(declared['distance_km'])):fail('distance','Total differs from frozen published result')
 if schedule_rows is not None:
  keys=lambda r:(int(r['vehicle']),int(r['position']),int(r['clean_node']))
  reported={keys(r):r for r in schedule_rows}
  if len(reported)!=len(schedule_rows) or set(reported)!={keys(r) for r in customer_records}:fail('published_schedule','Schedule has missing/duplicate/extra customer keys')
  for r in customer_records:
   q=reported.get(keys(r))
   if q is None:continue
   for field,value in r.items():
    ok=False
    if isinstance(value,bool):ok=str(q.get(field,'')).lower()==str(value).lower()
    elif field in ['earliest','latest','arrival','service_start','service_end']:ok=field in q and clock_value(q[field])==clock_value(value)
    elif isinstance(value,(D,int)):ok=field in q and D(q[field])==D(value)
    else:ok=q.get(field)==value
    if not ok:fail('published_schedule',f'{keys(r)} {field}:expected{value},got{q.get(field)}')
 return dict(valid=not any(errors.values()),checks={k:dict(passed=not v,violations=v) for k,v in errors.items()},violation_count=sum(len(v) for v in errors.values()),visited_customers=len(seen),unique_customers=len(actual),active_vehicles=active,total_distance_metres=str(total),total_distance_km=str(total/1000),vehicle_records=vehicle_records,stop_records=stop_records,customer_records=customer_records,
    original_alignment_verified=dataset['original_dir'] is not None and not dataset['alignment_errors'],basis='original_CSV_values' if dataset['original_dir'] else 'clean_CSV_values_originals_not_supplied',schedule_convention='Departure08:00; earliest service max(arrival,Arr); waiting allowed; Due bounds service START inclusive; shift08-16.')

def write_csv(path,records):
 if not records:return
 with Path(path).open('w',newline='',encoding='utf-8-sig') as f:
  writer=csv.DictWriter(f,fieldnames=list(records[0]));writer.writeheader();writer.writerows(records)

def main(argv=None):
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--data',type=Path,required=True);p.add_argument('--routes',type=Path,required=True);p.add_argument('--schedule',type=Path);p.add_argument('--parameters',type=Path);p.add_argument('--original-root',type=Path);p.add_argument('--require-original',action='store_true');p.add_argument('--output',type=Path,required=True);args=p.parse_args(argv);begin=time.perf_counter();args.output.mkdir(parents=True,exist_ok=True)
 try:
  if args.require_original and args.original_root is None:raise ValueError('--require-original needs --original-root')
  params=json.loads(args.parameters.read_text(encoding='utf-8')) if args.parameters else {};dataset=load_dataset(args.data,args.original_root);result=audit(dataset,rows(args.routes),rows(args.schedule) if args.schedule else None,params);integrity=[]
  for name,expected in params.get('input_hashes',{}).get('clean',{}).items():
   if sha(args.data/name)!=expected:integrity.append(f'Clean SHA-256 mismatch:{name}')
  for name,expected in params.get('input_hashes',{}).get('published',{}).items():
   path=args.routes if name=='routes.csv' else args.schedule
   if path is not None and sha(path)!=expected:integrity.append(f'Published SHA-256 mismatch:{name}')
  if dataset['original_dir']:
   for name,expected in params.get('input_hashes',{}).get('original',{}).items():
    if sha(dataset['original_dir']/name)!=expected:integrity.append(f'Original SHA-256 mismatch:{name}')
  result['checks']['integrity']=dict(passed=not integrity,violations=integrity);result['violation_count']+=len(integrity);result['valid'] &=not integrity
  result.update(python=platform.python_version(),seconds=time.perf_counter()-begin,optimization_executed=False,original_data_required=args.require_original)
  for field,name in [('vehicle_records','vehicle_validation.csv'),('stop_records','stop_validation.csv'),('customer_records','customer_schedule_load_validation.csv')]:write_csv(args.output/name,result[field])
  summary={k:v for k,v in result.items() if k not in ['vehicle_records','stop_records','customer_records']};(args.output/'audit_summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding='utf-8')
  text=f"BAĞIMSIZ FINAL DOĞRULAMA\nGeçerli:{result['valid']}\nTemel:{result['basis']}\nOrijinal eşleme doğrulandı:{result['original_alignment_verified']}\nMüşteri:{result['visited_customers']},aktif araç:{result['active_vehicles']}\nToplam km:{result['total_distance_km']}\nİhlal:{result['violation_count']}\n"+json.dumps(result['checks'],indent=2,ensure_ascii=False)
  (args.output/'DOGRULAMA_RAPORU_TR.txt').write_text(text,encoding='utf-8');print(json.dumps({k:summary[k] for k in ['valid','basis','original_alignment_verified','visited_customers','active_vehicles','total_distance_km','violation_count']},ensure_ascii=False));return 0 if result['valid'] else 1
 except Exception as exc:
  error=dict(valid=False,input_error=str(exc),optimization_executed=False);(args.output/'audit_summary.json').write_text(json.dumps(error,indent=2,ensure_ascii=False),encoding='utf-8');print(json.dumps(error,ensure_ascii=False));return 2
