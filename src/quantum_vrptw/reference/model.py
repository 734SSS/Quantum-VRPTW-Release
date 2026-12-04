"""RoutingModel: mandatory visits, directed costs, hard windows and backhauls."""
from ortools.constraint_solver import pywrapcp, routing_enums_pb2
from ..core.data_loader import HORIZON, CAPACITY, MAX_VEHICLES


def build_model(data):
    manager = pywrapcp.RoutingIndexManager(len(data.nodes),MAX_VEHICLES,0)
    routing = pywrapcp.RoutingModel(manager)
    distance = routing.RegisterTransitCallback(lambda a,b: data.distance[manager.IndexToNode(a)][manager.IndexToNode(b)])
    routing.SetArcCostEvaluatorOfAllVehicles(distance)
    travel_service = routing.RegisterTransitCallback(lambda a,b: data.time[manager.IndexToNode(a)][manager.IndexToNode(b)] + data.nodes[manager.IndexToNode(a)].service)
    routing.AddDimension(travel_service,HORIZON,HORIZON,True,'Time')
    clock = routing.GetDimensionOrDie('Time')
    for n in data.nodes[1:]:
        clock.CumulVar(manager.NodeToIndex(n.id)).SetRange(n.ready,n.due)
    # Only starts/ends represent depot: no reloads or intermediate depot visits.
    # With all deliveries before pickups, real load decreases from sum(deliveries)
    # to zero then increases to sum(pickups). These two bounds are exactly the
    # physical capacity constraint, including the loaded departure from depot.
    for kind in ('Delivery','Pickup'):
        callback = routing.RegisterUnaryTransitCallback(lambda index,k=kind: data.nodes[manager.IndexToNode(index)].weight if data.nodes[manager.IndexToNode(index)].kind==k else 0)
        routing.AddDimensionWithVehicleCapacity(callback,0,[CAPACITY]*MAX_VEHICLES,True,kind+'Total')
    # Removing every Pickup -> Delivery arc is a hard constraint: there is no
    # depot or third customer type that could bypass this phase transition.
    deliveries = [manager.NodeToIndex(n.id) for n in data.nodes if n.kind=='Delivery']
    for n in data.nodes:
        if n.kind=='Pickup':
            for j in deliveries:
                routing.NextVar(manager.NodeToIndex(n.id)).RemoveValue(j)
    for v in range(MAX_VEHICLES):
        clock.CumulVar(routing.End(v)).SetRange(0,HORIZON)
    return manager,routing


def search_parameters(first,local,seconds,seed):
    p = pywrapcp.DefaultRoutingSearchParameters()
    p.first_solution_strategy = getattr(routing_enums_pb2.FirstSolutionStrategy,first)
    p.local_search_metaheuristic = getattr(routing_enums_pb2.LocalSearchMetaheuristic,local)
    p.time_limit.FromMilliseconds(int(seconds*1000))
    # Classic CP routing has no public random_seed parameter. GLS is used here;
    # do not claim SAT's seed controls the classic CP routing search.
    p.sat_parameters.random_seed = seed
    p.sat_parameters.num_workers = 1
    p.use_full_propagation = True
    return p
