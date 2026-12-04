"""Small shared JSON helpers; outputs remain in explicitly supplied paths."""
import json
from pathlib import Path

def read(path):return json.loads(Path(path).read_text(encoding="utf-8-sig"))

def save(path,value):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value,ensure_ascii=False,indent=2,default=lambda v:v.item() if hasattr(v,"item") else str(v)),encoding="utf-8")
