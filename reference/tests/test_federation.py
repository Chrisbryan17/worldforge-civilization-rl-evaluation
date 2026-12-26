import unittest,copy
from civilization.federation import compile_federation,Federation,network_policy
from civilization.federation_verify import verify_federation
class FederationTest(unittest.TestCase):
 def test_funds_and_probes_are_independently_replayed(self):
  s=compile_federation(41,7,3);w=Federation(s);network_policy(w);r=verify_federation(s,w.export())
  self.assertTrue(r['valid']);self.assertEqual(r['days'],7);self.assertEqual(r['markets'],3);self.assertLessEqual(r['probes'],s['probe_limit'])
 def test_causal_shocks_and_tampering(self):
  s=compile_federation(42,7,3);w=Federation(s)
  w.act('advance',{})
  # No local mechanisms = no deliveries; ring downstream loses capacity next day.
  o=w.view()
  self.assertTrue(all(x['observation']['market']['capacity']<s['markets'][i]['tape'][1]['capacity'] for i,x in enumerate(o['markets'])))
  network_policy(w);x=w.export();self.assertTrue(verify_federation(s,x)['valid'])
  y=copy.deepcopy(x);y['markets'][0]['final']['cash']+=1
  self.assertFalse(verify_federation(s,y)['valid'])
 def test_global_probe_budget(self):
  s=compile_federation(4,7,3,probe_limit=1);w=Federation(s)
  w.act('local',{'market':0,'kind':'probe','args':{'axis':'settlement'}})
  x=w.export()
  with self.assertRaises(ValueError):w.act('local',{'market':1,'kind':'probe','args':{'axis':'inspection'}})
  self.assertEqual(x,w.export())
if __name__=='__main__':unittest.main()
class NetworkHttp(unittest.TestCase):
 def test_network_remote_interface(self):
  from civilization.api import Server
  from civilization.env import AgentEnv
  import tempfile,threading,json
  from pathlib import Path
  with tempfile.TemporaryDirectory() as d:
   s=compile_federation(31,7,3);p=Path(d)/'receipt';server=Server(('127.0.0.1',0),s,p)
   t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
   try:
    client=AgentEnv('http://127.0.0.1:'+str(server.server_port),shaped=True);o=client.reset();total=0
    self.assertEqual(len(o['markets']),3);self.assertNotIn('regime',o['markets'][0]['observation'])
    from civilization.policy import budget_program
    for m in range(3):
     o,r,done,truncated,info=client.step({'kind':'local','args':{'market':m,'kind':'deploy','args':{'program':budget_program()}}});total+=r;self.assertTrue(info['accepted'])
    while not done:
     o,r,done,truncated,info=client.step({'kind':'advance','args':{}});total+=r;self.assertTrue(info['accepted'])
    v=verify_federation(s,json.loads(p.read_text())['submission']);self.assertTrue(v['valid']);self.assertEqual(v['utility'],total)
   finally:server.shutdown();server.server_close();t.join()
