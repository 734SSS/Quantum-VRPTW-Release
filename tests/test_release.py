"""Regression tests for the portable release; no expensive optimization suites."""
from pathlib import Path
from decimal import Decimal
import ast,csv,copy,hashlib,importlib,itertools,json,os,pkgutil,sys,tempfile,unittest
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'dashboard'))
from quantum_vrptw.paths import DATA
from quantum_vrptw.io import read

class DataTests(unittest.TestCase):
 def test_lossless_preprocessing_and_no_overwrite(self):
  from quantum_vrptw.preprocessing import prepare
  expected=read(DATA/'config/algorithm_parameters.json')['input_hashes']['clean']
  with tempfile.TemporaryDirectory() as td:
   out=Path(td)/'processed';self.assertEqual(prepare(DATA/'original',out),expected)
   with self.assertRaises(FileExistsError):prepare(DATA/'original',out)
 def test_raw_final_independent_audit(self):
  from quantum_vrptw.validation.independent import load_dataset,rows,audit
  result=audit(load_dataset(DATA/'processed',DATA/'original'),rows(ROOT/'results/final/routes.csv'),rows(ROOT/'results/final/customer_schedule_load_validation.csv'),read(DATA/'config/algorithm_parameters.json'))
  self.assertTrue(result['valid']);self.assertTrue(result['original_alignment_verified']);self.assertEqual(result['total_distance_km'],'682.21918');self.assertEqual((result['visited_customers'],result['active_vehicles'],result['violation_count']),(47,5,0))
 def test_validator_recomputes_capacity_and_detects_missing_visit(self):
  from quantum_vrptw.validation.independent import load_dataset,rows,audit
  data=load_dataset(DATA/'processed',DATA/'original');routes=rows(ROOT/'results/final/routes.csv');node=next(int(r['node_id']) for r in routes if r['stop_type']=='Delivery');data['nodes'][node]['weight']=Decimal(50000)
  self.assertFalse(audit(data,routes)['checks']['capacity']['passed']);data=load_dataset(DATA/'processed',DATA/'original');routes.pop(next(i for i,r in enumerate(routes) if r['stop_type']=='Delivery'));self.assertFalse(audit(data,routes)['checks']['coverage']['passed'])
 def test_validator_detects_backhaul_violation(self):
  from quantum_vrptw.validation.independent import load_dataset,rows,audit
  data=load_dataset(DATA/'processed',DATA/'original');routes=rows(ROOT/'results/final/routes.csv');a=next(i for i,r in enumerate(routes) if r['vehicle_id']=='0' and r['stop_type']=='Delivery');b=next(i for i,r in enumerate(routes) if r['vehicle_id']=='0' and r['stop_type']=='Pickup');seq_a,seq_b=routes[a]['sequence'],routes[b]['sequence'];routes[a],routes[b]=routes[b],routes[a];routes[a]['sequence'],routes[b]['sequence']=seq_a,seq_b
  self.assertFalse(audit(data,routes)['checks']['backhaul']['passed'])
 def test_start_plan_and_global_evaluator(self):
  from quantum_vrptw.rolling_horizon.bridge51 import common,previous,verify
  from quantum_vrptw.rolling_horizon.global51 import Evaluator
  import time
  data,ids=common.prepare(DATA/'processed');routes=previous.extract(read(ROOT/'results/starting_routes.json'),7);solution,checked=verify(data,routes,ids)
  self.assertTrue(checked['valid']);self.assertEqual(solution['total_distance_units'],68352060);ev=Evaluator(data,time.perf_counter()+1,1000);self.assertTrue(ev.evaluate(routes[0])[0])
 def test_dataset_license_is_separate(self):
  p=read(DATA/'provenance.json');self.assertEqual(p['license_spdx'],'CC0-1.0');self.assertTrue(all(r['byte_identical_to_pinned_author_mirror'] for r in p['csv_verification']));self.assertTrue((ROOT/'LICENSE_STATUS.md').is_file());self.assertTrue((DATA/'LICENSE.md').is_file())

class MathematicalTests(unittest.TestCase):
 def test_real_corpus_all_energy_identities_and_optimum_routes(self):
  from quantum_vrptw.qaoa.model import Model
  import numpy as np
  folders=sorted(p for p in (DATA/'qubo_samples').iterdir() if p.is_dir());self.assertEqual(len(folders),12);states=0
  for p in folders:
   m=Model(p);states+=len(m.E)
   for index in [0,len(m.E)-1,int(np.flatnonzero(m.optimal)[0])]:self.assertEqual(m.q.energy(m.X[index].tolist()),m.h.energy(m.X[index].tolist()))
   self.assertTrue(m.raw_validate_index(int(np.flatnonzero(m.optimal)[0]))['valid'])
  self.assertEqual(states,88008)
 def test_exact_slack_full_range(self):
  from quantum_vrptw.assignment.bqm import slack_weights
  from quantum_vrptw.assignment.initialization import encode_slack
  weights=slack_weights(37000);self.assertEqual(len(weights),16);self.assertEqual(sum(weights),37000)
  for n in range(37001):self.assertEqual(sum(a*b for a,b in zip(weights,encode_slack(n,weights))),n)
 def test_assignment_energy_and_independent_pairs(self):
  from quantum_vrptw.assignment.data import load
  from quantum_vrptw.assignment.compatibility import analyze
  from quantum_vrptw.assignment.bqm import build,direct_components
  from quantum_vrptw.assignment.initialization import construct
  from quantum_vrptw.assignment.validator import validate
  cfg=read(DATA/'config/assignment.json');data=load(DATA/'processed',cfg['small_customer_ids']);pairs=analyze(data);model,parts,costs=build(data,3,cfg,pairs);sample,_=construct(data,3,cfg,pairs,42);values=direct_components(sample,data,3,cfg,pairs,costs)
  self.assertTrue(validate(data,sample,3,37000,pairs)['assignment_constraints_passed']);self.assertEqual(values['capacity_equality_nonzero_count'],0);self.assertAlmostEqual(model.energy(sample),sum(values[k] for k in ['one_hot','capacity','incompatible','objective']),delta=.02)
 def test_ordering_512_states_and_explicit_time_separation(self):
  import dimod
  from quantum_vrptw.core.data_loader import load_data
  from quantum_vrptw.ordering.qubo import build,components,decode
  from quantum_vrptw.ordering.exact_reference import simulate
  data=load_data(DATA/'processed');model,obj,meta=build(data,[1,2,3],read(DATA/'config/ordering.json'));ss=dimod.ExactSolver().sample(model);self.assertEqual(len(ss),512)
  for row in ss.data():self.assertAlmostEqual(float(row.energy),components(row.sample,obj,meta)['energy_direct'],places=7)
  order=decode(ss.first.sample,meta);self.assertFalse(simulate(order,data)[0])
 def test_full_time_route_encoding(self):
  from quantum_vrptw.core.data_loader import load_data
  from quantum_vrptw.ordering.qubo import build,components,encode_route,stats
  data=load_data(DATA/'processed');model,obj,meta=build(data,[2,1],read(DATA/'config/ordering.json'),full_time=True);sample=encode_route([2,1],model,meta,data);value=components(sample,obj,meta)
  self.assertTrue(value['qubo_constraints_passed']);self.assertEqual(value['time_equality_violation_count'],0);self.assertGreater(stats(model,meta)['time_bits'],0)
 def test_same_pool_three_selectors(self):
  from quantum_vrptw.rolling_horizon.selection51 import choose
  p=DATA/'qubo_samples/qubo47_3_4_01_M3';moves=[m['move'] for m in read(p/'moves.json')];results={method:choose(moves,method,42) for method in ['greedy','exact','SA']}
  self.assertLess(results['exact']['energy_units'],results['greedy']['energy_units']);self.assertTrue(all(r['valid_selection'] for r in results.values()))
 def test_reference_has_optional_seven_vehicles_and_no_fixed_cost(self):
  from quantum_vrptw.core.data_loader import load_data
  from quantum_vrptw.reference.model import build_model
  _,routing=build_model(load_data(DATA/'processed'));self.assertEqual(routing.vehicles(),7);self.assertTrue(all(routing.GetFixedCostOfVehicle(k)==0 for k in range(7)))
 def test_qaoa_circuit_statevector_normalization(self):
  from quantum_vrptw.qaoa.model import Model
  from quantum_vrptw.qaoa.circuits import Simulator
  from qiskit.quantum_info import Statevector
  import numpy as np
  m=Model(DATA/'qubo_samples/qubo47_3_4_02_M4');sim=Simulator(m,1);theta=[.2,.4];p=sim.probabilities(theta);independent=Statevector.from_instruction(sim.bind(sim.qc,theta)).probabilities();self.assertTrue(np.allclose(p,independent));self.assertAlmostEqual(float(p.sum()),1)

class PortabilityTests(unittest.TestCase):
 def test_all_package_imports(self):
  import quantum_vrptw
  for mod in pkgutil.walk_packages(quantum_vrptw.__path__,quantum_vrptw.__name__+'.'):
   with self.subTest(module=mod.name):importlib.import_module(mod.name)
 def test_no_archives_git_or_personal_paths(self):
  forbidden=['CHATGPT_INCELEME_PAKETI','01_BASLANGIC','03_SUNUM_VE_SAVUNMA','site-packages']
  ignored={'.git','.venv','venv','runs','__pycache__','.pytest_cache'}
  candidates=[p for p in ROOT.rglob('*') if not any(v in ignored for v in p.relative_to(ROOT).parts)]
  self.assertFalse(any(p.name in forbidden for p in candidates))
  self.assertFalse(any(p.suffix.lower() in ['.zip','.qpy','.npz'] for p in candidates if p.is_file()))
  import re
  pattern=re.compile(r'[A-Za-z]:[\\/]+Users[\\/]|/Users/|[A-Za-z]:[\\/]+Program Files',re.I)
  for p in list((ROOT/'src').rglob('*.py'))+list((ROOT/'dashboard').rglob('*.py')):
   self.assertIsNone(pattern.search(p.read_text(encoding='utf-8')),p.relative_to(ROOT))

class DashboardTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.temp=tempfile.TemporaryDirectory();cls.old=os.environ.get('QVRPTW_RUNS_DIR');os.environ['QVRPTW_RUNS_DIR']=cls.temp.name
 @classmethod
 def tearDownClass(cls):
  cls.temp.cleanup()
  if cls.old is None:os.environ.pop('QVRPTW_RUNS_DIR',None)
  else:os.environ['QVRPTW_RUNS_DIR']=cls.old
 def page(self,name):
  from streamlit.testing.v1 import AppTest
  a=AppTest.from_file(str(ROOT/'dashboard/app.py'),default_timeout=40);a.session_state['page']=name;a.run();self.clean(a);return a
 def clean(self,a):self.assertEqual([e.value for e in a.exception],[]);self.assertEqual([e.value for e in a.error],[])
 def test_all_nine_views(self):
  from app import PAGES
  for name in PAGES:
   with self.subTest(page=name):self.page(name)
 def test_real_verify_and_demo_buttons(self):
  for name,key in [('Bağımsız Doğrulama','verify'),('Canlı QUBO Demosu','demo')]:
   a=self.page(name);self.assertEqual(len(a.success),0);a.button(key='execute_'+key).click().run();self.clean(a);self.assertTrue(a.session_state['live_'+key]['success']);self.assertEqual(len(a.success),1)
 def test_widgets_and_presentation_navigation(self):
  a=self.page('Rolling Horizon');a.selectbox(key='horizon').select(1500).run();a.slider(key='window_1500').set_value(30).run();self.clean(a)
  a=self.page('Araç Rotaları')
  for v in [0,1,2,3,5]:a.selectbox(key='vehicle').select(v).run();self.clean(a)
  a=self.page('QAOA Deneyleri');a.multiselect(key='groups').set_value(['finite_training','noisy_training']).run();a.multiselect(key='ps').set_value([2]).run();a.slider(key='qubits').set_value((3,8)).run();self.clean(a)
  a=self.page('Ana Sayfa');a.toggle(key='presentation').set_value(True).run();self.clean(a);self.assertEqual(len(a.radio(key='page').options),8);a.button(key='next').click().run();self.clean(a);self.assertEqual(a.radio(key='page').value,'Rolling Horizon')
 def test_failed_command_never_green(self):
  from unittest.mock import patch
  import subprocess
  a=self.page('Bağımsız Doğrulama')
  with patch('operations.subprocess.run',return_value=subprocess.CompletedProcess([],19,'','TEST_ONLY expected failure')):a.button(key='execute_verify').click().run()
  self.assertEqual(len(a.success),0);self.assertFalse(a.session_state['live_verify']['success']);self.assertTrue(any('TEST_ONLY' in e.value for e in a.error))

if __name__=='__main__':unittest.main(verbosity=2)
