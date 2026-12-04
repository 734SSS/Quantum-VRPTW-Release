"""Pure compatibility exports used by the frozen move generator."""
import json,hashlib
from .simulation import simulate_route
from . import old_moves
def fingerprint(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()

