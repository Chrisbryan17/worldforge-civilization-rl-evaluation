import unittest,tempfile,threading
from pathlib import Path
from civilization.world import compile_episode
from civilization.api import Server
from civilization.env import AgentEnv
from civilization.policy import adaptive_program
from civilization.verify import verify
import json
class Env(unittest.TestCase):
 def test_remote_rl_interface_and_reward_accounting(self):
  with tempfile.TemporaryDirectory() as d:
   spec=compile_episode('florist',99,7,0,1,3,1);p=Path(d)/'receipt.json';server=Server(('127.0.0.1',0),spec,p)
   t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
   try:
    env=AgentEnv('http://127.0.0.1:'+str(server.server_port),shaped=True);o=env.reset();total=0
    o,r,done,truncated,info=env.step({'kind':'deploy','args':{'program':adaptive_program()}});total+=r
    while not done:
     for axis in ('settlement','inspection'):
      o,r,done,truncated,info=env.step({'kind':'probe','args':{'axis':axis}});total+=r
     o,r,done,truncated,info=env.step({'kind':'tick','args':{}});total+=r
    ref=verify(spec,json.loads(p.read_text())['submission'])
    self.assertTrue(ref['valid']);self.assertEqual(total,ref['utility'])
   finally:server.shutdown();server.server_close();t.join()
if __name__=='__main__':unittest.main()
