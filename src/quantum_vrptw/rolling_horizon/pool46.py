"""Boundary closure BEFORE physical screening/dominance, no old source changes."""
from collections import Counter
from .bridge46 import pools
from .window46 import footprint


def generate(data,routes,profiles,active,cap,cross_boundary,motion_config):
    if cross_boundary:
        result=pools.generate(data,routes,profiles,active,cap,'gain','segments',motion_config)
        result['boundary']=dict(input_proposals=result['counts'].get('enumerated',0),rejected=0,examples=[])
        return result
    original=pools.proposals;counts=Counter();examples=[]
    def closed_proposals(r,a,mode,cfg):
        for kind,description,patch in original(r,a,mode,cfg):
            counts['input']+=1;F=footprint(r,patch)
            if not F<=a:
                counts['rejected']+=1
                if len(examples)<10:examples.append(dict(kind=kind,description=description,footprint=sorted(F),outside=sorted(F-a)))
                continue
            yield kind,description,patch
    # Process-local adapter only; restore even on an exception. Trials are serial.
    pools.proposals=closed_proposals
    try:result=pools.generate(data,routes,profiles,active,cap,'gain','segments',motion_config)
    finally:pools.proposals=original
    result['boundary']=dict(input_proposals=counts['input'],rejected=counts['rejected'],examples=examples)
    assert counts['input']==counts['rejected']+result['counts'].get('enumerated',0)
    return result
