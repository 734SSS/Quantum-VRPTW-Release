"""Window-factor experiment; all accepted batches are full-plan verified."""

from collections import Counter

import time

from .bridge51 import common,previous,check_plan,pools,save,fingerprint,verify

SHIFT=2880000

from .window46 import step_ticks,membership,intersects

from .pool51 import generate

from .selection51 import choose





def run_trial(data,ids,initial,job,settings,out,raw):

    out.mkdir(parents=True);start=time.perf_counter();deadline=start+settings['trial_seconds']

    variant=job['variant'];routes=[r[:] for r in initial];counts=Counter();timings=Counter();accepted=[];passes=[];Ms=[];Ls=[];uncapped=[]

    t=time.perf_counter();solution,validation=verify(data,routes,ids,raw);timings['validation_seconds']+=time.perf_counter()-t

    assert validation['valid'];initial_distance=solution['total_distance_units'];timeout=False;stop='pass_limit'

    step=step_ticks(variant['H_seconds'],variant['overlap'])

    for turn in range(variant['passes']):

        beginning=solution['total_distance_units'];pass_moves=0

        for window,left in enumerate(range(0,SHIFT,step)):

            if time.perf_counter()>=deadline:timeout=True;stop='trial_time_limit';break

            right=min(SHIFT,left+variant['H_seconds']*100)

            t=time.perf_counter();current=check_plan(data,routes);assert current['valid']

            active,domains=membership(data,routes,current['profiles'],left,right,variant['membership'])

            timings['schedule_membership_seconds']+=time.perf_counter()-t

            t=time.perf_counter();pool=generate(data,routes,current['profiles'],active,variant['cap'],variant['cross_boundary'],settings['frozen_motion_config'],job.get('allowed'))

            elapsed=time.perf_counter()-t;timings['generation_seconds']+=elapsed;counts.update(pool['counts']);counts['windows']+=1

            counts['boundary_input']+=pool['boundary']['input_proposals'];counts['boundary_rejected']+=pool['boundary']['rejected']

            oldstarts={s['i']:s['start'] for p in current['profiles'] for s in p['stops']}

            w=dict(turn=turn,window=window,left_ticks=left,right_ticks=right,active=sorted(active),domains=domains,

                current_starts=oldstarts,routes_before=routes,state_sha256=fingerprint(routes),pool=pool,generation_seconds=elapsed,

                before_units=current['distance'],accepted=False)

            if pool['moves']:

                d=choose(pool['moves'],job['engine'],job.get('seed',42)+turn*100000+window*101);w['decision']=d;Ms.append(d['M']);Ls.append(d['L']);uncapped.append(len(pool['all_best']))

                counts['decisions']+=1;timings['BQM_build_seconds']+=d['build_seconds'];timings['solver_seconds']+=d['solver_seconds'];timings['shadow_solver_seconds']+=d['shadow_solver_seconds']

                selected=[pool['moves'][i] for i in d['selected']] if d['valid_selection'] else [];w['selected_moves']=selected

                if not d['valid_selection']:counts['invalid_actor_selection']+=1;w['rejection']='conflicting_SA_sample_rejected_without_fallback'

                assert all(not a['mask']&b['mask'] for n,a in enumerate(selected) for b in selected[n+1:])

                if selected:

                    proposed=pools.apply(routes,selected)

                    t=time.perf_counter();new,v=verify(data,proposed,ids,raw);timings['validation_seconds']+=time.perf_counter()-t

                    delta=new['total_distance_units']-current['distance'];predicted=sum(m['delta_units'] for m in selected)

                    w.update(validation=v,actual_delta_units=delta,predicted_delta_units=predicted)

                    if v['valid'] and delta==predicted and delta<0:

                        partial=routes;distance=current['distance']

                        for m in selected:

                            partial=pools.apply(partial,[m]);t=time.perf_counter();s,cv=verify(data,partial,ids,raw)

                            timings['validation_seconds']+=time.perf_counter()-t

                            assert cv['valid'] and s['total_distance_units']-distance==m['delta_units']

                            accepted.append(dict(turn=turn,window=window,move=m,before_units=distance,after_units=s['total_distance_units'],validation=cv))

                            distance=s['total_distance_units'];counts['accepted_'+m['kind']]+=1

                        newstarts={s['node_id']:s['service_start_ticks'] for r in new['routes'] for s in r['stops'] if s['node_id']}

                        changed=[dict(i=i,old_start=oldstarts[i],new_start=newstarts[i],eligible_before=i in active,

                            old_in_actual_window=intersects(oldstarts[i],oldstarts[i],left,right),new_in_actual_window=intersects(newstarts[i],newstarts[i],left,right))

                            for i in oldstarts if newstarts[i]!=oldstarts[i]]

                        w['schedule_changes']=changed;counts['outside_eligibility_time_changes']+=sum(not x['eligible_before'] for x in changed)

                        routes=proposed;solution=new;validation=v;counts['accepted_moves']+=len(selected);counts['accepted_batches']+=1;pass_moves+=len(selected)

                        w.update(accepted=True,routes_after=routes,after_units=new['total_distance_units'])

                        save(out/'last_valid_checkpoint.json',dict(routes=routes,distance_units=new['total_distance_units'],validation=v))

                    else:counts['rejected_selected_batches']+=1;w['rejection']='invalid_nonimproving_or_delta_mismatch'

                else:counts['zero_selections']+=1

            else:counts['empty_windows']+=1

            t=time.perf_counter();save(out/f'pass_{turn:02d}_window_{window:03d}.json',w);timings['window_IO_seconds']+=time.perf_counter()-t

        passes.append(dict(turn=turn,before_units=beginning,after_units=solution['total_distance_units'],accepted_moves=pass_moves,completed=not timeout))

        if timeout:break

        if not pass_moves:stop='no_accepted_move_in_complete_pass';break

    t=time.perf_counter();solution,validation=verify(data,routes,ids,raw);timings['validation_seconds']+=time.perf_counter()-t

    assert validation['valid'];assert job.get('allowed') is None or all(not r for k,r in enumerate(routes) if k not in job['allowed']);common.export_routes(out,solution);save(out/'validation.json',validation);save(out/'accepted_moves.json',accepted);save(out/'passes.json',passes)

    elapsed=time.perf_counter()-start

    summary=dict(job=job,valid=True,start_km=initial_distance/100000,end_km=solution['total_distance_units']/100000,

        improvement_percent=(initial_distance-solution['total_distance_units'])/initial_distance*100,vehicles=solution['used_vehicles'],

        step_seconds=step/100,counts=dict(counts),timings=dict(timings),M_min=min(Ms,default=0),M_mean=sum(Ms)/len(Ms) if Ms else 0,M_max=max(Ms,default=0),

        L_max=max(Ls,default=0),uncapped_M_max=max(uncapped,default=0),uncapped_M_mean=sum(uncapped)/len(uncapped) if uncapped else 0,

        completed_passes=sum(p['completed'] for p in passes),stop=stop,timed_out=timeout,total_seconds=elapsed,over_budget_seconds=max(0,elapsed-settings['trial_seconds']),

        scope='Frozen BQM; chosen actor exact/greedy/SA and same-state other selectors logged. Classical global generation is separate. Closed donor cannot reopen; actual M excludes empty windows.')

    save(out/'summary.json',summary);return summary

