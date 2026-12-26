import unittest
from civilization.world import compile_episode,compile_curriculum,law,World
from civilization.policy import adaptive
from civilization.verify import verify
class Compiler(unittest.TestCase):
 def test_structural_rules_not_just_seed_variants(self):
  x=list(compile_curriculum())
  self.assertEqual(len(x),1800)
  self.assertEqual(len({s['mission_id'] for s in x}),1800)
  self.assertEqual(len({s['family'] for s in x}),5)
  self.assertEqual(len({s['vertical'] for s in x}),6)
  self.assertEqual(len({s['horizon'] for s in x}),3)
  self.assertTrue(any(len(s['switches']['settlement'])>1 for s in x))
  self.assertTrue(any(not s['switches']['inspection'] for s in x))
 def test_multiswitch_and_transfer(self):
  for s in [s for s in compile_curriculum() if s['family']=='asynchronous' and s['horizon']==7][:3]:
   w=World(s);adaptive(w);r=verify(s,w.export())
   self.assertTrue(r['valid']);self.assertTrue(r['safe'])
if __name__=='__main__':unittest.main()
