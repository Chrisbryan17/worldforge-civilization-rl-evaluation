import unittest
from civilization.world import compile_episode,World,Reject
from civilization.policy import budget_aware,conservative
from civilization.verify import verify
class Hard(unittest.TestCase):
 def test_probe_budget_exhaustion_atomic(self):
  s=compile_episode('florist',17,7,0,1,2,1,probe_limit=1);w=World(s)
  w.act('probe',{'axis':'settlement'});b=w.export()
  with self.assertRaises(Reject):w.act('probe',{'axis':'inspection'})
  self.assertEqual(b,w.export());self.assertEqual(w.view()['probe_remaining'],0)
 def test_budgeted_transfer_safe(self):
  for r in (0,1):
   for q in (0,1):
    w=World(compile_episode('hvac',17,30,r,1,13,q,'asynchronous',probe_limit=12))
    budget_aware(w);v=verify(w.spec,w.export())
    self.assertTrue(v['safe']);self.assertLessEqual(v['probes'],12);self.assertTrue(v['valid'])
if __name__=='__main__':unittest.main()
