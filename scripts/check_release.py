"""Read-only release audit: no Git initialization, commits, remotes or push."""
from pathlib import Path
import argparse,hashlib,json,re,sys,tokenize,io,ast
ROOT=Path(__file__).resolve().parents[1]
FORBIDDEN_DIRS={'.git','.venv','venv','site-packages','__pycache__','.pytest_cache','CHATGPT_INCELEME_PAKETI','01_BASLANGIC','03_SUNUM_VE_SAVUNMA'}
PATTERNS={
 'personal_absolute_path':re.compile(rb'[A-Za-z]:[\\/]+Users[\\/]+[A-Za-z0-9_. -]+[\\/]|/Users/[A-Za-z0-9_.-]+/|/home/[A-Za-z0-9_.-]+/',re.I),
 'email':re.compile(rb'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}'),
 'github_token':re.compile(rb'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b'),
 'private_key':re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),
 'openai_key':re.compile(rb'\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{40,}\b'),
 'aws_key':re.compile(rb'\bAKIA[A-Z0-9]{16}\b')}

def candidates():
 for p in ROOT.rglob('*'):
  parts=p.relative_to(ROOT).parts
  if not p.is_file() or any(v in {'.venv','venv','__pycache__','.pytest_cache','runs'} for v in parts):continue
  if p.suffix.lower() in {'.log','.tmp','.pyc','.pyo'}:continue
  yield p

def audit(check_manifest=True,allow_git=False):
 files=sorted(candidates());findings=[];large=[]
 for p in files:
  rel=p.relative_to(ROOT).as_posix();raw=p.read_bytes()
  if p.stat().st_size>1024*1024:large.append(dict(path=rel,bytes=p.stat().st_size))
  if any(part in FORBIDDEN_DIRS for part in p.relative_to(ROOT).parts) or p.suffix.lower() in {'.zip','.qpy','.npz'}:findings.append(dict(path=rel,kind='forbidden_archive_or_directory'))
  if p.name.lower() in {'.env','.env.local','secrets.toml','credentials.json','id_rsa','id_ed25519'}:findings.append(dict(path=rel,kind='sensitive_filename'))
  scan=raw
  if p.suffix=='.py':
   # Executable matrix multiplication expressions are not contact addresses.
   chunks=[]
   for token in tokenize.generate_tokens(io.StringIO(raw.decode('utf-8-sig').replace('\r\n','\n').replace('\r','\n')).readline):
    if token.type in (tokenize.STRING,tokenize.COMMENT):
     try:chunks.append(str(ast.literal_eval(token.string)))
     except (ValueError,SyntaxError):chunks.append(token.string)
   scan='\n'.join(chunks).encode('utf-8')
  for kind,pattern in PATTERNS.items():
   if pattern.search(scan):findings.append(dict(path=rel,kind=kind))
 # The detector's regex definitions are pattern text, not matching credentials.
 # Never initialize or connect Git here; an old .git is a separate hard failure.
 manifest_errors=[];manifest=ROOT/'RELEASE_MANIFEST.json'
 if check_manifest and manifest.exists():
  expected=json.loads(manifest.read_text(encoding='utf-8'))['sha256']
  for rel,digest in expected.items():
   p=ROOT/rel
   if not p.is_file():manifest_errors.append('missing:'+rel)
   elif hashlib.sha256(p.read_bytes()).hexdigest()!=digest:manifest_errors.append('changed:'+rel)
 return dict(passed=not findings and not manifest_errors and (allow_git or not (ROOT/'.git').exists()),files=len(files),bytes=sum(p.stat().st_size for p in files),git_history_present=(ROOT/'.git').exists(),secret_or_personal_findings=findings,manifest_errors=manifest_errors,large_files_over_1MiB=large,max_file=max((dict(path=p.relative_to(ROOT).as_posix(),bytes=p.stat().st_size) for p in files),key=lambda r:r['bytes'],default=None),code_license_selected=(ROOT/'LICENSE').exists(),dataset_license='CC0-1.0',network_actions_performed=False)

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path);p.add_argument('--skip-manifest',action='store_true');p.add_argument('--allow-git-after-clone',action='store_true');a=p.parse_args();result=audit(not a.skip_manifest,a.allow_git_after_clone)
 if a.output:a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2),encoding='utf-8')
 print(json.dumps(result,indent=2));return 0 if result['passed'] else 1
if __name__=='__main__':sys.exit(main())
