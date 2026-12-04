"""Fetch three pinned author-mirror CSVs; never substitute a data version."""
from pathlib import Path
import argparse,json,urllib.request,hashlib
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,default=ROOT/'data/original');a=p.parse_args();meta=json.loads((ROOT/'data/provenance.json').read_text());a.output.mkdir(parents=True,exist_ok=True);rows=[]
 for record in meta['csv_verification']:
  name=record['file'];target=a.output/name
  if target.exists():
   if hashlib.sha256(target.read_bytes()).hexdigest()!=record['sha256']:raise ValueError('Existing data differs; refusing overwrite: '+name)
   rows.append(dict(file=name,status='already_verified'));continue
  url='https://raw.githubusercontent.com/pengdongbo/New-benchmark-EVRPBTW-dataset/'+meta['author_mirror_commit']+'/realcase_dataset/'+name
  data=urllib.request.urlopen(url,timeout=30).read()
  if hashlib.sha256(data).hexdigest()!=record['sha256']:raise ValueError('Downloaded SHA differs: '+name)
  target.write_bytes(data);rows.append(dict(file=name,status='downloaded_and_verified'))
 print(json.dumps(rows,indent=2))
if __name__=='__main__':main()
