"""Independent original-CSV parser and Decimal schedule/load/distance audit.



No project data loader, move generator, reporting module or solver imported.

Original node IDs index original headerless directed matrices; clean mapping

is checked against those original rows before any route is checked.

"""

from collections import Counter

import csv

from decimal import Decimal

from pathlib import Path



D=Decimal





class RawCSVValidator:

    def __init__(self,root):

        root=Path(root)

        directory=root/'data/original'

        def rows(p):

            with p.open(newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))

        original=rows(directory/'Section3_real_case_data.csv')

        assert [int(r['id']) for r in original]==list(range(len(original)))

        self.nodes={int(r['id']):dict(kind=r['stop_type'],service=D(r['Stop Duration']),weight=D(r['weight']),ready=D(r['Arr']),due=D(r['Due'])) for r in original}

        def matrix(p):

            with p.open(newline='',encoding='utf-8-sig') as f:m=[[D(v) for v in row] for row in csv.reader(f)]

            assert len(m)==len(original) and all(len(r)==len(original) for r in m)

            assert all(v>=0 and v.is_finite() for r in m for v in r)

            return m

        self.distance=matrix(directory/'real_case_distance_matrix.csv')

        self.time=matrix(directory/'real_case_time_matrix.csv')

        mapping=rows(root/'data/processed/node_id_mapping.csv')

        self.mapping={int(r['new_id']):int(r['original_id']) for r in mapping}

        retained=[i for i,n in self.nodes.items() if n['kind'] in ['Depot','Delivery','Pickup']]

        assert list(self.mapping)==list(range(48)) and list(self.mapping.values())==retained

        assert Counter(self.nodes[i]['kind'] for i in retained)=={'Depot':1,'Delivery':33,'Pickup':14}

        clean=rows(root/'data/processed/customers_clean.csv')

        assert len(clean)==48

        for r in clean:

            n=self.nodes[self.mapping[int(r['id'])]]

            assert r['stop_type']==n['kind']

            for key,column in [('service','Stop Duration'),('weight','weight'),('ready','Arr'),('due','Due')]:assert D(r[column])==n[key]

        for filename,raw in [('distance_clean.csv',self.distance),('time_clean.csv',self.time)]:

            with (root/'data/processed'/filename).open(newline='',encoding='utf-8-sig') as f:m=[[D(v) for v in row] for row in csv.reader(f)]

            assert len(m)==48 and all(len(row)==48 for row in m)

            assert all(m[i][j]==raw[self.mapping[i]][self.mapping[j]] for i in range(48) for j in range(48))

        self.expected=Counter(i for i in retained if i!=0)

        self.alignment=dict(passed=True,retained_nodes=48,customers=47,original_shape=[len(original),len(original)],clean_shape=[48,48],

            unit_convention='Raw numeric distance interpreted as metres; raw time/service/windows as seconds after08:00, weights as lbs. No rounding. Same convention checked against both source loaders; units inferred from provenance, not literal CSV labels.',

            all_clean_entries_exactly_match_original=True)



    def validate(self,solution):

        errors={k:[] for k in ['coverage','depot','vehicles','windows','service_travel_wait','capacity','backhaul','shift','reported_distance','reported_load_time']}

        def fail(k,message):errors[k].append(message)

        seen=[];used=[];total=D(0);global_peak=D(0);latest=D(0)

        routes=solution.get('routes',[])

        if not 1<=len(routes)<=7:fail('vehicles','route count outside1..7')

        for r in routes:

            k=r['vehicle_id'];used.append(k)

            stops=r['stops'];ids=[s['original_id'] for s in stops]

            if not ids or ids[0]!=0 or ids[-1]!=0 or 0 in ids[1:-1]:fail('depot',str(ids))

            if any(i not in self.nodes or self.nodes[i]['kind']=='CS' for i in ids):fail('coverage','invalid/CS node');continue

            seen.extend(ids[1:-1])

            load=sum((self.nodes[i]['weight'] for i in ids[1:-1] if self.nodes[i]['kind']=='Delivery'),D(0));initial=load;peak=load

            distance=D(0);depart=D(0);previous=0;pickup=False

            for pos,(i,s) in enumerate(zip(ids,stops)):

                node=self.nodes[i];travel=D(0) if pos==0 else self.time[previous][i]

                leg=D(0) if pos==0 else self.distance[previous][i]

                arrival=depart+travel;start=max(arrival,node['ready']);wait=start-arrival;depart=start+node['service'];before=load

                if pos not in (0,len(ids)-1):

                    if node['kind']=='Delivery':

                        if pickup:fail('backhaul',f'{k}:{i}')

                        load-=node['weight']

                    elif node['kind']=='Pickup':pickup=True;load+=node['weight']

                if not 0<=before<=37000 or not 0<=load<=37000:fail('capacity',f'{k}:{i}:{before}->{load}')

                if not node['ready']<=start<=node['due']:fail('windows',f'{k}:{i}:{start}')

                if depart>28800 or arrival<0:fail('shift',f'{k}:{i}:{depart}')

                expected={'arrival_ticks':arrival*100,'service_start_ticks':start*100,'waiting_ticks':wait*100,

                    'service_ticks':node['service']*100,'departure_ticks':depart*100,'travel_ticks':travel*100,

                    'load_before_lbs':before,'load_after_lbs':load,'leg_distance_units':leg*100}

                for field,value in expected.items():

                    if D(str(s.get(field,'NaN')))!=value:fail('service_travel_wait' if 'ticks' in field else 'reported_load_time',f'{k}:{i}:{field}')

                if self.mapping.get(s['node_id'])!=i or s['stop_type']!=node['kind']:fail('coverage','mapping/type mismatch')

                if r['node_sequence'][pos]!=s['node_id']:fail('coverage','sequence mismatch')

                peak=max(peak,before,load);distance+=leg;previous=i

            if D(str(r['distance_units']))!=distance*100:fail('reported_distance',f'{k}:distance')

            if D(str(r['initial_load_lbs']))!=initial or D(str(r['return_load_lbs']))!=load or D(str(r['peak_load_lbs']))!=peak:fail('reported_load_time',f'{k}:load')

            total+=distance;global_peak=max(global_peak,peak);latest=max(latest,depart)

        if Counter(seen)!=self.expected:fail('coverage','missing or duplicate original customer')

        if len(used)!=len(set(used)) or any(type(k) is not int or not 0<=k<7 for k in used):fail('vehicles','invalid IDs')

        if solution.get('used_vehicles')!=len(routes):fail('vehicles','used count')

        if D(str(solution.get('total_distance_units')))!=total*100 or D(str(solution.get('total_distance_metres')))!=total:fail('reported_distance','total')

        return dict(valid=not any(errors.values()),checks={k:dict(passed=not v,errors=v) for k,v in errors.items()},

            raw_distance_metres=str(total),visited_customers=len(seen),used_vehicles=len(routes),peak_load_lbs=str(global_peak),latest_return_seconds=str(latest))

