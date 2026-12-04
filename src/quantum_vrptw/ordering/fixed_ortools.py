"""RoutingModel with every customer's VehicleVar fixed to the frozen value."""
import time
from ortools.constraint_solver import pywrapcp,routing_enums_pb2
from .common import save,checked_routes,export_routes


def solve(data,fixed,groups,clean_ids,out,config):
    records=[];best=None
    for strategy in config['ortools_strategies']:
        manager=pywrapcp.RoutingIndexManager(len(data.nodes),len(groups),0);routing=pywrapcp.RoutingModel(manager)
        cb=routing.RegisterTransitCallback(lambda a,b:data.distance[manager.IndexToNode(a)][manager.IndexToNode(b)])
        routing.SetArcCostEvaluatorOfAllVehicles(cb)
        cb=routing.RegisterTransitCallback(lambda a,b:data.nodes[manager.IndexToNode(a)].service+data.time[manager.IndexToNode(a)][manager.IndexToNode(b)])
        routing.AddDimension(cb,2880000,2880000,True,'Time');clock=routing.GetDimensionOrDie('Time')
        for i,k in fixed.items():
            index=manager.NodeToIndex(i);routing.VehicleVar(index).SetValue(k)
            clock.CumulVar(index).SetRange(data.nodes[i].ready,data.nodes[i].due)
        for kind in ('Delivery','Pickup'):
            cb=routing.RegisterUnaryTransitCallback(lambda a,t=kind:data.nodes[manager.IndexToNode(a)].weight if data.nodes[manager.IndexToNode(a)].kind==t else 0)
            routing.AddDimensionWithVehicleCapacity(cb,0,[37000]*len(groups),True,kind)
        for n in data.nodes:
            if n.kind=='Pickup':
                for d in data.nodes:
                    if d.kind=='Delivery':routing.NextVar(manager.NodeToIndex(n.id)).RemoveValue(manager.NodeToIndex(d.id))
        p=pywrapcp.DefaultRoutingSearchParameters();p.first_solution_strategy=getattr(routing_enums_pb2.FirstSolutionStrategy,strategy)
        p.local_search_metaheuristic=routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
        p.time_limit.FromMilliseconds(int(config['ortools_seconds_per_attempt']*1000));p.sat_parameters.random_seed=42;p.sat_parameters.num_workers=1
        (out/f'{strategy}.textproto').write_text(str(p),encoding='utf-8')
        start=time.perf_counter();assignment=routing.SolveWithParameters(p);elapsed=time.perf_counter()-start
        record={'strategy':strategy,'local_search':'GUIDED_LOCAL_SEARCH','requested_seconds':config['ortools_seconds_per_attempt'],
                'seconds':elapsed,'status':routing.status(),'status_name':routing_enums_pb2.RoutingSearchStatus.Value.Name(routing.status()),'found':assignment is not None}
        if assignment:
            sequences=[]
            for k in groups:
                index=routing.Start(k);ids=[0]
                while not routing.IsEnd(index):
                    index=assignment.Value(routing.NextVar(index));ids.append(manager.IndexToNode(index))
                if len(ids)>2:sequences.append((k,ids))
            result,checked=checked_routes(data,sequences,fixed,clean_ids)
            assert checked['valid'] and result['total_distance_units']==assignment.ObjectiveValue()
            record.update(distance_metres=result['total_distance_metres'],validation=checked)
            if best is None or result['total_distance_units']<best['total_distance_units']:best=result
        records.append(record);save(out/'attempts.json',records)
    if best:
        export_routes(out,best);_,checked=checked_routes(data,[(r['vehicle_id'],r['node_sequence']) for r in best['routes']],fixed,clean_ids)
        save(out/'validation.json',checked)
    save(out/'summary.json',{'method':'OR-Tools fixed assignment ONLY','attempts':records,'found':best is not None,
        'best_distance_metres':None if best is None else best['total_distance_metres'],
        'no_solution_interpretation':'A routing search failure or timeout alone is not an infeasibility proof.'})
    return best
