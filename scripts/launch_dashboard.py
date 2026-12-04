"""Start the release dashboard on loopback; choose a free local port."""
from pathlib import Path
import argparse,socket,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser();p.add_argument('--no-browser',action='store_true');p.add_argument('--port',type=int);args=p.parse_args();port=None
 for candidate in ([args.port] if args.port else range(8501,8511)):
  try:
   with socket.socket() as probe:probe.bind(('127.0.0.1',candidate))
   port=candidate;break
  except OSError:continue
 if port is None:raise RuntimeError('No free local port; use --port with an available value')
 cmd=[sys.executable,'-B','-m','streamlit','run',str(ROOT/'dashboard/app.py'),'--server.address','127.0.0.1','--server.port',str(port),'--server.headless','true' if args.no_browser else 'false','--server.fileWatcherType','none','--browser.gatherUsageStats','false']
 print(f'Quantum-VRPTW: http://127.0.0.1:{port}',flush=True);return subprocess.call(cmd,cwd=ROOT/'dashboard')
if __name__=='__main__':raise SystemExit(main())
