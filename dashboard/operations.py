"""Only two explicit, bounded dashboard commands; no arbitrary shell input."""
from datetime import datetime,timezone
import subprocess,sys,os,time,uuid
from pathlib import Path
from project_data import read_json,sha256

def run_action(paths,action):
 if action not in ['verify','demo']:raise ValueError('Only verify and demo are allowed')
 folder=paths.runs/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')+'_'+action+'_'+uuid.uuid4().hex[:6]);folder.mkdir(parents=True,exist_ok=False);output=folder/'output'
 tracked=[p for d in ['src','data','scripts'] for p in (paths.root/d).rglob('*') if p.is_file() and '__pycache__' not in p.parts]+list((paths.root/'results/final').glob('*'))
 before={p.relative_to(paths.root).as_posix():sha256(p) for p in tracked};cmd=[sys.executable,'-I','-B',str(paths.root/'scripts/run.py'),'verify' if action=='verify' else 'qubo-demo','--output',str(output)];start=time.perf_counter();record=dict(action=action,success=False,error=None,output=str(output),command=cmd,result=None)
 try:
  proc=subprocess.run(cmd,cwd=paths.root,capture_output=True,text=True,encoding='utf-8',timeout=45,shell=False,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1'));(folder/'stdout.txt').write_text(proc.stdout,encoding='utf-8');(folder/'stderr.txt').write_text(proc.stderr,encoding='utf-8');record['exit_code']=proc.returncode
  if proc.returncode:raise RuntimeError(proc.stderr or proc.stdout)
  result=read_json(output/('audit_summary.json' if action=='verify' else 'summary.json'));record['result']=result
  passed=(result.get('valid') and result.get('original_alignment_verified') and result.get('violation_count')==0 and result.get('visited_customers')==47 and result.get('active_vehicles')==5) if action=='verify' else result.get('exact_context_validation',{}).get('valid')
  if not passed:raise RuntimeError('Command result failed its independent validation')
  record['success']=True
 except Exception as exc:record['error']=str(exc)
 after={p.relative_to(paths.root).as_posix():sha256(p) for p in tracked};record['source_changes']=[k for k,v in before.items() if after.get(k)!=v];record['source_hashes_unchanged']=not record['source_changes'];record['seconds']=time.perf_counter()-start
 if record['source_changes']:record['success']=False;record['error']='Release source/data changed during operation'
 (folder/'result.json').write_text(__import__('json').dumps(record,ensure_ascii=False,indent=2),encoding='utf-8');return record
