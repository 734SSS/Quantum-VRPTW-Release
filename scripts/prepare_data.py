"""Regenerate clean CSVs without altering inputs or existing output folders."""
from pathlib import Path
import sys,argparse,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from quantum_vrptw.preprocessing import prepare
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--raw',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();print(json.dumps(prepare(a.raw,a.output),indent=2))
if __name__=='__main__':main()
