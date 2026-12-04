"""Old movement generator with a process-local closed-vehicle filter."""
from collections import Counter
from .bridge51 import pools
from .pool46 import generate as frozen_generate

def generate(data,routes,profiles,active,cap,cross_boundary,motion_config,allowed=None):
 original=pools.proposals;counts=Counter();allowed=set(range(7)) if allowed is None else set(allowed)
 def proposals(r,a,mode,cfg):
  for kind,description,patch in original(r,a,mode,cfg):
   counts['before_closed_vehicle_filter']+=1
   if any(k not in allowed and new for k,new in patch.items()):counts['closed_vehicle_rejected']+=1;continue
   yield kind,description,patch
 pools.proposals=proposals
 try:result=frozen_generate(data,routes,profiles,active,cap,cross_boundary,motion_config)
 finally:pools.proposals=original
 result['closed_vehicle_filter']=dict(counts);return result

