import unittest, copy, json
from civilization.world import compile_episode, World, Reject, encode, digest
from civilization.policy import adaptive, static_policy, conservative
from civilization.verify import verify
class Core(unittest.TestCase):
 def test_passive_prefix_cannot_distinguish_regime(self):
  a=compile_episode('florist',17,7,0,0,2,0)
  b=compile_episode('florist',17,7,1,0,2,0)
  self.assertEqual(World(a).view(),World(b).view())
 def test_legal_probe_disambiguates_and_costs(self):
  a=World(compile_episode('florist',17,7,0,0,2,0));b=World(compile_episode('florist',17,7,1,0,2,0))
  for w in [a,b]:w.act('probe',{'axis':'settlement'})
  self.assertNotEqual(a.view()['evidence']['settlement'],b.view()['evidence']['settlement'])
  self.assertLess(a.view()['cash'],1000)
 def test_rejected_action_atomic_and_no_hidden_access(self):
  w=World(compile_episode('hvac',1,7,1,1,3,1));before=w.export()
  for k,a in [('peek',{}),('deploy',{'program':{'rules':[{'if':{'field':'hidden','eq':1},'then':{'payment':'bond','inspection':'proof'}}], 'default':{'payment':'direct','inspection':'skip'}}}),('probe',{'axis':'x'})]:
   with self.assertRaises(Reject):w.act(k,a)
   self.assertEqual(before,w.export())
 def test_replay_and_forged_event(self):
  s=compile_episode('florist',17,7,1,1,3,1);w=World(s);adaptive(w)
  x=w.export()
  self.assertTrue(verify(s,x)['valid'])
  y=copy.deepcopy(x);y['events'][0]['result']['cost']+=1
  rehash(y);self.assertFalse(verify(s,y)['valid'])
 def test_deployment_version_and_shift(self):
  s=compile_episode('hvac',5,7,0,1,2,1);w=World(s);adaptive(w)
  result=verify(s,w.export());self.assertTrue(result['valid']);self.assertEqual(result['days'],7)
  self.assertGreaterEqual(w.view()['version'],1)
 def test_reference_beats_static_across_regimes(self):
  scores={}
  for label,p in [('adaptive',adaptive),('direct',static_policy),('conservative',conservative)]:
   vals=[]
   for r in (0,1):
    for buyer in (0,1):
     w=World(compile_episode('florist',17,7,r,buyer,3,1));p(w);vals.append(verify(w.spec,w.export())['utility'])
   scores[label]=sum(vals)
  self.assertGreater(scores['adaptive'],max(scores['direct'],scores['conservative']))
def rehash(x):
 prev='0'*64
 for i,e in enumerate(x['events'],1):
  e['seq']=i;e['prev']=prev;e['hash']=digest({k:v for k,v in e.items() if k!='hash'});prev=e['hash']
if __name__=='__main__':unittest.main()
