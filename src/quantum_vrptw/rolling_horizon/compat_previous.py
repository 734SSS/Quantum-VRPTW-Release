"""Portable I/O adapter, no routing algorithm."""
from . import compat_common as common
def extract(solution,K):
 routes=[[] for _ in range(K)]
 for r in solution['routes']:routes[r['vehicle_id']]=r['node_sequence'][1:-1]
 return routes

